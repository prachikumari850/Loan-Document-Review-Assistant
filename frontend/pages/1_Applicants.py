from datetime import date, datetime

import streamlit as st

from frontend.services.api_client import (
    get,
    post,
    put,
    delete,
    APIError,
)

from frontend.services.auth import require_auth

require_auth(["admin", "credit_officer"])


st.markdown(
    """
    <style>
    .stApp {
        background: #F5F7FC;
    }

    .main .block-container {
        max-width: 1600px;
        padding: 2rem 2.2rem 3rem;
    }

    .page-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 25px;
    }

    .page-title {
        color: #172B4D;
        font-size: 32px;
        font-weight: 800;
        letter-spacing: -0.7px;
    }

    .page-subtitle {
        color: #78849A;
        font-size: 14px;
        margin-top: 6px;
    }

    .section-title {
        color: #172B4D;
        font-size: 20px;
        font-weight: 750;
        margin: 12px 0;
    }

    .applicant-card {
        background: white;
        border: 1px solid #E5E9F3;
        border-radius: 15px;
        padding: 17px 20px;
        box-shadow: 0 4px 14px rgba(36,48,80,0.045);
        margin-bottom: 12px;
    }

    .applicant-name {
        color: #172B4D;
        font-size: 17px;
        font-weight: 750;
    }

    .applicant-detail {
        color: #78849A;
        font-size: 13px;
        margin-top: 6px;
    }

    .applicant-avatar {
        background: #EEE9FF;
        color: #7047EB;
        border-radius: 12px;
        width: 44px;
        height: 44px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 17px;
        font-weight: 800;
    }

    .metric-panel {
        background: white;
        border: 1px solid #E5E9F3;
        border-radius: 15px;
        padding: 18px 20px;
        box-shadow: 0 4px 14px rgba(36,48,80,0.045);
    }

    .metric-label {
        color: #78849A;
        font-size: 13px;
        font-weight: 600;
    }

    .metric-value {
        color: #172B4D;
        font-size: 30px;
        font-weight: 800;
        margin-top: 5px;
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: white;
        border: 1px solid #E5E9F3;
        border-radius: 15px;
        box-shadow: 0 4px 14px rgba(36,48,80,0.04);
    }

    div[data-testid="stButton"] button {
        border-radius: 9px;
        font-weight: 650;
        min-height: 40px;
    }

    div[data-testid="stButton"] button[kind="primary"],
    div[data-testid="stFormSubmitButton"] button {
        background: #7047EB;
        color: white;
        border: 1px solid #7047EB;
    }

    div[data-testid="stButton"] button[kind="primary"]:hover,
    div[data-testid="stFormSubmitButton"] button:hover {
        background: #5934CE;
        color: white;
        border-color: #5934CE;
    }

    div[data-testid="stTextInput"] input {
        border-radius: 9px;
        min-height: 42px;
    }

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }

    
    /* Applicant card and container improvements */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: #FFFFFF;
        border: 1px solid #E4E9F3;
        border-radius: 16px;
        box-shadow: 0 3px 12px rgba(23, 43, 77, 0.045);
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }

    div[data-testid="stVerticalBlockBorderWrapper"]:hover {
        border-color: #CFC2FF;
        box-shadow: 0 6px 18px rgba(112, 71, 235, 0.08);
    }

    /* Applicant initials */
    .applicant-avatar {
        background: linear-gradient(135deg, #EEE9FF, #E2DAFF);
        color: #7047EB;
        border: 1px solid #DED4FF;
        border-radius: 13px;
        width: 46px;
        height: 46px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 17px;
        font-weight: 800;
    }

    /* Applicant name and details */
    .applicant-name {
        color: #172B4D;
        font-size: 18px;
        font-weight: 750;
        letter-spacing: -0.2px;
    }

    .applicant-detail {
        color: #78849A;
        font-size: 13px;
        margin-top: 7px;
        line-height: 1.6;
    }

    /* Expander styling */
    div[data-testid="stExpander"] {
        border: 1px solid #E6EAF2;
        border-radius: 10px;
        background: #FFFFFF;
        margin-top: 7px;
        overflow: hidden;
    }

    div[data-testid="stExpander"] summary {
        color: #344563;
        font-weight: 650;
        font-size: 13px;
        padding: 10px 14px;
    }

    div[data-testid="stExpander"] summary:hover {
        color: #7047EB;
        background: #F8F6FF;
    }

    div[data-testid="stExpander"] details[open] {
        border-color: #D8CCFF;
    }

    div[data-testid="stExpander"] div[data-testid="stExpanderDetails"] {
        padding: 12px 15px;
        border-top: 1px solid #EEF0F6;
    }

    /* Applicant ID */
    div[data-testid="stCode"] {
        border-radius: 8px;
    }

    /* Buttons */
    div[data-testid="stButton"] button {
        border-radius: 9px;
        font-weight: 650;
        min-height: 40px;
        transition: all 0.2s ease;
    }

    div[data-testid="stButton"] button:not(:disabled):hover {
        border-color: #7047EB;
        color: #7047EB;
    }

    /* Delete confirmation */
    div[data-testid="stCheckbox"] label {
        color: #46546B;
        font-size: 13px;
    }

    /* Horizontal divider */
    hr {
        border-color: #E5E9F3;
        margin: 22px 0;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ==========================================
# DATA HELPERS
# ==========================================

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


def format_created_date(value):
    if not value:
        return "Not available"

    try:
        created_date = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
        return created_date.strftime("%d %b %Y, %I:%M %p")
    except (ValueError, TypeError, AttributeError):
        return str(value)


def get_initials(name):
    parts = str(name or "Applicant").strip().split()

    return "".join(
        part[0].upper() for part in parts[:2]
    )


# ==========================================
# PAGE HEADER
# ==========================================

header_col1, header_col2 = st.columns([5, 1.4])

with header_col1:
    st.markdown(
        """
        <div class="page-title">Applicant Directory</div>
        <div class="page-subtitle">
            Manage applicant profiles, contact information
            and personal details.
        </div>
        """,
        unsafe_allow_html=True,
    )

with header_col2:
    st.write("")
    if st.button(
        "+ Add Applicant",
        type="primary",
        use_container_width=True,
    ):
        st.session_state["show_add_form"] = True


# ==========================================
# LOAD DATA
# ==========================================

try:
    applicants = load_applicants()

    total_applicants = len(applicants)

    applicants_with_phone = sum(
        1 for applicant in applicants
        if applicant.get("phone_number")
    )

    today = date.today()

    recent_applicants = 0

    for applicant in applicants:
        created_at = applicant.get("created_at")

        if created_at:
            try:
                created_date = datetime.fromisoformat(
                    created_at.replace("Z", "+00:00")
                ).date()

                if (today - created_date).days <= 30:
                    recent_applicants += 1

            except (ValueError, TypeError, AttributeError):
                pass

    # ======================================
    # SUMMARY METRICS
    # ======================================

    metric1, metric2, metric3 = st.columns(3)

    with metric1:
        st.markdown(
            f"""
            <div class="metric-panel">
                <div class="metric-label">TOTAL APPLICANTS</div>
                <div class="metric-value">{total_applicants}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with metric2:
        st.markdown(
            f"""
            <div class="metric-panel">
                <div class="metric-label">ADDED IN LAST 30 DAYS</div>
                <div class="metric-value">{recent_applicants}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with metric3:
        st.markdown(
            f"""
            <div class="metric-panel">
                <div class="metric-label">APPLICANTS WITH PHONE</div>
                <div class="metric-value">{applicants_with_phone}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")

    # ======================================
    # ADD APPLICANT FORM
    # ======================================

    if st.session_state.get("show_add_form", False):

        with st.container(border=True):

            st.markdown(
                '<div class="section-title">Create New Applicant</div>',
                unsafe_allow_html=True,
            )

            st.caption(
                "Enter the applicant's personal and contact information."
            )

            with st.form("add_applicant_form"):

                form_col1, form_col2 = st.columns(2)

                with form_col1:
                    full_name = st.text_input(
                        "Full Name *",
                        max_chars=150,
                        placeholder="Enter full name",
                    )

                    phone_number = st.text_input(
                        "Phone Number",
                        max_chars=20,
                        placeholder="Enter phone number",
                    )

                with form_col2:
                    date_of_birth = st.date_input(
                        "Date of Birth",
                        value=None,
                        min_value=date(1900, 1, 1),
                        max_value=date.today(),
                        format="DD/MM/YYYY",
                    )

                submit_col, cancel_col = st.columns(2)

                with submit_col:
                    submitted = st.form_submit_button(
                        "Create Applicant",
                        type="primary",
                        use_container_width=True,
                    )

                with cancel_col:
                    cancelled = st.form_submit_button(
                        "Cancel",
                        use_container_width=True,
                    )

                if cancelled:
                    st.session_state["show_add_form"] = False
                    st.rerun()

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
                            "phone_number": phone_number.strip() or None,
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

                            st.session_state["show_add_form"] = False

                            st.success(
                                "Applicant created successfully."
                            )

                            st.rerun()

                        except APIError as error:
                            st.error(str(error))

    # ======================================
    # SEARCH AND DIRECTORY
    # ======================================

    st.markdown(
        '<div class="section-title">Applicant Directory</div>',
        unsafe_allow_html=True,
    )

    search_col, count_col = st.columns([4, 1])

    with search_col:
        search_query = st.text_input(
            "Search applicants",
            placeholder="Search by name, phone number or applicant ID...",
            label_visibility="collapsed",
        )

    query = search_query.strip().casefold()

    filtered_applicants = [
        applicant
        for applicant in applicants
        if (
            query in str(
                applicant.get("full_name", "")
            ).casefold()
            or query in str(
                applicant.get("phone_number") or ""
            ).casefold()
            or query in str(
                applicant.get("id", "")
            ).casefold()
        )
    ]

    with count_col:
        st.caption(
            f"{len(filtered_applicants)} / {total_applicants} records"
        )

    st.write("")

    # ======================================
    # APPLICANT RECORDS
    # ======================================

    if not filtered_applicants:

        st.info(
            "No applicants found. Try another search or add a new applicant."
        )

    else:

        for applicant in filtered_applicants:

            applicant_id = str(applicant["id"])

            full_name = applicant.get(
                "full_name",
                "Unnamed Applicant",
            )

            phone = applicant.get("phone_number") or "Not provided"

            dob = format_date(
                applicant.get("date_of_birth")
            )

            initials = get_initials(full_name)

            with st.container(border=True):

                col_avatar, col_info, col_id = st.columns(
                    [0.7, 4, 1.5]
                )

                with col_avatar:
                    st.markdown(
                        f"""
                        <div class="applicant-avatar">
                            {initials}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                with col_info:
                    st.markdown(
                        f"""
                        <div class="applicant-name">
                            {full_name}
                        </div>
                        <div class="applicant-detail">
                            Phone: {phone}
                            &nbsp; | &nbsp;
                            Date of Birth: {dob}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                with col_id:
                    st.caption("APPLICANT ID")
                    st.code(
                        applicant_id[:8] + "...",
                        language=None,
                    )

                with st.expander("View applicant details"):

                    detail_col1, detail_col2 = st.columns(2)

                    with detail_col1:
                        st.write("**Full Name**")
                        st.write(full_name)

                        st.write("**Phone Number**")
                        st.write(phone)

                    with detail_col2:
                        st.write("**Date of Birth**")
                        st.write(dob)

                        st.write("**Created At**")
                        st.write(
                            format_created_date(
                                applicant.get("created_at")
                            )
                        )

                    st.write("**Applicant ID**")
                    st.code(applicant_id)

                # ==================================
                # EDIT APPLICANT
                # ==================================

                with st.expander("Edit applicant"):

                    with st.form(
                        f"edit_applicant_{applicant_id}"
                    ):

                        updated_name = st.text_input(
                            "Full Name",
                            value=full_name,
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
                        except (ValueError, TypeError):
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
                            type="primary",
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

                # ==================================
                # DELETE APPLICANT
                # ==================================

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

except (ValueError, TypeError, AttributeError):
    st.error(
        "We couldn't load the applicants. "
        "Please refresh the page and try again."
    )
