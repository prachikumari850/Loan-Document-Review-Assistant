from pathlib import Path

import pymupdf


def extract_text_from_pdf(pdf_path: str) -> dict:
    """
    Extract text from a PDF document page by page.
    """

    file_path = Path(pdf_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"PDF file not found: {file_path}"
        )

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    pages = []

    try:
        with pymupdf.open(file_path) as pdf:

            if pdf.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported.")

            if len(pdf) == 0:
                raise ValueError("The PDF contains no pages.")

            for page_number, page in enumerate(pdf, start=1):

                extracted_text = page.get_text("text").strip()

                pages.append({
                    "page_number": page_number,
                    "text": extracted_text,
                    "has_text": bool(extracted_text),
                })

    except pymupdf.FileDataError as error:
        raise ValueError(
            "The provided file is not a valid readable PDF."
        ) from error

    total_pages = len(pages)

    pages_with_text = sum(
        1 for page in pages if page["has_text"]
    )

    return {
        "file_name": file_path.name,
        "total_pages": total_pages,
        "pages_with_text": pages_with_text,
        "requires_ocr": pages_with_text < total_pages,
        "pages": pages,
    }
