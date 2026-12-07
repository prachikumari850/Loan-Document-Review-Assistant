from uuid import uuid4

import pytest

from backend.app.core.dependencies import get_current_user
from backend.app.main import app
from backend.app.models.user import User


def create_user(db_session, role="reviewer", email=None, is_active=True):
    user = User(
        email=email or f"{uuid4().hex[:10]}@example.com",
        full_name=f"Test {role.title()}",
        password_hash="test-password-hash",
        role=role,
        is_active=is_active,
    )

    db_session.add(user)
    db_session.flush()

    return user


def authorize_as(user):
    app.dependency_overrides[get_current_user] = lambda: user


def test_admin_can_create_user(client, db_session):
    admin = create_user(db_session, role="admin")
    authorize_as(admin)

    response = client.post(
        "/api/v1/users/",
        json={
            "email": "newreviewer@example.com",
            "full_name": "New Reviewer",
            "password": "TestPassword@123",
            "role": "reviewer",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "newreviewer@example.com"
    assert response.json()["role"] == "reviewer"
    assert "password_hash" not in response.json()


def test_admin_cannot_create_duplicate_email(client, db_session):
    admin = create_user(db_session, role="admin")
    create_user(
        db_session,
        email="existing@example.com",
    )
    authorize_as(admin)

    response = client.post(
        "/api/v1/users/",
        json={
            "email": "existing@example.com",
            "full_name": "Duplicate User",
            "password": "TestPassword@123",
            "role": "reviewer",
        },
    )

    assert response.status_code == 409


def test_admin_can_list_users(client, db_session):
    admin = create_user(db_session, role="admin")
    create_user(db_session, role="reviewer")
    authorize_as(admin)

    response = client.get("/api/v1/users/")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_admin_can_list_active_reviewers(client, db_session):
    admin = create_user(db_session, role="admin")
    create_user(db_session, role="reviewer", email="active@example.com")
    create_user(
        db_session,
        role="reviewer",
        email="inactive@example.com",
        is_active=False,
    )
    authorize_as(admin)

    response = client.get("/api/v1/users/reviewers")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["email"] == "active@example.com"


def test_credit_officer_can_list_reviewers(client, db_session):
    credit_officer = create_user(db_session, role="credit_officer")
    create_user(db_session, role="reviewer")
    authorize_as(credit_officer)

    response = client.get("/api/v1/users/reviewers")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_admin_can_update_user_role(client, db_session):
    admin = create_user(db_session, role="admin")
    reviewer = create_user(db_session, role="reviewer")
    authorize_as(admin)

    response = client.patch(
        f"/api/v1/users/{reviewer.id}/role",
        json={"role": "credit_officer"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "credit_officer"


def test_admin_can_deactivate_user(client, db_session):
    admin = create_user(db_session, role="admin")
    reviewer = create_user(db_session, role="reviewer")
    authorize_as(admin)

    response = client.patch(
        f"/api/v1/users/{reviewer.id}/status",
        json={"is_active": False},
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_admin_can_reactivate_user(client, db_session):
    admin = create_user(db_session, role="admin")
    reviewer = create_user(
        db_session,
        role="reviewer",
        is_active=False,
    )
    authorize_as(admin)

    response = client.patch(
        f"/api/v1/users/{reviewer.id}/status",
        json={"is_active": True},
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is True


@pytest.mark.parametrize(
    "method,url,json_body",
    [
        (
            "post",
            "/api/v1/users/",
            {
                "email": "blocked@example.com",
                "full_name": "Blocked User",
                "password": "TestPassword@123",
                "role": "reviewer",
            },
        ),
        ("get", "/api/v1/users/", None),
    ],
)
def test_reviewer_cannot_create_or_list_users(
    client,
    db_session,
    method,
    url,
    json_body,
):
    reviewer = create_user(db_session, role="reviewer")
    authorize_as(reviewer)

    if method == "post":
        response = client.post(url, json=json_body)
    else:
        response = client.get(url)
    assert response.status_code == 403


@pytest.mark.parametrize(
    "method,url,json_body",
    [
        (
            "patch",
            None,
            {"role": "credit_officer"},
        ),
        (
            "patch",
            None,
            {"is_active": False},
        ),
    ],
)
def test_reviewer_cannot_manage_other_users(
    client,
    db_session,
    method,
    url,
    json_body,
):
    reviewer = create_user(db_session, role="reviewer")
    another_user = create_user(db_session, role="credit_officer")
    authorize_as(reviewer)

    if "role" in json_body:
        url = f"/api/v1/users/{another_user.id}/role"
    else:
        url = f"/api/v1/users/{another_user.id}/status"

    response = getattr(client, method)(url, json=json_body)

    assert response.status_code == 403


def test_reviewer_cannot_list_reviewers(client, db_session):
    reviewer = create_user(db_session, role="reviewer")
    authorize_as(reviewer)

    response = client.get("/api/v1/users/reviewers")

    assert response.status_code == 403


def test_credit_officer_cannot_manage_users(client, db_session):
    credit_officer = create_user(db_session, role="credit_officer")
    another_user = create_user(db_session, role="reviewer")
    authorize_as(credit_officer)

    create_response = client.post(
        "/api/v1/users/",
        json={
            "email": "blocked@example.com",
            "full_name": "Blocked User",
            "password": "TestPassword@123",
            "role": "reviewer",
        },
    )

    list_response = client.get("/api/v1/users/")

    role_response = client.patch(
        f"/api/v1/users/{another_user.id}/role",
        json={"role": "credit_officer"},
    )

    status_response = client.patch(
        f"/api/v1/users/{another_user.id}/status",
        json={"is_active": False},
    )

    assert create_response.status_code == 403
    assert list_response.status_code == 403
    assert role_response.status_code == 403
    assert status_response.status_code == 403


def test_admin_cannot_change_own_role(client, db_session):
    admin = create_user(db_session, role="admin")
    authorize_as(admin)

    response = client.patch(
        f"/api/v1/users/{admin.id}/role",
        json={"role": "reviewer"},
    )

    assert response.status_code == 400


def test_admin_cannot_deactivate_own_account(client, db_session):
    admin = create_user(db_session, role="admin")
    authorize_as(admin)

    response = client.patch(
        f"/api/v1/users/{admin.id}/status",
        json={"is_active": False},
    )

    assert response.status_code == 400


def test_admin_cannot_demote_last_admin(client, db_session):
    admin = create_user(db_session, role="admin")
    another_admin = create_user(db_session, role="admin")
    authorize_as(admin)

    response = client.patch(
        f"/api/v1/users/{another_admin.id}/role",
        json={"role": "reviewer"},
    )

    assert response.status_code == 200

    # The remaining Admin is still protected from demotion.
    response = client.patch(
        f"/api/v1/users/{admin.id}/role",
        json={"role": "reviewer"},
    )

    assert response.status_code == 400


def test_admin_cannot_deactivate_last_active_admin(client, db_session):
    admin = create_user(db_session, role="admin")
    another_admin = create_user(db_session, role="admin")
    authorize_as(admin)

    response = client.patch(
        f"/api/v1/users/{another_admin.id}/status",
        json={"is_active": False},
    )

    assert response.status_code == 200

    response = client.patch(
        f"/api/v1/users/{admin.id}/status",
        json={"is_active": False},
    )

    assert response.status_code == 400
