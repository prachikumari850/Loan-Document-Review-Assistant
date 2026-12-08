import json
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session
from backend.app.models.document import Document
from backend.app.models.document_extraction import DocumentExtraction
from backend.app.models.review_case import ReviewCase
from backend.app.models.document_structured_extraction import (
    DocumentStructuredExtraction,
)
from backend.app.modules.documents.text_extractor import (
    extract_document_text,
)
from backend.app.modules.documents.bank_statement_parser import (
    parse_bank_statement,
)
from backend.app.integrations.ollama import (
    extract_payslip_fields,
    extract_identity_fields,
)
from decimal import Decimal, InvalidOperation
from backend.app.modules.rag.ingestion import ingest_document_pages

def process_document(
    db: Session,
    document_id: UUID,
) -> dict:
    document = db.get(Document, document_id)

    if document is None:
        raise ValueError(f"Document not found: {document_id}")

    file_path = Path(document.storage_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Stored document file not found: {file_path}"
        )

    extension = file_path.suffix.lower()

    if extension not in {".pdf", ".jpg", ".jpeg", ".png"}:
        raise ValueError(
            "Only PDF, JPG, JPEG and PNG documents are supported."
        )

    try:
        extraction_result = extract_document_text(
            pdf_path=str(file_path),
        )

        pages = extraction_result["pages"]

        db.query(DocumentExtraction).filter(
            DocumentExtraction.document_id == document.id
        ).delete(synchronize_session=False)

        for page in pages:
            db.add(
                DocumentExtraction(
                    document_id=document.id,
                    page_number=page["page_number"],
                    extracted_text=page["text"],
                    extraction_method=page["extraction_method"],
                )
            )

        document_text = "\n\n".join(
            page["text"] for page in pages
        ).strip()

        rag_pages = [
            (page["page_number"], page["text"])
            for page in pages
            if page["text"].strip()
        ]

        rag_chunk_count = ingest_document_pages(
            db=db,
            document_id=document.id,
            pages=rag_pages,
            commit=False,
        )

        document_type = document.document_type.lower()

        structured_data = None
        extraction_method = None
        extraction_status = "completed"

        if not document_text:
            structured_data = {
                "message": "No readable text could be extracted. Manual review is required."
            }
            extraction_method = "ocr"
            extraction_status = "review_required"
        
        elif document_type == "payslip":
            result = extract_payslip_fields(document_text)

            structured_data = result.model_dump(mode="json")
            extraction_method = "ollama"

            salary_fields = {
                "gross_salary": structured_data.get("gross_salary"),
                "total_deductions": structured_data.get("total_deductions"),
                "net_salary": structured_data.get("net_salary"),
            }

            reconciliation_issues = []

            parsed_values = {}

            for field, value in salary_fields.items():
                if value is None:
                    reconciliation_issues.append(
                        f"{field.replace('_', ' ').title()} is missing."
                    )
                    continue

                try:
                    parsed_values[field] = Decimal(str(value))

                except (InvalidOperation, ValueError):
                    reconciliation_issues.append(
                        f"{field.replace('_', ' ').title()} is invalid."
                    )

            expected_net_salary = None
            salary_difference = None

            if (
                "gross_salary" in parsed_values
                and "total_deductions" in parsed_values
            ):
                expected_net_salary = (
                    parsed_values["gross_salary"]
                    - parsed_values["total_deductions"]
                )

                if "net_salary" in parsed_values:
                    salary_difference = (
                        parsed_values["net_salary"] - expected_net_salary
                    )

                    if abs(salary_difference) > Decimal("0.01"):
                        reconciliation_issues.append(
                            "Net salary does not match gross salary minus total deductions."
                        )

            reconciliation_status = (
                "failed"
                if reconciliation_issues and len(parsed_values) == 3
                else "incomplete"
                if reconciliation_issues
                else "passed"
            )

            structured_data["salary_reconciliation"] = {
                "status": reconciliation_status,
                "gross_salary": salary_fields["gross_salary"],
                "total_deductions": salary_fields["total_deductions"],
                "expected_net_salary": (
                    str(expected_net_salary)
                    if expected_net_salary is not None
                    else None
                ),
                "extracted_net_salary": salary_fields["net_salary"],
                "difference": (
                    str(salary_difference)
                    if salary_difference is not None
                    else None
                ),
                "issues": reconciliation_issues,
            }

            if reconciliation_status != "passed":
                extraction_status = "review_required"


        elif document_type == "bank_statement":
            if extension == ".pdf":
                result = parse_bank_statement(str(file_path))

                structured_data = {
                    "extraction": result["extraction"].model_dump(
                        mode="json"
                    ),
                    "reconciliation_issues": result[
                        "reconciliation_issues"
                    ],
                    "total_transactions": result["total_transactions"],
                    "opening_balance": (
                        str(result["opening_balance"])
                        if result["opening_balance"] is not None
                        else None
                    ),
                    "closing_balance": (
                        str(result["closing_balance"])
                        if result["closing_balance"] is not None
                        else None
                    ),
                }

                extraction_method = "pymupdf_parser"

            else:
                structured_data = {
                    "message": (
                        "Text was extracted using OCR, but structured "
                        "bank statement parsing currently supports PDF "
                        "documents only. Manual review is required."
                    )
                }
                extraction_method = "ocr"
                extraction_status = "review_required"

        elif document_type in {
            "pan",
            "aadhaar",
            "identity_profile",
        }:
            result = extract_identity_fields(
                document_text=document_text,
                expected_document_type=document_type,
            )

            structured_data = result.model_dump(mode="json")
            extraction_method = "ollama"

        elif document_type == "other":
            extraction_status = "not_supported"

        if structured_data is not None:
            db.query(DocumentStructuredExtraction).filter(
                DocumentStructuredExtraction.document_id == document.id
            ).delete(synchronize_session=False)

            db.add(
                DocumentStructuredExtraction(
                    document_id=document.id,
                    extraction_status=extraction_status,
                    extracted_data=json.dumps(structured_data),
                    extraction_method=extraction_method,
                )
            )

        document.status = (
            "processed"
            if extraction_status == "completed"
            else "review_required"
        )

        if extraction_status == "review_required":
            existing_review = (
                db.query(ReviewCase)
                .filter(
                    ReviewCase.document_id == document.id
                )
                .first()
            )

            if existing_review is None:
                review_case = ReviewCase(
                    document_id=document.id,
                    verification_result_id=None,
                    review_status="pending",
                    reviewer_comments=(
                        "Document extraction requires manual review."
                    ),
                )

                db.add(review_case)

        db.commit()
        db.refresh(document)

        return {
            "document_id": str(document.id),
            "application_id": str(document.application_id),
            "document_type": document.document_type,
            "original_filename": document.original_filename,
            "total_pages": extraction_result["total_pages"],
            "pages_with_text": extraction_result["pages_with_text"],
            "saved_pages": len(pages),
            "rag_chunks_created": rag_chunk_count,
            "status": document.status,
            "structured_extraction_status": extraction_status,
            "extraction_method": extraction_method,
            "structured_data": structured_data,
            "pages": pages,
        }

    except Exception:
        db.rollback()
        raise
