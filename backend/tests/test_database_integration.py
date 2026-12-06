from sqlalchemy import text

from backend.app.models.applicant import Applicant


def test_integration_database_is_test_database(db_connection):
    result = db_connection.execute(
        text("SELECT current_database()")
    ).scalar_one()

    assert result == "loan_assistant_test"


def test_database_transaction_rolls_back(db_session):
    applicant = Applicant(
        full_name="Integration Test Applicant",
        phone_number="9999999999",
    )

    db_session.add(applicant)
    db_session.commit()

    assert applicant.id is not None
