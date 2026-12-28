"""Add verified approver identity and delegation columns

Revision ID: 9c4b2f8a1e3d
Revises: 7ca0a60d905e
Create Date: 2026-12-28 12:15:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9c4b2f8a1e3d"
down_revision: Union[str, None] = "7ca0a60d905e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("approval_assignments", schema=None) as batch_op:
        batch_op.add_column(sa.Column("delegation_id", sa.String(length=36), nullable=True))
        batch_op.create_foreign_key(
            "fk_approval_assignments_delegation_id",
            "delegation_records",
            ["delegation_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("approval_decisions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("workflow_stage_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("assigned_user_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("required_role_type", sa.String(length=60), nullable=True))
        batch_op.add_column(sa.Column("decided_by_role", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("delegation_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("is_delegated", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.create_foreign_key(
            "fk_approval_decisions_assigned_user_id",
            "users",
            ["assigned_user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_approval_decisions_delegation_id",
            "delegation_records",
            ["delegation_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("approval_decisions", schema=None) as batch_op:
        batch_op.drop_constraint("fk_approval_decisions_delegation_id", type_="foreignkey")
        batch_op.drop_constraint("fk_approval_decisions_assigned_user_id", type_="foreignkey")
        batch_op.drop_column("is_delegated")
        batch_op.drop_column("delegation_id")
        batch_op.drop_column("decided_by_role")
        batch_op.drop_column("required_role_type")
        batch_op.drop_column("assigned_user_id")
        batch_op.drop_column("workflow_stage_id")

    with op.batch_alter_table("approval_assignments", schema=None) as batch_op:
        batch_op.drop_constraint("fk_approval_assignments_delegation_id", type_="foreignkey")
        batch_op.drop_column("delegation_id")
