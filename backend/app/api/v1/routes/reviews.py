from uuid import UUID
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.app.db.session import get_db
from backend.app.models.review_case import ReviewCase
from backend.app.models.review_history import ReviewHistory
from backend.app.models.verification_result import VerificationResult
from backend.app.models.document import Document
from backend.app.models.user import User

from backend.app.core.dependencies import (
    get_current_user,
    require_roles,
)


router = APIRouter(
    prefix="/reviews",
    tags=["Credit Officer Reviews"],
)


class ReviewCaseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verification_result_id: UUID


class ReviewerAssignmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_reviewer_id: UUID


class ReviewStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: Literal["pending", "in_review"]
    comments: str | None = None


class ReviewDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
        "needs_more_information",
    ]
    comments: str


def get_reviewer_name(
    review_case: ReviewCase,
    db: Session,
) -> str | None:
    if review_case.assigned_reviewer_id:
        reviewer = db.get(User, review_case.assigned_reviewer_id)

        if reviewer:
            return reviewer.full_name

    return review_case.assigned_reviewer


def ensure_assigned_reviewer(
    review_case: ReviewCase,
    current_user: User,
):
    if (
        current_user.role != "reviewer"
        or review_case.assigned_reviewer_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access review cases assigned to you.",
        )


def ensure_review_access(
    review_case: ReviewCase,
    current_user: User,
):
    if current_user.role in ("admin", "credit_officer"):
        return

    ensure_assigned_reviewer(review_case, current_user)


def build_review_response(
    review: ReviewCase,
    db: Session,
    include_updated_at: bool = False,
):
    assigned_reviewer = get_reviewer_name(review, db)

    if review.verification_result_id:
        verification = db.get(
            VerificationResult,
            review.verification_result_id,
        )

        if not verification:
            return None

        response = {
            "review_case_id": str(review.id),
            "review_type": "salary_verification",
            "verification_id": str(verification.id),
            "document_id": None,
            "application_id": str(verification.application_id),
            "overall_status": verification.overall_status,
            "assigned_reviewer": assigned_reviewer,
            "review_status": review.review_status,
            "decision": review.decision,
            "reviewer_comments": review.reviewer_comments,
            "created_at": review.created_at,
        }

    elif review.document_id:
        document = db.get(
            Document,
            review.document_id,
        )

        if not document:
            return None

        response = {
            "review_case_id": str(review.id),
            "review_type": "document_extraction",
            "verification_id": None,
            "document_id": str(document.id),
            "application_id": str(document.application_id),
            "document_type": document.document_type,
            "document_filename": document.original_filename,
            "document_status": document.status,
            "overall_status": None,
            "assigned_reviewer": assigned_reviewer,
            "review_status": review.review_status,
            "decision": review.decision,
            "reviewer_comments": review.reviewer_comments,
            "created_at": review.created_at,
        }

    else:
        return None

    if include_updated_at:
        response["updated_at"] = review.updated_at

    return response


@router.get("/")
def get_all_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
):
    records = (
        db.query(ReviewCase)
        .order_by(ReviewCase.created_at.desc())
        .all()
    )

    reviews = []

    for review in records:
        response = build_review_response(
            review,
            db,
            include_updated_at=True,
        )

        if response:
            reviews.append(response)

    return {
        "total_reviews": len(reviews),
        "reviews": reviews,
    }


@router.get("/pending")
def get_pending_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ReviewCase).filter(
        ReviewCase.review_status == "pending"
    )

    if current_user.role == "reviewer":
        query = query.filter(
            ReviewCase.assigned_reviewer_id == current_user.id
        )

    elif current_user.role not in ("admin", "credit_officer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view pending reviews.",
        )

    records = (
        query
        .order_by(ReviewCase.created_at.desc())
        .all()
    )

    reviews = []

    for review in records:
        response = build_review_response(review, db)

        if response:
            reviews.append(response)

    return {
        "total_pending": len(reviews),
        "reviews": reviews,
    }


