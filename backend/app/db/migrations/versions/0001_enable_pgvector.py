"""Enable pgvector extension.

Revision ID: 0001_enable_pgvector
Revises:
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_enable_pgvector"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    # Dropping vector extension fails if dependent columns exist; safe only on empty/dev DBs.
    op.execute("DROP EXTENSION IF EXISTS vector")
