from pathlib import Path

from backend.app.modules.documents.text_extractor import (
    extract_document_text,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

pdf_files = [
    PROJECT_ROOT / "test_data" / "synthetic_identity_profile_aarav_mehta.pdf",
    PROJECT_ROOT / "test_data" / "synthetic_payslip_aarav_mehta_mar_2026.pdf",
    PROJECT_ROOT / "test_data" / "synthetic_bank_statement_aarav_mehta_jan_mar_2026.pdf",
]

for pdf_path in pdf_files:
    print("\n" + "=" * 80)
    print(f"FILE: {pdf_path.name}")
    print("=" * 80)

    result = extract_document_text(str(pdf_path))

    for page in result["pages"]:
        print(f"\n--- PAGE {page['page_number']} ---")
        print(page["text"][:1500])
