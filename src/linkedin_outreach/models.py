from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Target:
    linkedin_url: str
    first_name: str = ""
    last_name: str = ""
    company: str = ""
    role: str = ""
    status: str = ""
    row_number: Optional[int] = None


@dataclass(frozen=True)
class ProfileContext:
    linkedin_url: str
    name: str = ""
    headline: str = ""
    current_role: str = ""
    recent_activity: str = ""
    mutual_connections: str = ""


@dataclass(frozen=True)
class ReviewedNote:
    note: str
    approved: bool
    reason: str = ""
