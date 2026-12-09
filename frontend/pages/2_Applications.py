from datetime import datetime
from decimal import Decimal, InvalidOperation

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



def load_applications():
    result = get("/api/v1/applications/")

    if not isinstance(result, list):
        raise ValueError("Unexpected applications response.")

    return result


def load_applicants():
    result = get("/api/v1/applicants/")

    if not isinstance(result, list):
        raise ValueError("Unexpected applicants response.")

    return result


def format_amount(value):
    try:
        amount = Decimal(str(value))
        return f"₹{amount:,.2f}"
    except (InvalidOperation, ValueError, TypeError):
        return str(value)


def format_datetime(value):
    if not value:
        return "Not available"

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
        return parsed.strftime("%d %b %Y, %I:%M %p")
    except (ValueError, AttributeError):
        return str(value)


def validate_amount(value):
    try:
        amount = Decimal(value.strip())

        if not amount.is_finite() or amount <= 0:
            return None

        return amount

    except (InvalidOperation, ValueError, AttributeError):
        return None


def get_applicant_name(applicant_id, applicant_lookup):
    applicant = applicant_lookup.get(applicant_id)

    if applicant:
        return applicant.get("full_name", "Unknown Applicant")

    return "Applicant not found"


def applicant_label(applicant_id, applicant_lookup):
    applicant = applicant_lookup[applicant_id]

    name = applicant.get("full_name", "Unknown Applicant")
    phone = applicant.get("phone_number") or "No phone"

    return f"{name} | {phone} | {applicant_id[:8]}"


def status_color(status):
    colors = {
        "draft": "#A5D8FA",
        "submitted": "#C4B5FD",
        "under_review": "#F7A8C4",
        "approved": "#A7E8C2",
        "rejected": "#FCA5A5",
        "pending": "#FCD69B",
    }

    return colors.get(
        str(status).lower(),
        "#D8DCE8",
    )


st.markdown(
    """
    <div class="page-title">Applications</div>
    <div class="page-subtitle">
        Create and manage loan applications linked to applicants.
    </div>
    """,
    unsafe_allow_html=True,
)


