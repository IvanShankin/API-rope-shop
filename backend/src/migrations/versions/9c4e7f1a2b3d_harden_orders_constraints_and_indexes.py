"""harden orders payment unique indexes, check constraints, and fk indexes

Revision ID: 9c4e7f1a2b3d
Revises: 2e46b20b85dc
Create Date: 2026-12-30 19:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9c4e7f1a2b3d"
down_revision: Union[str, Sequence[str], None] = "2e46b20b85dc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_index(op.f("ix_orders_payment_session_id"), table_name="orders")
    op.drop_index(op.f("ix_orders_payment_transaction_id"), table_name="orders")
    op.create_index(
        "uq_orders_payment_session_id_not_null",
        "orders",
        ["payment_session_id"],
        unique=True,
        postgresql_where=sa.text("payment_session_id IS NOT NULL"),
    )
    op.create_index(
        "uq_orders_payment_transaction_id_not_null",
        "orders",
        ["payment_transaction_id"],
        unique=True,
        postgresql_where=sa.text("payment_transaction_id IS NOT NULL"),
    )

    op.create_index(op.f("ix_order_items_variant_id"), "order_items", ["variant_id"], unique=False)
    op.create_index(op.f("ix_order_items_color_id"), "order_items", ["color_id"], unique=False)
    op.create_index(op.f("ix_order_items_end_a_type_id"), "order_items", ["end_a_type_id"], unique=False)
    op.create_index(op.f("ix_order_items_end_b_type_id"), "order_items", ["end_b_type_id"], unique=False)
    op.create_index(op.f("ix_order_items_splice_type_id"), "order_items", ["splice_type_id"], unique=False)
    op.create_index(op.f("ix_order_items_splice_material_id"), "order_items", ["splice_material_id"], unique=False)

    op.create_check_constraint("ck_order_items_base_cost_non_negative", "order_items", "base_cost_eur >= 0")
    op.create_check_constraint("ck_order_items_extras_cost_non_negative", "order_items", "extras_cost_eur >= 0")
    op.create_check_constraint("ck_order_items_end_a_cost_non_negative", "order_items", "end_a_cost_eur >= 0")
    op.create_check_constraint("ck_order_items_end_b_cost_non_negative", "order_items", "end_b_cost_eur >= 0")
    op.create_check_constraint("ck_order_items_unit_price_non_negative", "order_items", "unit_price_eur >= 0")
    op.create_check_constraint("ck_order_items_total_non_negative", "order_items", "total_eur >= 0")
    op.create_check_constraint("ck_order_items_weight_non_negative", "order_items", "weight_g >= 0")
    op.create_check_constraint("ck_order_items_splices_count_non_negative", "order_items", "splices_count >= 0")

    op.create_check_constraint("ck_order_item_extras_quantity_positive", "order_item_extras", "quantity >= 1")
    op.create_check_constraint(
        "ck_order_item_extras_unit_price_non_negative", "order_item_extras", "unit_price_eur >= 0"
    )
    op.create_check_constraint("ck_order_item_extras_total_non_negative", "order_item_extras", "total_eur >= 0")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("ck_order_item_extras_total_non_negative", "order_item_extras", type_="check")
    op.drop_constraint("ck_order_item_extras_unit_price_non_negative", "order_item_extras", type_="check")
    op.drop_constraint("ck_order_item_extras_quantity_positive", "order_item_extras", type_="check")

    op.drop_constraint("ck_order_items_splices_count_non_negative", "order_items", type_="check")
    op.drop_constraint("ck_order_items_weight_non_negative", "order_items", type_="check")
    op.drop_constraint("ck_order_items_total_non_negative", "order_items", type_="check")
    op.drop_constraint("ck_order_items_unit_price_non_negative", "order_items", type_="check")
    op.drop_constraint("ck_order_items_end_b_cost_non_negative", "order_items", type_="check")
    op.drop_constraint("ck_order_items_end_a_cost_non_negative", "order_items", type_="check")
    op.drop_constraint("ck_order_items_extras_cost_non_negative", "order_items", type_="check")
    op.drop_constraint("ck_order_items_base_cost_non_negative", "order_items", type_="check")

    op.drop_index(op.f("ix_order_items_splice_material_id"), table_name="order_items")
    op.drop_index(op.f("ix_order_items_splice_type_id"), table_name="order_items")
    op.drop_index(op.f("ix_order_items_end_b_type_id"), table_name="order_items")
    op.drop_index(op.f("ix_order_items_end_a_type_id"), table_name="order_items")
    op.drop_index(op.f("ix_order_items_color_id"), table_name="order_items")
    op.drop_index(op.f("ix_order_items_variant_id"), table_name="order_items")

    op.drop_index("uq_orders_payment_transaction_id_not_null", table_name="orders")
    op.drop_index("uq_orders_payment_session_id_not_null", table_name="orders")
    op.create_index(op.f("ix_orders_payment_transaction_id"), "orders", ["payment_transaction_id"], unique=False)
    op.create_index(op.f("ix_orders_payment_session_id"), "orders", ["payment_session_id"], unique=False)
