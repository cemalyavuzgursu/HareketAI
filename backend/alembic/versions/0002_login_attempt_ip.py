"""login_attempts.ip: rate limit per (email, ip)

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "login_attempts", sa.Column("ip", sa.Text, nullable=False, server_default="")
    )
    op.drop_index("ix_login_attempts_email_at", table_name="login_attempts")
    op.create_index("ix_login_attempts_email_ip_at", "login_attempts", ["email", "ip", "at"])


def downgrade() -> None:
    op.drop_index("ix_login_attempts_email_ip_at", table_name="login_attempts")
    op.create_index("ix_login_attempts_email_at", "login_attempts", ["email", "at"])
    op.drop_column("login_attempts", "ip")
