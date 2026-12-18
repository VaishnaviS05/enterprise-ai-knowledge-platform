from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.services.docx_extraction_service import extract_text_from_docx
from app.services.pdf_ocr_service import extract_text_from_pdf_page
from app.services.spreadsheet_extraction_service import (
    extract_text_from_csv,
    extract_text_from_xlsx,
)
from app.services.txt_extraction_service import extract_text_from_txt


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int | None
    text: str
    ocr_used: bool = False


def extract_text_from_pdf(file_path: str) -> str:
    return "\n\n".join(
        page.text
        for page in extract_pages_from_pdf(file_path)
        if page.text.strip()
    )


def extract_pages_from_pdf(file_path: str) -> list[ExtractedPage]:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Document file not found: {file_path}")

    try:
        extracted_pages = []
        with pymupdf.open(path) as pdf_document:
            for page_number, page in enumerate(pdf_document, start=1):
                page_text = page.get_text("text")
                ocr_used = not page_text.strip() and bool(page.get_images(full=True))
                if ocr_used:
                    page_text = extract_text_from_pdf_page(page)
                extracted_pages.append(
                    ExtractedPage(
                        page_number=page_number,
                        text=page_text.strip(),
                        ocr_used=ocr_used,
                    )
                )
        return extracted_pages
    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise ValueError(f"PDF extraction failed: {error}") from error


def extract_document_pages(
    file_path: str,
    original_filename: str,
) -> list[ExtractedPage]:
    """Extract logical text pages, retaining PDF page numbers when available."""
    extension = Path(original_filename).suffix.lower()
    if extension == ".pdf":
        return extract_pages_from_pdf(file_path)
    if extension == ".docx":
        text = extract_text_from_docx(file_path)
    elif extension == ".txt":
        text = extract_text_from_txt(file_path)
    elif extension == ".xlsx":
        text = extract_text_from_xlsx(file_path)
    elif extension == ".csv":
        text = extract_text_from_csv(file_path)
    else:
        raise ValueError("Unsupported file format")
    return [ExtractedPage(page_number=None, text=text)]


def extract_text(file_path: str, original_filename: str) -> str:
    """Extract text from one supported document format."""
    extension = Path(original_filename).suffix.lower()
    if extension == ".pdf":
        return extract_text_from_pdf(file_path)
    if extension == ".docx":
        return extract_text_from_docx(file_path)
    if extension == ".txt":
        return extract_text_from_txt(file_path)
    if extension == ".xlsx":
        return extract_text_from_xlsx(file_path)
    if extension == ".csv":
        return extract_text_from_csv(file_path)
    raise ValueError("Unsupported file format")