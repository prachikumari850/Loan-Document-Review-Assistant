"""link review cases and history to users

Revision ID: a22184a118a3
Revises: 3237a217cb70
Create Date: 2026-12-07 10:36:26.481413
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a22184a118a3"
down_revision: Union[str, Sequence[str], None] = "3237a217cb70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "review_cases",
        sa.Column("assigned_reviewer_id", sa.UUID(), nullable=True),
    )
    op.create_index(
        "ix_review_cases_assigned_reviewer_id",
        "review_cases",
        ["assigned_reviewer_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_review_cases_assigned_reviewer_id_users",
        "review_cases",
        "users",
        ["assigned_reviewer_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "review_history",
        sa.Column("actor_user_id", sa.UUID(), nullable=True),
    )
    op.create_index(
        "ix_review_history_actor_user_id",
        "review_history",
        ["actor_user_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_review_history_actor_user_id_users",
        "review_history",
        "users",
        ["actor_user_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_review_history_actor_user_id_users",
        "review_history",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_review_history_actor_user_id",
        table_name="review_history",
    )
    op.drop_column("review_history", "actor_user_id")

    op.drop_constraint(
        "fk_review_cases_assigned_reviewer_id_users",
        "review_cases",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_review_cases_assigned_reviewer_id",
        table_name="review_cases",
    )
    op.drop_column("review_cases", "assigned_reviewer_id")
