from dataclasses import dataclass
import re
from typing import Sequence

from app.config.settings import settings
from app.services.extraction_service import ExtractedPage


CHUNK_SIZE = settings.CHUNK_SIZE
CHUNK_OVERLAP = settings.CHUNK_OVERLAP


@dataclass(frozen=True)
class DocumentTextChunk:
    chunk_index: int
    page_number: int | None
    start_char: int
    end_char: int
    text: str
    section_heading: str | None = None
    content_type: str = "text"


_HEADING_PATTERN = re.compile(r"^#{1,6}\s+(.+)$")


def _find_chunk_end(text: str, start: int, maximum_end: int) -> int:
    if maximum_end >= len(text):
        return len(text)

    minimum_break = start + max(1, (maximum_end - start) // 2)
    paragraph_break = text.rfind("\n\n", minimum_break, maximum_end)
    line_break = text.rfind("\n", minimum_break, maximum_end)
    word_break = text.rfind(" ", minimum_break, maximum_end)
    preferred_break = max(paragraph_break, line_break, word_break)

    if preferred_break < 0:
        return maximum_end
    if preferred_break == paragraph_break:
        return preferred_break + 2
    if preferred_break == line_break:
        return preferred_break + 1
    return preferred_break


def chunk_document_pages(
    pages: Sequence[ExtractedPage],
    *,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[DocumentTextChunk]:
    """Split page text into ordered chunks while retaining source context."""
    chunk_size = CHUNK_SIZE if chunk_size is None else chunk_size
    overlap = CHUNK_OVERLAP if overlap is None else overlap
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between zero and chunk_size")

    chunks: list[DocumentTextChunk] = []
    for page in pages:
        text = page.text
        start = 0
        section_heading: str | None = None
        while start < len(text):
            maximum_end = min(start + chunk_size, len(text))
            end = _find_chunk_end(text, start, maximum_end)

            content = text[start:end]
            leading_space = len(content) - len(content.lstrip())
            chunk_text = content.strip()
            if chunk_text:
                for line in chunk_text.splitlines():
                    heading = _HEADING_PATTERN.match(line.strip())
                    if heading:
                        section_heading = heading.group(1).strip()
                chunk_start = start + leading_space
                chunk_end = chunk_start + len(chunk_text)
                chunks.append(
                    DocumentTextChunk(
                        chunk_index=len(chunks),
                        page_number=page.page_number,
                        start_char=chunk_start,
                        end_char=chunk_end,
                        text=chunk_text,
                        section_heading=section_heading,
                        content_type=(
                            "table"
                            if any(
                                line.count("|") >= 2
                                for line in chunk_text.splitlines()
                            )
                            else "text"
                        ),
                    )
                )
            else:
                chunk_end = end

            if end >= len(text):
                break

            next_start = max(end - overlap, start + 1)
            while next_start < len(text) and text[next_start].isspace():
                next_start += 1
            start = next_start

    return chunks
