import os
import shutil
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pymupdf
from docx import Document as WordDocument
from fastapi import HTTPException, UploadFile
from PIL import Image, ImageDraw, ImageFont
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.api.documents import read_document_text
from app.database.connection import engine
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.user import User
from app.services import document_service


RUN_INTEGRATION_TESTS = os.getenv("RUN_POSTGRES_INTEGRATION_TESTS") == "1"
TESSERACT_COMMAND = os.getenv("TESSERACT_CMD", "tesseract")
TESSERACT_AVAILABLE = bool(shutil.which(TESSERACT_COMMAND))


@unittest.skipUnless(
    RUN_INTEGRATION_TESTS,
    "Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against configured PostgreSQL.",
)
class DocumentWorkflowIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.upload_directory = Path(self.temp_directory.name) / "uploads"
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(
            bind=self.connection,
            join_transaction_mode="create_savepoint",
        )
        self.user = User(
            full_name="Integration Test",
            email=f"document-integration-{uuid4().hex}@example.test",
            hashed_password="not-a-login-credential",
            role="employee",
            is_active=True,
        )
        self.db.add(self.user)
        self.db.flush()
        self.upload_patch = patch.object(
            document_service,
            "UPLOAD_DIR",
            self.upload_directory,
        )
        self.upload_patch.start()

    def tearDown(self):
        self.upload_patch.stop()
        self.db.close()
        if self.transaction.is_active:
            self.transaction.rollback()
        self.connection.close()
        self.temp_directory.cleanup()

    @staticmethod
    def make_docx() -> bytes:
        word_document = WordDocument()
        word_document.add_paragraph("DOCX integration sentinel.")
        buffer = BytesIO()
        word_document.save(buffer)
        return buffer.getvalue()

    @staticmethod
    def make_xlsx() -> bytes:
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Staff"
        worksheet.append(["Name", "Department"])
        worksheet.append(["Integration sentinel", "Research"])
        buffer = BytesIO()
        workbook.save(buffer)
        workbook.close()
        return buffer.getvalue()

    @staticmethod
    def make_text_pdf() -> bytes:
        pdf = pymupdf.open()
        page = pdf.new_page()
        page.insert_text((72, 72), "PDF integration sentinel.")
        content = pdf.tobytes()
        pdf.close()
        return content

    @staticmethod
    def make_scanned_pdf() -> bytes:
        image = Image.new("RGB", (1600, 420), "white")
        draw = ImageDraw.Draw(image)
        font_candidates = [
            os.getenv("OCR_TEST_FONT"),
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        font = None
        for candidate in font_candidates:
            if candidate and Path(candidate).is_file():
                font = ImageFont.truetype(candidate, 62)
                break
        if font is None:
            font = ImageFont.load_default(size=62)
        draw.text((55, 150), "SCANNED OCR SENTINEL 7391", fill="black", font=font)

        image_buffer = BytesIO()
        image.save(image_buffer, format="PNG")
        pdf = pymupdf.open()
        page = pdf.new_page(width=800, height=210)
        page.insert_image(page.rect, stream=image_buffer.getvalue())
        content = pdf.tobytes()
        pdf.close()
        return content

    def upload(self, filename: str, content: bytes):
        return document_service.upload_document(
            db=self.db,
            file=UploadFile(filename=filename, file=BytesIO(content)),
            user_id=self.user.id,
        )

    def test_supported_formats_persist_text_chunks_and_status(self):
        documents = [
            self.upload("notes.txt", b"TXT integration sentinel."),
            self.upload("guide.docx", self.make_docx()),
            self.upload("report.pdf", self.make_text_pdf()),
            self.upload("staff.xlsx", self.make_xlsx()),
            self.upload(
                "staff.csv",
                b"Name,Department\nCSV integration sentinel,Research\n",
            ),
        ]

        for document, sentinel in zip(
            documents,
            (
                "TXT integration sentinel",
                "DOCX integration sentinel",
                "PDF integration sentinel",
                "Integration sentinel",
                "CSV integration sentinel",
            ),
        ):
            self.assertEqual(document.processing_status, "completed")
            self.assertIn(sentinel, document.extracted_text)
            self.assertIsNotNone(document.processed_at)
            self.assertGreater(
                self.db.query(DocumentChunk)
                .filter(DocumentChunk.document_id == document.id)
                .count(),
                0,
            )

        owner_response = read_document_text(
            documents[0].id,
            db=self.db,
            current_user=self.user,
        )
        self.assertIn("TXT integration sentinel", owner_response["extracted_text"])

        other_user = SimpleNamespace(id=uuid4(), role="employee")
        with self.assertRaises(HTTPException) as error:
            read_document_text(
                documents[0].id,
                db=self.db,
                current_user=other_user,
            )
        self.assertEqual(error.exception.status_code, 403)

        admin = SimpleNamespace(id=uuid4(), role="admin")
        self.assertEqual(
            read_document_text(
                documents[0].id,
                db=self.db,
                current_user=admin,
            )["document_id"],
            documents[0].id,
        )

    @unittest.skipUnless(
        TESSERACT_AVAILABLE,
        "Install Tesseract or set TESSERACT_CMD to run the scanned-PDF OCR check.",
    )
    def test_scanned_pdf_is_processed_through_tesseract(self):
        document = self.upload("scanned.pdf", self.make_scanned_pdf())

        self.assertEqual(document.processing_status, "completed")
        self.assertIn("7391", document.extracted_text)
        self.assertEqual(
            self.db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document.id)
            .count(),
            1,
        )

    def test_unreadable_pdf_reports_failed_status_and_cleanup_removes_file(self):
        blank_pdf = pymupdf.open()
        blank_pdf.new_page()
        content = blank_pdf.tobytes()
        blank_pdf.close()

        document = self.upload("blank.pdf", content)
        self.assertEqual(document.processing_status, "failed")
        self.assertIsNotNone(document.processing_error)
        self.assertTrue(Path(document.file_path).is_file())

        document_path = Path(document.file_path)
        document_service.delete_document_service(self.db, document)

        self.assertFalse(document_path.exists())
        self.assertIsNone(
            self.db.query(Document)
            .filter(Document.id == document.id)
            .first()
        )


if __name__ == "__main__":
    unittest.main()
