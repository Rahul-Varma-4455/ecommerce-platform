"""add seller-specific order fulfillment records

Revision ID: 9f2b4c8d1a73
Revises: a17b6e3f2d90
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9f2b4c8d1a73"
down_revision: Union[str, Sequence[str], None] = "a17b6e3f2d90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "order_fulfillments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("seller_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default="payment_pending",
        ),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"]),
        sa.ForeignKeyConstraint(["seller_id"], ["users.id"]),
        sa.UniqueConstraint(
            "order_id",
            "seller_id",
            name="unique_order_seller_fulfillment",
        ),
    )
    op.create_index(
        "ix_order_fulfillments_seller_id",
        "order_fulfillments",
        ["seller_id"],
    )

    op.add_column(
        "order_items",
        sa.Column("fulfillment_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_order_items_fulfillment_id_order_fulfillments",
        "order_items",
        "order_fulfillments",
        ["fulfillment_id"],
        ["id"],
    )

    op.execute(
        sa.text(
            """
            INSERT INTO order_fulfillments (order_id, seller_id, status)
            SELECT DISTINCT orders.id, products.seller_id, orders.status
            FROM orders
            JOIN order_items ON order_items.order_id = orders.id
            JOIN products ON products.id = order_items.product_id
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE order_items
            SET fulfillment_id = order_fulfillments.id
            FROM products, order_fulfillments
            WHERE order_items.product_id = products.id
              AND order_fulfillments.order_id = order_items.order_id
              AND order_fulfillments.seller_id = products.seller_id
            """
        )
    )
    op.alter_column("order_items", "fulfillment_id", nullable=False)


def downgrade() -> None:
    op.drop_constraint(
        "fk_order_items_fulfillment_id_order_fulfillments",
        "order_items",
        type_="foreignkey",
    )
    op.drop_column("order_items", "fulfillment_id")
    op.drop_index(
        "ix_order_fulfillments_seller_id",
        table_name="order_fulfillments",
    )
    op.drop_table("order_fulfillments")
