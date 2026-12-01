import sys
import json
from pathlib import Path

import pymupdf

# Get the project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Add project root to Python import path
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Import after setting sys.path
from backend.app.integrations.ollama import extract_identity_fields


PDF_PATH = (
    PROJECT_ROOT
    / "test_data"
    / "synthetic_identity_profile_aarav_mehta.pdf"
)


def main():
    if not PDF_PATH.exists():
        raise FileNotFoundError(PDF_PATH)

    document = pymupdf.open(PDF_PATH)

    try:
        document_text = "\n".join(
            page.get_text()
            for page in document
        )
    finally:
        document.close()

    result = extract_identity_fields(document_text)

    print("\nIDENTITY EXTRACTION RESULT")
    print("=" * 50)

    print(
        json.dumps(
            result.model_dump(mode="json"),
            indent=4,
        )
    )


if __name__ == "__main__":
    main()
