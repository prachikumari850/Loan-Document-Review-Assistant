from uuid import UUID

from fastapi import APIRouter, Depends , HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.review_case import ReviewCase
from backend.app.models.verification_result import VerificationResult
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from typing import Literal
from backend.app.models.review_history import ReviewHistory
from backend.app.models.document import Document
from backend.app.models.document_structured_extraction import (
    DocumentStructuredExtraction,
)
from backend.app.models.application import Application

router = APIRouter(
    prefix="/reviews",
    tags=["Credit Officer Reviews"],
)

class ReviewCaseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verification_result_id: UUID

class ReviewerAssignmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_reviewer: str
    actor_name: str

class ReviewStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: Literal["pending", "in_review", "completed"]
    actor_name: str
    comments: str | None = None

class ReviewDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
        "needs_more_information",
    ]
    actor_name: str
    comments: str


@router.get("/")
def get_all_reviews(
    db: Session = Depends(get_db),
):
    records = (
        db.query(ReviewCase)
        .order_by(ReviewCase.created_at.desc())
        .all()
    )

    reviews = []

    for review in records:
        if review.verification_result_id:
            verification = db.get(
                VerificationResult,
                review.verification_result_id,
            )

            if not verification:
                continue

            reviews.append({
                "review_case_id": str(review.id),
                "review_type": "salary_verification",
                "verification_id": str(verification.id),
                "document_id": None,
                "application_id": str(verification.application_id),
                "overall_status": verification.overall_status,
                "assigned_reviewer": review.assigned_reviewer,
                "review_status": review.review_status,
                "decision": review.decision,
                "reviewer_comments": review.reviewer_comments,
                "created_at": review.created_at,
                "updated_at": review.updated_at,
            })

        elif review.document_id:
            document = db.get(
                Document,
                review.document_id,
            )

            if not document:
                continue

            reviews.append({
                "review_case_id": str(review.id),
                "review_type": "document_extraction",
                "verification_id": None,
                "document_id": str(document.id),
                "application_id": str(document.application_id),
                "document_type": document.document_type,
                "document_filename": document.original_filename,
                "document_status": document.status,
                "overall_status": None,
                "assigned_reviewer": review.assigned_reviewer,
                "review_status": review.review_status,
                "decision": review.decision,
                "reviewer_comments": review.reviewer_comments,
                "created_at": review.created_at,
                "updated_at": review.updated_at,
            })

    return {
        "total_reviews": len(reviews),
        "reviews": reviews,
    }


@router.get("/pending")
def get_pending_reviews(
    db: Session = Depends(get_db),
):
    records = (
        db.query(ReviewCase)
        .filter(ReviewCase.review_status == "pending")
        .order_by(ReviewCase.created_at.desc())
        .all()
    )

    reviews = []

    for review in records:
        if review.verification_result_id:
            verification = db.get(
                VerificationResult,
                review.verification_result_id,
            )

            if not verification:
                continue

            reviews.append({
                "review_case_id": str(review.id),
                "review_type": "salary_verification",
                "verification_id": str(verification.id),
                "document_id": None,
                "application_id": str(verification.application_id),
                "overall_status": verification.overall_status,
                "assigned_reviewer": review.assigned_reviewer,
                "review_status": review.review_status,
                "decision": review.decision,
                "created_at": review.created_at,
            })

        elif review.document_id:
            document = db.get(
                Document,
                review.document_id,
            )

            if not document:
                continue

            reviews.append({
                "review_case_id": str(review.id),
                "review_type": "document_extraction",
                "verification_id": None,
                "document_id": str(document.id),
                "application_id": str(document.application_id),
                "document_type": document.document_type,
                "document_filename": document.original_filename,
                "document_status": document.status,
                "overall_status": None,
                "assigned_reviewer": review.assigned_reviewer,
                "review_status": review.review_status,
                "decision": review.decision,
                "created_at": review.created_at,
            })

    return {
        "total_pending": len(reviews),
        "reviews": reviews,
    }


@router.post("/test-create", status_code=status.HTTP_201_CREATED)
def create_test_review_case(
    payload: ReviewCaseCreate,
    db: Session = Depends(get_db),
):
    verification = db.get(
        VerificationResult,
        payload.verification_result_id,
    )

    if not verification:
        raise HTTPException(
            status_code=404,
            detail="Verification result not found.",
        )

    existing_case = (
        db.query(ReviewCase)
        .filter(
            ReviewCase.verification_result_id
            == payload.verification_result_id
        )
        .first()
    )

    if existing_case:
        raise HTTPException(
            status_code=409,
            detail="A review case already exists for this verification.",
        )

    review_case = ReviewCase(
        verification_result_id=verification.id,
        review_status="pending",
    )

    try:
        db.add(review_case)
        db.commit()
        db.refresh(review_case)

        return {
            "message": "Test review case created successfully.",
            "review_case_id": str(review_case.id),
            "verification_id": str(verification.id),
            "review_status": review_case.review_status,
        }

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create review case.",
        )

