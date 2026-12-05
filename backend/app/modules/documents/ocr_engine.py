import io
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image


TESSERACT_PATH = Path(
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

if TESSERACT_PATH.exists():
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_PATH)


def extract_text_from_page(
    page: pymupdf.Page,
    language: str = "eng",
    dpi: int = 200,
) -> str:
    """
    Extract text from one PDF page using OCR.
    """

    if dpi < 100 or dpi > 600:
        raise ValueError("DPI must be between 100 and 600.")

    available_languages = pytesseract.get_languages(config="")
    requested_languages = language.split("+")

    missing_languages = [
        lang for lang in requested_languages
        if lang not in available_languages
    ]

    if missing_languages:
        raise ValueError(
            f"OCR language not installed: {missing_languages}"
        )

    zoom = dpi / 72
    matrix = pymupdf.Matrix(zoom, zoom)

    pixmap = page.get_pixmap(
        matrix=matrix,
        alpha=False,
    )

    image_bytes = pixmap.tobytes("png")

    image = Image.open(
        io.BytesIO(image_bytes)
    ).convert("RGB")

    extracted_text = pytesseract.image_to_string(
        image,
        lang=language,
        config="--psm 3",
    )

    return extracted_text.strip()


def extract_text_from_pdf_with_ocr(
    pdf_path: str,
    language: str = "eng",
    dpi: int = 200,
) -> dict:
    """
    Extract text from every page of a PDF using OCR.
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

                extracted_text = extract_text_from_page(
                    page=page,
                    language=language,
                    dpi=dpi,
                )

                pages.append({
                    "page_number": page_number,
                    "text": extracted_text,
                    "has_text": bool(extracted_text),
                })

    except pytesseract.TesseractNotFoundError as error:
        raise RuntimeError(
            "Tesseract OCR was not found. Check its installation path."
        ) from error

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
        "language": language,
        "dpi": dpi,
        "pages": pages,
    }


def extract_text_from_image(
    image_path: str,
    language: str = "eng",
) -> dict:
    """
    Extract text from a JPG or PNG image using Tesseract OCR.
    """

    file_path = Path(image_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Image file not found: {file_path}"
        )

    if file_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise ValueError(
            "Only JPG, JPEG and PNG images are supported."
        )

    available_languages = pytesseract.get_languages(config="")
    requested_languages = language.split("+")

    missing_languages = [
        lang for lang in requested_languages
        if lang not in available_languages
    ]

    if missing_languages:
        raise ValueError(
            f"OCR language not installed: {missing_languages}"
        )

    try:
        with Image.open(file_path) as image:
            image.load()
            image = image.convert("RGB")

            extracted_text = pytesseract.image_to_string(
                image,
                lang=language,
                config="--psm 3",
            )

    except pytesseract.TesseractNotFoundError as error:
        raise RuntimeError(
            "Tesseract OCR was not found. Check its installation path."
        ) from error

    except pytesseract.TesseractError as error:
        raise RuntimeError(
            f"Image OCR failed: {error}"
        ) from error

    except Exception as error:
        raise ValueError(
            "The uploaded image is invalid or cannot be read."
        ) from error

    return {
        "file_name": file_path.name,
        "total_pages": 1,
        "pages_with_text": 1 if extracted_text.strip() else 0,
        "pages": [
            {
                "page_number": 1,
                "text": extracted_text.strip(),
                "extraction_method": "ocr",
                "has_text": bool(extracted_text.strip()),
            }
        ],
    }
