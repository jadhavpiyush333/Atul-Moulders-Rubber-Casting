"""Customer approval and authorization lifecycle

Revision ID: 20261231_0002
Revises: 20261218_0001
Create Date: 2026-12-31
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "20261231_0002"
down_revision: Union[str, None] = "20261218_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("customers")}
    check_constraints = {constraint["name"] for constraint in inspector.get_check_constraints("customers")}

    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE customers DROP CONSTRAINT IF EXISTS ck_customer_status")
    elif bind.dialect.name == "sqlite":
        with op.batch_alter_table("customers") as batch_op:
            batch_op.drop_constraint("ck_customer_status", type_="check")

    op.execute("UPDATE customers SET status='PENDING' WHERE status='PENDING_ONBOARDING'")
    # Legacy ACTIVE means consent activation only in this implementation. It does
    # not prove owner approval, so it is re-mapped to PENDING for reapproval.
    op.execute("UPDATE customers SET status='PENDING' WHERE status='ACTIVE'")

    with op.batch_alter_table("customers") as batch_op:
        if "status_reason" not in columns:
            batch_op.add_column(sa.Column("status_reason", sa.Text(), nullable=True))
        if "status_changed_by" not in columns:
            batch_op.add_column(
                sa.Column(
                    "status_changed_by",
                    sa.String(length=36),
                    sa.ForeignKey(
                        "owners.id",
                        name="fk_customers_status_changed_by_owners",
                        ondelete="RESTRICT",
                    ),
                    nullable=True,
                )
            )
        if "status_changed_at" not in columns:
            batch_op.add_column(sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=True))
        if "authorization_version" not in columns:
            batch_op.add_column(
                sa.Column("authorization_version", sa.Integer(), nullable=False, server_default="0")
            )
        if "ck_customer_authorization_version" not in check_constraints:
            batch_op.create_check_constraint(
                "ck_customer_authorization_version",
                "authorization_version >= 0",
            )

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("customers") as batch_op:
            batch_op.create_check_constraint(
                "ck_customer_status",
                "status IN ('PENDING', 'APPROVED', 'REJECTED', 'SUSPENDED', 'ANONYMIZED_DELETED')",
            )
    if bind.dialect.name == "postgresql":
        op.execute(
            "ALTER TABLE customers ADD CONSTRAINT ck_customer_status "
            "CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'SUSPENDED', 'ANONYMIZED_DELETED'))"
        )
    op.create_index("idx_customers_status", "customers", ["status"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE customers DROP CONSTRAINT IF EXISTS ck_customer_status")
    elif bind.dialect.name == "sqlite":
        with op.batch_alter_table("customers") as batch_op:
            batch_op.drop_constraint("ck_customer_status", type_="check")

    op.execute("UPDATE customers SET status='PENDING_ONBOARDING' WHERE status='PENDING'")
    op.execute("UPDATE customers SET status='ACTIVE' WHERE status='APPROVED'")
    op.execute("UPDATE customers SET status='SUSPENDED' WHERE status='REJECTED'")
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("customers") as batch_op:
            batch_op.create_check_constraint(
                "ck_customer_status",
                "status IN ('PENDING_ONBOARDING', 'ACTIVE', 'SUSPENDED', 'ANONYMIZED_DELETED')",
            )
    elif bind.dialect.name == "postgresql":
        op.execute(
            "ALTER TABLE customers ADD CONSTRAINT ck_customer_status "
            "CHECK (status IN ('PENDING_ONBOARDING', 'ACTIVE', 'SUSPENDED', 'ANONYMIZED_DELETED'))"
        )

    with op.batch_alter_table("customers") as batch_op:
        batch_op.drop_constraint("ck_customer_authorization_version", type_="check")
        batch_op.drop_column("authorization_version")
        batch_op.drop_column("status_changed_at")
        batch_op.drop_column("status_changed_by")
        batch_op.drop_column("status_reason")
    op.drop_index("idx_customers_status", table_name="customers")
