from __future__ import annotations

import random
import time

from .browser import LinkedInAutomator, PauseCondition
from .config import Settings
from .logging import logger
from .llm import NoteGenerator
from .models import Target
from .sheets import CsvTargetRepository, GoogleSheetsTargetRepository, TargetRepository
from .state import StateStore


def build_repository(settings: Settings) -> TargetRepository:
    if settings.data_source == "google":
        return GoogleSheetsTargetRepository(
            settings.google_sheet_id,
            settings.google_worksheet_name,
            settings.google_service_account_json,
        )
    return CsvTargetRepository(settings.csv_path)


class OutreachRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.repository = build_repository(settings)
        self.state = StateStore(settings.state_db_path)
        self.notes = NoteGenerator(settings)

    def run(self) -> None:
        self.settings.ensure_directories()
        self.state.initialize()
        targets = self.repository.read_targets()
        self.state.upsert_targets(targets)
        remaining_daily = max(0, self.settings.max_daily_requests - self.state.count_sent_today())
        run_limit = min(self.settings.max_requests_per_run, remaining_daily)
        if run_limit == 0:
            logger.warning("Daily request cap already reached")
            return
        rows = self.state.next_targets(run_limit)
        logger.info("Loaded {} runnable target(s)", len(rows))
        if not rows:
            return
        target_by_url = {target.linkedin_url: target for target in targets}
        with LinkedInAutomator(self.settings) as browser:
            for index, row in enumerate(rows, start=1):
                target = target_by_url.get(row["linkedin_url"]) or Target(linkedin_url=row["linkedin_url"])
                try:
                    context = browser.extract_context(target.linkedin_url)
                    self.state.mark_profile_context(target.linkedin_url, context)
                    reviewed = self.notes.generate(target, context)
                    if not reviewed.approved:
                        raise RuntimeError(f"LLM review rejected note: {reviewed.reason}")
                    browser.send_connection_request(reviewed.note)
                    sent_timestamp = self.state.mark_sent(target.linkedin_url, reviewed.note)
                    self.repository.update_row(
                        target,
                        {"status": "sent", "final_note": reviewed.note, "sent_timestamp": sent_timestamp, "error": ""},
                    )
                    logger.info("Sent connection request {}/{} to {}", index, len(rows), target.linkedin_url)
                except PauseCondition as exc:
                    screenshot = browser.screenshot(f"pause-{row['id']}")
                    self.state.mark_status(target.linkedin_url, "paused", error=str(exc))
                    self.repository.update_row(target, {"status": "paused", "error": str(exc)})
                    logger.error("Paused automation: {} screenshot={}", exc, screenshot)
                    break
                except Exception as exc:
                    screenshot = browser.screenshot(f"failed-{row['id']}")
                    self.state.mark_status(target.linkedin_url, "failed_retryable", error=str(exc))
                    self.repository.update_row(target, {"status": "failed_retryable", "error": str(exc)})
                    logger.exception("Failed target {} screenshot={}", target.linkedin_url, screenshot)
                if index < len(rows):
                    self._delay()

    def _delay(self) -> None:
        seconds = random.uniform(self.settings.min_delay_seconds, self.settings.max_delay_seconds)
        if self.settings.dry_run or self.settings.skip_delays:
            logger.info("Skipping configured delay of {:.1f}s", seconds)
            return
        logger.info("Waiting {:.1f}s before next profile", seconds)
        time.sleep(seconds)
