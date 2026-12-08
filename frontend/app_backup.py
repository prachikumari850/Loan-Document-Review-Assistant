from collections import Counter

import streamlit as st

from frontend.services.api_client import get, APIError
from frontend.services.auth import (
    login,
    logout,
    is_authenticated,
    get_current_user,
)

st.set_page_config(
    page_title="Loan Review Assistant",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)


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
        background: linear-gradient(180deg, #172B4D 0%, #253B61 100%);
        border-right: 1px solid #344C70;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #E8EAF8;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] {
        gap: 8px;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
        background: #E85D91;
        border-radius: 9px;
        padding: 8px;
    }

    .sidebar-brand {
        font-size: 23px;
        font-weight: 800;
        color: #FFFFFF;
        padding: 12px 0 4px;
    }

    .sidebar-caption {
        color: #C4D0E5;
        font-size: 12px;
        margin-bottom: 25px;
    }

    .dashboard-header {
        padding: 8px 0 22px;
    }

    .dashboard-title {
        color: #172B4D;
        font-size: 32px;
        font-weight: 800;
        letter-spacing: -0.7px;
    }

    .dashboard-subtitle {
        color: #77839A;
        font-size: 14px;
        margin-top: 5px;
    }

    .section-heading {
        color: #263957;
        font-size: 19px;
        font-weight: 750;
        margin: 12px 0 15px;
    }

    .metric-card {
        min-height: 120px;
        padding: 19px 20px;
        border-radius: 15px;
        background: #FFFFFF;
        border: 1px solid #E8EAF2;
        border-left: 5px solid var(--accent);
        box-shadow: 0 5px 16px rgba(36, 48, 80, 0.06);
        margin-bottom: 12px;
    }

    .metric-icon {
        font-size: 23px;
        margin-bottom: 9px;
    }

    .metric-label {
        color: #758198;
        font-size: 13px;
        font-weight: 650;
    }

    .metric-value {
        color: #172B4D;
        font-size: 31px;
        font-weight: 800;
        margin-top: 3px;
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: #FFFFFF;
        border: 1px solid #E7EAF2;
        border-radius: 15px;
        box-shadow: 0 4px 14px rgba(36, 48, 80, 0.045);
    }

    div[data-testid="stButton"] button {
        background: #E85D91;
        color: white;
        border: none;
        border-radius: 9px;
        font-weight: 650;
        padding: 8px 17px;
    }

    div[data-testid="stButton"] button:hover {
        background: #D7477D;
        color: white;
        border: none;
    }

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }

    .review-title {
        color: #263957;
        font-size: 16px;
        font-weight: 750;
    }

    .review-detail {
        color: #78849A;
        font-size: 13px;
        margin-top: 7px;
    }

    hr {
        border-color: #E5E8F0;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


def show_login():
    st.markdown(
        """
        <div style="text-align:center; padding:50px 0 20px;">
            <h1 style="color:#172B4D;">Loan Review Assistant</h1>
            <p style="color:#77839A;">
                Document Intelligence Platform
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, login_col, _ = st.columns([1, 1.2, 1])

    with login_col:
        with st.container(border=True):
            st.markdown("### Sign in")
            st.caption("Enter your account credentials to continue.")

            with st.form("login_form"):
                email = st.text_input(
                    "Email address",
                    placeholder="Enter your email",
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                )

                submitted = st.form_submit_button(
                    "Sign in",
                    use_container_width=True,
                )

            if submitted:
                if not email.strip() or not password:
                    st.warning("Enter both email and password.")
                else:
                    try:
                        login(email, password)
                        st.rerun()

                    except APIError as error:
                        st.error(str(error))


if not is_authenticated():
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] {
            display: none;
        }

        [data-testid="collapsedControl"] {
            display: none;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    show_login()
    st.stop()


def load_dashboard_data():
    applicants = get("/api/v1/applicants/")
    applications = get("/api/v1/applications/")
    documents = get("/api/v1/documents/")
    pending_reviews = get("/api/v1/reviews/pending")

    if not isinstance(applicants, list):
        raise ValueError("Unexpected applicants response.")

    if not isinstance(applications, list):
        raise ValueError("Unexpected applications response.")

    if not isinstance(documents, list):
        raise ValueError("Unexpected documents response.")

    if not isinstance(pending_reviews, dict):
        raise ValueError("Unexpected pending reviews response.")

    return {
        "applicants": applicants,
        "applications": applications,
        "documents": documents,
        "pending_reviews": pending_reviews,
    }


def show_status_chart(title, records):
    st.markdown(
        f'<div class="section-heading">{title}</div>',
        unsafe_allow_html=True,
    )

    if not records:
        st.info("No records available.")
        return

    statuses = Counter(
        record.get("status") or "Unknown"
        for record in records
    )

    chart_data = {
        "Status": list(statuses.keys()),
        "Count": list(statuses.values()),
    }

    st.bar_chart(
        chart_data,
        x="Status",
        y="Count",
        horizontal=True,
    )


with st.sidebar:
    st.markdown(
        '<div class="sidebar-brand">Loan Review</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sidebar-caption">'
        'Document Intelligence Platform'
        '</div>',
        unsafe_allow_html=True,
    )

    st.divider()

    st.markdown("### Navigation")
    st.radio(
        "Main navigation",
        ["Dashboard"],
        index=0,
        label_visibility="collapsed",
    )

    st.divider()

    current_user = get_current_user()

    st.caption("SIGNED IN AS")
    st.markdown(f"**{current_user.get('full_name', 'User')}**")
    st.caption(current_user.get("role", "").replace("_", " ").title())

    if st.button("Logout", use_container_width=True):
        logout()
        st.rerun()

    st.divider()

    st.caption("WORKSPACE")
    st.markdown("Loan Document Review Assistant")

    st.divider()

    st.caption("Backend")
    st.markdown("FastAPI · Connected")


st.markdown(
    """
    <div class="dashboard-header">
        <div class="dashboard-title">Dashboard Overview</div>
        <div class="dashboard-subtitle">
            Monitor applications, documents, verification,
            and credit officer reviews.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


header_col1, header_col2 = st.columns([5, 1])

with header_col2:
    refresh = st.button(
        "↻ Refresh",
        use_container_width=True,
    )

if refresh:
    st.rerun()


try:
    data = load_dashboard_data()

    applicants = data["applicants"]
    applications = data["applications"]
    documents = data["documents"]
    pending_reviews = data["pending_reviews"]

    total_pending_reviews = pending_reviews.get(
        "total_pending",
        0,
    )

    if not isinstance(total_pending_reviews, int):
        total_pending_reviews = 0

    st.markdown(
        '<div class="section-heading">Key Metrics</div>',
        unsafe_allow_html=True,
    )

    
    metrics = [
        ("Total Applicants", len(applicants), "👥", "#A5D8FA"),
        ("Total Applications", len(applications), "📋", "#C4B5FD"),
        ("Total Documents", len(documents), "📁", "#A7E8C2"),
        ("Pending Reviews", total_pending_reviews, "🔔", "#F7A8C4"),
    ]

    for start in range(0, len(metrics), 2):
        metric_columns = st.columns(2)

        for column, (label, value, icon, accent) in zip(
            metric_columns,
            metrics[start:start + 2],
        ):
            with column:
                st.markdown(
                    f"""
                    <div class="metric-card"
                         style="--accent: {accent};">
                        <div class="metric-icon">{icon}</div>
                        <div class="metric-label">{label}</div>
                        <div class="metric-value">{value}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


    st.divider()

    with st.container(border=True):
        show_status_chart(
            "Application Status",
            applications,
        )

    with st.container(border=True):
        show_status_chart(
            "Document Processing Status",
            documents,
        )

    st.divider()

    st.markdown(
        '<div class="section-heading">'
        'Pending Credit Officer Reviews'
        '</div>',
        unsafe_allow_html=True,
    )

    reviews = pending_reviews.get("reviews", [])

    if reviews:
        for review in reviews:
            with st.container(border=True):
                review_col1, review_col2 = st.columns([4, 1])

                with review_col1:
                    st.markdown(
                        f'<div class="review-title">'
                        f'{review.get("assigned_reviewer") or "Unassigned"}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                    st.markdown(
                        f'<div class="review-detail">'
                        f'Application: {review.get("application_id", "N/A")}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                    st.markdown(
                        f'<div class="review-detail">'
                        f'Review status: '
                        f'{review.get("review_status", "N/A")}'
                        f' &nbsp; | &nbsp; Verification: '
                        f'{review.get("overall_status", "N/A")}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                with review_col2:
                    st.write("")
                    review_status = str(
                        review.get("review_status", "pending")
                    ).lower()

                    if review_status == "pending":
                        st.warning("Pending")
                    elif review_status == "approved":
                        st.success("Approved")
                    elif review_status == "rejected":
                        st.error("Rejected")
                    else:
                        st.info(review_status.title())
    else:
        st.success("There are no pending reviews.")

    st.divider()

    st.caption(
        "Loan Document Review Assistant · Live data from FastAPI"
    )

except APIError as error:
    st.error(str(error))

except (ValueError, TypeError, AttributeError) as error:
    st.error(
        f"Unable to display dashboard data: {error}"
    )
