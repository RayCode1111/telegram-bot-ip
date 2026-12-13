"""In-process duplicate, rate, and concurrency protection for searches."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from book_bot import config


class SearchCoordinator:
    def __init__(self):
        self._active_users: set[int] = set()
        self._announced_busy: set[int] = set()
        self._last_search: dict[int, float] = {}
        self._recent_searches: dict[int, deque[float]] = defaultdict(deque)
        self._recent_global_searches: deque[float] = deque()
        self._recent_global_downloads: deque[float] = deque()
        self._semaphore = asyncio.Semaphore(config.MAX_CONCURRENT_SEARCHES)
        self._last_prune = 0.0

    def is_active(self, user_id: int) -> bool:
        return user_id in self._active_users

    def should_announce_busy(self, user_id: int) -> bool:
        if user_id in self._announced_busy:
            return False
        self._announced_busy.add(user_id)
        return True

    async def acquire(self, user_id: int) -> str | None:
        now = time.monotonic()
        if user_id in self._active_users:
            return "busy"
        previous = self._last_search.get(user_id)
        if previous is not None and now - previous < config.USER_SEARCH_COOLDOWN_SECONDS:
            return "rate_limit"
        if (
            now - self._last_prune >= 60
            or len(self._last_search) >= config.MAX_TRACKED_SEARCH_USERS
        ):
            for tracked_user, last in tuple(self._last_search.items()):
                if (
                    tracked_user not in self._active_users
                    and now - last >= max(60, config.USER_SEARCH_COOLDOWN_SECONDS)
                ):
                    self._last_search.pop(tracked_user, None)
                    self._recent_searches.pop(tracked_user, None)
            self._last_prune = now
        if (
            user_id not in self._last_search
            and len(self._last_search) >= config.MAX_TRACKED_SEARCH_USERS
        ):
            return "service_busy"
        recent = self._recent_searches.get(user_id, deque())
        while recent and now - recent[0] >= 60:
            recent.popleft()
        if len(recent) >= config.USER_SEARCHES_PER_MINUTE:
            return "rate_limit"
        while self._recent_global_searches and now - self._recent_global_searches[0] >= 60:
            self._recent_global_searches.popleft()
        if len(self._recent_global_searches) >= config.MAX_GLOBAL_SEARCHES_PER_MINUTE:
            return "service_busy"
        self._recent_searches[user_id] = recent
        self._active_users.add(user_id)
        self._last_search[user_id] = now
        recent.append(now)
        self._recent_global_searches.append(now)
        self._announced_busy.discard(user_id)
        try:
            await asyncio.wait_for(self._semaphore.acquire(), timeout=2)
        except TimeoutError:
            self._active_users.discard(user_id)
            return "service_busy"
        return None

    def admit_download(self) -> bool:
        now = time.monotonic()
        while self._recent_global_downloads and now - self._recent_global_downloads[0] >= 60:
            self._recent_global_downloads.popleft()
        if len(self._recent_global_downloads) >= config.MAX_GLOBAL_DOWNLOADS_PER_MINUTE:
            return False
        self._recent_global_downloads.append(now)
        return True

    def release(self, user_id: int) -> None:
        if user_id in self._active_users:
            self._active_users.remove(user_id)
            self._semaphore.release()
        self._announced_busy.discard(user_id)
