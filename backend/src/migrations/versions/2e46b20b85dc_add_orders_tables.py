"""add_orders_tables

Revision ID: 2e46b20b85dc
Revises: f081daded3e1
Create Date: 2026-12-29 17:57:56.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2e46b20b85dc'
down_revision: Union[str, Sequence[str], None] = 'f081daded3e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(sa.schema.CreateSequence(sa.Sequence('order_number_seq')))

    op.create_table(
        'orders',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('order_number', sa.String(length=50), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column(
            'status',
            sa.Enum(
                'new', 'in_progress', 'confirmed', 'shipped', 'completed', 'cancelled',
                name='order_status',
                native_enum=False,
                length=30,
            ),
            server_default='new',
            nullable=False,
        ),
        sa.Column(
            'payment_status',
            sa.Enum(
                'pending', 'paid', 'failed', 'cancelled', 'refunded',
                name='order_payment_status',
                native_enum=False,
                length=30,
            ),
            server_default='pending',
            nullable=False,
        ),
        sa.Column('locale', sa.String(length=10), server_default='ger', nullable=False),
        sa.Column('customer_account_type', sa.String(length=20), server_default='b2c', nullable=False),
        sa.Column('customer_name', sa.String(length=500), nullable=False),
        sa.Column('customer_email', sa.String(length=255), nullable=False),
        sa.Column('customer_phone', sa.String(length=100), nullable=True),
        sa.Column('company_name', sa.String(length=1000), nullable=True),
        sa.Column('vat_id', sa.String(length=50), nullable=True),
        sa.Column('company_phone', sa.String(length=100), nullable=True),
        sa.Column('company_website', sa.String(length=1000), nullable=True),
        sa.Column('company_info', sa.Text(), nullable=True),
        sa.Column('shipping_country_code', sa.String(length=2), nullable=False),
        sa.Column('shipping_city', sa.String(length=255), nullable=False),
        sa.Column('shipping_postal_code', sa.String(length=50), nullable=False),
        sa.Column('shipping_street', sa.String(length=500), nullable=False),
        sa.Column('comment', sa.Text(), nullable=True),
        sa.Column('shipping_zone_code', sa.String(length=50), nullable=False),
        sa.Column('shipping_zone_name', sa.String(length=255), nullable=False),
        sa.Column('items_weight_g', sa.Integer(), server_default='0', nullable=False),
        sa.Column('packaging_weight_g', sa.Integer(), server_default='0', nullable=False),
        sa.Column('total_weight_g', sa.Integer(), server_default='0', nullable=False),
        sa.Column('parcels_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('free_shipping_applied', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('free_shipping_threshold_eur', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('has_customer_rope', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('is_shipping_estimated', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('workshop_address_snapshot', sa.JSON(), nullable=True),
        sa.Column('currency', sa.String(length=10), server_default='EUR', nullable=False),
        sa.Column('is_urgent', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('total_splices', sa.Integer(), server_default='0', nullable=False),
        sa.Column('subtotal_eur', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('urgent_surcharge_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False),
        sa.Column('shipping_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False),
        sa.Column('total_eur', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('vat_rate', sa.Numeric(precision=5, scale=2), server_default='0', nullable=False),
        sa.Column('vat_amount_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False),
        sa.Column('vat_note', sa.String(length=255), nullable=True),
        sa.Column('payment_provider', sa.String(length=50), nullable=True),
        sa.Column('payment_session_id', sa.String(length=255), nullable=True),
        sa.Column('payment_transaction_id', sa.String(length=255), nullable=True),
        sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tracking_number', sa.String(length=100), nullable=True),
        sa.Column('shipped_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('subtotal_eur >= 0', name='ck_orders_subtotal_non_negative'),
        sa.CheckConstraint('urgent_surcharge_eur >= 0', name='ck_orders_urgent_surcharge_non_negative'),
        sa.CheckConstraint('shipping_eur >= 0', name='ck_orders_shipping_non_negative'),
        sa.CheckConstraint('total_eur >= 0', name='ck_orders_total_non_negative'),
        sa.CheckConstraint('items_weight_g >= 0', name='ck_orders_items_weight_non_negative'),
        sa.CheckConstraint('packaging_weight_g >= 0', name='ck_orders_packaging_weight_non_negative'),
        sa.CheckConstraint('total_weight_g >= 0', name='ck_orders_total_weight_non_negative'),
        sa.CheckConstraint('parcels_count >= 0', name='ck_orders_parcels_count_non_negative'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_orders_created_at'), 'orders', ['created_at'], unique=False)
    op.create_index(op.f('ix_orders_customer_email'), 'orders', ['customer_email'], unique=False)
    op.create_index(op.f('ix_orders_order_number'), 'orders', ['order_number'], unique=True)
    op.create_index(op.f('ix_orders_payment_session_id'), 'orders', ['payment_session_id'], unique=False)
    op.create_index(op.f('ix_orders_payment_status'), 'orders', ['payment_status'], unique=False)
    op.create_index(op.f('ix_orders_payment_transaction_id'), 'orders', ['payment_transaction_id'], unique=False)
    op.create_index(op.f('ix_orders_status'), 'orders', ['status'], unique=False)
    op.create_index(op.f('ix_orders_user_id'), 'orders', ['user_id'], unique=False)

    op.create_table(
        'order_items',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False),
        sa.Column(
            'item_type',
            sa.Enum(
                'catalog', 'rope_config', 'service_loop', 'service_splice',
                name='order_item_type',
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column('title_snapshot', sa.String(length=500), nullable=False),
        sa.Column('image_url_snapshot', sa.String(length=500), nullable=True),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=True),
        sa.Column('variant_id', sa.Integer(), nullable=True),
        sa.Column('color_id', sa.Integer(), nullable=True),
        sa.Column('end_a_type_id', sa.Integer(), nullable=True),
        sa.Column('end_b_type_id', sa.Integer(), nullable=True),
        sa.Column('splice_type_id', sa.Integer(), nullable=True),
        sa.Column('splice_material_id', sa.Integer(), nullable=True),
        sa.Column('color_name_snapshot', sa.String(length=255), nullable=True),
        sa.Column('material_name_snapshot', sa.String(length=255), nullable=True),
        sa.Column('diameter_mm', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('length_m', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('allowance_m', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('effective_length_m', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('end_a_name_snapshot', sa.String(length=255), nullable=True),
        sa.Column('end_a_eye_size_cm', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('end_a_cost_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False),
        sa.Column('end_b_name_snapshot', sa.String(length=255), nullable=True),
        sa.Column('end_b_eye_size_cm', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('end_b_cost_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False),
        sa.Column('eye_size_cm', sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column('price_unit', sa.String(length=20), nullable=True),
        sa.Column('splices_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('is_customer_rope', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('base_cost_eur', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('extras_cost_eur', sa.Numeric(precision=10, scale=2), server_default='0', nullable=False),
        sa.Column('unit_price_eur', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('total_eur', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('weight_g', sa.Integer(), server_default='0', nullable=False),
        sa.Column('details_snapshot', sa.JSON(), nullable=False),
        sa.CheckConstraint('quantity >= 1 AND quantity <= 10000', name='ck_order_items_quantity_range'),
        sa.ForeignKeyConstraint(['color_id'], ['colors.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['end_a_type_id'], ['splice_types.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['end_b_type_id'], ['splice_types.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['splice_material_id'], ['splice_materials.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['splice_type_id'], ['splice_types.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['variant_id'], ['product_variants.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_order_items_order_id'), 'order_items', ['order_id'], unique=False)
    op.create_index(op.f('ix_order_items_product_id'), 'order_items', ['product_id'], unique=False)

    op.create_table(
        'order_item_extras',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('order_item_id', sa.Integer(), nullable=False),
        sa.Column('extra_id', sa.Integer(), nullable=True),
        sa.Column('code_snapshot', sa.String(length=100), nullable=False),
        sa.Column('name_snapshot', sa.String(length=255), nullable=False),
        sa.Column('billing_type_snapshot', sa.String(length=50), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_price_eur', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('total_eur', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('deduplicated', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.ForeignKeyConstraint(['extra_id'], ['configurator_extras.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['order_item_id'], ['order_items.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_order_item_extras_extra_id'), 'order_item_extras', ['extra_id'], unique=False)
    op.create_index(op.f('ix_order_item_extras_order_item_id'), 'order_item_extras', ['order_item_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_order_item_extras_order_item_id'), table_name='order_item_extras')
    op.drop_index(op.f('ix_order_item_extras_extra_id'), table_name='order_item_extras')
    op.drop_table('order_item_extras')

    op.drop_index(op.f('ix_order_items_product_id'), table_name='order_items')
    op.drop_index(op.f('ix_order_items_order_id'), table_name='order_items')
    op.drop_table('order_items')

    op.drop_index(op.f('ix_orders_user_id'), table_name='orders')
    op.drop_index(op.f('ix_orders_status'), table_name='orders')
    op.drop_index(op.f('ix_orders_payment_transaction_id'), table_name='orders')
    op.drop_index(op.f('ix_orders_payment_status'), table_name='orders')
    op.drop_index(op.f('ix_orders_payment_session_id'), table_name='orders')
    op.drop_index(op.f('ix_orders_order_number'), table_name='orders')
    op.drop_index(op.f('ix_orders_customer_email'), table_name='orders')
    op.drop_index(op.f('ix_orders_created_at'), table_name='orders')
    op.drop_table('orders')

    op.execute(sa.schema.DropSequence(sa.Sequence('order_number_seq')))
