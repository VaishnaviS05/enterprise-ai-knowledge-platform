import re
import unicodedata


def clean_extracted_text(text: str) -> str:
    """Normalize extracted text without changing its wording or paragraph structure."""
    normalized_text = unicodedata.normalize("NFC", text).replace("\x00", "")
    normalized_text = normalized_text.replace("\r\n", "\n").replace("\r", "\n")
    normalized_text = re.sub(r"[^\S\n]+", " ", normalized_text)
    normalized_text = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", normalized_text)
    normalized_text = re.sub(r"(?m)^[ \t]+|[ \t]+$", "", normalized_text)
    return normalized_text.strip()
