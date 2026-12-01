from pathlib import Path

import pymupdf

from backend.app.modules.documents.ocr_engine import (
    extract_text_from_page,
)


def extract_document_text(
    pdf_path: str,
    language: str = "eng",
    dpi: int = 200,
) -> dict:
    """
    Extract text page by page.

    Use native extraction first.
    Use OCR only when native extraction returns no text.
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
                raise ValueError(
                    "Encrypted PDFs are not supported."
                )

            if len(pdf) == 0:
                raise ValueError(
                    "The PDF contains no pages."
                )

            for page_number, page in enumerate(pdf, start=1):

                native_text = page.get_text("text").strip()

                if native_text:
                    extracted_text = native_text
                    extraction_method = "native"

                else:
                    extracted_text = extract_text_from_page(
                        page=page,
                        language=language,
                        dpi=dpi,
                    )
                    extraction_method = "ocr"

                pages.append({
                    "page_number": page_number,
                    "text": extracted_text,
                    "extraction_method": extraction_method,
                    "has_text": bool(extracted_text),
                })

    except pymupdf.FileDataError as error:
        raise ValueError(
            "The provided file is not a valid readable PDF."
        ) from error

    return {
        "file_name": file_path.name,
        "total_pages": len(pages),
        "pages_with_text": sum(
            1 for page in pages if page["has_text"]
        ),
        "pages": pages,
    }
