import json

import streamlit as st

from frontend.services.api_client import (
    get,
    patch,
    post,
    APIError,
)

from frontend.services.auth import require_auth

current_user = require_auth(
    ["admin", "credit_officer", "reviewer"]
)

current_role = current_user.get("role")

def parse_json_data(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value

    return value


def load_all_reviews(current_role):
    if current_role == "reviewer":
        response = get("/api/v1/reviews/pending")
    else:
        response = get("/api/v1/reviews/")

    if not isinstance(response, dict):
        raise ValueError("Unexpected reviews response.")

    return response.get("reviews", [])


def load_verification(verification_id):
    return get(
        f"/api/v1/verification/{verification_id}"
    )


def load_review_history(review_id):
    return get(
        f"/api/v1/reviews/{review_id}/history"
    )

def load_document(document_id):
    return get(
        f"/api/v1/documents/{document_id}"
    )


def load_document_extractions(document_id):
    return get(
        f"/api/v1/documents/{document_id}/extractions"
    )


def load_structured_extraction(document_id):
    return get(
        f"/api/v1/documents/{document_id}/structured-extraction"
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

    .section-heading {
        color: #172B4D;
        font-size: 21px;
        font-weight: 750;
        margin-bottom: 12px;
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

review_heading = (
    "My Assigned Reviews"
    if current_role == "reviewer"
    else "Credit Officer Reviews"
)

st.markdown(
    f"""
    <div class="review-header">
        <div class="review-heading">
            {review_heading}
        </div>
        <div class="review-subheading">
            Review verification findings and manage
            manual credit assessment cases.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if "selected_review" not in st.session_state:
    st.session_state.selected_review = None


try:
    
    all_reviews = load_all_reviews(current_role)

    st.markdown(
        '<div class="review-section">Review Queue</div>',
        unsafe_allow_html=True,
    )

    review_groups = {
        "pending": "Pending Reviews",
        "in_review": "In Progress",
        "completed": "Completed Reviews",
    }

    st.caption(f"{len(all_reviews)} total review case(s)")

    for status_value, section_title in review_groups.items():
        reviews = [
            review
            for review in all_reviews
            if review.get("review_status") == status_value
        ]

        with st.expander(
            f"{section_title} ({len(reviews)})",
            expanded=status_value != "completed",
        ):
            if not reviews:
                st.info("No cases in this section.")

            for review in reviews:
                review_id = review.get("review_case_id")

                with st.container(border=True):
                    col1, col2 = st.columns([4, 1])

                    
                    with col1:
                        review_type = review.get(
                            "review_type",
                            "salary_verification",
                        )

                        st.markdown(
                            f"**Application:** "
                            f"{review.get('application_id', 'N/A')}"
                        )

                        if review_type == "document_extraction":
                            st.caption("Review Type: Document Extraction")

                            st.write(
                                f"**Document:** "
                                f"{review.get('document_filename', 'N/A')}"
                            )

                            st.caption(
                                f"Type: {review.get('document_type', 'N/A')} "
                                f"| Document Status: "
                                f"{review.get('document_status', 'N/A')}"
                            )

                        else:
                            st.caption("Review Type: Salary Verification")

                            st.caption(
                                f"Verification: "
                                f"{review.get('overall_status', 'N/A')}"
                            )

                        st.caption(
                            f"Review Status: "
                            f"{review.get('review_status', 'N/A')}"
                        )

                        st.caption(
                            f"Reviewer: "
                            f"{review.get('assigned_reviewer') or 'Unassigned'}"
                        )

                        if review.get("decision"):
                            st.caption(
                                f"Decision: {review['decision']}"
                            )


                    with col2:
                        if st.button(
                            "Open Review",
                            key=f"open_{review_id}",
                            use_container_width=True,
                        ):
                            st.session_state.selected_review = review
                            st.rerun()

    selected_review = st.session_state.selected_review

    if selected_review:
        st.divider()

        review_id = selected_review.get("review_case_id")
        verification_id = selected_review.get("verification_id")
        review_status = selected_review.get("review_status", "pending")

        st.markdown(
            '<div class="review-section">Review Workspace</div>',
            unsafe_allow_html=True,
        )

        if st.button("← Back to Review Queue"):
            st.session_state.selected_review = None
            st.rerun()

        st.write(
            f"**Review Case ID:** `{review_id}`"
        )

        st.write(
            f"**Application ID:** "
            f"`{selected_review.get('application_id', 'N/A')}`"
        )

        st.write(
            f"**Current Review Status:** "
            f"`{selected_review.get('review_status', 'pending')}`"
        )

        review_status = selected_review.get(
            "review_status",
            "pending",
        )

        
        st.divider()

        review_type = selected_review.get(
            "review_type",
            "salary_verification",
        )

        if review_type == "document_extraction":
            st.markdown("### Document Information")

            document_id = selected_review.get("document_id")

            document = load_document(document_id)

            st.write(
                f"**Filename:** {document.get('original_filename', 'N/A')}"
            )
            st.write(
                f"**Document Type:** {document.get('document_type', 'N/A')}"
            )
            st.write(
                f"**Document Status:** {document.get('status', 'N/A')}"
            )

            st.divider()

            st.markdown("### Structured Extraction")

            structured_extraction = load_structured_extraction(
                document_id
            )

            if structured_extraction:
                extracted_data = parse_json_data(
                    structured_extraction.get("extracted_data", {})
                )

                st.write(
                    f"**Extraction Status:** "
                    f"{structured_extraction.get('extraction_status', 'N/A')}"
                )

                st.write(
                    f"**Extraction Method:** "
                    f"{structured_extraction.get('extraction_method', 'N/A')}"
                )

                if isinstance(extracted_data, dict):
                    if extracted_data.get("salary_reconciliation"):
                        st.markdown("#### Salary Reconciliation")
                        st.json(extracted_data["salary_reconciliation"])

                    st.markdown("#### Extracted Fields")
                    st.json(extracted_data)
                else:
                    st.write(extracted_data)

            else:
                st.warning(
                    "Structured extraction is not available for this document."
                )

            st.divider()

            st.markdown("### Page-wise Extracted Text")

            page_extractions = load_document_extractions(
                document_id
            )

            if page_extractions:
                for page in page_extractions:
                    with st.expander(
                        f"Page {page.get('page_number', 'N/A')}",
                        expanded=False,
                    ):
                        st.caption(
                            f"Extraction method: "
                            f"{page.get('extraction_method', 'N/A')}"
                        )

                        st.text(
                            page.get("extracted_text", "")
                        )
            else:
                st.info("No page-wise extraction text available.")

        else:
            st.markdown("### Verification Findings")

            verification = load_verification(
                verification_id
            )

            result_data = parse_json_data(
                verification.get("result_data", {})
            )

            if isinstance(result_data, dict):
                extracted_data = result_data.get(
                    "extracted_data",
                    {},
                )

                verification_findings = result_data.get(
                    "verification",
                    {},
                )

                reconciliation_issues = result_data.get(
                    "bank_reconciliation_issues",
                    [],
                )

                tab1, tab2, tab3, tab4 = st.tabs(
                    [
                        "Payslip",
                        "Bank Statement",
                        "Identity",
                        "Complete Result",
                    ]
                )

                with tab1:
                    st.markdown("#### Payslip Information")

                    payslip_data = extracted_data.get(
                        "payslip",
                        {},
                    )

                    if payslip_data:
                        st.json(payslip_data)
                    else:
                        st.info("No payslip extraction data available.")

                    salary_check = verification_findings.get(
                        "salary_calculation"
                    )

                    if salary_check:
                        st.markdown("#### Salary Calculation Check")
                        st.json(salary_check)

                with tab2:
                    st.markdown("#### Bank Statement Information")

                    bank_data = extracted_data.get(
                        "bank_statement",
                        {},
                    )

                    if bank_data:
                        st.json(bank_data)
                    else:
                        st.info("No bank extraction data available.")

                    bank_check = verification_findings.get(
                        "bank_salary_matching"
                    )

                    if bank_check:
                        st.markdown("#### Bank Salary Matching")
                        st.json(bank_check)

                    st.markdown("#### Reconciliation Issues")

                    if reconciliation_issues:
                        st.warning(
                            f"{len(reconciliation_issues)} issue(s) found."
                        )
                        st.json(reconciliation_issues)
                    else:
                        st.success(
                            "No reconciliation issues reported."
                        )

                with tab3:
                    st.markdown("#### Identity Information")

                    identity_data = extracted_data.get(
                        "identity_document",
                        {},
                    )

                    identity_check = verification_findings.get(
                        "identity_name_matching"
                    )

                    if identity_data:
                        st.json(identity_data)
                    else:
                        st.info(
                            "No identity document was included."
                        )

                    if identity_check:
                        st.markdown("#### Identity Name Matching")
                        st.json(identity_check)

                with tab4:
                    st.json(result_data)

            else:
                st.warning(
                    "Verification result is not available in the expected format."
                )
                st.write(result_data)


        st.divider()

    if current_role in ["admin", "credit_officer"]:
        st.divider()

    st.markdown("### Reviewer Assignment")

    if selected_review and selected_review.get("review_status") != "completed":
        try:
            reviewers_response = get("/api/v1/users/reviewers")

            if isinstance(reviewers_response, dict):
                reviewers = reviewers_response.get(
                    "reviewers",
                    reviewers_response.get("users", []),
                )
            else:
                reviewers = reviewers_response

            reviewer_options = {
                f"{reviewer['full_name']} ({reviewer['email']})":
                    reviewer["id"]
                for reviewer in reviewers
            }

            if not reviewer_options:
                st.warning("No active reviewers are available.")

            else:
                reviewer_labels = list(reviewer_options.keys())

                assigned_reviewer_id = selected_review.get(
                    "assigned_reviewer_id"
                )

                current_index = 0

                for index, label in enumerate(reviewer_labels):
                    if reviewer_options[label] == assigned_reviewer_id:
                        current_index = index
                        break

                with st.form("assignment_form"):
                    selected_reviewer = st.selectbox(
                        "Select Reviewer",
                        reviewer_labels,
                        index=current_index,
                    )

                    assign_clicked = st.form_submit_button(
                        "Assign Reviewer",
                        use_container_width=True,
                    )

                if assign_clicked:
                    reviewer_id = reviewer_options[selected_reviewer]

                    response = patch(
                        f"/api/v1/reviews/{review_id}/assign",
                        json={
                            "assigned_reviewer_id": reviewer_id
                        },
                    )

                    st.success(
                        response.get(
                            "message",
                            "Reviewer assigned successfully.",
                        )
                    )

                    st.rerun()

        except APIError as error:
            st.error(str(error))

        if current_role == "reviewer":
            st.markdown("### Review Actions")

        if selected_review and selected_review.get("review_status") != "completed":

            if review_status == "pending":
                if st.button(
                    "Start Review",
                    use_container_width=True,
                ):

                    st.session_state.show_start_review_form = True

                if st.session_state.get(
                    "show_start_review_form",
                    False,
                ):
                    with st.form("start_review_form"):

                        start_comments = st.text_area(
                            "Review notes (optional)",
                        )

                        start_clicked = st.form_submit_button(
                            "Confirm Start Review",
                            use_container_width=True,
                        )

                    if start_clicked:
                        response = patch(
                            f"/api/v1/reviews/{review_id}/status",
                            json={
                                "review_status": "in_review",
                                "comments": start_comments.strip() or None,
                            },
                        )

                        selected_review["review_status"] = "in_review"
                        st.session_state.selected_review = selected_review
                        st.session_state.show_start_review_form = False

                        st.success(
                            response.get(
                                "message",
                                "Review started successfully.",
                            )
                        )

                        st.rerun()

            elif review_status == "in_review":

                with st.form("decision_form"):
                    st.markdown("#### Submit Review Decision")

                    decision = st.selectbox(
                        "Decision",
                        [
                            "approved",
                            "rejected",
                            "needs_more_information",
                        ],
                        format_func=lambda value: {
                            "approved": "Approve",
                            "rejected": "Reject",
                            "needs_more_information": "Needs More Information",
                        }[value],
                    )

                    decision_comments = st.text_area(
                        "Comments / Reason for decision",
                    )

                    decision_clicked = st.form_submit_button(
                        "Submit Decision",
                        use_container_width=True,
                    )

                if decision_clicked:
                    if not decision_comments.strip():
                        st.error("Decision comments are required.")
                    else:
                        response = post(
                            f"/api/v1/reviews/{review_id}/decision",
                            json={
                                "decision": decision,
                                "comments": decision_comments.strip(),
                            },
                        )

                        selected_review["review_status"] = "completed"
                        selected_review["decision"] = decision

                        st.session_state.selected_review = selected_review

                        st.success(
                            response.get(
                                "message",
                                "Decision submitted successfully.",
                            )
                        )

                        st.rerun()

        else:
            st.success(
                f"Review completed. Decision: "
                f"{selected_review.get('decision', 'N/A')}"
            )

        
        st.divider()

        if current_role in ["admin", "credit_officer"]:
            st.markdown("### Reviewer Assignment")

            if review_status != "completed":
                try:
                    reviewers_response = get("/api/v1/users/reviewers")

                    if isinstance(reviewers_response, dict):
                        reviewers = reviewers_response.get(
                            "reviewers",
                            reviewers_response.get("users", []),
                        )
                    else:
                        reviewers = reviewers_response

                    reviewer_options = {
                        f"{reviewer['full_name']} ({reviewer['email']})":
                            reviewer["id"]
                        for reviewer in reviewers
                    }

                    if not reviewer_options:
                        st.warning("No active reviewers are available.")
                    else:
                        reviewer_labels = list(reviewer_options.keys())

                        assigned_reviewer_id = selected_review.get(
                            "assigned_reviewer_id"
                        )

                        current_index = 0

                        for index, label in enumerate(reviewer_labels):
                            if reviewer_options[label] == assigned_reviewer_id:
                                current_index = index
                                break

                        with st.form("assignment_form"):
                            selected_reviewer = st.selectbox(
                                "Select Reviewer",
                                reviewer_labels,
                                index=current_index,
                            )

                            assign_clicked = st.form_submit_button(
                                "Assign Reviewer",
                                use_container_width=True,
                            )

                        if assign_clicked:
                            reviewer_id = reviewer_options[selected_reviewer]

                            response = patch(
                                f"/api/v1/reviews/{review_id}/assign",
                                json={
                                    "assigned_reviewer_id": reviewer_id
                                },
                            )

                            selected_review["assigned_reviewer_id"] = reviewer_id
                            selected_review["assigned_reviewer"] = (
                                selected_reviewer.split(" (")[0]
                            )
                            st.session_state.selected_review = selected_review

                            st.success(
                                response.get(
                                    "message",
                                    "Reviewer assigned successfully.",
                                )
                            )

                            st.rerun()

                except APIError as error:
                    st.error(str(error))

        if current_role == "reviewer":
            st.markdown("### Review Actions")

            if review_status == "pending":
                if st.button(
                    "Start Review",
                    use_container_width=True,
                ):
                    st.session_state.show_start_review_form = True

                if st.session_state.get(
                    "show_start_review_form",
                    False,
                ):
                    with st.form("start_review_form"):
                        start_comments = st.text_area(
                            "Review notes (optional)",
                        )

                        start_clicked = st.form_submit_button(
                            "Confirm Start Review",
                            use_container_width=True,
                        )

                    if start_clicked:
                        response = patch(
                            f"/api/v1/reviews/{review_id}/status",
                            json={
                                "review_status": "in_review",
                                "comments": start_comments.strip() or None,
                            },
                        )

                        selected_review["review_status"] = "in_review"
                        st.session_state.selected_review = selected_review
                        st.session_state.show_start_review_form = False

                        st.success(
                            response.get(
                                "message",
                                "Review started successfully.",
                            )
                        )

                        st.rerun()

            elif review_status == "in_review":
                with st.form("decision_form"):
                    st.markdown("#### Submit Review Decision")

                    decision = st.selectbox(
                        "Decision",
                        [
                            "approved",
                            "rejected",
                            "needs_more_information",
                        ],
                        format_func=lambda value: {
                            "approved": "Approve",
                            "rejected": "Reject",
                            "needs_more_information": "Needs More Information",
                        }[value],
                    )

                    decision_comments = st.text_area(
                        "Comments / Reason for decision",
                    )

                    decision_clicked = st.form_submit_button(
                        "Submit Decision",
                        use_container_width=True,
                    )

                if decision_clicked:
                    if not decision_comments.strip():
                        st.error("Decision comments are required.")
                    else:
                        response = post(
                            f"/api/v1/reviews/{review_id}/decision",
                            json={
                                "decision": decision,
                                "comments": decision_comments.strip(),
                            },
                        )

                        selected_review["review_status"] = "completed"
                        selected_review["decision"] = decision
                        st.session_state.selected_review = selected_review

                        st.success(
                            response.get(
                                "message",
                                "Decision submitted successfully.",
                            )
                        )

                        st.rerun()

            elif review_status == "completed":
                st.success(
                    f"Review completed. Decision: "
                    f"{selected_review.get('decision', 'N/A')}"
                )

        st.divider()

        st.markdown("### Review History")

        history = load_review_history(review_id)
        history_records = history.get("history", [])

        if history_records:
            for record in history_records:
                with st.container(border=True):
                    st.write(
                        f"**{record.get('action_type', 'Action')}**"
                    )

                    st.caption(
                        f"By: {record.get('actor_name', 'N/A')}"
                    )

                    st.caption(
                        f"Date: {record.get('created_at', 'N/A')}"
                    )

                    if record.get("previous_value") is not None:
                        st.write(
                            f"Previous: {record['previous_value']}"
                        )

                    if record.get("new_value") is not None:
                        st.write(
                            f"New: {record['new_value']}"
                        )

                    if record.get("comments"):
                        st.write(
                            f"Comments: {record['comments']}"
                        )
        else:
            st.info("No review history available.")

except APIError as error:
    st.error(str(error))

except (ValueError, TypeError, AttributeError, KeyError) as error:
    st.error(
        f"Unable to display review information: {error}"
    )