@router.get("/assigned")
def get_assigned_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "reviewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only reviewers can access their assigned reviews.",
        )

    records = (
        db.query(ReviewCase)
        .filter(
            ReviewCase.assigned_reviewer_id == current_user.id
        )
        .order_by(ReviewCase.created_at.desc())
        .all()
    )

    reviews = []

    for review in records:
        response = build_review_response(review, db)

        if response:
            reviews.append(response)

    return {
        "total_reviews": len(reviews),
        "reviews": reviews,
    }


@router.post(
    "/test-create",
    status_code=status.HTTP_201_CREATED,
)
def create_test_review_case(
    payload: ReviewCaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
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
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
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

    reviewer = db.get(
        User,
        payload.assigned_reviewer_id,
    )

    if (
        reviewer is None
        or reviewer.role != "reviewer"
        or not reviewer.is_active
    ):
        raise HTTPException(
            status_code=400,
            detail="Selected reviewer does not exist or is inactive.",
        )

    if review_case.assigned_reviewer_id == reviewer.id:
        raise HTTPException(
            status_code=400,
            detail="This reviewer is already assigned.",
        )

    previous_reviewer = review_case.assigned_reviewer

    if review_case.assigned_reviewer_id:
        previous_user = db.get(
            User,
            review_case.assigned_reviewer_id,
        )

        if previous_user:
            previous_reviewer = previous_user.full_name

    try:
        review_case.assigned_reviewer_id = reviewer.id
        review_case.assigned_reviewer = reviewer.full_name

        history = ReviewHistory(
            review_case_id=review_case.id,
            actor_name=current_user.full_name,
            actor_user_id=current_user.id,
            action_type="reviewer_assigned",
            previous_value=previous_reviewer,
            new_value=reviewer.full_name,
            comments="Reviewer assignment updated.",
        )

        db.add(history)
        db.commit()
        db.refresh(review_case)

        return {
            "message": "Reviewer assigned successfully.",
            "review_case_id": str(review_case.id),
            "previous_reviewer": previous_reviewer,
            "assigned_reviewer": reviewer.full_name,
            "assigned_reviewer_id": str(reviewer.id),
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
    current_user: User = Depends(
        require_roles("reviewer")
    ),
):
    review_case = db.get(ReviewCase, review_id)

    if not review_case:
        raise HTTPException(
            status_code=404,
            detail="Review case not found.",
        )

    ensure_assigned_reviewer(review_case, current_user)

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
            actor_name=current_user.full_name,
            actor_user_id=current_user.id,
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
    current_user: User = Depends(
        require_roles("reviewer")
    ),
):
    review_case = db.get(ReviewCase, review_id)

    if not review_case:
        raise HTTPException(
            status_code=404,
            detail="Review case not found.",
        )

    ensure_assigned_reviewer(review_case, current_user)

    if review_case.review_status != "in_review":
        raise HTTPException(
            status_code=400,
            detail="Review case must be in_review before submitting a decision.",
        )

    comments = payload.comments.strip()

    if not comments:
        raise HTTPException(
            status_code=400,
            detail="Comments cannot be empty.",
        )

    try:
        review_case.decision = payload.decision
        review_case.reviewer_comments = comments
        review_case.review_status = "completed"

        history = ReviewHistory(
            review_case_id=review_case.id,
            actor_name=current_user.full_name,
            actor_user_id=current_user.id,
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
    current_user: User = Depends(get_current_user),
):
    review_case = db.get(ReviewCase, review_id)

    if not review_case:
        raise HTTPException(
            status_code=404,
            detail="Review case not found.",
        )

    ensure_review_access(review_case, current_user)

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
                "actor_user_id": (
                    str(record.actor_user_id)
                    if record.actor_user_id else None
                ),
                "action_type": record.action_type,
                "previous_value": record.previous_value,
                "new_value": record.new_value,
                "comments": record.comments,
                "created_at": record.created_at,
            }
            for record in history_records
        ],
    }
