import os
from docx import Document


def extract_text_from_docx(file_path: str) -> str:
    """
    Extract text from a DOCX document.
    """

    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"Document file not found: {file_path}"
        )

    try:
        document = Document(file_path)

        extracted_text = []

        # Extract text from paragraphs
        for paragraph in document.paragraphs:

            paragraph_text = paragraph.text.strip()

            if paragraph_text:
                style_name = paragraph.style.name.lower() if paragraph.style else ""
                if style_name.startswith("heading"):
                    level = "".join(character for character in style_name if character.isdigit())
                    prefix = "#" * min(int(level or "1"), 6)
                    extracted_text.append(f"{prefix} {paragraph_text}")
                else:
                    extracted_text.append(paragraph_text)

        # Extract text from tables
        for table in document.tables:

            for row in table.rows:

                row_text = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                extracted_text.append(" | ".join(row_text))

        return "\n".join(extracted_text).strip()

    except Exception as error:
        raise ValueError(
            f"DOCX extraction failed: {str(error)}"
        )