"""Shared group order contributions."""
from alembic import op
import sqlalchemy as sa
from app.database import Base
from app import models  # noqa: F401
from migrations.schema_guard import table_exists_compatible

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    if not table_exists_compatible(op.get_bind(), Base.metadata.tables["group_orders"]):
        op.create_table("group_orders",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("invite_code", sa.String(48), nullable=False, unique=True),
            sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("restaurant_id", sa.String(10), sa.ForeignKey("restaurants.id")),
            sa.Column("status", sa.String(20), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    _ensure_index("ix_group_orders_invite_code", "group_orders", ["invite_code"], unique=True)
    _ensure_index("ix_group_orders_owner_id", "group_orders", ["owner_id"])
    if not table_exists_compatible(op.get_bind(), Base.metadata.tables["group_items"]):
        op.create_table("group_items",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("group_id", sa.String(36), sa.ForeignKey("group_orders.id"), nullable=False),
            sa.Column("dish_id", sa.String(10), sa.ForeignKey("dishes.id"), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("guest_name", sa.String(80), nullable=False),
            sa.Column("allergens", sa.JSON(), nullable=False),
            sa.Column("diet", sa.String(20), nullable=False))
    _ensure_index("ix_group_items_group_id", "group_items", ["group_id"])


def _ensure_index(name, table, columns, unique=False):
    from sqlalchemy import inspect
    existing = {index["name"]: index for index in inspect(op.get_bind()).get_indexes(table)}
    if name in existing:
        if existing[name]["unique"] != unique or existing[name]["column_names"] != columns:
            raise RuntimeError(f"Existing {name} index has an unexpected definition.")
        return
    op.create_index(name, table, columns, unique=unique)


def downgrade():
    op.drop_table("group_items")
    op.drop_table("group_orders")
