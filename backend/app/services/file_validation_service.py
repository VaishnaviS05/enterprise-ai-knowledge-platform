import os
import zipfile

from pathlib import Path
import pymupdf


ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".xlsx", ".csv"}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


def validate_file(file_path: str, original_filename: str):

    path = Path(file_path)

    # 1. Check file existence
    if not path.exists() or not path.is_file():
        raise FileNotFoundError("Uploaded file not found")

    # 2. Check extension
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file format")

    # 3. Check file size
    file_size = os.path.getsize(file_path)

    if file_size == 0:
        raise ValueError("Empty files are not allowed")

    if file_size > MAX_FILE_SIZE:
        raise ValueError("File size exceeds 10 MB limit")

    # 4. Validate actual file format
    if extension == ".pdf":

        try:
            with pymupdf.open(file_path) as pdf:
                if pdf.is_encrypted:
                    raise ValueError("Encrypted PDFs are not supported")

                if len(pdf) == 0:
                    raise ValueError("PDF contains no pages")

        except ValueError:
            raise
        except Exception:
            raise ValueError("Invalid or corrupted PDF file")

    elif extension == ".docx":

        try:
            with zipfile.ZipFile(file_path, "r") as docx:

                if "word/document.xml" not in docx.namelist():
                    raise ValueError("Invalid DOCX document")

                if docx.testzip() is not None:
                    raise ValueError("Corrupted DOCX document")

        except zipfile.BadZipFile:
            raise ValueError("Invalid or corrupted DOCX file")

    elif extension == ".txt":

        try:
            with open(
                file_path,
                "r",
                encoding="utf-8-sig"
            ) as file:
                file.read()

        except UnicodeDecodeError:
            raise ValueError("Invalid TXT encoding")

    elif extension == ".csv":
        try:
            with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
                file.read()
        except UnicodeDecodeError as error:
            raise ValueError("Invalid CSV encoding; use UTF-8.") from error

    elif extension == ".xlsx":
        from app.services.spreadsheet_extraction_service import validate_xlsx_archive

        validate_xlsx_archive(file_path)

    return {
        "valid": True,
        "filename": original_filename,
        "file_size": file_size,
        "file_type": extension.lstrip(".")
    }