try:
    applications = load_applications()
    applicants = load_applicants()

    applicant_lookup = {
        applicant["id"]: applicant
        for applicant in applicants
    }

    total_applications = len(applications)

    total_requested = sum(
        (
            Decimal(str(application.get("requested_amount", 0)))
            for application in applications
        ),
        Decimal("0"),
    )

    status_counts = {}

    for application in applications:
        status = application.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1

    # HEADER METRICS

    metric_col1, metric_col2, metric_col3 = st.columns(3)

    with metric_col1:
        st.metric(
            "Total Applications",
            total_applications,
        )

    with metric_col2:
        st.metric(
            "Total Requested Amount",
            format_amount(total_requested),
        )

    with metric_col3:
        st.metric(
            "Available Applicants",
            len(applicants),
        )

    st.divider()

    # CREATE APPLICATION

    header_col1, header_col2 = st.columns([4, 1])

    with header_col1:
        st.subheader("Application Directory")

    with header_col2:
        if st.button(
            "+ New Application",
            use_container_width=True,
        ):
            st.session_state["show_application_form"] = True

    if st.session_state.get("show_application_form", False):

        with st.container(border=True):
            st.subheader("Create New Application")

            if not applicants:

                st.warning(
                    "No applicants available. Create an applicant first."
                )

            else:

                with st.form("create_application_form"):

                    selected_applicant_id = st.selectbox(
                        "Select Applicant *",
                        options=list(applicant_lookup.keys()),
                        format_func=lambda applicant_id: applicant_label(
                            applicant_id,
                            applicant_lookup,
                        ),
                    )

                    loan_type = st.text_input(
                        "Loan Type *",
                        max_chars=50,
                        placeholder="Example: Personal Loan, Home Loan",
                    )

                    requested_amount = st.text_input(
                        "Requested Amount (₹) *",
                        placeholder="Example: 500000",
                    )

                    submitted = st.form_submit_button(
                        "Create Application",
                        use_container_width=True,
                    )

                    if submitted:

                        amount = validate_amount(requested_amount)

                        if not loan_type.strip():
                            st.error("Loan type is required.")

                        elif len(loan_type.strip()) < 2:
                            st.error(
                                "Loan type must contain at least 2 characters."
                            )

                        elif amount is None:
                            st.error(
                                "Enter a valid amount greater than zero."
                            )

                        else:

                            payload = {
                                "applicant_id": selected_applicant_id,
                                "loan_type": loan_type.strip(),
                                "requested_amount": str(amount),
                            }

                            try:
                                post(
                                    "/api/v1/applications/",
                                    json=payload,
                                )

                                st.session_state[
                                    "show_application_form"
                                ] = False

                                st.success(
                                    "Application created successfully."
                                )

                                st.rerun()

                            except APIError as error:
                                st.error(str(error))

            if st.button(
                "Cancel",
                key="cancel_application_form",
            ):
                st.session_state[
                    "show_application_form"
                ] = False

                st.rerun()

    # SEARCH AND FILTER

    st.divider()

    search_col, filter_col = st.columns([3, 1])

    with search_col:
        search_query = st.text_input(
            "Search applications",
            placeholder="Search by applicant name, loan type or application ID...",
        )

    available_statuses = sorted({
        str(application.get("status", "unknown"))
        for application in applications
    })

    with filter_col:
        selected_status = st.selectbox(
            "Filter by status",
            options=["All"] + available_statuses,
        )

    filtered_applications = []

    for application in applications:

        applicant_name = get_applicant_name(
            application.get("applicant_id"),
            applicant_lookup,
        )

        searchable_text = " ".join([
            applicant_name,
            application.get("loan_type", ""),
            application.get("id", ""),
            application.get("status", ""),
        ]).casefold()

        matches_search = (
            not search_query.strip()
            or search_query.strip().casefold() in searchable_text
        )

        matches_status = (
            selected_status == "All"
            or application.get("status") == selected_status
        )

        if matches_search and matches_status:
            filtered_applications.append(application)

    st.caption(
        f"Showing {len(filtered_applications)} of "
        f"{total_applications} applications"
    )

    # APPLICATION LIST

    if not filtered_applications:

        st.info("No applications found.")

    else:

        for application in filtered_applications:

            application_id = application["id"]
            applicant_id = application["applicant_id"]

            applicant_name = get_applicant_name(
                applicant_id,
                applicant_lookup,
            )

            status = application.get("status", "unknown")

            with st.container(border=True):

                info_col, amount_col = st.columns([3, 1])

                with info_col:

                    st.markdown(
                        f"""
                        <div class="application-name">
                            {applicant_name}
                        </div>
                        <div class="application-detail">
                            {application.get("loan_type", "Unknown Loan")}
                        </div>
                        <div class="application-detail">
                            Application ID: {application_id[:8]}...
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                with amount_col:

                    st.markdown("**Requested Amount**")
                    st.markdown(
                        f"### {format_amount(application.get('requested_amount'))}"
                    )

                    st.markdown(
                        f"""
                        <div style="
                            background: {status_color(status)};
                            color: #172B4D;
                            padding: 6px 12px;
                            border-radius: 8px;
                            display: inline-block;
                            font-size: 12px;
                            font-weight: 700;
                        ">
                            {status.replace("_", " ").title()}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                # DETAILS

                with st.expander("View application details"):

                    st.write("**Application ID:**", application_id)

                    st.write("**Applicant:**", applicant_name)

                    st.write("**Applicant ID:**", applicant_id)

                    st.write(
                        "**Loan Type:**",
                        application.get("loan_type"),
                    )

                    st.write(
                        "**Requested Amount:**",
                        format_amount(
                            application.get("requested_amount")
                        ),
                    )

                    st.write("**Status:**", status.title())

                    st.write(
                        "**Created At:**",
                        format_datetime(
                            application.get("created_at")
                        ),
                    )

                # EDIT

                with st.expander("Edit application"):

                    with st.form(
                        f"edit_application_{application_id}"
                    ):

                        updated_loan_type = st.text_input(
                            "Loan Type",
                            value=application.get("loan_type", ""),
                            max_chars=50,
                        )

                        updated_amount = st.text_input(
                            "Requested Amount (₹)",
                            value=str(
                                application.get("requested_amount", "")
                            ),
                        )

                        st.caption(
                            f"Current status: {status.title()} "
                            "(status is managed by the backend workflow)"
                        )

                        update_submitted = st.form_submit_button(
                            "Save Changes",
                            use_container_width=True,
                        )

                        if update_submitted:

                            amount = validate_amount(updated_amount)

                            if not updated_loan_type.strip():
                                st.error("Loan type is required.")

                            elif len(updated_loan_type.strip()) < 2:
                                st.error(
                                    "Loan type must contain at least 2 characters."
                                )

                            elif amount is None:
                                st.error(
                                    "Enter a valid amount greater than zero."
                                )

                            else:

                                payload = {
                                    "loan_type": updated_loan_type.strip(),
                                    "requested_amount": str(amount),
                                }

                                try:
                                    put(
                                        f"/api/v1/applications/{application_id}",
                                        json=payload,
                                    )

                                    st.success(
                                        "Application updated successfully."
                                    )

                                    st.rerun()

                                except APIError as error:
                                    st.error(str(error))

                # DELETE

                with st.expander("Delete application"):

                    st.warning(
                        "Deleting an application may affect associated "
                        "documents, verification results, or review records."
                    )

                    confirm_delete = st.checkbox(
                        "I confirm that I want to delete this application.",
                        key=f"confirm_delete_application_{application_id}",
                    )

                    if st.button(
                        "Delete Application",
                        key=f"delete_application_{application_id}",
                        disabled=not confirm_delete,
                    ):

                        try:
                            delete(
                                f"/api/v1/applications/{application_id}"
                            )

                            st.success(
                                "Application deleted successfully."
                            )

                            st.rerun()

                        except APIError as error:
                            st.error(str(error))

except APIError as error:
    st.error(str(error))

except (ValueError, TypeError, AttributeError):
    st.error(
        "We couldn't load the applications. "
        "Please refresh the page and try again."
    )