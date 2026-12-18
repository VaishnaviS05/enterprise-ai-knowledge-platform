from io import BytesIO
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch

import pymupdf
from fastapi import HTTPException, UploadFile
from PIL import Image
from docx import Document as WordDocument
from openpyxl import Workbook

from app.services import document_service
from app.services.file_validation_service import validate_file
from app.services.extraction_service import (
    ExtractedPage,
    extract_document_pages,
    extract_pages_from_pdf,
    extract_text,
    extract_text_from_pdf,
)
from app.services.text_cleaning_service import clean_extracted_text
from app.services.text_chunking_service import chunk_document_pages


class TextCleaningTests(unittest.TestCase):
    def test_normalizes_whitespace_without_collapsing_paragraphs(self):
        self.assertEqual(
            clean_extracted_text("  Cafe\u0301 \t policy\r\n\r\n\r\nnext\x00 "),
            "Caf\u00e9 policy\n\nnext",
        )


class TextExtractionTests(unittest.TestCase):
    def test_dispatches_supported_formats(self):
        with (
            patch(
                "app.services.extraction_service.extract_text_from_pdf",
                return_value="pdf",
            ) as pdf_extractor,
            patch(
                "app.services.extraction_service.extract_text_from_docx",
                return_value="docx",
            ) as docx_extractor,
            patch(
                "app.services.extraction_service.extract_text_from_txt",
                return_value="txt",
            ) as txt_extractor,
        ):
            self.assertEqual(extract_text("file", "file.PDF"), "pdf")
            self.assertEqual(extract_text("file", "file.docx"), "docx")
            self.assertEqual(extract_text("file", "file.txt"), "txt")

        pdf_extractor.assert_called_once_with("file")
        docx_extractor.assert_called_once_with("file")
        txt_extractor.assert_called_once_with("file")

    def test_rejects_unsupported_format(self):
        with self.assertRaisesRegex(ValueError, "Unsupported file format"):
            extract_text("file", "file.xls")

    def test_extracts_csv_rows_and_skips_empty_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "policy.csv"
            csv_path.write_text(
                "Name,Department\nAsha,Research\n,\n",
                encoding="utf-8",
            )

            text = extract_text(str(csv_path), csv_path.name)

        self.assertEqual(text, "Name | Department\nAsha | Research")

    def test_extracts_xlsx_sheet_names_and_values(self):
        with tempfile.TemporaryDirectory() as directory:
            xlsx_path = Path(directory) / "policy.xlsx"
            workbook = Workbook()
            worksheet = workbook.active
            worksheet.title = "Policies"
            worksheet.append(["Name", "Department"])
            worksheet.append(["Asha", "Research"])
            workbook.save(xlsx_path)
            workbook.close()

            text = extract_text(str(xlsx_path), xlsx_path.name)

        self.assertEqual(
            text,
            "[Sheet: Policies]\nName | Department\nAsha | Research",
        )

    def test_rejects_invalid_xlsx_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            xlsx_path = Path(directory) / "invalid.xlsx"
            xlsx_path.write_text("not a workbook", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "Invalid or corrupted XLSX"):
                from app.services.spreadsheet_extraction_service import validate_xlsx_archive

                validate_xlsx_archive(str(xlsx_path))

    def test_validates_csv_encoding_and_xlsx_container(self):
            with tempfile.TemporaryDirectory() as directory:
                csv_path = Path(directory) / "rows.csv"
                csv_path.write_text("a,b\n1,2\n", encoding="utf-8")
                xlsx_path = Path(directory) / "rows.xlsx"
                workbook = Workbook()
                workbook.active.append(["a", "b"])
                workbook.save(xlsx_path)
                workbook.close()

                self.assertEqual(validate_file(str(csv_path), csv_path.name)["file_type"], "csv")
                self.assertEqual(validate_file(str(xlsx_path), xlsx_path.name)["file_type"], "xlsx")

    def test_ocr_is_used_for_image_only_pdf_pages(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf_path = Path(directory) / "mixed.pdf"
            image_path = Path(directory) / "scan.png"
            Image.new("RGB", (20, 20), "white").save(image_path)

            pdf = pymupdf.open()
            text_page = pdf.new_page()
            text_page.insert_text((72, 72), "embedded text")
            image_page = pdf.new_page()
            image_page.insert_image(image_page.rect, filename=str(image_path))
            pdf.save(pdf_path)
            pdf.close()

            with patch(
                "app.services.extraction_service.extract_text_from_pdf_page",
                return_value="recognized scan",
            ) as ocr:
                self.assertEqual(
                    extract_text_from_pdf(str(pdf_path)),
                    "embedded text\n\nrecognized scan",
                )

            ocr.assert_called_once()

    def test_pdf_extraction_preserves_original_page_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf_path = Path(directory) / "pages.pdf"
            pdf = pymupdf.open()
            first = pdf.new_page()
            first.insert_text((72, 72), "page one")
            pdf.new_page()
            third = pdf.new_page()
            third.insert_text((72, 72), "page three")
            pdf.save(pdf_path)
            pdf.close()

            pages = extract_pages_from_pdf(str(pdf_path))

        self.assertEqual(
            [(page.page_number, page.text) for page in pages],
            [(1, "page one"), (2, ""), (3, "page three")],
        )


class TextChunkingTests(unittest.TestCase):
    def test_prefers_word_boundaries_without_exceeding_limit(self):
        page = ExtractedPage(
            page_number=None,
            text="alpha beta gamma delta epsilon",
        )
        chunks = chunk_document_pages(
            [page],
            chunk_size=20,
            overlap=0,
        )

        self.assertEqual(
            [chunk.text for chunk in chunks],
            ["alpha beta gamma", "delta epsilon"],
        )

    def test_chunks_preserve_page_offsets_and_overlap(self):
        pages = [
            ExtractedPage(page_number=1, text="A" * 45),
            ExtractedPage(page_number=3, text="B" * 25),
        ]

        chunks = chunk_document_pages(pages, chunk_size=20, overlap=5)

        self.assertEqual([chunk.chunk_index for chunk in chunks], list(range(5)))
        self.assertEqual(
            [chunk.page_number for chunk in chunks],
            [1, 1, 1, 3, 3],
        )
        for chunk, source in zip(chunks, ["A" * 45] * 3 + ["B" * 25] * 2):
            self.assertLessEqual(len(chunk.text), 20)
            self.assertEqual(
                chunk.text,
                source[chunk.start_char:chunk.end_char],
            )
        self.assertEqual(chunks[0].start_char, 0)
        self.assertEqual(chunks[1].start_char, 15)
        self.assertEqual(chunks[2].end_char, 45)
        self.assertEqual(chunks[3].start_char, 0)

    def test_non_pdf_chunks_have_no_invented_page_number(self):
        with tempfile.TemporaryDirectory() as directory:
            txt_path = Path(directory) / "notes.txt"
            txt_path.write_text("A" * 40, encoding="utf-8")
            docx_path = Path(directory) / "notes.docx"
            docx = WordDocument()
            docx.add_paragraph("B" * 40)
            docx.save(docx_path)

            chunks = []
            for path in (txt_path, docx_path):
                pages = extract_document_pages(str(path), path.name)
                chunks.extend(
                    chunk_document_pages(pages, chunk_size=20, overlap=5)
                )

        self.assertTrue(chunks)
        self.assertTrue(all(chunk.page_number is None for chunk in chunks))

    def test_rejects_invalid_chunk_parameters(self):
        page = [ExtractedPage(page_number=None, text="text")]

        with self.assertRaisesRegex(ValueError, "chunk_size"):
            chunk_document_pages(page, chunk_size=0)
        with self.assertRaisesRegex(ValueError, "overlap"):
            chunk_document_pages(page, chunk_size=10, overlap=10)

    def test_short_document_is_one_chunk_and_preserves_heading_and_table_context(self):
        page = ExtractedPage(
            page_number=2,
            text="# Retention policy\n\nKeep records | Owner | Years",
        )
        chunks = chunk_document_pages([page], chunk_size=200, overlap=20)

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].page_number, 2)
        self.assertEqual(chunks[0].section_heading, "Retention policy")
        self.assertEqual(chunks[0].content_type, "table")
        self.assertEqual(
            page.text[chunks[0].start_char:chunks[0].end_char],
            chunks[0].text,
        )

    def test_very_long_unbroken_text_is_bounded_and_progresses(self):
        chunks = chunk_document_pages(
            [ExtractedPage(page_number=None, text="x" * 2500)],
            chunk_size=100,
            overlap=25,
        )

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk.text) <= 100 for chunk in chunks))
        self.assertEqual(chunks[0].start_char, 0)
        self.assertEqual(chunks[1].start_char, 75)
        self.assertEqual(chunks[-1].end_char, 2500)


class UploadProcessingTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.upload_directory = Path(self.temp_directory.name)
        self.document = SimpleNamespace(
            id=uuid4(),
            original_filename="policy.txt",
            processing_status="processing",
            extracted_text=None,
            processing_error=None,
            processed_at=None,
        )

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_saves_cleaned_text_and_marks_document_completed(self):
        def set_processing_result(db, document, status, extracted_text=None,
                                  processing_error=None):
            document.processing_status = status
            document.extracted_text = extracted_text
            document.processing_error = processing_error
            return document

        with (
            patch.object(document_service, "UPLOAD_DIR", self.upload_directory),
            patch.object(
                document_service,
                "validate_file",
            ) as validate,
            patch.object(
                document_service,
                "create_document",
                return_value=self.document,
            ) as create,
            patch.object(
                document_service,
                "extract_document_pages",
                return_value=[
                    ExtractedPage(
                        page_number=None,
                        text="  Company\tpolicy\r\n\r\n rules  ",
                    )
                ],
            ),
            patch.object(
                document_service,
                "create_document_chunks",
            ) as create_chunks,
            patch.object(
                document_service,
                "update_document_processing",
                side_effect=set_processing_result,
            ),
        ):
            result = document_service.upload_document(
                db=None,
                file=UploadFile(filename="..\\policy.txt", file=BytesIO(b"raw")),
                user_id=uuid4(),
            )

        self.assertIs(result, self.document)
        self.assertEqual(result.processing_status, "completed")
        self.assertEqual(result.extracted_text, "Company policy\n\nrules")
        self.assertIsNone(result.processing_error)
        validate.assert_called_once()
        self.assertEqual(create.call_args.kwargs["original_filename"], "policy.txt")
        create_chunks.assert_called_once()
        persisted_chunks = create_chunks.call_args.kwargs["chunks"]
        self.assertEqual(len(persisted_chunks), 1)
        self.assertIsNone(persisted_chunks[0].page_number)
        self.assertEqual(persisted_chunks[0].text, "Company policy\n\nrules")

    def test_records_extraction_failure_without_hiding_upload(self):
        def set_processing_result(db, document, status, extracted_text=None,
                                  processing_error=None):
            document.processing_status = status
            document.extracted_text = extracted_text
            document.processing_error = processing_error
            return document

        with (
            patch.object(document_service, "UPLOAD_DIR", self.upload_directory),
            patch.object(document_service, "validate_file"),
            patch.object(
                document_service,
                "create_document",
                return_value=self.document,
            ),
            patch.object(
                document_service,
                "extract_document_pages",
                side_effect=RuntimeError("OCR engine unavailable"),
            ),
            patch.object(
                document_service,
                "update_document_processing",
                side_effect=set_processing_result,
            ),
            self.assertLogs("app.services.document_service", level="ERROR"),
        ):
            result = document_service.upload_document(
                db=None,
                file=UploadFile(filename="policy.txt", file=BytesIO(b"raw")),
                user_id=uuid4(),
            )

        self.assertEqual(result.processing_status, "failed")
        self.assertEqual(
            result.processing_error,
            "Text extraction failed. Check the server logs for details.",
        )

    def test_records_chunking_failure_and_does_not_create_chunks(self):
        def set_processing_result(db, document, status, extracted_text=None,
                                  processing_error=None):
            document.processing_status = status
            document.extracted_text = extracted_text
            document.processing_error = processing_error
            return document

        with (
            patch.object(document_service, "UPLOAD_DIR", self.upload_directory),
            patch.object(document_service, "validate_file"),
            patch.object(
                document_service,
                "create_document",
                return_value=self.document,
            ),
            patch.object(
                document_service,
                "extract_document_pages",
                return_value=[ExtractedPage(page_number=1, text="valid text")],
            ),
            patch.object(
                document_service,
                "chunk_document_pages",
                side_effect=ValueError("Invalid chunk configuration"),
            ),
            patch.object(
                document_service,
                "create_document_chunks",
            ) as create_chunks,
            patch.object(
                document_service,
                "update_document_processing",
                side_effect=set_processing_result,
            ),
            self.assertLogs("app.services.document_service", level="ERROR"),
        ):
            result = document_service.upload_document(
                db=None,
                file=UploadFile(filename="policy.txt", file=BytesIO(b"raw")),
                user_id=uuid4(),
            )

        self.assertEqual(result.processing_status, "failed")
        self.assertEqual(
            result.processing_error,
            "Text chunking failed. Check the server logs for details.",
        )
        create_chunks.assert_not_called()

    def test_rejects_oversized_upload_and_removes_partial_file(self):
        with (
            patch.object(document_service, "UPLOAD_DIR", self.upload_directory),
            patch.object(document_service, "MAX_FILE_SIZE", 4),
            patch.object(document_service, "create_document") as create,
        ):
            with self.assertRaises(HTTPException) as error:
                document_service.upload_document(
                    db=None,
                    file=UploadFile(
                        filename="policy.txt",
                        file=BytesIO(b"12345"),
                    ),
                    user_id=uuid4(),
                )

        self.assertEqual(error.exception.status_code, 413)
        self.assertEqual(list(self.upload_directory.iterdir()), [])
        create.assert_not_called()

    def test_defers_extraction_when_background_processing_is_requested(self):
        with (
            patch.object(document_service, "UPLOAD_DIR", self.upload_directory),
            patch.object(document_service, "validate_file"),
            patch.object(
                document_service,
                "create_document",
                return_value=self.document,
            ),
            patch.object(document_service, "extract_document_pages") as extract,
        ):
            result = document_service.upload_document(
                db=None,
                file=UploadFile(filename="policy.txt", file=BytesIO(b"raw")),
                user_id=uuid4(),
                defer_processing=True,
            )

        self.assertIs(result, self.document)
        self.assertEqual(result.processing_status, "processing")
        extract.assert_not_called()


if __name__ == "__main__":
    unittest.main()
