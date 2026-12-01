from pathlib import Path

from backend.app.integrations.ollama import (
    extract_identity_fields,
    extract_payslip_fields,
)
from backend.app.modules.documents.text_extractor import (
    extract_document_text,
)
from backend.app.modules.documents.bank_statement_parser import (
    parse_bank_statement,
)
from backend.app.modules.verification.salary_rules import (
    verify_salary,
)
from backend.app.modules.verification.bank_rules import (
    verify_bank_salary,
)
from backend.app.modules.verification.identity_rules import (
    verify_identity_name,
)


def process_payslip(pdf_path: str) -> dict:
    """
    Extract payslip information and verify salary calculations.
    """

    file_path = Path(pdf_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Payslip not found: {file_path}"
        )

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF payslips are supported.")

    document_result = extract_document_text(
        pdf_path=str(file_path),
    )

    document_text = "\n".join(
        page["text"]
        for page in document_result["pages"]
    )

    extraction = extract_payslip_fields(
        document_text=document_text,
    )

    verification = verify_salary(extraction)

    return {
        "file_name": file_path.name,
        "extraction": extraction.model_dump(mode="json"),
        "verification": verification,
    }


def process_salary_verification(
    payslip_path: str,
    bank_statement_path: str,
    identity_document_path: str | None = None,
) -> dict:
    """
    Extract payslip and bank statement data.

    Optionally extract an identity document and compare
    its name against the payslip employee name.

    Run:
    1. Salary calculation verification.
    2. Bank salary matching.
    3. Identity name matching, when an identity PDF is supplied.
    """

    payslip_file = Path(payslip_path)
    bank_file = Path(bank_statement_path)

    identity_file = (
        Path(identity_document_path)
        if identity_document_path
        else None
    )

    # Step 1: Validate files.

    if not payslip_file.exists():
        raise FileNotFoundError(
            f"Payslip not found: {payslip_file}"
        )

    if not bank_file.exists():
        raise FileNotFoundError(
            f"Bank statement not found: {bank_file}"
        )

    if payslip_file.suffix.lower() != ".pdf":
        raise ValueError("Payslip must be a PDF file.")

    if bank_file.suffix.lower() != ".pdf":
        raise ValueError("Bank statement must be a PDF file.")

    if identity_file:
        if not identity_file.exists():
            raise FileNotFoundError(
                f"Identity document not found: {identity_file}"
            )

        if identity_file.suffix.lower() != ".pdf":
            raise ValueError("Identity document must be a PDF file.")

    # Step 2: Extract payslip text.

    payslip_document = extract_document_text(
        pdf_path=str(payslip_file)
    )

    payslip_text = "\n".join(
        page["text"]
        for page in payslip_document["pages"]
    )

    # Step 3: Extract payslip fields using Ollama.

    payslip_extraction = extract_payslip_fields(
        document_text=payslip_text
    )

    # Step 4: Parse bank statement.

    bank_result = parse_bank_statement(
        pdf_path=str(bank_file)
    )

    bank_extraction = bank_result["extraction"]

    # Step 5: Verify salary arithmetic.

    salary_calculation = verify_salary(
        extraction=payslip_extraction
    )

    # Step 6: Match payslip salary with bank credits.

    bank_salary_matching = verify_bank_salary(
        payslip=payslip_extraction,
        bank_statement=bank_extraction,
    )

    # Step 7: Prepare extracted data and verification results.

    extracted_data = {
        "payslip": payslip_extraction.model_dump(mode="json"),
        "bank_statement": bank_extraction.model_dump(mode="json"),
    }

    verification = {
        "salary_calculation": salary_calculation,
        "bank_salary_matching": bank_salary_matching,
    }

    individual_statuses = [
        salary_calculation["status"],
        bank_salary_matching["status"],
    ]

    # Step 8: Extract and verify identity, if supplied.

    if identity_file:

        identity_document = extract_document_text(
            pdf_path=str(identity_file)
        )

        identity_text = "\n".join(
            page["text"]
            for page in identity_document["pages"]
        )

        identity_extraction = extract_identity_fields(
            document_text=identity_text
        )

        identity_name_matching = verify_identity_name(
            identity_name=identity_extraction.full_name,
            payslip_name=payslip_extraction.employee_name,
        )

        extracted_data["identity_document"] = (
            identity_extraction.model_dump(mode="json")
        )

        verification["identity_name_matching"] = (
            identity_name_matching
        )

        individual_statuses.append(
            identity_name_matching["status"]
        )

    # Step 9: Determine overall status.

    if "failed" in individual_statuses:
        overall_status = "failed"

    elif (
        "review_required" in individual_statuses
        or bank_result["reconciliation_issues"]
    ):
        overall_status = "review_required"

    else:
        overall_status = "passed"

    # Step 10: Return complete verification result.

    result = {
        "payslip_file": payslip_file.name,
        "bank_statement_file": bank_file.name,
        "overall_status": overall_status,
        "extracted_data": extracted_data,
        "verification": verification,
        "bank_reconciliation_issues": (
            bank_result["reconciliation_issues"]
        ),
    }

    if identity_file:
        result["identity_document_file"] = identity_file.name

    return result
