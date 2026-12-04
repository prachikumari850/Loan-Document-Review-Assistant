"""add unique document hash per application

Revision ID: 04c44167687f
Revises: 00a968500681
Create Date: 2026-12-05 03:47:11.666978

"""

from typing import Sequence, Union

from alembic import op

revision: str = "04c44167687f"
down_revision: Union[str, Sequence[str], None] = "00a968500681"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_documents_application_sha256",
        "documents",
        ["application_id", "sha256"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_documents_application_sha256",
        "documents",
        type_="unique",
    )