"""Metadata vị trí của chunk (Chương, Điều, Khoản…) cho văn bản pháp luật.

Chunk cũ để NULL; nạp lại tài liệu thì được chia theo cấu trúc mới.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("chunks", sa.Column("meta", postgresql.JSONB(), nullable=True))
    op.create_index("ix_chunks_article", "chunks", ["kb_id", sa.text("(meta ->> 'article')")])


def downgrade() -> None:
    op.drop_index("ix_chunks_article", table_name="chunks")
    op.drop_column("chunks", "meta")
