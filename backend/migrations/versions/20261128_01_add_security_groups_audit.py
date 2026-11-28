"""add local auth fields, sessions, groups, and audit logs

Revision ID: 20261128_01
Revises: 20261107_03
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261128_01"
down_revision = "20261107_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    inspector = inspect(connection)

    profile_cols = {c["name"] for c in inspector.get_columns("profiles")}
    if "password_hash" not in profile_cols:
        op.add_column("profiles", sa.Column("password_hash", sa.String(length=255), nullable=True))
    if "is_banned" not in profile_cols:
        op.add_column("profiles", sa.Column("is_banned", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    if "ban_reason" not in profile_cols:
        op.add_column("profiles", sa.Column("ban_reason", sa.String(length=500), nullable=True))
    if "banned_at" not in profile_cols:
        op.add_column("profiles", sa.Column("banned_at", sa.DateTime(timezone=True), nullable=True))
    if "failed_login_attempts" not in profile_cols:
        op.add_column("profiles", sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default=sa.text("0")))
    if "locked_until" not in profile_cols:
        op.add_column("profiles", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))

    tables = set(inspector.get_table_names())

    if "user_sessions" not in tables:
        op.create_table(
            "user_sessions",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column("user_id", sa.String(length=128), sa.ForeignKey("profiles.auth_user_id", ondelete="CASCADE"), nullable=False),
            sa.Column("refresh_token_hash", sa.String(length=128), nullable=False, unique=True),
            sa.Column("device_name", sa.String(length=255), nullable=False, server_default="Web Browser"),
            sa.Column("device_type", sa.String(length=50), nullable=False, server_default="Laptop"),
            sa.Column("browser", sa.String(length=100), nullable=False, server_default="Web Browser"),
            sa.Column("os", sa.String(length=100), nullable=False, server_default="Desktop"),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    if "groups" not in tables:
        op.create_table(
            "groups",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("description", sa.String(length=1000), nullable=True),
            sa.Column("owner_id", sa.String(length=128), sa.ForeignKey("profiles.auth_user_id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_groups_owner_id", "groups", ["owner_id"])

    if "group_members" not in tables:
        op.create_table(
            "group_members",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("group_id", sa.Integer(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.String(length=128), sa.ForeignKey("profiles.auth_user_id", ondelete="CASCADE"), nullable=False),
            sa.Column("can_create", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("can_update", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("can_assign", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("group_id", "user_id", name="uq_group_members_group_user"),
        )
        op.create_index("ix_group_members_group_id", "group_members", ["group_id"])
        op.create_index("ix_group_members_user_id", "group_members", ["user_id"])

    if "group_books" not in tables:
        op.create_table(
            "group_books",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("group_id", sa.Integer(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=False),
            sa.Column("book_id", sa.Integer(), sa.ForeignKey("books.id", ondelete="CASCADE"), nullable=False),
            sa.Column("notes", sa.String(length=1000), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="to_read"),
            sa.Column("created_by_id", sa.String(length=128), sa.ForeignKey("profiles.auth_user_id", ondelete="CASCADE"), nullable=False),
            sa.Column("assigned_to_id", sa.String(length=128), sa.ForeignKey("profiles.auth_user_id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_group_books_group_id", "group_books", ["group_id"])

    if "audit_logs" not in tables:
        op.create_table(
            "audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("event_type", sa.String(length=50), nullable=False),
            sa.Column("actor_id", sa.String(length=128), nullable=True),
            sa.Column("actor_email", sa.String(length=255), nullable=True),
            sa.Column("target_type", sa.String(length=50), nullable=True),
            sa.Column("target_id", sa.String(length=128), nullable=True),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("browser", sa.String(length=255), nullable=True),
            sa.Column("details", sa.String(length=1000), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_audit_logs_event_type", "audit_logs", ["event_type"])
        op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
        op.create_index("ix_audit_logs_ip_address", "audit_logs", ["ip_address"])
        op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("group_books")
    op.drop_table("group_members")
    op.drop_table("groups")
    op.drop_table("user_sessions")
    op.drop_column("profiles", "locked_until")
    op.drop_column("profiles", "failed_login_attempts")
    op.drop_column("profiles", "banned_at")
    op.drop_column("profiles", "ban_reason")
    op.drop_column("profiles", "is_banned")
    op.drop_column("profiles", "password_hash")
