from collections import Counter

import streamlit as st

from frontend.services.api_client import get, APIError

from frontend.services.auth import require_auth

current_user = require_auth(["admin", "credit_officer", "reviewer"])

if current_user.get("role") == "reviewer":
    st.title("Reviewer Dashboard")
    st.caption(f"Welcome, {current_user.get('full_name', 'Reviewer')}")

    try:
        assigned_data = get("/api/v1/reviews/assigned")

        if not isinstance(assigned_data, dict):
            raise APIError("Invalid response from assigned reviews API.")

        reviews = assigned_data.get("reviews", [])

        if not isinstance(reviews, list):
            raise APIError("Invalid reviews data.")

        total_reviews = len(reviews)
        pending_count = sum(
            1 for review in reviews
            if review.get("review_status") == "pending"
        )
        in_review_count = sum(
            1 for review in reviews
            if review.get("review_status") == "in_review"
        )
        completed_count = sum(
            1 for review in reviews
            if review.get("review_status") == "completed"
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Assigned", total_reviews)
        col2.metric("Pending", pending_count)
        col3.metric("In Review", in_review_count)
        col4.metric("Completed", completed_count)

        st.subheader("My Assigned Reviews")

        if reviews:
            st.dataframe(
                reviews,
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("You currently have no assigned reviews.")

    except APIError as exc:
        st.error(f"Unable to load your assigned reviews: {exc}")

    st.stop()


st.markdown(
    """
    <style>
    /* Main application background */
    .stApp {
        background: #F5F6FF;
    }

    .main .block-container {
        max-width: 1800px;
        padding: 2rem 2rem 3rem;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #172B55 0%, #202F67 100%);
        border-right: 1px solid #293D70;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #E5E9FF;
        border-radius: 10px;
        padding: 7px 10px;
        transition: background 0.2s ease;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
        background: linear-gradient(90deg, #7047EB, #9145F5);
        color: white;
    }

    .sidebar-brand {
        font-size: 23px;
        font-weight: 800;
        color: white;
        padding: 12px 0 4px;
    }

    .sidebar-caption {
        color: #C5D0EE;
        font-size: 12px;
        margin-bottom: 25px;
    }

    /* Dashboard heading */
    .dashboard-header {
        padding: 8px 0 25px;
    }

    .dashboard-title {
        color: #171C4A;
        font-size: 34px;
        font-weight: 800;
        letter-spacing: -0.8px;
    }

    .dashboard-subtitle {
        color: #737C9C;
        font-size: 15px;
        margin-top: 7px;
    }

    .section-heading {
        color: #202653;
        font-size: 21px;
        font-weight: 750;
        margin: 12px 0 17px;
    }

    /* Metric cards */
    .metric-card {
        position: relative;
        overflow: hidden;
        min-height: 145px;
        padding: 20px;
        border-radius: 17px;
        background: linear-gradient(135deg, #FFFFFF 65%, var(--tint));
        border: 1px solid #E5E8FA;
        border-left: 5px solid var(--accent);
        box-shadow: 0 7px 20px rgba(39, 48, 100, 0.07);
        margin-bottom: 12px;
    }

    .metric-icon {
        font-size: 27px;
        margin-bottom: 10px;
    }

    .metric-label {
        color: #747C9B;
        font-size: 14px;
        font-weight: 650;
    }

    .metric-value {
        color: #171C4A;
        font-size: 34px;
        font-weight: 800;
        margin-top: 3px;
    }

    /* Content panels */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: #FFFFFF;
        border: 1px solid #E4E7F7;
        border-radius: 17px;
        box-shadow: 0 5px 17px rgba(39, 48, 100, 0.055);
        padding: 5px;
    }

    /* Buttons */
    div[data-testid="stButton"] button {
        background: linear-gradient(100deg, #7047EB, #9145F5);
        color: white;
        border: none;
        border-radius: 10px;
        font-weight: 700;
        padding: 9px 18px;
        transition: all 0.2s ease;
    }

    div[data-testid="stButton"] button:hover {
        background: linear-gradient(100deg, #6036D9, #8035E8);
        color: white;
        border: none;
        box-shadow: 0 5px 13px rgba(112, 71, 235, 0.22);
    }

    /* Alerts and review cards */
    div[data-testid="stAlert"] {
        border-radius: 12px;
    }

    .review-title {
        color: #202653;
        font-size: 17px;
        font-weight: 750;
    }

    .review-detail {
        color: #737C9C;
        font-size: 13px;
        margin-top: 7px;
    }

    /* Charts */
    [data-testid="stVegaLiteChart"],
    [data-testid="stArrowVegaLiteChart"] {
        border-radius: 12px;
    }

    /* Dividers */
    hr {
        border-color: #E4E7F5;
        margin: 24px 0;
    }

    /* Footer */
    .dashboard-footer {
        color: #858DAA;
        font-size: 13px;
        padding: 12px 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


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

except (ValueError, TypeError, AttributeError):
    st.error(
        "We couldn't display the dashboard data. "
        "Please refresh the page and try again."
    )
