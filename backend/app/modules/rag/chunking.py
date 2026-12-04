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

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if chunk_overlap < 0:
        raise ValueError("Chunk overlap cannot be negative.")

    if chunk_overlap >= chunk_size:
        raise ValueError("Chunk overlap must be smaller than chunk size.")

    if not text or not text.strip():
        return []

    lines = [
        " ".join(line.split())
        for line in text.splitlines()
        if line.strip()
    ]

    text = "\n".join(lines)

    chunks = []
    start = 0
    chunk_index = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))

        if end < len(text):
            boundary = text.rfind(" ", start, end)
            newline_boundary = text.rfind("\n", start, end)

            boundary = max(boundary, newline_boundary)

            if boundary > start:
                end = boundary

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

        if end >= len(text):
            break

        start = max(start + 1, end - chunk_overlap)

    return chunks
