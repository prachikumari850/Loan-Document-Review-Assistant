from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models import Applicant
from uuid import UUID

from sqlalchemy import select 
from backend.app.schemas.applicant import (
    ApplicantCreate,
    ApplicantResponse,
    ApplicantUpdate,
)

from backend.app.core.dependencies import require_roles

router = APIRouter(
    prefix="/applicants",
    tags=["Applicants"],
    dependencies=[
        Depends(require_roles("admin", "credit_officer"))
    ],
)

@router.post(
    "/",
    response_model=ApplicantResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_applicant(
    applicant_data: ApplicantCreate,
    db: Session = Depends(get_db),
):

    new_applicant = Applicant(
        full_name=applicant_data.full_name,
        phone_number=applicant_data.phone_number,
        date_of_birth=applicant_data.date_of_birth,
    )

    try:
        db.add(new_applicant)
        db.commit()
        db.refresh(new_applicant)

        return new_applicant

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create applicant",
        )

@router.get(
    "/",
    response_model=list[ApplicantResponse],
)
def get_all_applicants(
    db: Session = Depends(get_db),
):

    statement = select(Applicant).order_by(
        Applicant.created_at.desc()
    )

    applicants = db.scalars(statement).all()

    return applicants


@router.get(
    "/{applicant_id}",
    response_model=ApplicantResponse,
)
def get_applicant_by_id(
    applicant_id: UUID,
    db: Session = Depends(get_db),
):

    applicant = db.get(Applicant, applicant_id)

    if applicant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant not found",
        )

    return applicant

@router.put(
    "/{applicant_id}",
    response_model=ApplicantResponse,
)
def update_applicant(
    applicant_id: UUID,
    applicant_data: ApplicantUpdate,
    db: Session = Depends(get_db),
):

    applicant = db.get(Applicant, applicant_id)

    if applicant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant not found",
        )

    update_data = applicant_data.model_dump(
        exclude_unset=True
    )

    for field, value in update_data.items():
        setattr(applicant, field, value)

    try:
        db.commit()
        db.refresh(applicant)

        return applicant

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update applicant",
        )

@router.delete(
    "/{applicant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_applicant(
    applicant_id: UUID,
    db: Session = Depends(get_db),
):

    applicant = db.get(Applicant, applicant_id)

    if applicant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant not found",
        )

    try:
        db.delete(applicant)
        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete applicant",
        )