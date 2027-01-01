"""Locator-preserving passage chunking and content hashing."""

import hashlib
import re
from dataclasses import dataclass

from app.core.enums import PassageType
from app.services.parsing import ParsedBlock

_WS_RE = re.compile(r"\s+")

DEFAULT_MAX_CHUNK_CHARS = 1200


@dataclass(frozen=True, slots=True)
class PassageChunk:
    """Chunked source passage retaining exact origin locators and normalized hash."""

    text: str
    passage_type: PassageType
    page_number: int | None
    section_title: str | None
    paragraph_index: int | None
    start_offset: int | None
    end_offset: int | None
    content_hash: str


def normalize_for_hash(text: str) -> str:
    """Normalize whitespace and casing for duplicate/revision content hashing."""
    return _WS_RE.sub(" ", text).strip().lower()


def compute_content_hash(text: str) -> str:
    """Return SHA-256 hex digest of normalized passage text."""
    return hashlib.sha256(normalize_for_hash(text).encode("utf-8")).hexdigest()


def _split_oversized_text(text: str, max_chars: int) -> list[tuple[str, int, int]]:
    parts: list[tuple[str, int, int]] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + max_chars, length)
        if end < length:
            split_at = text.rfind(" ", start, end)
            if split_at > start + max_chars // 2:
                end = split_at
        piece = text[start:end].strip()
        if piece:
            parts.append((piece, start, end))
        start = end + 1 if end < length and text[end] == " " else end
    return parts


def chunk_parsed_blocks(
    blocks: list[ParsedBlock],
    *,
    passage_type: PassageType = PassageType.FULL_TEXT,
    max_chars: int = DEFAULT_MAX_CHUNK_CHARS,
) -> list[PassageChunk]:
    """Group parsed blocks along page/section boundaries and deduplicate identical chunks."""
    chunks: list[PassageChunk] = []
    seen_hashes: set[str] = set()

    buffer: list[ParsedBlock] = []
    buffer_len = 0

    def _flush() -> None:
        nonlocal buffer, buffer_len
        if not buffer:
            return
        combined_text = "\n\n".join(b.text for b in buffer)
        digest = compute_content_hash(combined_text)
        if digest not in seen_hashes:
            seen_hashes.add(digest)
            first = buffer[0]
            last = buffer[-1]
            chunks.append(
                PassageChunk(
                    text=combined_text,
                    passage_type=passage_type,
                    page_number=first.page_number,
                    section_title=first.section_title,
                    paragraph_index=first.paragraph_index,
                    start_offset=first.start_offset,
                    end_offset=last.end_offset,
                    content_hash=digest,
                )
            )
        buffer = []
        buffer_len = 0

    for block in blocks:
        if len(block.text) > max_chars:
            _flush()
            for piece, rel_start, rel_end in _split_oversized_text(block.text, max_chars):
                digest = compute_content_hash(piece)
                if digest in seen_hashes:
                    continue
                seen_hashes.add(digest)
                chunks.append(
                    PassageChunk(
                        text=piece,
                        passage_type=passage_type,
                        page_number=block.page_number,
                        section_title=block.section_title,
                        paragraph_index=block.paragraph_index,
                        start_offset=block.start_offset + rel_start,
                        end_offset=block.start_offset + rel_end,
                        content_hash=digest,
                    )
                )
            continue

        boundary_changed = bool(buffer) and (
            block.page_number != buffer[-1].page_number
            or block.section_title != buffer[-1].section_title
        )
        would_overflow = bool(buffer) and (buffer_len + 2 + len(block.text) > max_chars)

        if boundary_changed or would_overflow:
            _flush()

        buffer.append(block)
        buffer_len += len(block.text) + (2 if len(buffer) > 1 else 0)

    _flush()
    return chunks


def build_abstract_chunk(abstract: str) -> PassageChunk | None:
    """Create a single explicitly labelled abstract passage chunk."""
    cleaned = _WS_RE.sub(" ", abstract).strip()
    if not cleaned:
        return None
    return PassageChunk(
        text=cleaned,
        passage_type=PassageType.ABSTRACT,
        page_number=None,
        section_title="Abstract",
        paragraph_index=0,
        start_offset=0,
        end_offset=len(cleaned),
        content_hash=compute_content_hash(cleaned),
    )
