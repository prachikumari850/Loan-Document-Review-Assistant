import streamlit as st
import os

import requests


API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000",
)

REQUEST_TIMEOUT = 30


class APIError(Exception):
    pass


def request_api(
    method: str,
    endpoint: str,
    timeout: int = REQUEST_TIMEOUT,
    **kwargs,
):
    url = f"{API_BASE_URL}{endpoint}"

    try:
        headers = kwargs.pop("headers", {}).copy()

        access_token = st.session_state.get("access_token")

        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"

        response = requests.request(
            method=method,
            url=url,
            timeout=timeout,
            headers=headers,
            **kwargs,
        )

        response.raise_for_status()

        if not response.content:
            return None

        return response.json()

    except requests.exceptions.ConnectionError:
        raise APIError(
            "Cannot connect to the FastAPI backend. "
            "Make sure the backend server is running."
        )

    except requests.exceptions.Timeout:
        raise APIError(
            f"The backend request timed out after {timeout} seconds."
        )

    except requests.exceptions.HTTPError as error:
        try:
            detail = response.json().get(
                "detail",
                response.text,
            )
        except ValueError:
            detail = response.text

        raise APIError(
            f"API Error ({response.status_code}): {detail}"
        ) from error


def get(endpoint: str, **kwargs):
    return request_api("GET", endpoint, **kwargs)


def post(endpoint: str, **kwargs):
    return request_api("POST", endpoint, **kwargs)


def patch(endpoint: str, **kwargs):
    return request_api("PATCH", endpoint, **kwargs)


def put(endpoint: str, **kwargs):
    return request_api("PUT", endpoint, **kwargs)


def delete(endpoint: str, **kwargs):
    return request_api("DELETE", endpoint, **kwargs)


def check_api_connection():
    return get("/openapi.json")


def upload_document(
    application_id: str,
    document_type: str,
    uploaded_file,
):
    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            uploaded_file.type or "application/octet-stream",
        )
    }

    data = {
        "application_id": application_id,
        "document_type": document_type,
    }

    return post(
        "/api/v1/documents/upload",
        data=data,
        files=files,
    )
