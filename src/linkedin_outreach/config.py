from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


def _bool(value: str | bool | None, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _int(name: str, default: int) -> int:
    value = os.getenv(name)
    return default if value in (None, "") else int(value)


def _float(name: str, default: float) -> float:
    value = os.getenv(name)
    return default if value in (None, "") else float(value)


@dataclass(frozen=True)
class Settings:
    data_source: str
    csv_path: Path
    google_sheet_id: str
    google_worksheet_name: str
    google_service_account_json: Path
    state_db_path: Path
    screenshot_dir: Path
    linkedin_user_data_dir: Path
    headless: bool
    dry_run: bool
    max_requests_per_run: int
    min_delay_seconds: int
    max_delay_seconds: int
    max_daily_requests: int
    followup_after_days: int
    skip_delays: bool
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_temperature: float
    note_max_chars: int
    pause_on_captcha: bool
    pause_on_login_required: bool
    pause_on_linkedin_warning: bool

    @classmethod
    def load(cls, env_file: str | None = None) -> "Settings":
        load_dotenv(env_file)
        settings = cls(
            data_source=os.getenv("DATA_SOURCE", "csv").lower(),
            csv_path=Path(os.getenv("CSV_PATH", "linkedin_targets_template.csv")),
            google_sheet_id=os.getenv("GOOGLE_SHEET_ID", ""),
            google_worksheet_name=os.getenv("GOOGLE_WORKSHEET_NAME", "Targets"),
            google_service_account_json=Path(os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "service-account.json")),
            state_db_path=Path(os.getenv("STATE_DB_PATH", "data/outreach.sqlite3")),
            screenshot_dir=Path(os.getenv("SCREENSHOT_DIR", "data/screenshots")),
            linkedin_user_data_dir=Path(os.getenv("LINKEDIN_USER_DATA_DIR", "data/linkedin-profile")),
            headless=_bool(os.getenv("HEADLESS"), False),
            dry_run=_bool(os.getenv("DRY_RUN"), True),
            max_requests_per_run=_int("MAX_REQUESTS_PER_RUN", 25),
            min_delay_seconds=_int("MIN_DELAY_SECONDS", 120),
            max_delay_seconds=_int("MAX_DELAY_SECONDS", 300),
            max_daily_requests=_int("MAX_DAILY_REQUESTS", 25),
            followup_after_days=_int("FOLLOWUP_AFTER_DAYS", 14),
            skip_delays=_bool(os.getenv("SKIP_DELAYS"), False),
            llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            llm_api_key=os.getenv("LLM_API_KEY", ""),
            llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            llm_temperature=_float("LLM_TEMPERATURE", 0.7),
            note_max_chars=_int("NOTE_MAX_CHARS", 300),
            pause_on_captcha=_bool(os.getenv("PAUSE_ON_CAPTCHA"), True),
            pause_on_login_required=_bool(os.getenv("PAUSE_ON_LOGIN_REQUIRED"), True),
            pause_on_linkedin_warning=_bool(os.getenv("PAUSE_ON_LINKEDIN_WARNING"), True),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.data_source not in {"csv", "google"}:
            raise ValueError("DATA_SOURCE must be 'csv' or 'google'")
        if self.min_delay_seconds > self.max_delay_seconds:
            raise ValueError("MIN_DELAY_SECONDS cannot be greater than MAX_DELAY_SECONDS")
        if self.max_requests_per_run < 1:
            raise ValueError("MAX_REQUESTS_PER_RUN must be at least 1")
        if self.note_max_chars > 300:
            raise ValueError("NOTE_MAX_CHARS cannot exceed LinkedIn's 300 character note limit")
        if self.data_source == "google" and not self.google_sheet_id:
            raise ValueError("GOOGLE_SHEET_ID is required when DATA_SOURCE=google")

    def ensure_directories(self) -> None:
        for path in (self.state_db_path.parent, self.screenshot_dir, self.linkedin_user_data_dir):
            path.mkdir(parents=True, exist_ok=True)


def load_yaml_overrides(path: Path) -> dict[str, Any]:
    import yaml

    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}
