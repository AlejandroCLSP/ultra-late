"""
models/types.py — Shared SQLAlchemy column types.

JSONField: Stores a Python dict or list as JSON text in a TEXT column.
           Returns None when the DB value is NULL.

JSONList:  Like JSONField but returns an empty list instead of None
           when the DB value is NULL or empty.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator


class JSONField(TypeDecorator):
    """Stores a Python dict or list as JSON text in a TEXT column.

    Returns None when the stored value is NULL or empty.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Optional[str]:
        if value is None:
            return None
        return json.dumps(value)

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        if value is None or value == "":
            return None
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return None


class JSONList(TypeDecorator):
    """Stores a Python list as JSON text in a TEXT column.

    Returns an empty list (never None) when the stored value is NULL or empty.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> str:
        if value is None:
            return "[]"
        return json.dumps(value)

    def process_result_value(self, value: Any, dialect: Any) -> list:
        if not value:
            return []
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return []
