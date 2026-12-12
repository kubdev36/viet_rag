"""Hàng đợi xử lý trong bảng documents: số lần thử, lịch chạy lại, khoá worker, tiến độ.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column(
        "documents",
        sa.Column("run_after", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.add_column("documents", sa.Column("locked_by", sa.String(100), nullable=True))
    op.add_column("documents", sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("documents", sa.Column("progress_done", sa.Integer(), server_default="0", nullable=False))
    op.add_column("documents", sa.Column("progress_total", sa.Integer(), server_default="0", nullable=False))
    op.create_index(
        "ix_documents_queue",
        "documents",
        ["run_after", "created_at"],
        postgresql_where=sa.text("status = 'queued'"),
    )
    # Tài liệu đang dở dang từ thời BackgroundTasks sẽ không bao giờ xong: đưa lại vào hàng đợi.
    op.execute("UPDATE documents SET status = 'queued' WHERE status IN ('parsing', 'embedding')")


def downgrade() -> None:
    op.drop_index("ix_documents_queue", table_name="documents")
    for col in ("progress_total", "progress_done", "locked_at", "locked_by", "run_after", "attempts"):
        op.drop_column("documents", col)
