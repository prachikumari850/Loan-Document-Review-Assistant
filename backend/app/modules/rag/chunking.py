from dataclasses import dataclass


@dataclass
class TextChunk:
    chunk_index: int
    content: str
    page_number: int | None = None


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
    page_number: int | None = None,
) -> list[TextChunk]:
    """
    Split extracted document text into smaller overlapping chunks.

    Args:
        text: Extracted text from a document.
        chunk_size: Maximum characters in each chunk.
        chunk_overlap: Characters repeated between consecutive chunks.
        page_number: Original PDF page number, if known.

    Returns:
        A list of TextChunk objects.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")

    if chunk_overlap < 0:
        raise ValueError("chunk_overlap cannot be negative.")

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size.")

    if not text or not text.strip():
        return []

    text = " ".join(text.split())

    chunks: list[TextChunk] = []

    start = 0
    chunk_index = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        content = text[start:end].strip()

        if content:
            chunks.append(
                TextChunk(
                    chunk_index=chunk_index,
                    content=content,
                    page_number=page_number,
                )
            )
            chunk_index += 1

        if end == len(text):
            break

        start = end - chunk_overlap

    return chunks
