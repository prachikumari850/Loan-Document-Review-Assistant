import streamlit as st

from frontend.services.api_client import post, APIError


def login(email: str, password: str):
    response = post(
        "/api/v1/auth/login",
        json={
            "email": email.strip().lower(),
            "password": password,
        },
    )

    if not isinstance(response, dict):
        raise APIError("Invalid login response from backend.")

    access_token = response.get("access_token")
    user = response.get("user")

    if not access_token or not isinstance(user, dict):
        raise APIError("Authentication response is incomplete.")

    st.session_state["access_token"] = access_token
    st.session_state["current_user"] = user


def logout():
    # Clear all account-specific AI chat histories.
    for key in list(st.session_state.keys()):
        if key.startswith("rag_chat_history_"):
            st.session_state.pop(key, None)

    # Clear authentication data.
    st.session_state.pop("access_token", None)
    st.session_state.pop("current_user", None)


def is_authenticated() -> bool:
    return bool(
        st.session_state.get("access_token")
        and st.session_state.get("current_user")
    )


def get_current_user():
    return st.session_state.get("current_user")


def require_auth(allowed_roles=None):
    if not is_authenticated():
        st.warning("Please log in to access this page.")
        st.stop()

    user = get_current_user()

    if allowed_roles and user.get("role") not in allowed_roles:
        st.error("You do not have permission to access this page.")
        st.stop()

    return user
