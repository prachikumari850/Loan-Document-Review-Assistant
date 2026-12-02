"""link verification results to documents

Revision ID: b792f84d49cb
Revises: 226efa9aa890
Create Date: 2026-12-03 02:07:17.289874
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b792f84d49cb"
down_revision: Union[str, Sequence[str], None] = "226efa9aa890"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "verification_results",
        sa.Column("payslip_document_id", sa.UUID(), nullable=True),
    )

    op.add_column(
        "verification_results",
        sa.Column("bank_statement_document_id", sa.UUID(), nullable=True),
    )

    op.add_column(
        "verification_results",
        sa.Column("identity_document_id", sa.UUID(), nullable=True),
    )

    op.create_index(
        "ix_verification_results_payslip_document_id",
        "verification_results",
        ["payslip_document_id"],
        unique=False,
    )

    op.create_index(
        "ix_verification_results_bank_statement_document_id",
        "verification_results",
        ["bank_statement_document_id"],
        unique=False,
    )

    op.create_index(
        "ix_verification_results_identity_document_id",
        "verification_results",
        ["identity_document_id"],
        unique=False,
    )

    op.create_foreign_key(
        "fk_verification_results_payslip_document_id_documents",
        "verification_results",
        "documents",
        ["payslip_document_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "fk_verification_results_bank_statement_document_id_documents",
        "verification_results",
        "documents",
        ["bank_statement_document_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "fk_verification_results_identity_document_id_documents",
        "verification_results",
        "documents",
        ["identity_document_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_verification_results_identity_document_id_documents",
        "verification_results",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_verification_results_bank_statement_document_id_documents",
        "verification_results",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_verification_results_payslip_document_id_documents",
        "verification_results",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_verification_results_identity_document_id",
        table_name="verification_results",
    )

    op.drop_index(
        "ix_verification_results_bank_statement_document_id",
        table_name="verification_results",
    )

    op.drop_index(
        "ix_verification_results_payslip_document_id",
        table_name="verification_results",
    )

    op.drop_column("verification_results", "identity_document_id")
    op.drop_column("verification_results", "bank_statement_document_id")
    op.drop_column("verification_results", "payslip_document_id")
