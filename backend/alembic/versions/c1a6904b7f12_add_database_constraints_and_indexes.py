"""add database constraints and document query indexes

Revision ID: c1a6904b7f12
Revises: a3f19c2e8d64
Create Date: 2026-11-23 13:15:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "c1a6904b7f12"
down_revision: Union[str, Sequence[str], None] = "a3f19c2e8d64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_users_valid_role",
        "users",
        "role IN ('admin', 'employee')",
    )
    op.create_check_constraint(
        "ck_documents_positive_file_size",
        "documents",
        "file_size > 0",
    )
    op.create_check_constraint(
        "ck_documents_supported_file_type",
        "documents",
        "file_type IN ('pdf', 'docx', 'txt')",
    )
    op.create_check_constraint(
        "ck_documents_valid_processing_status",
        "documents",
        "processing_status IN ('pending', 'processing', 'completed', 'failed')",
    )
    op.create_index(
        "ix_documents_uploaded_by_created_at",
        "documents",
        ["uploaded_by", "created_at"],
    )
    op.create_index(
        "ix_documents_created_at",
        "documents",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_documents_created_at", table_name="documents")
    op.drop_index("ix_documents_uploaded_by_created_at", table_name="documents")
    op.drop_constraint(
        "ck_documents_valid_processing_status",
        "documents",
        type_="check",
    )
    op.drop_constraint(
        "ck_documents_supported_file_type",
        "documents",
        type_="check",
    )
    op.drop_constraint(
        "ck_documents_positive_file_size",
        "documents",
        type_="check",
    )
    op.drop_constraint("ck_users_valid_role", "users", type_="check")
