"""Store Genie conversation and pending approval.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("conversations",
                    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
                    sa.Column("history", sa.JSON(), nullable=False),
                    sa.Column("pending_confirmation_id", sa.String(36)),
                    sa.Column("awaiting_high_value", sa.Boolean(), nullable=False))


def downgrade():
    op.drop_table("conversations")
