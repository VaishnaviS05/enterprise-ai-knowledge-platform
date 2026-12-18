import os
import pytesseract

from PIL import Image


if tesseract_cmd := os.getenv("TESSERACT_CMD"):
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


def extract_text_from_image(file_path: str) -> str:
    """
    Extract text from JPG, JPEG and PNG images using OCR.
    """

    # 1. Check whether image exists
    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"Image file not found: {file_path}"
        )

    try:

        # 2. Open image
        with Image.open(file_path) as image:

            # 3. Convert image into RGB format
            image = image.convert("RGB")

            # 4. Extract text using Tesseract OCR
            extracted_text = pytesseract.image_to_string(
                image,
                lang="eng"
            )

        # 5. Return extracted text
        return extracted_text.strip()

    except pytesseract.TesseractNotFoundError:
        raise RuntimeError(
            "Tesseract OCR is not installed or its path is incorrect."
        )

    except Exception as error:
        raise ValueError(
            f"Image OCR extraction failed: {str(error)}"
        )