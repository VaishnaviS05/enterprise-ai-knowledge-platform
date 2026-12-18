import os
import pymupdf
import pytesseract

from PIL import Image
from io import BytesIO


if tesseract_cmd := os.getenv("TESSERACT_CMD"):
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


def extract_text_from_pdf_page(page) -> str:
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
    with Image.open(BytesIO(pixmap.tobytes("png"))) as image:
        return pytesseract.image_to_string(image, lang="eng").strip()


def extract_text_from_scanned_pdf(file_path: str) -> str:
    """
    Extract text from scanned PDF documents using OCR.
    """

    # Check whether PDF exists
    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"PDF file not found: {file_path}"
        )

    extracted_pages = []

    try:

        # Open PDF document
        with pymupdf.open(file_path) as pdf_document:

            for page in pdf_document:
                page_text = extract_text_from_pdf_page(page)

                if page_text.strip():
                    extracted_pages.append(page_text)

        return "\n\n".join(extracted_pages)

    except Exception as error:

        raise ValueError(
            f"Scanned PDF OCR failed: {str(error)}"
        )