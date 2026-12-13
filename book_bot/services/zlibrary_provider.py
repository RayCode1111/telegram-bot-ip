"""Small standalone client for the Z-Library EAPI used by this bot."""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

from book_bot import config

logger = logging.getLogger(__name__)

DEFAULT_DOMAINS = ("z-library.ec", "z-library.sk", "1lib.sk")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
        "Chrome/120.0.0.0 Mobile Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/x-www-form-urlencoded",
    "source": "android",
}


class ProviderError(RuntimeError):
    """A provider request failed without exposing credentials or response data."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _hostname(value: str) -> str:
    value = value.strip().lower().rstrip(".")
    if value.startswith(("https://", "http://")):
        value = urlsplit(value).hostname or ""
    if not value or not re.fullmatch(r"[a-z0-9.-]{1,253}", value):
        raise ProviderError("invalid_domain")
    labels = value.split(".")
    if len(labels) < 2 or any(
        not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
        for label in labels
    ):
        raise ProviderError("invalid_domain")
    return value


def _normalize_book(raw: dict) -> dict:
    author = raw.get("author") or ""
    return {
        "id": str(raw.get("id") or ""),
        "hash": str(raw.get("hash") or raw.get("book_hash") or ""),
        "book_hash": str(raw.get("hash") or raw.get("book_hash") or ""),
        "title": str(raw.get("title") or raw.get("name") or ""),
        "name": str(raw.get("title") or raw.get("name") or ""),
        "author": str(author),
        "authors": [str(author)] if author else [],
        "year": raw.get("year") or "",
        "language": raw.get("language") or "",
        "extension": str(raw.get("extension") or "").lower().lstrip("."),
        "size": raw.get("filesize") or raw.get("size") or "",
        "cover": raw.get("cover") or raw.get("cover_url") or "",
        "url": raw.get("href") or raw.get("url") or "",
        "isbn": raw.get("isbn") or "",
        "publisher": raw.get("publisher") or "",
        "pages": raw.get("pages") or "",
    }


class ZLibraryProvider:
    """One authenticated EAPI session, kept local to a search or download."""

    def __init__(self, domain: str, timeout: float = 30):
        self.domain = _hostname(domain)
        self.timeout = max(5.0, float(timeout))
        self.client = httpx.AsyncClient(
            headers=HEADERS,
            timeout=httpx.Timeout(self.timeout, connect=min(self.timeout, 10.0)),
            follow_redirects=False,
        )
        self.user_id = ""
        self.user_key = ""

    @property
    def base_url(self) -> str:
        return f"https://{self.domain}"

    async def close(self) -> None:
        await self.client.aclose()

    async def _json(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = await self.client.request(
                method, f"{self.base_url}{path}", **kwargs
            )
        except httpx.TimeoutException as error:
            raise ProviderError("timeout") from error
        except httpx.HTTPError as error:
            raise ProviderError("provider_unreachable") from error

        if response.status_code in (307, 403, 513, 517) or "diamwall" in response.text.lower():
            raise ProviderError("provider_blocked")
        try:
            payload = response.json()
        except ValueError as error:
            raise ProviderError("invalid_provider_response") from error
        if not isinstance(payload, dict):
            raise ProviderError("invalid_provider_response")
        if response.status_code >= 400:
            error = str(payload.get("error") or "").strip().lower()
            auth_errors = {
                "please login",
                "authentication required",
                "incorrect email or password",
                "authorization failed",
            }
            if response.status_code == 401 or error in auth_errors:
                raise ProviderError("authentication_failed")
            if response.status_code == 400:
                raise ProviderError("provider_blocked")
            raise ProviderError("provider_error")
        if payload.get("success") == 0:
            error = str(payload.get("error") or "").strip().lower()
            if error in {
                "please login",
                "authentication required",
                "incorrect email or password",
                "authorization failed",
            }:
                raise ProviderError("authentication_failed")
            raise ProviderError("provider_blocked")
        return payload

    async def login(self, email: str, password: str) -> None:
        payload = await self._json(
            "POST",
            "/eapi/user/login",
            data={"email": email, "password": password},
        )
        user = payload.get("user")
        if payload.get("success") != 1 or not isinstance(user, dict):
            raise ProviderError("authentication_failed")
        self.user_id = str(user.get("id") or "")
        self.user_key = str(user.get("remix_userkey") or "")
        if not self.user_id or not self.user_key:
            raise ProviderError("authentication_failed")
        self.client.cookies.update(
            {"remix_userid": self.user_id, "remix_userkey": self.user_key}
        )

    async def search(self, query: str, *, exact: bool) -> list[dict]:
        data: dict[str, object] = {"message": query, "limit": "50", "page": "1"}
        if exact:
            data["e"] = "1"
        payload = await self._json("POST", "/eapi/book/search", data=data)
        books = payload.get("books")
        if not isinstance(books, list):
            raise ProviderError("invalid_provider_response")
        return [_normalize_book(book) for book in books if isinstance(book, dict)]

    async def download(self, book: dict, output_dir: str, filename: str) -> Path:
        book_id = str(book.get("id") or "")
        book_hash = str(book.get("hash") or book.get("book_hash") or "")
        if not book_id.isdigit() or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", book_hash):
            raise ProviderError("invalid_book_reference")
        payload = await self._json("GET", f"/eapi/book/{book_id}/{book_hash}/file")
        file_data = payload.get("file")
        link = (
            (file_data.get("downloadLink") if isinstance(file_data, dict) else None)
            or payload.get("downloadLink")
            or payload.get("url")
            or payload.get("link")
        )
        if not isinstance(link, str) or not link.strip():
            raise ProviderError("download_link_missing")
        link = urljoin(f"{self.base_url}/", link)
        if urlsplit(link).scheme != "https" or not urlsplit(link).hostname:
            raise ProviderError("invalid_download_link")

        output_path = Path(output_dir) / filename
        try:
            async with httpx.AsyncClient(
                headers={"User-Agent": HEADERS["User-Agent"]},
                follow_redirects=False,
                timeout=httpx.Timeout(self.timeout, connect=min(self.timeout, 10.0)),
            ) as downloader:
                current_url = link
                for redirect_count in range(6):
                    parts = urlsplit(current_url)
                    if parts.scheme != "https" or not parts.hostname:
                        raise ProviderError("invalid_download_link")
                    cookies = (
                        {"remix_userid": self.user_id, "remix_userkey": self.user_key}
                        if parts.hostname.lower() == self.domain
                        else {}
                    )
                    async with downloader.stream(
                        "GET", current_url, cookies=cookies
                    ) as response:
                        if response.status_code in (301, 302, 303, 307, 308):
                            location = response.headers.get("location")
                            if not location or redirect_count == 5:
                                raise ProviderError("download_redirect_failed")
                            current_url = urljoin(current_url, location)
                            continue
                        response.raise_for_status()
                        with output_path.open("wb") as output:
                            async for chunk in response.aiter_bytes():
                                output.write(chunk)
                        break
        except httpx.TimeoutException as error:
            output_path.unlink(missing_ok=True)
            raise ProviderError("timeout") from error
        except (httpx.HTTPError, OSError) as error:
            output_path.unlink(missing_ok=True)
            raise ProviderError("download_failed") from error
        if not output_path.is_file() or output_path.stat().st_size == 0:
            output_path.unlink(missing_ok=True)
            raise ProviderError("download_failed")
        return output_path


async def open_provider(timeout: float = 30) -> ZLibraryProvider:
    email = os.getenv("ZLIBRARY_EMAIL", "").strip()
    password = os.getenv("ZLIBRARY_PASSWORD", "")
    if not email or not password:
        raise ProviderError("credentials_missing")

    pinned_domain = config.ZLIBRARY_EAPI_DOMAIN
    domains = (_hostname(pinned_domain),) if pinned_domain else DEFAULT_DOMAINS
    last_error: ProviderError | None = None
    for domain in domains:
        provider = ZLibraryProvider(domain, timeout)
        try:
            await provider.login(email, password)
            return provider
        except ProviderError as error:
            await provider.close()
            last_error = error
            if pinned_domain:
                break
            # Credentials rejected on one reachable domain should not be sent
            # repeatedly to more domains.
            if error.args and error.args[0] == "authentication_failed":
                break
            logger.warning("Z-Library endpoint %s was unavailable: %s", domain, error)
    raise last_error or ProviderError("provider_unreachable")
