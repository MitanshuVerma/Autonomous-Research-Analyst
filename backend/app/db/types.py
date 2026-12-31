"""Portable SQLAlchemy column types for PostgreSQL (+ pgvector) and SQLite test DBs."""

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB

DEFAULT_EMBEDDING_DIMENSION = 768

JSONBType = JSON().with_variant(JSONB(), "postgresql")


def embedding_vector_type(dimension: int = DEFAULT_EMBEDDING_DIMENSION):
    """Use native pgvector column on PostgreSQL and JSON array on SQLite tests."""
    return Vector(dimension).with_variant(JSON(), "sqlite")


def str_enum_type(enum_cls: type, *, name: str) -> SAEnum:
    """Persist StrEnum values verbatim as portable non-native CHECK-constrained VARCHARs."""
    return SAEnum(
        enum_cls,
        name=name,
        values_callable=lambda members: [m.value for m in members],
        native_enum=False,
        validate_strings=True,
    )
