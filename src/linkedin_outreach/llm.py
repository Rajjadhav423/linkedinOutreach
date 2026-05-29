from __future__ import annotations

import json
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .config import Settings
from .jitter import apply_note_jitter, fallback_note
from .models import ProfileContext, ReviewedNote, Target


class NoteGenerator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _chat(self, messages: list[dict[str, str]], temperature: float | None = None) -> str:
        if not self.settings.llm_api_key:
            raise RuntimeError("LLM_API_KEY is required unless DRY_RUN=true")
        payload = {
            "model": self.settings.llm_model,
            "messages": messages,
            "temperature": self.settings.llm_temperature if temperature is None else temperature,
        }
        request = Request(
            f"{self.settings.llm_base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.llm_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                with urlopen(request, timeout=45) as response:
                    response_payload = json.loads(response.read().decode("utf-8"))
                return response_payload["choices"][0]["message"]["content"].strip()
            except (HTTPError, TimeoutError, OSError, KeyError, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(min(2**attempt, 8))
        raise RuntimeError(f"LLM request failed after retries: {last_error}")

    def generate(self, target: Target, context: ProfileContext) -> ReviewedNote:
        if self.settings.dry_run and not self.settings.llm_api_key:
            note = fallback_note(context.name or target.first_name, context.headline or target.role, self.settings.note_max_chars)
            return ReviewedNote(note=note, approved=True, reason="dry-run fallback")

        draft = self._draft(target, context)
        jittered = apply_note_jitter(draft, self.settings.note_max_chars)
        return self._review(jittered, target, context)

    def _draft(self, target: Target, context: ProfileContext) -> str:
        prompt = f"""
Write a personalized LinkedIn connection note no longer than {self.settings.note_max_chars} characters.
Use one concrete detail from the profile. Keep it professional, warm, and non-salesy.

Target metadata:
- first_name: {target.first_name}
- last_name: {target.last_name}
- company: {target.company}
- role: {target.role}

Visible profile context:
- name: {context.name}
- headline: {context.headline}
- current_role: {context.current_role}
- recent_activity: {context.recent_activity}
- mutual_connections: {context.mutual_connections}

Return only the note text.
""".strip()
        return self._chat(
            [
                {"role": "system", "content": "You write concise, relevant LinkedIn connection notes."},
                {"role": "user", "content": prompt},
            ]
        )

    def _review(self, note: str, target: Target, context: ProfileContext) -> ReviewedNote:
        prompt = f"""
Review this LinkedIn connection note. It must be relevant, professional, under {self.settings.note_max_chars}
characters, and must not sound spammy or generic.

Note: {note}
Profile name: {context.name or target.first_name}
Headline: {context.headline}
Role: {context.current_role or target.role}

Return compact JSON with keys: approved (boolean), note (string), reason (string).
If it fails, rewrite it once in the note field.
""".strip()
        raw = self._chat(
            [
                {"role": "system", "content": "You are a strict compliance reviewer for outreach notes."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        try:
            payload = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
            reviewed_note = apply_note_jitter(str(payload["note"]), self.settings.note_max_chars)
            return ReviewedNote(
                note=reviewed_note,
                approved=bool(payload.get("approved", False)) and len(reviewed_note) <= self.settings.note_max_chars,
                reason=str(payload.get("reason", "")),
            )
        except (json.JSONDecodeError, KeyError, TypeError):
            reviewed_note = apply_note_jitter(note, self.settings.note_max_chars)
            return ReviewedNote(note=reviewed_note, approved=len(reviewed_note) <= self.settings.note_max_chars, reason="review JSON parse fallback")
