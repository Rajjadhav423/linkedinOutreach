from __future__ import annotations

import csv
from pathlib import Path
from typing import Protocol

from .models import Target


class TargetRepository(Protocol):
    def read_targets(self) -> list[Target]:
        ...

    def update_row(self, target: Target, updates: dict[str, str]) -> None:
        ...


class CsvTargetRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    def read_targets(self) -> list[Target]:
        with self.path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        targets: list[Target] = []
        for index, row in enumerate(rows, start=2):
            linkedin_url = (row.get("linkedin_url") or "").strip()
            if not linkedin_url:
                continue
            targets.append(
                Target(
                    linkedin_url=linkedin_url,
                    first_name=(row.get("first_name") or "").strip(),
                    last_name=(row.get("last_name") or "").strip(),
                    company=(row.get("company") or "").strip(),
                    role=(row.get("role") or "").strip(),
                    status=(row.get("status") or "").strip(),
                    row_number=index,
                )
            )
        return targets

    def update_row(self, target: Target, updates: dict[str, str]) -> None:
        with self.path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = list(reader)
            fieldnames = list(reader.fieldnames or [])
        for key in updates:
            if key not in fieldnames:
                fieldnames.append(key)
        row_index = (target.row_number or 2) - 2
        if 0 <= row_index < len(rows):
            rows[row_index].update(updates)
        with self.path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)


class GoogleSheetsTargetRepository:
    def __init__(self, sheet_id: str, worksheet_name: str, service_account_json: Path) -> None:
        self.sheet_id = sheet_id
        self.worksheet_name = worksheet_name
        self.service_account_json = service_account_json

    def _worksheet(self):
        import gspread

        client = gspread.service_account(filename=str(self.service_account_json))
        return client.open_by_key(self.sheet_id).worksheet(self.worksheet_name)

    def read_targets(self) -> list[Target]:
        worksheet = self._worksheet()
        records = worksheet.get_all_records()
        targets: list[Target] = []
        for index, row in enumerate(records, start=2):
            linkedin_url = str(row.get("linkedin_url") or "").strip()
            if not linkedin_url:
                continue
            targets.append(
                Target(
                    linkedin_url=linkedin_url,
                    first_name=str(row.get("first_name") or "").strip(),
                    last_name=str(row.get("last_name") or "").strip(),
                    company=str(row.get("company") or "").strip(),
                    role=str(row.get("role") or "").strip(),
                    status=str(row.get("status") or "").strip(),
                    row_number=index,
                )
            )
        return targets

    def update_row(self, target: Target, updates: dict[str, str]) -> None:
        if not target.row_number:
            return
        worksheet = self._worksheet()
        headers = worksheet.row_values(1)
        for key in updates:
            if key not in headers:
                headers.append(key)
                worksheet.update_cell(1, len(headers), key)
        for key, value in updates.items():
            worksheet.update_cell(target.row_number, headers.index(key) + 1, value)
