"""Sửa chunk qua giao diện: bật/tắt chunk và đánh dấu chunk đã sửa tay.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("chunks", sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("chunks", sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("chunks", "edited_at")
    op.drop_column("chunks", "enabled")
