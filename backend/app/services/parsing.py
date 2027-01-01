"""Document parsing for openly accessible PDFs, HTML pages, and plain text."""

import io
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PdfReadError

_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{2,}")
_NOISE_HTML_TAGS = ("script", "style", "noscript", "nav", "footer", "header", "aside", "svg")
_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4"})
_CONTENT_TAGS = frozenset({"p", "li", "blockquote", "pre"})


class ParsingError(ValueError):
    """Raised when document bytes are corrupt, encrypted, or yield no readable text."""


@dataclass(frozen=True, slots=True)
class ParsedBlock:
    """Readable text block retaining source locator metadata."""

    text: str
    page_number: int | None
    section_title: str | None
    paragraph_index: int
    start_offset: int
    end_offset: int


def _normalize_whitespace(text: str) -> str:
    return _MULTI_SPACE_RE.sub(" ", text).strip()


def parse_plain_text(text: str, *, page_number: int | None = None) -> list[ParsedBlock]:
    """Split plain text on paragraph boundaries while preserving character offsets."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks: list[ParsedBlock] = []
    cursor = 0
    paragraph_index = 0

    for part in _MULTI_NEWLINE_RE.split(normalized):
        cleaned = _normalize_whitespace(part.replace("\n", " "))
        if not cleaned:
            cursor += len(part)
            continue
        pos = normalized.find(part, cursor)
        start = pos if pos >= 0 else cursor
        end = start + len(part)
        cursor = end
        blocks.append(
            ParsedBlock(
                text=cleaned,
                page_number=page_number,
                section_title=None,
                paragraph_index=paragraph_index,
                start_offset=start,
                end_offset=end,
            )
        )
        paragraph_index += 1

    return blocks


def parse_pdf_bytes(data: bytes, *, max_pages: int = 120) -> list[ParsedBlock]:
    """Extract page-by-page text from an accessible, unencrypted PDF."""
    if not data:
        raise ParsingError("PDF file is empty.")

    try:
        reader = PdfReader(io.BytesIO(data))
    except (PdfReadError, ValueError, OSError) as exc:
        raise ParsingError("PDF file is corrupt or unreadable.") from exc

    if reader.is_encrypted:
        raise ParsingError("PDF file is encrypted and cannot be read without bypassing access.")

    blocks: list[ParsedBlock] = []
    global_para_idx = 0
    global_offset = 0

    for page_idx, page in enumerate(reader.pages[:max_pages], start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:
            raise ParsingError(f"Failed to extract text from PDF page {page_idx}.") from exc

        page_blocks = parse_plain_text(page_text, page_number=page_idx)
        for blk in page_blocks:
            blocks.append(
                ParsedBlock(
                    text=blk.text,
                    page_number=page_idx,
                    section_title=None,
                    paragraph_index=global_para_idx,
                    start_offset=global_offset + blk.start_offset,
                    end_offset=global_offset + blk.end_offset,
                )
            )
            global_para_idx += 1
        global_offset += len(page_text) + 1

    if not blocks:
        raise ParsingError("PDF contains no extractable text.")
    return blocks


def parse_html_bytes(data: bytes) -> list[ParsedBlock]:
    """Extract readable body paragraphs from HTML while preserving heading section titles."""
    if not data:
        raise ParsingError("HTML document is empty.")

    html_text = data.decode("utf-8", errors="replace")
    soup = BeautifulSoup(html_text, "html.parser")

    for tag_name in _NOISE_HTML_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    root = soup.find("article") or soup.find("main") or soup.body or soup
    blocks: list[ParsedBlock] = []
    current_section: str | None = None
    paragraph_index = 0
    offset = 0

    for element in root.find_all(list(_HEADING_TAGS | _CONTENT_TAGS)):
        # Skip nested content tags whose parent is already captured (e.g. p inside blockquote).
        if element.find_parent(list(_CONTENT_TAGS)) is not None:
            continue

        cleaned = _normalize_whitespace(element.get_text(" ", strip=True))
        if not cleaned:
            continue

        if element.name in _HEADING_TAGS:
            current_section = cleaned[:200]
            continue

        start = offset
        end = start + len(cleaned)
        offset = end + 1
        blocks.append(
            ParsedBlock(
                text=cleaned,
                page_number=None,
                section_title=current_section,
                paragraph_index=paragraph_index,
                start_offset=start,
                end_offset=end,
            )
        )
        paragraph_index += 1

    if not blocks:
        raise ParsingError("HTML document contains no readable paragraphs.")
    return blocks
