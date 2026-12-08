from decimal import Decimal
from uuid import uuid4

from backend.app.models import Applicant, Application


def create_test_applicant(client, admin_headers):
    response = client.post(
        "/api/v1/applicants/",
        headers=admin_headers,
        json={
            "full_name": "Integration Test Applicant",
            "phone_number": "9999999999",
            "date_of_birth": "1998-05-15",
        },
    )

    assert response.status_code == 201
    return response.json()


def test_create_applicant(client, db_session, admin_headers):
    response = client.post(
        "/api/v1/applicants/",
        headers=admin_headers,
        json={
            "full_name": "Rahul Sharma",
            "phone_number": "9876543210",
            "date_of_birth": "1998-05-15",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["full_name"] == "Rahul Sharma"
    assert data["phone_number"] == "9876543210"
    assert data["date_of_birth"] == "1998-05-15"

    applicant = db_session.get(Applicant, data["id"])
    assert applicant is not None
    assert applicant.full_name == "Rahul Sharma"


def test_create_applicant_rejects_invalid_name(client, admin_headers):
    response = client.post(
        "/api/v1/applicants/",
        headers=admin_headers,
        json={"full_name": "A"},
    )

    assert response.status_code == 422


def test_get_applicant_by_id(client, admin_headers):
    applicant = create_test_applicant(client, admin_headers)

    response = client.get(
        f"/api/v1/applicants/{applicant['id']}",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Integration Test Applicant"


def test_get_missing_applicant_returns_404(client, admin_headers):
    response = client.get(
        f"/api/v1/applicants/{uuid4()}",
        headers=admin_headers,
    )

    assert response.status_code == 404


def test_update_applicant(client, db_session, admin_headers):
    applicant = create_test_applicant(client, admin_headers)

    response = client.put(
        f"/api/v1/applicants/{applicant['id']}",
        headers=admin_headers,
        json={"full_name": "Updated Test Applicant"},
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Updated Test Applicant"

    updated_applicant = db_session.get(
        Applicant,
        applicant["id"],
    )

    assert updated_applicant.full_name == "Updated Test Applicant"


def test_create_application(client, db_session, admin_headers):
    applicant = create_test_applicant(client, admin_headers)

    response = client.post(
        "/api/v1/applications/",
        headers=admin_headers,
        json={
            "applicant_id": applicant["id"],
            "loan_type": "Personal Loan",
            "requested_amount": "250000.00",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["applicant_id"] == applicant["id"]
    assert data["loan_type"] == "Personal Loan"
    assert Decimal(data["requested_amount"]) == Decimal("250000.00")
    assert data["status"] == "draft"

    application = db_session.get(Application, data["id"])

    assert application is not None
    assert application.loan_type == "Personal Loan"
    assert application.requested_amount == Decimal("250000.00")


def test_create_application_with_missing_applicant_returns_404(
    client, admin_headers
):
    response = client.post(
        "/api/v1/applications/",
        headers=admin_headers,
        json={
            "applicant_id": str(uuid4()),
            "loan_type": "Personal Loan",
            "requested_amount": "250000.00",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Applicant not found"


def test_create_application_rejects_zero_amount(client, admin_headers):
    applicant = create_test_applicant(client, admin_headers)

    response = client.post(
        "/api/v1/applications/",
        headers=admin_headers,
        json={
            "applicant_id": applicant["id"],
            "loan_type": "Personal Loan",
            "requested_amount": "0",
        },
    )

    assert response.status_code == 422


def test_get_application_by_id(client, admin_headers):
    applicant = create_test_applicant(client, admin_headers)

    created = client.post(
        "/api/v1/applications/",
        headers=admin_headers,
        json={
            "applicant_id": applicant["id"],
            "loan_type": "Home Loan",
            "requested_amount": "1500000.00",
        },
    )

    application_id = created.json()["id"]

    response = client.get(
        f"/api/v1/applications/{application_id}",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["loan_type"] == "Home Loan"
    assert Decimal(response.json()["requested_amount"]) == Decimal("1500000.00")


def test_update_application(client, db_session, admin_headers):
    applicant = create_test_applicant(client, admin_headers)

    created = client.post(
        "/api/v1/applications/",
        headers=admin_headers,
        json={
            "applicant_id": applicant["id"],
            "loan_type": "Personal Loan",
            "requested_amount": "100000.00",
        },
    )

    application_id = created.json()["id"]

    response = client.put(
        f"/api/v1/applications/{application_id}",
        headers=admin_headers,
        json={
            "loan_type": "Business Loan",
            "requested_amount": "300000.00",
        },
    )

    assert response.status_code == 200
    assert response.json()["loan_type"] == "Business Loan"
    assert Decimal(response.json()["requested_amount"]) == Decimal("300000.00")

    application = db_session.get(Application, application_id)

    assert application.loan_type == "Business Loan"
    assert application.requested_amount == Decimal("300000.00")


def test_get_missing_application_returns_404(client, admin_headers):
    response = client.get(
        f"/api/v1/applications/{uuid4()}",
        headers=admin_headers,
    )

    assert response.status_code == 404
