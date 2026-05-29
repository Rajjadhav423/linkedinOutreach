from __future__ import annotations

from pathlib import Path

from .config import Settings
from .logging import logger
from .models import ProfileContext


class PauseCondition(RuntimeError):
    pass


class LinkedInAutomator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._playwright = None
        self._context = None
        self._page = None

    def __enter__(self) -> "LinkedInAutomator":
        if self.settings.dry_run:
            logger.info("DRY_RUN enabled; browser actions will be simulated")
            return self
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()
        self._context = self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(self.settings.linkedin_user_data_dir.resolve()),
            headless=self.settings.headless,
            viewport={"width": 1366, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._page = self._context.pages[0] if self._context.pages else self._context.new_page()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        if self._context:
            self._context.close()
        if self._playwright:
            self._playwright.stop()

    def extract_context(self, linkedin_url: str) -> ProfileContext:
        if self.settings.dry_run:
            return ProfileContext(linkedin_url=linkedin_url, name="", headline="", current_role="", recent_activity="")
        page = self._page
        page.goto(linkedin_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)
        self._check_pause_conditions()
        return ProfileContext(
            linkedin_url=linkedin_url,
            name=self._first_text(["h1", "main h1"]),
            headline=self._first_text([".text-body-medium.break-words", "section div.text-body-medium"]),
            current_role=self._first_text(
                [
                    "#experience ~ div li:first-child span[aria-hidden='true']",
                    "section:has(#experience) li:first-child span[aria-hidden='true']",
                ]
            ),
            recent_activity=self._first_text(
                [
                    "section:has(#recent_activity) span[aria-hidden='true']",
                    "section:has(a[href*='recent-activity']) span[aria-hidden='true']",
                ]
            ),
            mutual_connections=self._first_text(["a[href*='facetNetwork'] span", "span:has-text('mutual')"]),
        )

    def send_connection_request(self, note: str) -> None:
        if self.settings.dry_run:
            logger.info("DRY_RUN send skipped with note: {}", note)
            return
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                self._send_connection_request_once(note)
                return
            except Exception as exc:
                last_error = exc
                if attempt == 0:
                    self._page.wait_for_timeout(3000)
        raise RuntimeError(f"Connect flow failed after retry: {last_error}")

    def _send_connection_request_once(self, note: str) -> None:
        page = self._page
        self._check_pause_conditions()
        connect = self._locator_by_text(["Connect"])
        if not connect:
            more = self._locator_by_text(["More"])
            if more:
                more.click()
                connect = self._locator_by_text(["Connect"])
        if not connect:
            raise RuntimeError("Connect button not found")
        connect.click()
        add_note = self._locator_by_text(["Add a note", "Add note"])
        if add_note:
            add_note.click()
        textbox = page.locator("textarea[name='message'], textarea").first
        textbox.fill(note)
        send = self._locator_by_text(["Send", "Send invitation"])
        if not send:
            raise RuntimeError("Send button not found")
        send.click()
        page.wait_for_timeout(1500)

    def check_invitation_status(self, linkedin_url: str) -> str:
        if self.settings.dry_run:
            return "withdrawn"
        page = self._page
        page.goto(linkedin_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)
        self._check_pause_conditions()
        if self._locator_by_text(["Message"]):
            return "accepted"
        pending = self._locator_by_text(["Pending"])
        if pending:
            pending.click()
            withdraw = self._locator_by_text(["Withdraw"])
            if withdraw:
                withdraw.click()
                confirm = self._locator_by_text(["Withdraw"])
                if confirm:
                    confirm.click()
            return "withdrawn"
        return "sent"

    def screenshot(self, name: str) -> Path | None:
        if self.settings.dry_run or not self._page:
            return None
        path = self.settings.screenshot_dir / f"{name}.png"
        self._page.screenshot(path=str(path), full_page=True)
        return path

    def _first_text(self, selectors: list[str]) -> str:
        for selector in selectors:
            locator = self._page.locator(selector).first
            try:
                if locator.count() and locator.is_visible(timeout=1000):
                    return " ".join(locator.inner_text(timeout=2000).split())
            except Exception:
                continue
        return ""

    def _locator_by_text(self, labels: list[str]):
        for label in labels:
            locator = self._page.get_by_role("button", name=label).first
            try:
                if locator.count() and locator.is_visible(timeout=1000):
                    return locator
            except Exception:
                pass
            locator = self._page.get_by_text(label, exact=True).first
            try:
                if locator.count() and locator.is_visible(timeout=1000):
                    return locator
            except Exception:
                pass
        return None

    def _check_pause_conditions(self) -> None:
        body = self._page.locator("body").inner_text(timeout=5000).lower()
        if self.settings.pause_on_login_required and ("sign in" in body or "join linkedin" in body):
            raise PauseCondition("LinkedIn login required")
        if self.settings.pause_on_captcha and ("security check" in body or "captcha" in body):
            raise PauseCondition("LinkedIn security check detected")
        if self.settings.pause_on_linkedin_warning and ("unusual activity" in body or "temporarily restricted" in body):
            raise PauseCondition("LinkedIn warning or restriction detected")
