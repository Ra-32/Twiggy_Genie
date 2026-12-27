"""Initial commerce schema.

Revision ID: 0001
Revises:
"""
from alembic import op
from app.database import Base
from app import models  # noqa: F401
from migrations.schema_guard import table_exists_compatible

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

INITIAL_TABLES = ("users", "tokens", "restaurants", "dishes", "carts", "cart_items",
                  "confirmations", "orders", "order_items", "order_status_history")


def upgrade():
    # Freeze revision 0001 to its original commerce tables. Later models must
    # never be pulled into this historical migration by metadata.create_all().
    tables = [Base.metadata.tables[name] for name in INITIAL_TABLES]
    for table in tables:
        table_exists_compatible(op.get_bind(), table)
    Base.metadata.create_all(bind=op.get_bind(), tables=tables)


def downgrade():
    Base.metadata.drop_all(bind=op.get_bind(), tables=[Base.metadata.tables[name] for name in INITIAL_TABLES])
