import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from app.services import ai_service, vector_store


class AiServiceTests(unittest.TestCase):
    def test_irrelevant_retrieval_returns_grounded_fallback_without_calling_llm(self):
        with patch.object(ai_service, "_chat_model") as chat_model:
            answer = ai_service.answer_with_context(
                "What is the vacation policy?",
                [(SimpleNamespace(page_content="Unrelated content", metadata={}), 0.01)],
            )

        self.assertEqual(answer, ai_service.INSUFFICIENT_CONTEXT_ANSWER)
        chat_model.assert_not_called()

    def test_ai_features_fail_explicitly_when_disabled(self):
        with patch.object(vector_store.settings, "AI_ENABLED", False):
            with self.assertRaises(HTTPException) as error:
                vector_store._ensure_ai_configured()

        self.assertEqual(error.exception.status_code, 503)
        self.assertIn("disabled", error.exception.detail)

    def test_ai_features_require_a_provider_key_when_enabled(self):
        with (
            patch.object(vector_store.settings, "AI_ENABLED", True),
            patch.object(vector_store.settings, "OPENAI_API_KEY", None),
        ):
            with self.assertRaises(HTTPException) as error:
                vector_store._ensure_ai_configured()

        self.assertEqual(error.exception.status_code, 503)
        self.assertIn("OPENAI_API_KEY", error.exception.detail)

    def test_chunk_metadata_keeps_source_and_model_identity(self):
        document = SimpleNamespace(
            id="document-id",
            uploaded_by="owner-id",
            original_filename="handbook.docx",
            file_type="docx",
            category="Policy",
            department="People",
        )
        chunk = SimpleNamespace(
            chunk_index=3,
            start_char=60,
            end_char=100,
            page_number=None,
            section_heading="Leave",
            content_type="table",
        )

        with patch.object(vector_store.settings, "EMBEDDING_MODEL", "test-model"):
            metadata = vector_store.chunk_metadata(document, chunk)

        self.assertEqual(metadata["document_id"], "document-id")
        self.assertEqual(metadata["filename"], "handbook.docx")
        self.assertEqual(metadata["chunk_index"], 3)
        self.assertEqual(metadata["section_heading"], "Leave")
        self.assertEqual(metadata["content_type"], "table")
        self.assertEqual(metadata["embedding_model"], "test-model")
        self.assertNotIn("page_number", metadata)


if __name__ == "__main__":
    unittest.main()
