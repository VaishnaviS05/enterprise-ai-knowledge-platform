import os


def extract_text_from_txt(file_path: str) -> str:
    """
    Extract text from a TXT document.
    """

    if not os.path.exists(file_path):
        raise FileNotFoundError(
            f"Document file not found: {file_path}"
        )

    try:
        with open(
            file_path,
            "r",
            encoding="utf-8-sig"
        ) as file:

            extracted_text = file.read()

        return extracted_text.strip()

    except UnicodeDecodeError:
        raise ValueError(
            "Unable to read TXT file. Unsupported text encoding."
        )

    except OSError as error:
        raise ValueError(
            f"TXT extraction failed: {str(error)}"
        )