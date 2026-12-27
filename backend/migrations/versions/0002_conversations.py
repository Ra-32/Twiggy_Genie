"""Store Genie conversation and pending approval.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa
from app.database import Base
from app import models  # noqa: F401
from migrations.schema_guard import table_exists_compatible

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    if table_exists_compatible(op.get_bind(), Base.metadata.tables["conversations"]):
        return  # Legacy 0001 created it from current metadata; keep its data.
    op.create_table("conversations",
                    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
                    sa.Column("history", sa.JSON(), nullable=False),
                    sa.Column("pending_confirmation_id", sa.String(36)),
                    sa.Column("awaiting_high_value", sa.Boolean(), nullable=False))


def downgrade():
    op.drop_table("conversations")
