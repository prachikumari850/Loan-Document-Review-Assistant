import re


def clean_rag_text(text: str) -> str:
    """
    Remove known document header noise before RAG chunking.

    Original extracted document text remains unchanged.
    """

    if not text or not text.strip():
        return ""

    cleaned_lines = []

    for line in text.splitlines():
        normalized = line.strip()

        if not normalized:
            continue

        if normalized.upper() == "SYNTHETIC TEST DATA":
            continue

        if normalized.upper() == (
            "FICTIONAL SAMPLE — NOT VALID FOR IDENTITY, "
            "BANKING OR EMPLOYMENT USE"
        ):
            continue

        if re.fullmatch(r"Page\s+\d+", normalized, re.IGNORECASE):
            continue

        cleaned_lines.append(normalized)

    return "\n".join(cleaned_lines)
