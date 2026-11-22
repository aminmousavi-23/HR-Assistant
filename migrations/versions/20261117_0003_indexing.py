"""indexing: embedding_cache and index bookkeeping on document_versions

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "document_versions", sa.Column("index_collection", sa.String(length=120), nullable=True)
    )
    op.add_column(
        "document_versions", sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_table(
        "embedding_cache",
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("vector", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("model", "input_hash", name=op.f("pk_embedding_cache")),
    )


def downgrade() -> None:
    op.drop_table("embedding_cache")
    op.drop_column("document_versions", "indexed_at")
    op.drop_column("document_versions", "index_collection")
