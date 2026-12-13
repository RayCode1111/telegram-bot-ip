#!/usr/bin/env python3
"""Export stored bot transcripts to CSV or a multi-sheet Excel workbook."""

from __future__ import annotations

import argparse
import csv
import sqlite3
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = PROJECT_DIR / "data" / "bot_analytics.sqlite3"


def spreadsheet_safe(value: str) -> str:
    """Prevent spreadsheet apps from interpreting transcript text as formulas."""
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def export(database: Path, output: Path, conversation: str | None = None) -> int:
    if not database.is_file():
        raise FileNotFoundError(f"Transcript database not found: {database}")

    # Read-only access avoids creating or modifying the bot's database.
    uri = database.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    try:
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            output.parent.chmod(0o700)
        except OSError:
            pass
        query = """SELECT conversation_key, role, message_type, content, language, created_at
                   FROM messages"""
        params: tuple[str, ...] = ()
        if conversation:
            query += " WHERE conversation_key = ?"
            params = (conversation,)
        query += " ORDER BY conversation_key, created_at, id"
        rows = connection.execute(query, params)
        with output.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(("Conversation", "Time (UTC)", "Speaker", "Message type", "Language", "Message"))
            count = 0
            for row in rows:
                writer.writerow(_row_values(row))
                count += 1
    finally:
        connection.close()

    try:
        output.chmod(0o600)
    except OSError:
        pass
    return count


def _row_values(row: sqlite3.Row) -> tuple[str, ...]:
    return (
        row["conversation_key"],
        row["created_at"],
        row["role"],
        row["message_type"],
        row["language"],
        spreadsheet_safe(row["content"]),
    )


def export_xlsx(database: Path, output: Path, conversation: str | None = None) -> tuple[int, int]:
    """Export each conversation to its own worksheet; return messages and sheets."""
    try:
        from openpyxl import Workbook
    except ImportError as error:
        raise RuntimeError("XLSX export needs openpyxl; install project requirements first") from error

    if not database.is_file():
        raise FileNotFoundError(f"Transcript database not found: {database}")

    uri = database.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    workbook = Workbook(write_only=True)
    index = workbook.create_sheet("Index")
    header = ("Worksheet", "Conversation key", "Messages")
    index.append(header)
    total_messages = 0
    sheet_count = 0
    try:
        query = """SELECT conversation_key, role, message_type, content, language, created_at
                   FROM messages"""
        params: tuple[str, ...] = ()
        if conversation:
            query += " WHERE conversation_key = ?"
            params = (conversation,)
        query += " ORDER BY conversation_key, created_at, id"
        rows = connection.execute(query, params)

        for sheet_number, (conversation_key, conversation_rows) in enumerate(
            groupby(rows, key=lambda row: row["conversation_key"]), start=1
        ):
            sheet_name = f"Chat {sheet_number:03d}"
            sheet = workbook.create_sheet(sheet_name)
            sheet.freeze_panes = "A2"
            sheet.append(("Conversation", "Time (UTC)", "Speaker", "Message type", "Language", "Message"))
            message_count = 0
            for row in conversation_rows:
                sheet.append(_row_values(row))
                message_count += 1
            index.append((sheet_name, conversation_key, message_count))
            total_messages += message_count
            sheet_count += 1

        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            output.parent.chmod(0o700)
        except OSError:
            pass
        workbook.save(output)
    finally:
        connection.close()

    try:
        output.chmod(0o600)
    except OSError:
        pass
    return total_messages, sheet_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE,
                        help=f"SQLite database path (default: {DEFAULT_DATABASE})")
    parser.add_argument("--output", type=Path,
                        help="Output file (default: timestamped CSV in exports/)")
    parser.add_argument("--format", choices=("csv", "xlsx"),
                        help="Export format (inferred from --output when possible; otherwise csv)")
    parser.add_argument("--conversation", help="Export only this pseudonymous conversation key")
    args = parser.parse_args()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    export_format = args.format or (args.output.suffix.lower().lstrip(".") if args.output else "csv")
    if export_format not in {"csv", "xlsx"}:
        parser.error("--output must end in .csv or .xlsx")
    output = args.output or PROJECT_DIR / "exports" / f"conversations-{stamp}.{export_format}"
    if output.suffix.lower() != f".{export_format}":
        parser.error(f"--output extension must match --format {export_format}")
    try:
        if export_format == "xlsx":
            count, sheets = export_xlsx(args.database, output, args.conversation)
        else:
            count = export(args.database, output, args.conversation)
            sheets = None
    except (OSError, sqlite3.Error) as error:
        parser.error(str(error))
    except RuntimeError as error:
        parser.error(str(error))
    suffix = f" across {sheets} conversation sheets" if sheets is not None else ""
    print(f"Exported {count} messages{suffix} to {output.resolve()}")
    if count == 0:
        print("No transcript rows matched the export selection.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
