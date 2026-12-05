"""Repository base helpers."""

from __future__ import annotations

import json
from typing import Any

from ..database import Database


class BaseRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def decode(row: dict[str, Any] | None, *fields: str) -> dict[str, Any] | None:
        if row is None:
            return None
        result = dict(row)
        for field in fields:
            key = f"{field}_json"
            raw = result.get(key)
            if raw is None:
                continue
            try:
                result[field] = json.loads(raw)
            except (TypeError, ValueError):
                result[field] = []
        return result

    @staticmethod
    def encode(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
