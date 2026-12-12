"""Chỉ mục từ khóa cho tìm kiếm BM25: cột search_tokens (tsvector có vị trí) và n_tokens.

Lập chỉ mục luôn cho các chunk đã có (chỉ tách từ, không tính lại embedding).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("chunks", sa.Column("search_tokens", postgresql.TSVECTOR(), nullable=True))
    op.add_column("chunks", sa.Column("n_tokens", sa.Integer(), nullable=True))
    op.create_index("ix_chunks_search_tokens", "chunks", ["search_tokens"], postgresql_using="gin")

    from app.services.keyword_index import reindex

    reindex(Session(bind=op.get_bind()))


def downgrade() -> None:
    op.drop_index("ix_chunks_search_tokens", table_name="chunks")
    op.drop_column("chunks", "n_tokens")
    op.drop_column("chunks", "search_tokens")
