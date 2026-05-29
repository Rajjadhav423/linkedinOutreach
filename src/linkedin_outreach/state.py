from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .models import ProfileContext, Target


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class StateStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        schema_path = Path("schema.sql")
        if not schema_path.exists():
            schema_path = Path(__file__).resolve().parents[2] / "schema.sql"
        schema = schema_path.read_text(encoding="utf-8")
        with self.connect() as connection:
            connection.executescript(schema)

    def upsert_targets(self, targets: Iterable[Target]) -> None:
        with self.connect() as connection:
            for target in targets:
                connection.execute(
                    """
                    INSERT INTO outreach_actions (
                        linkedin_url, first_name, last_name, company, role, status, sheet_row, updated_at
                    ) VALUES (?, ?, ?, ?, ?, COALESCE(NULLIF(?, ''), 'new'), ?, ?)
                    ON CONFLICT(linkedin_url) DO UPDATE SET
                        first_name=excluded.first_name,
                        last_name=excluded.last_name,
                        company=excluded.company,
                        role=excluded.role,
                        status=CASE
                            WHEN excluded.status IS NOT NULL AND excluded.status != '' THEN excluded.status
                            ELSE outreach_actions.status
                        END,
                        sheet_row=excluded.sheet_row,
                        updated_at=excluded.updated_at
                    """,
                    (
                        target.linkedin_url,
                        target.first_name,
                        target.last_name,
                        target.company,
                        target.role,
                        target.status,
                        target.row_number,
                        utc_now(),
                    ),
                )

    def count_sent_today(self) -> int:
        today = datetime.now(timezone.utc).date().isoformat()
        with self.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM outreach_actions WHERE status='sent' AND sent_timestamp LIKE ?",
                (f"{today}%",),
            ).fetchone()
        return int(row["total"])

    def next_targets(self, limit: int) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return list(
                connection.execute(
                    """
                    SELECT * FROM outreach_actions
                    WHERE COALESCE(status, 'new') IN ('', 'new', 'queued', 'failed_retryable')
                    ORDER BY id ASC
                    LIMIT ?
                    """,
                    (limit,),
                )
            )

    def pending_for_followup(self, older_than_iso: str) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return list(
                connection.execute(
                    """
                    SELECT * FROM outreach_actions
                    WHERE status='sent' AND sent_timestamp <= ?
                    ORDER BY sent_timestamp ASC
                    """,
                    (older_than_iso,),
                )
            )

    def mark_profile_context(self, linkedin_url: str, context: ProfileContext) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE outreach_actions
                SET profile_name=?, headline=?, current_role=?, recent_activity=?,
                    mutual_connections=?, updated_at=?
                WHERE linkedin_url=?
                """,
                (
                    context.name,
                    context.headline,
                    context.current_role,
                    context.recent_activity,
                    context.mutual_connections,
                    utc_now(),
                    linkedin_url,
                ),
            )

    def mark_sent(self, linkedin_url: str, note: str) -> str:
        timestamp = utc_now()
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE outreach_actions
                SET status='sent', final_note=?, sent_timestamp=?, error=NULL, updated_at=?
                WHERE linkedin_url=?
                """,
                (note, timestamp, timestamp, linkedin_url),
            )
        return timestamp

    def mark_status(self, linkedin_url: str, status: str, timestamp_column: str | None = None, error: str = "") -> str:
        timestamp = utc_now()
        allowed_timestamp_columns = {"accepted_timestamp", "withdrawn_timestamp", "last_checked_timestamp"}
        assignments = ["status=?", "error=?", "updated_at=?"]
        values: list[str] = [status, error, timestamp]
        if timestamp_column:
            if timestamp_column not in allowed_timestamp_columns:
                raise ValueError(f"Unsupported timestamp column: {timestamp_column}")
            assignments.append(f"{timestamp_column}=?")
            values.append(timestamp)
        values.append(linkedin_url)
        with self.connect() as connection:
            connection.execute(
                f"UPDATE outreach_actions SET {', '.join(assignments)} WHERE linkedin_url=?",
                values,
            )
        return timestamp
