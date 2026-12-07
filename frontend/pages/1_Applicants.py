from datetime import date, datetime

import streamlit as st

from frontend.services.api_client import (
    get,
    post,
    put,
    delete,
    APIError,
)


st.set_page_config(
    page_title="Applicants | Loan Review Assistant",
    page_icon="👥",
    layout="wide",
)

from frontend.services.auth import require_auth

require_auth()

st.markdown(
    """
    <style>
    .stApp {
        background: #F6F7FC;
    }

    .main .block-container {
        padding: 2rem 2.2rem 3rem;
        max-width: 1600px;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #172B4D, #253B61);
    }

    [data-testid="stSidebar"] * {
        color: white;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #E8EAF8;
    }

    .page-title {
        color: #172B4D;
        font-size: 30px;
        font-weight: 800;
    }

    .page-subtitle {
        color: #77839A;
        font-size: 14px;
        margin-bottom: 22px;
    }

    .application-name {
        color: #172B4D;
        font-size: 17px;
        font-weight: 750;
    }

    .application-detail {
        color: #77839A;
        font-size: 13px;
        margin-top: 6px;
    }

    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #E8EAF2;
        border-radius: 13px;
        padding: 19px;
        box-shadow: 0 4px 14px rgba(36, 48, 80, 0.05);
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: white;
        border: 1px solid #E8EAF2;
        border-radius: 13px;
        box-shadow: 0 4px 14px rgba(36, 48, 80, 0.04);
    }

    div[data-testid="stButton"] button {
        border-radius: 9px;
        font-weight: 650;
    }

    div[data-testid="stButton"] button[kind="primary"] {
        background: #E85D91;
        color: white;
        border: none;
    }

    div[data-testid="stButton"] button[kind="primary"]:hover {
        background: #D7477D;
        color: white;
    }

    hr {
        border-color: #E5E8F0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def load_applicants():
    result = get("/api/v1/applicants/")

    if not isinstance(result, list):
        raise ValueError("Unexpected applicants response.")

    return result


def format_date(value):
    if not value:
        return "Not provided"

    try:
        return date.fromisoformat(str(value)[:10]).strftime(
            "%d %b %Y"
        )
    except ValueError:
        return str(value)


def create_applicant():
    st.session_state["show_add_form"] = True


def clear_add_form():
    st.session_state["show_add_form"] = False


st.markdown(
    """
    <div class="page-title">Applicants</div>
    <div class="page-subtitle">
        Manage applicant profiles and personal information.
    </div>
    """,
    unsafe_allow_html=True,
)


try:
    applicants = load_applicants()

    total_applicants = len(applicants)

    col1, col2 = st.columns([4, 1])

    with col1:
        st.metric("Total Applicants", total_applicants)

    with col2:
        if st.button(
            "+ Add Applicant",
            use_container_width=True,
        ):
            create_applicant()

    st.divider()

    # ADD APPLICANT

    if st.session_state.get("show_add_form", False):

        with st.container(border=True):
            st.subheader("Add New Applicant")

            with st.form("add_applicant_form"):

                full_name = st.text_input(
                    "Full Name *",
                    max_chars=150,
                    placeholder="Enter applicant's full name",
                )

                phone_number = st.text_input(
                    "Phone Number",
                    max_chars=20,
                    placeholder="Enter phone number",
                )

                date_of_birth = st.date_input(
                    "Date of Birth",
                    value=None,
                    min_value=date(1900, 1, 1),
                    max_value=date.today(),
                    format="DD/MM/YYYY",
                )

                submitted = st.form_submit_button(
                    "Create Applicant",
                    use_container_width=True,
                )

                if submitted:

                    if not full_name.strip():
                        st.error("Full name is required.")

                    elif len(full_name.strip()) < 2:
                        st.error(
                            "Full name must contain at least 2 characters."
                        )

                    else:
                        payload = {
                            "full_name": full_name.strip(),
                            "phone_number": (
                                phone_number.strip() or None
                            ),
                            "date_of_birth": (
                                date_of_birth.isoformat()
                                if date_of_birth
                                else None
                            ),
                        }

                        try:
                            post(
                                "/api/v1/applicants/",
                                json=payload,
                            )

                            st.session_state[
                                "show_add_form"
                            ] = False

                            st.success(
                                "Applicant created successfully."
                            )

                            st.rerun()

                        except APIError as error:
                            st.error(str(error))

            if st.button(
                "Cancel",
                key="cancel_add_applicant",
            ):
                clear_add_form()
                st.rerun()

    # SEARCH

    st.subheader("Applicant Directory")

    search_query = st.text_input(
        "Search applicants",
        placeholder="Search by name, phone number or applicant ID...",
    )

    filtered_applicants = applicants

    if search_query.strip():

        query = search_query.strip().casefold()

        filtered_applicants = [
            applicant
            for applicant in applicants
            if query in str(
                applicant.get("full_name", "")
            ).casefold()
            or query in str(
                applicant.get("phone_number") or ""
            ).casefold()
            or query in str(
                applicant.get("id", "")
            ).casefold()
        ]

    st.caption(
        f"Showing {len(filtered_applicants)} of "
        f"{total_applicants} applicants"
    )

    # APPLICANT LIST

    if not filtered_applicants:

        st.info("No applicants found.")

    else:

        for applicant in filtered_applicants:

            applicant_id = applicant["id"]

            with st.container(border=True):

                col1, col2 = st.columns([4, 1])

                with col1:

                    st.markdown(
                        f"""
                        <div class="applicant-name">
                            {applicant.get("full_name", "Unnamed Applicant")}
                        </div>
                        <div class="applicant-detail">
                            Phone: {applicant.get("phone_number") or "Not provided"}
                        </div>
                        <div class="applicant-detail">
                            Date of Birth: {format_date(applicant.get("date_of_birth"))}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                with col2:

                    st.caption("Applicant ID")

                    st.code(
                        applicant_id[:8] + "...",
                        language=None,
                    )

                with st.expander("View applicant details"):

                    st.write("**Full Name:**", applicant.get("full_name"))
                    st.write(
                        "**Phone Number:**",
                        applicant.get("phone_number") or "Not provided",
                    )
                    st.write(
                        "**Date of Birth:**",
                        format_date(applicant.get("date_of_birth")),
                    )
                    st.write("**Applicant ID:**", applicant_id)

                    created_at = applicant.get("created_at")

                    if created_at:
                        try:
                            created_date = datetime.fromisoformat(
                                created_at.replace("Z", "+00:00")
                            )
                            created_at = created_date.strftime(
                                "%d %b %Y, %I:%M %p"
                            )
                        except ValueError:
                            pass

                    st.write(
                        "**Created At:**",
                        created_at or "Not available",
                    )

                with st.expander("Edit applicant"):

                    with st.form(
                        f"edit_applicant_{applicant_id}"
                    ):

                        updated_name = st.text_input(
                            "Full Name",
                            value=applicant.get("full_name", ""),
                            max_chars=150,
                        )

                        updated_phone = st.text_input(
                            "Phone Number",
                            value=applicant.get("phone_number") or "",
                            max_chars=20,
                        )

                        existing_dob = applicant.get(
                            "date_of_birth"
                        )

                        try:
                            existing_dob = (
                                date.fromisoformat(
                                    existing_dob[:10]
                                )
                                if existing_dob
                                else None
                            )
                        except ValueError:
                            existing_dob = None

                        updated_dob = st.date_input(
                            "Date of Birth",
                            value=existing_dob,
                            min_value=date(1900, 1, 1),
                            max_value=date.today(),
                            format="DD/MM/YYYY",
                        )

                        update_submitted = st.form_submit_button(
                            "Save Changes",
                            use_container_width=True,
                        )

                        if update_submitted:

                            if not updated_name.strip():
                                st.error("Full name is required.")

                            elif len(updated_name.strip()) < 2:
                                st.error(
                                    "Full name must contain at least 2 characters."
                                )

                            else:

                                payload = {
                                    "full_name": updated_name.strip(),
                                    "phone_number": (
                                        updated_phone.strip() or None
                                    ),
                                    "date_of_birth": (
                                        updated_dob.isoformat()
                                        if updated_dob
                                        else None
                                    ),
                                }

                                try:
                                    put(
                                        f"/api/v1/applicants/{applicant_id}",
                                        json=payload,
                                    )

                                    st.success(
                                        "Applicant updated successfully."
                                    )

                                    st.rerun()

                                except APIError as error:
                                    st.error(str(error))

                with st.expander("Delete applicant"):

                    st.warning(
                        "Deleting an applicant may be restricted "
                        "if related applications exist."
                    )

                    confirm_delete = st.checkbox(
                        "I confirm that I want to delete this applicant.",
                        key=f"confirm_delete_{applicant_id}",
                    )

                    if st.button(
                        "Delete Applicant",
                        key=f"delete_{applicant_id}",
                        disabled=not confirm_delete,
                    ):

                        try:
                            delete(
                                f"/api/v1/applicants/{applicant_id}"
                            )

                            st.success(
                                "Applicant deleted successfully."
                            )

                            st.rerun()

                        except APIError as error:
                            st.error(str(error))

except APIError as error:
    st.error(str(error))

except (ValueError, TypeError, AttributeError) as error:
    st.error(f"Unable to load applicants: {error}")
