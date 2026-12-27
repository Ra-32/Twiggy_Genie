"""Shared group order contributions."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("group_orders",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("invite_code", sa.String(48), nullable=False, unique=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("restaurant_id", sa.String(10), sa.ForeignKey("restaurants.id")),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_group_orders_invite_code", "group_orders", ["invite_code"], unique=True)
    op.create_index("ix_group_orders_owner_id", "group_orders", ["owner_id"])
    op.create_table("group_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("group_id", sa.String(36), sa.ForeignKey("group_orders.id"), nullable=False),
        sa.Column("dish_id", sa.String(10), sa.ForeignKey("dishes.id"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("guest_name", sa.String(80), nullable=False),
        sa.Column("allergens", sa.JSON(), nullable=False),
        sa.Column("diet", sa.String(20), nullable=False))
    op.create_index("ix_group_items_group_id", "group_items", ["group_id"])


def downgrade():
    op.drop_table("group_items")
    op.drop_table("group_orders")