@router.patch("/{review_id}/assign")
def assign_reviewer(
    review_id: UUID,
    payload: ReviewerAssignmentRequest,
    db: Session = Depends(get_db),
):
    review_case = db.get(ReviewCase, review_id)

    if not review_case:
        raise HTTPException(
            status_code=404,
            detail="Review case not found.",
        )

    if review_case.review_status == "completed":
        raise HTTPException(
            status_code=400,
            detail="Cannot assign a completed review case.",
        )

    reviewer_name = payload.assigned_reviewer.strip()
    actor_name = payload.actor_name.strip()

    if not reviewer_name or not actor_name:
        raise HTTPException(
            status_code=400,
            detail="Reviewer name and actor name cannot be empty.",
        )

    previous_reviewer = review_case.assigned_reviewer

    if previous_reviewer == reviewer_name:
        raise HTTPException(
            status_code=400,
            detail="This reviewer is already assigned.",
        )

    try:
        review_case.assigned_reviewer = reviewer_name

        history = ReviewHistory(
            review_case_id=review_case.id,
            actor_name=actor_name,
            action_type="reviewer_assigned",
            previous_value=previous_reviewer,
            new_value=reviewer_name,
            comments="Reviewer assignment updated.",
        )

        db.add(history)
        db.commit()
        db.refresh(review_case)

        return {
            "message": "Reviewer assigned successfully.",
            "review_case_id": str(review_case.id),
            "previous_reviewer": previous_reviewer,
            "assigned_reviewer": review_case.assigned_reviewer,
            "review_status": review_case.review_status,
        }

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not assign reviewer.",
        )

@router.patch("/{review_id}/status")
def update_review_status(
    review_id: UUID,
    payload: ReviewStatusUpdateRequest,
    db: Session = Depends(get_db),
):
    review_case = db.get(ReviewCase, review_id)

    if not review_case:
        raise HTTPException(
            status_code=404,
            detail="Review case not found.",
        )

    actor_name = payload.actor_name.strip()

    if not actor_name:
        raise HTTPException(
            status_code=400,
            detail="Actor name cannot be empty.",
        )

    if review_case.review_status == "completed":
        raise HTTPException(
            status_code=400,
            detail="Completed review cases cannot be modified.",
        )

    previous_status = review_case.review_status
    new_status = payload.review_status

    if previous_status == new_status:
        raise HTTPException(
            status_code=400,
            detail="Review case already has this status.",
        )

    try:
        review_case.review_status = new_status

        history = ReviewHistory(
            review_case_id=review_case.id,
            actor_name=actor_name,
            action_type="status_updated",
            previous_value=previous_status,
            new_value=new_status,
            comments=payload.comments,
        )

        db.add(history)
        db.commit()
        db.refresh(review_case)

        return {
            "message": "Review status updated successfully.",
            "review_case_id": str(review_case.id),
            "previous_status": previous_status,
            "new_status": review_case.review_status,
        }

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update review status.",
        )

@router.post("/{review_id}/decision")
def submit_review_decision(
    review_id: UUID,
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
):
    review_case = db.get(ReviewCase, review_id)

    if not review_case:
        raise HTTPException(
            status_code=404,
            detail="Review case not found.",
        )

    if review_case.review_status != "in_review":
        raise HTTPException(
            status_code=400,
            detail="Review case must be in_review before submitting a decision.",
        )

    actor_name = payload.actor_name.strip()
    comments = payload.comments.strip()

    if not actor_name or not comments:
        raise HTTPException(
            status_code=400,
            detail="Actor name and comments cannot be empty.",
        )

    if not review_case.assigned_reviewer:
        raise HTTPException(
            status_code=400,
            detail="Assign a reviewer before submitting a decision.",
        )

    try:
        review_case.decision = payload.decision
        review_case.reviewer_comments = comments
        review_case.review_status = "completed"

        history = ReviewHistory(
            review_case_id=review_case.id,
            actor_name=actor_name,
            action_type="decision_submitted",
            previous_value="in_review",
            new_value=payload.decision,
            comments=comments,
        )

        db.add(history)
        db.commit()
        db.refresh(review_case)

        return {
            "message": "Review decision submitted successfully.",
            "review_case_id": str(review_case.id),
            "decision": review_case.decision,
            "review_status": review_case.review_status,
            "reviewer_comments": review_case.reviewer_comments,
        }

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not submit review decision.",
        )

@router.get("/{review_id}/history")
def get_review_history(
    review_id: UUID,
    db: Session = Depends(get_db),
):
    review_case = db.get(ReviewCase, review_id)

    if not review_case:
        raise HTTPException(
            status_code=404,
            detail="Review case not found.",
        )

    history_records = (
        db.query(ReviewHistory)
        .filter(
            ReviewHistory.review_case_id == review_id
        )
        .order_by(ReviewHistory.created_at.asc())
        .all()
    )

    return {
        "review_case_id": str(review_case.id),
        "total_history_records": len(history_records),
        "history": [
            {
                "history_id": str(record.id),
                "actor_name": record.actor_name,
                "action_type": record.action_type,
                "previous_value": record.previous_value,
                "new_value": record.new_value,
                "comments": record.comments,
                "created_at": record.created_at,
            }
            for record in history_records
        ],
    }