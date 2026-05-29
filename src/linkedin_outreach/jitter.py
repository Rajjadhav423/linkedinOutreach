from __future__ import annotations

import random
import re


GREETINGS = ("Hi", "Hello", "Hey")
SOFTENERS = (
    "I noticed",
    "I came across",
    "I saw",
)
CLOSERS = (
    "Would be glad to connect.",
    "Would love to connect.",
    "Happy to connect here.",
)


def compact_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def apply_note_jitter(note: str, max_chars: int) -> str:
    note = compact_whitespace(note).strip('"')
    note = re.sub(r"^(hi|hello|hey)\s+", f"{random.choice(GREETINGS)} ", note, flags=re.IGNORECASE)
    note = note.replace("I noticed", random.choice(SOFTENERS), 1)
    if random.random() < 0.25 and not any(mark in note for mark in ("!", "🙂")):
        note = note.rstrip(".") + "!"
    if len(note) <= max_chars:
        return note
    shortened = note[: max_chars - 1].rsplit(" ", 1)[0].rstrip(",.;:")
    if len(shortened) < 40:
        shortened = note[:max_chars].rstrip(",.;:")
    return shortened


def fallback_note(name: str, headline: str, max_chars: int) -> str:
    first_name = name.split(" ", 1)[0] if name else "there"
    topic = headline or "your work"
    note = f"Hi {first_name}, I came across {topic} and thought your work looked relevant. Would be glad to connect."
    return apply_note_jitter(note, max_chars)
