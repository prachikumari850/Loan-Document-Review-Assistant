from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.review_case import ReviewCase
from backend.app.models.verification_result import VerificationResult


router = APIRouter(
    prefix="/reviews",
    tags=["Credit Officer Reviews"],
)


@router.get("/pending")
def get_pending_reviews(
    db: Session = Depends(get_db),
):
    records = (
        db.query(ReviewCase, VerificationResult)
        .join(
            VerificationResult,
            ReviewCase.verification_result_id == VerificationResult.id,
        )
        .filter(ReviewCase.review_status == "pending")
        .order_by(ReviewCase.created_at.desc())
        .all()
    )

    return {
        "total_pending": len(records),
        "reviews": [
            {
                "review_case_id": str(review.id),
                "verification_id": str(verification.id),
                "application_id": str(verification.application_id),
                "overall_status": verification.overall_status,
                "assigned_reviewer": review.assigned_reviewer,
                "review_status": review.review_status,
                "decision": review.decision,
                "created_at": review.created_at,
            }
            for review, verification in records
        ],
    }
