"""allow spreadsheet document types

Revision ID: b6c09f8d2a41
Revises: 72d9c4a103ef
Create Date: 2026-12-01 17:20:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "b6c09f8d2a41"
down_revision: Union[str, Sequence[str], None] = "72d9c4a103ef"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_documents_supported_file_type",
        "documents",
        type_="check",
    )
    op.create_check_constraint(
        "ck_documents_supported_file_type",
        "documents",
        "file_type IN ('pdf', 'docx', 'txt', 'xlsx', 'csv')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_documents_supported_file_type",
        "documents",
        type_="check",
    )
    op.create_check_constraint(
        "ck_documents_supported_file_type",
        "documents",
        "file_type IN ('pdf', 'docx', 'txt')",
    )
