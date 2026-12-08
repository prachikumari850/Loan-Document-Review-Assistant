import streamlit as st

from frontend.services.api_client import get, post, patch, APIError
from frontend.services.auth import require_auth


# Only Admin can access this page.
current_user = require_auth(["admin"])


st.title("User Management")
st.caption("Create and manage accounts for the Loan Review Assistant.")

st.divider()

st.subheader("Create New User")

with st.container(border=True):
    with st.form("create_user_form", clear_on_submit=True):

        col1, col2 = st.columns(2)

        with col1:
            full_name = st.text_input(
                "Full Name",
                placeholder="Enter full name",
            )

            email = st.text_input(
                "Email Address",
                placeholder="Enter email address",
            )

        with col2:
            password = st.text_input(
                "Temporary Password",
                type="password",
                placeholder="Minimum 8 characters",
            )

            role = st.selectbox(
                "Assign Role",
                options=[
                    "reviewer",
                    "credit_officer",
                    "admin",
                ],
                format_func=lambda value: value.replace(
                    "_", " "
                ).title(),
            )

        create_submitted = st.form_submit_button(
            "Create Account",
            use_container_width=True,
        )

    if create_submitted:

        if not full_name.strip() or not email.strip() or not password:
            st.warning("Please complete all fields.")

        elif len(password) < 8:
            st.warning("Password must contain at least 8 characters.")

        else:
            payload = {
                "full_name": full_name.strip(),
                "email": email.strip().lower(),
                "password": password,
                "role": role,
            }

            try:
                post(
                    "/api/v1/users/",
                    json=payload,
                )

                st.success(
                    f"Account created successfully for {full_name.strip()}."
                )

                st.rerun()

            except APIError as error:
                st.error(str(error))


st.divider()


# --------------------------------------------------
# USER LIST
# --------------------------------------------------

st.subheader("Registered Users")

col1, col2 = st.columns([3, 1])

with col1:
    st.caption("View accounts and manage their roles and access.")

with col2:
    if st.button("Refresh Users", use_container_width=True):
        st.rerun()


try:
    users = get("/api/v1/users/")

    if not isinstance(users, list):
        st.error("Unexpected response received from the server.")
        st.stop()

    if not users:
        st.info("No users found.")

    else:

        # Summary metrics
        total_users = len(users)

        active_users = sum(
            1 for user in users if user.get("is_active")
        )

        inactive_users = total_users - active_users

        metric1, metric2, metric3 = st.columns(3)

        metric1.metric("Total Users", total_users)
        metric2.metric("Active Users", active_users)
        metric3.metric("Inactive Users", inactive_users)

        st.divider()

        # Search
        search_query = st.text_input(
            "Search Users",
            placeholder="Search by name or email...",
        ).strip().lower()

        filtered_users = [
            user for user in users
            if search_query in user.get("full_name", "").lower()
            or search_query in user.get("email", "").lower()
        ]

        if not filtered_users:
            st.info("No users match your search.")

        for user in filtered_users:

            user_id = user.get("id")
            user_name = user.get("full_name", "Unknown")
            user_email = user.get("email", "")
            user_role = user.get("role", "reviewer")
            is_active = user.get("is_active", False)

            with st.container(border=True):

                info_col, role_col, status_col = st.columns(
                    [2.5, 1.5, 1]
                )

                with info_col:
                    st.markdown(f"**{user_name}**")
                    st.caption(user_email)

                    if user_id == current_user.get("id"):
                        st.caption("Your account")

                with role_col:
                    st.markdown("**Role**")
                    st.write(
                        user_role.replace("_", " ").title()
                    )

                with status_col:
                    st.markdown("**Status**")

                    if is_active:
                        st.success("Active")
                    else:
                        st.error("Inactive")

                # Account management controls
                is_current_user = (
                    str(user_id) == str(current_user.get("id"))
                )

                if not is_current_user:

                    action_col1, action_col2 = st.columns(2)

                    with action_col1:

                        with st.popover("Change Role"):

                            new_role = st.selectbox(
                                "Select New Role",
                                options=[
                                    "reviewer",
                                    "credit_officer",
                                    "admin",
                                ],
                                index=[
                                    "reviewer",
                                    "credit_officer",
                                    "admin",
                                ].index(user_role),
                                format_func=lambda value: value.replace(
                                    "_", " "
                                ).title(),
                                key=f"role_{user_id}",
                            )

                            if st.button(
                                "Save Role",
                                key=f"save_role_{user_id}",
                                use_container_width=True,
                            ):

                                if new_role == user_role:
                                    st.info("No role changes detected.")

                                else:
                                    try:
                                        patch(
                                            f"/api/v1/users/{user_id}/role",
                                            json={"role": new_role},
                                        )

                                        st.success("User role updated.")
                                        st.rerun()

                                    except APIError as error:
                                        st.error(str(error))

                    with action_col2:

                        action_label = (
                            "Deactivate Account"
                            if is_active
                            else "Activate Account"
                        )

                        if st.button(
                            action_label,
                            key=f"status_{user_id}",
                            use_container_width=True,
                            type="secondary",
                        ):

                            try:
                                patch(
                                    f"/api/v1/users/{user_id}/status",
                                    json={"is_active": not is_active},
                                )

                                st.success(
                                    "Account status updated successfully."
                                )

                                st.rerun()

                            except APIError as error:
                                st.error(str(error))

                else:
                    st.caption(
                        "Your own role and account status cannot be changed here."
                    )

except APIError as error:
    st.error(f"Unable to load users: {error}")
