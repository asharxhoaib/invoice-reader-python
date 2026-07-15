"""JSON column type: JSONB on PostgreSQL, plain JSON elsewhere (SQLite in tests)."""

from __future__ import annotations

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON

JSONType = JSON().with_variant(JSONB(), "postgresql")
