"""harden refresh_tokens (hash at rest, family_id, cascade FK) and add users.token_version

Revision ID: d4e5f6a7b8c9
Revises: 9c4e7f1a2b3d
Create Date: 2026-12-30 19:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "9c4e7f1a2b3d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), server_default="1", nullable=False),
    )

    op.add_column(
        "refresh_tokens",
        sa.Column("family_id", sa.String(length=64), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE refresh_tokens "
            "SET family_id = md5(random()::text || clock_timestamp()::text || refresh_token_id::text) "
            "WHERE family_id IS NULL"
        )
    )
    op.alter_column("refresh_tokens", "family_id", nullable=False)
    op.create_index(op.f("ix_refresh_tokens_family_id"), "refresh_tokens", ["family_id"], unique=False)

    # Hash any legacy plaintext refresh tokens in place using SHA-256 hex digest.
    op.execute(
        sa.text(
            "UPDATE refresh_tokens "
            "SET token = encode(sha256(convert_to(token, 'UTF8')), 'hex') "
            "WHERE length(token) <> 64 OR token !~ '^[0-9a-f]{64}$'"
        )
    )

    # Ensure ON DELETE CASCADE on refresh_tokens.user_id FK.
    op.drop_constraint("refresh_tokens_user_id_fkey", "refresh_tokens", type_="foreignkey")
    op.create_foreign_key(
        "refresh_tokens_user_id_fkey",
        "refresh_tokens",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("refresh_tokens_user_id_fkey", "refresh_tokens", type_="foreignkey")
    op.create_foreign_key(
        "refresh_tokens_user_id_fkey",
        "refresh_tokens",
        "users",
        ["user_id"],
        ["id"],
    )
    op.drop_index(op.f("ix_refresh_tokens_family_id"), table_name="refresh_tokens")
    op.drop_column("refresh_tokens", "family_id")
    op.drop_column("users", "token_version")
