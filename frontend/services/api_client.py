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

def get_friendly_error_message(status_code: int, endpoint: str) -> str:

    # Login-specific error
    if status_code == 401:
        if endpoint.rstrip("/") == "/api/v1/auth/login":
            return "Email or password is incorrect."

        return "Your session has expired. Please log in again."

    error_messages = {
        400: "The request could not be processed. Please check your information.",
        403: "You don't have permission to perform this action.",
        404: "The requested information could not be found.",
        409: "This record already exists or conflicts with existing information.",
        413: "The uploaded file is too large. Please choose a smaller file.",
        415: "This file format is not supported.",
        422: "Please check the information you entered and try again.",
        429: "Too many requests. Please wait a moment and try again.",
        500: "Something went wrong on our server. Please try again later.",
        502: "The server is temporarily unavailable. Please try again.",
        503: "The service is temporarily unavailable. Please try again later.",
        504: "The server took too long to respond. Please try again.",
    }

    if status_code in error_messages:
        return error_messages[status_code]

    if status_code >= 500:
        return "A server error occurred. Please try again later."

    return "We couldn't complete your request. Please try again."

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
            "Unable to connect to the service. Please try again shortly."
        )

    except requests.exceptions.Timeout:
        raise APIError(
            "This is taking longer than expected. Please try again."
        )

    except requests.exceptions.HTTPError as error:
        message = get_friendly_error_message(
            response.status_code,
            endpoint,
        )

        raise APIError(message) from error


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
