"""Add product review versions, attribution and immutable history.

Revision ID: b72e19f4c603
Revises: 9f2b4c8d1a73
"""
from alembic import op
import sqlalchemy as sa

revision = "b72e19f4c603"
down_revision = "9f2b4c8d1a73"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("products", sa.Column("review_revision", sa.Integer(), server_default="1", nullable=False))
    op.add_column("products", sa.Column("submitted_at", sa.DateTime(timezone=True)))
    op.execute("UPDATE products SET submitted_at = COALESCE(updated_at, created_at)")
    op.alter_column("products", "submitted_at", nullable=False)
    op.create_index("ix_products_review_queue", "products", ["approval_status", "submitted_at", "id"])
    op.create_index("ix_products_seller_review_queue", "products", ["seller_id", "approval_status", "submitted_at", "id"])
    op.create_index("ix_products_category_review_queue", "products", ["category_id", "approval_status", "submitted_at", "id"])
    op.create_table(
        "product_review_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("product_name", sa.String(200), nullable=False),
        sa.Column("seller_name", sa.String(100), nullable=False),
        sa.Column("image_url", sa.String(500)),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("provenance", sa.String(30), nullable=False),
        sa.UniqueConstraint("product_id", "revision", name="uq_product_review_revision"),
    )
    op.create_index("ix_product_review_versions_seller_id", "product_review_versions", ["seller_id"])
    op.create_index("ix_product_review_versions_image_url", "product_review_versions", ["image_url"])
    op.create_table(
        "product_review_decisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version_id", sa.Integer(), sa.ForeignKey("product_review_versions.id"), nullable=False, unique=True),
        sa.Column("admin_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("admin_name", sa.String(100)),
        sa.Column("previous_status", sa.String(20)),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("notes", sa.String(2000)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("decision IN ('approved', 'rejected')", name="ck_review_decision"),
    )
    for name, columns in [
        ("ix_review_history_cursor", ["recorded_at", "id"]),
        ("ix_review_history_admin", ["admin_id", "recorded_at", "id"]),
        ("ix_review_history_decision", ["decision", "recorded_at", "id"]),
        ("ix_review_history_reviewed_at", ["reviewed_at"]),
    ]:
        op.create_index(name, "product_review_decisions", columns)

    # SQL backfill stays inside the database, without loading all products into Python.
    # These are current legacy details, NOT invented snapshots of a historical review.
    op.execute("""
        INSERT INTO product_review_versions
            (product_id, revision, seller_id, product_name, seller_name, image_url, snapshot, provenance)
        SELECT p.id, 1, p.seller_id, p.name, u.name, p.image_url,
            json_build_object('id', p.id, 'name', p.name, 'description', p.description,
                'price', p.price::text, 'category_id', p.category_id, 'category', c.name,
                'image_url', p.image_url, 'is_active', p.is_active,
                'seller', json_build_object('id', u.id, 'name', u.name, 'email', u.email),
                'submitted_at', p.submitted_at, 'revision', 1),
            'legacy_current'
        FROM products p JOIN users u ON u.id = p.seller_id JOIN categories c ON c.id = p.category_id
        WHERE p.approval_status IN ('approved', 'rejected')
    """)
    op.execute("""
        INSERT INTO product_review_decisions (version_id, decision, recorded_at)
        SELECT v.id, p.approval_status, CURRENT_TIMESTAMP
        FROM product_review_versions v JOIN products p ON p.id = v.product_id
    """)
    # Prefix searches can use these indexes without requiring a PostgreSQL extension.
    for table, column in [("products", "name"), ("users", "name"),
                          ("product_review_versions", "product_name"),
                          ("product_review_versions", "seller_name"),
                          ("product_review_decisions", "admin_name")]:
        op.execute(f"CREATE INDEX ix_{table}_{column}_prefix ON {table} (lower({column}) text_pattern_ops)")
    op.execute("""
        CREATE FUNCTION protect_product_review_history() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Product review history is read-only';
        END;
        $$ LANGUAGE plpgsql
    """)
    for table in ["product_review_versions", "product_review_decisions"]:
        op.execute(f"CREATE TRIGGER immutable_review_history BEFORE UPDATE OR DELETE ON {table} "
                   "FOR EACH ROW EXECUTE FUNCTION protect_product_review_history()")


def downgrade():
    for table in ["product_review_versions", "product_review_decisions"]:
        op.execute(f"DROP TRIGGER immutable_review_history ON {table}")
    op.execute("DROP FUNCTION protect_product_review_history()")
    op.drop_table("product_review_decisions")
    op.drop_table("product_review_versions")
    op.drop_index("ix_users_name_prefix", table_name="users")
    op.drop_index("ix_products_name_prefix", table_name="products")
    for name in ["ix_products_review_queue", "ix_products_seller_review_queue", "ix_products_category_review_queue"]:
        op.drop_index(name, table_name="products")
    op.drop_column("products", "submitted_at")
    op.drop_column("products", "review_revision")
