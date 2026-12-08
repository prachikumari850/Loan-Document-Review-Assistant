from pathlib import Path
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.application import Application
from backend.app.models.document import Document
from backend.app.models.verification_result import VerificationResult
from backend.app.schemas.verification import SalaryVerificationRequest
from backend.app.modules.verification.service import (
    process_salary_verification,
)
from backend.app.models.review_case import ReviewCase
from backend.app.core.dependencies import (
    get_current_user,
    require_roles,
)
from backend.app.models.user import User
from sqlalchemy import select

router = APIRouter(
    prefix="/verification",
    tags=["Verification"],
)


def make_json_compatible(value):
    """
    Convert nested Python values into JSON-compatible values.
    Decimal values are stored as strings to preserve monetary precision.
    """

    if isinstance(value, BaseModel):
        return make_json_compatible(value.model_dump(mode="python"))

    if isinstance(value, dict):
        return {
            str(key): make_json_compatible(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [make_json_compatible(item) for item in value]

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, (UUID, Path)):
        return str(value)

    return value


# ---------------------------------------------------------
# POST: Run salary and document verification
# ---------------------------------------------------------

@router.post("/salary")
def verify_salary_documents(
    payload: SalaryVerificationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
):
    # 1. Retrieve the payslip.
    payslip = db.get(
        Document,
        payload.payslip_document_id,
    )

    if not payslip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payslip document not found.",
        )

    # 2. Retrieve the bank statement.
    bank_statement = db.get(
        Document,
        payload.bank_statement_document_id,
    )

    if not bank_statement:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bank statement document not found.",
        )

    # 3. Validate document types.
    if payslip.document_type != "payslip":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected document is not a payslip.",
        )

    if bank_statement.document_type != "bank_statement":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected document is not a bank statement.",
        )

    # 4. Retrieve the optional identity document.
    identity_document = None

    if payload.identity_document_id:
        identity_document = db.get(
            Document,
            payload.identity_document_id,
        )

        if not identity_document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Identity document not found.",
            )

        if identity_document.document_type not in {
            "pan",
            "aadhaar",
            "identity_profile",
            "other",
        }:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected document is not an identity document.",
            )

    # 5. Ensure all documents belong to the same application.
    application_ids = {
        payslip.application_id,
        bank_statement.application_id,
    }

    if identity_document:
        application_ids.add(identity_document.application_id)

    if len(application_ids) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All documents must belong to the same application.",
        )

    # 6. Validate stored files.
    documents = [payslip, bank_statement]

    if identity_document:
        documents.append(identity_document)

    for document in documents:
        file_path = Path(document.storage_path)

        if not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Stored file not found: {document.original_filename}",
            )

        if document.content_type != "application/pdf":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{document.original_filename} is not a PDF.",
            )

    # 7. Execute verification and save the result.
    try:
        result = process_salary_verification(
            payslip_path=payslip.storage_path,
            bank_statement_path=bank_statement.storage_path,
            identity_document_path=(
                identity_document.storage_path
                if identity_document
                else None
            ),
        )

        application_id = payslip.application_id

        result["application_id"] = str(application_id)

        result["document_ids"] = {
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
            "identity_document_id": (
                str(identity_document.id)
                if identity_document
                else None
            ),
        }

        saved_result_data = make_json_compatible(result)

        verification_record = VerificationResult(
            application_id=application_id,
            payslip_document_id=payslip.id,
            bank_statement_document_id=bank_statement.id,
            identity_document_id=(
                identity_document.id
                if identity_document
                else None
            ),
            overall_status=result["overall_status"],
            result_data=saved_result_data,
        )
        db.add(verification_record)

        # Flush to generate the verification record ID
        # without committing the transaction.
        db.flush()

        review_case = None

        # Create a review case only when manual review is required.
        if result["overall_status"] in {"review_required", "failed"}:

            review_case = ReviewCase(
                verification_result_id=verification_record.id,
                review_status="pending",
            )

            db.add(review_case)

        # Commit both records together.
        db.commit()

        db.refresh(verification_record)

        if review_case:
            db.refresh(review_case)

        # Include database record IDs in the API response.
        result["verification_id"] = str(verification_record.id)

        result["review_case"] = (
            {
                "review_case_id": str(review_case.id),
                "review_status": review_case.review_status,
            }
            if review_case
            else None
        )

        return result

    except FileNotFoundError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="A document file could not be found.",
        )

    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Verification completed, but the result could not be saved.",
        )


# ---------------------------------------------------------
# GET: Retrieve all verification attempts for an application
# ---------------------------------------------------------

@router.get("/applications/{application_id}")
def get_application_verification_history(
    application_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Check whether the application exists.
    application = db.get(Application, application_id)

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )

    # 2. Retrieve verification records, newest first.
    query = db.query(VerificationResult).filter(
        VerificationResult.application_id == application_id
    )

    if current_user.role == "reviewer":
        assigned_verification_ids = (
            select(ReviewCase.verification_result_id)
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                ReviewCase.verification_result_id.is_not(None),
            )
        )

        query = query.filter(
            VerificationResult.id.in_(assigned_verification_ids)
        )

    elif current_user.role not in {"admin", "credit_officer"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access verification history.",
        )

    records = (
        query
        .order_by(VerificationResult.created_at.desc())
        .all()
    )

    if current_user.role == "reviewer" and not records:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to verification history for this application.",
        )

    # 3. Return verification history.
    return {
        "application_id": str(application_id),
        "total_verifications": len(records),
        "verification_history": [
            {
                "verification_id": str(record.id),
                "overall_status": record.overall_status,
                "created_at": record.created_at,
                "result_data": record.result_data,
            }
            for record in records
        ],
    }


# ---------------------------------------------------------
# GET: Retrieve one verification result
# ---------------------------------------------------------

@router.get("/{verification_id}")
def get_verification_by_id(
    verification_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.get(
        VerificationResult,
        verification_id,
    )

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification result not found.",
        )

    if current_user.role == "reviewer":
        assigned_review = db.execute(
            select(ReviewCase.id).where(
                ReviewCase.verification_result_id == verification_id,
                ReviewCase.assigned_reviewer_id == current_user.id,
            )
        ).scalar_one_or_none()

        if assigned_review is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this verification result.",
            )

    elif current_user.role not in {"admin", "credit_officer"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this verification result.",
        )

    return {
        "verification_id": str(record.id),
        "application_id": str(record.application_id),
        "overall_status": record.overall_status,
        "created_at": record.created_at,
        "result_data": record.result_data,
    }
