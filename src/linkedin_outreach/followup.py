from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .browser import LinkedInAutomator, PauseCondition
from .config import Settings
from .logging import logger
from .models import Target
from .runner import build_repository
from .state import StateStore


class FollowUpRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.repository = build_repository(settings)
        self.state = StateStore(settings.state_db_path)

    def run(self) -> None:
        self.settings.ensure_directories()
        self.state.initialize()
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.settings.followup_after_days)
        rows = self.state.pending_for_followup(cutoff.isoformat(timespec="seconds"))
        logger.info("Loaded {} invitation(s) for follow-up", len(rows))
        with LinkedInAutomator(self.settings) as browser:
            for row in rows:
                target = Target(linkedin_url=row["linkedin_url"], row_number=row["sheet_row"])
                try:
                    status = browser.check_invitation_status(target.linkedin_url)
                    timestamp_column = "accepted_timestamp" if status == "accepted" else "withdrawn_timestamp" if status == "withdrawn" else "last_checked_timestamp"
                    timestamp = self.state.mark_status(target.linkedin_url, status, timestamp_column=timestamp_column)
                    updates = {"status": status, "error": ""}
                    if status == "accepted":
                        updates["accepted_timestamp"] = timestamp
                    elif status == "withdrawn":
                        updates["withdrawn_timestamp"] = timestamp
                    self.repository.update_row(target, updates)
                except PauseCondition as exc:
                    self.state.mark_status(target.linkedin_url, "paused", error=str(exc))
                    self.repository.update_row(target, {"status": "paused", "error": str(exc)})
                    logger.error("Paused follow-up: {}", exc)
                    break
                except Exception as exc:
                    self.state.mark_status(target.linkedin_url, "followup_failed", error=str(exc))
                    self.repository.update_row(target, {"status": "followup_failed", "error": str(exc)})
                    logger.exception("Follow-up failed for {}", target.linkedin_url)
