"""initial schema

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

NOW = sa.text("now()")


def upgrade() -> None:
    for t in ("departments", "roles"):
        op.create_table(
            t,
            sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
            sa.Column("name", sa.Text, nullable=False),
            sa.Column("name_key", sa.Text, nullable=False, unique=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        )
    op.create_table(
        "users",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.Text, nullable=False, unique=True),
        sa.Column("full_name", sa.Text, nullable=False),
        sa.Column("password_hash", sa.Text, nullable=True),
        sa.Column("auth_provider", sa.Text, nullable=False, server_default="local"),
        sa.Column("entra_object_id", sa.Text, nullable=True, unique=True),
        sa.Column("system_role", sa.Text, nullable=False, server_default="user"),
        sa.Column("department_id", pg.UUID(as_uuid=True), sa.ForeignKey("departments.id", ondelete="RESTRICT")),
        sa.Column("role_id", pg.UUID(as_uuid=True), sa.ForeignKey("roles.id", ondelete="RESTRICT")),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("auth_provider IN ('local','microsoft')", name="ck_users_auth_provider"),
        sa.CheckConstraint("system_role IN ('admin','user')", name="ck_users_system_role"),
    )
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.Text, primary_key=True),
        sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("email", sa.Text, nullable=False),
        sa.Column("success", sa.Boolean, nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
    )
    op.create_index("ix_login_attempts_email_at", "login_attempts", ["email", "at"])
    op.create_table(
        "integration_settings",
        sa.Column("key", sa.Text, primary_key=True),
        sa.Column("values", pg.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("secrets", pg.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.Column("updated_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
    )


def downgrade() -> None:
    for t in ("integration_settings", "login_attempts", "sessions", "users", "roles", "departments"):
        op.drop_table(t)
