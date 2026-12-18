import unittest

from app.database.base import Base
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.user import User


class DatabaseMetadataTests(unittest.TestCase):
    def test_role_document_and_chunk_constraints_are_declared(self):
        self.assertIn(
            "ck_users_valid_role",
            {constraint.name for constraint in User.__table__.constraints},
        )
        self.assertTrue(
            {
                "ck_documents_positive_file_size",
                "ck_documents_supported_file_type",
                "ck_documents_valid_processing_status",
            }.issubset(
                {constraint.name for constraint in Document.__table__.constraints}
            )
        )
        self.assertTrue(
            {
                "uq_document_chunks_document_index",
                "ck_document_chunks_nonnegative_index",
                "ck_document_chunks_positive_page",
                "ck_document_chunks_valid_offsets",
            }.issubset(
                {constraint.name for constraint in DocumentChunk.__table__.constraints}
            )
        )

    def test_document_access_indexes_and_cascading_foreign_keys_exist(self):
        index_names = {
            index.name
            for index in Document.__table__.indexes
        }
        self.assertIn("ix_documents_uploaded_by_created_at", index_names)
        self.assertIn("ix_documents_created_at", index_names)

        document_user_fk = next(
            foreign_key
            for foreign_key in Document.__table__.c.uploaded_by.foreign_keys
        )
        chunk_document_fk = next(
            foreign_key
            for foreign_key in DocumentChunk.__table__.c.document_id.foreign_keys
        )
        self.assertEqual(document_user_fk.ondelete, "CASCADE")
        self.assertEqual(chunk_document_fk.ondelete, "CASCADE")

    def test_all_application_models_are_registered_with_base_metadata(self):
        self.assertTrue(
            {"users", "documents", "document_chunks"}.issubset(Base.metadata.tables)
        )


if __name__ == "__main__":
    unittest.main()
