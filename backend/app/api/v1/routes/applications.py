from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models import Applicant, Application
from backend.app.schemas.application import (
    ApplicationCreate,
    ApplicationUpdate,
    ApplicationResponse,
)
from backend.app.core.dependencies import require_roles

router = APIRouter(
    prefix="/applications",
    tags=["Applications"],
    dependencies=[
        Depends(require_roles("admin", "credit_officer"))
    ],
)

# CREATE APPLICATION
@router.post(
    "/",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_application(
    application_data: ApplicationCreate,
    db: Session = Depends(get_db),
):

    applicant = db.get(
        Applicant,
        application_data.applicant_id,
    )

    if applicant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant not found",
        )

    new_application = Application(
        applicant_id=application_data.applicant_id,
        loan_type=application_data.loan_type,
        requested_amount=application_data.requested_amount,
    )

    try:
        db.add(new_application)
        db.commit()
        db.refresh(new_application)

        return new_application

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create application",
        )


# GET ALL APPLICATIONS
@router.get(
    "/",
    response_model=list[ApplicationResponse],
)
def get_all_applications(
    db: Session = Depends(get_db),
):

    statement = select(Application).order_by(
        Application.created_at.desc()
    )

    applications = db.scalars(statement).all()

    return applications


# GET APPLICATION BY ID
@router.get(
    "/{application_id}",
    response_model=ApplicationResponse,
)
def get_application_by_id(
    application_id: UUID,
    db: Session = Depends(get_db),
):

    application = db.get(
        Application,
        application_id,
    )

    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )

    return application


# UPDATE APPLICATION
@router.put(
    "/{application_id}",
    response_model=ApplicationResponse,
)
def update_application(
    application_id: UUID,
    application_data: ApplicationUpdate,
    db: Session = Depends(get_db),
):

    application = db.get(
        Application,
        application_id,
    )

    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )

    update_data = application_data.model_dump(
        exclude_unset=True,
        exclude_none=True,
    )

    for field, value in update_data.items():
        setattr(application, field, value)

    try:
        db.commit()
        db.refresh(application)

        return application

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update application",
        )


# DELETE APPLICATION
@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_application(
    application_id: UUID,
    db: Session = Depends(get_db),
):

    application = db.get(
        Application,
        application_id,
    )

    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )

    try:
        db.delete(application)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete application",
        )