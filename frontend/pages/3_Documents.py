import json

import pandas as pd
import streamlit as st

from frontend.services.api_client import (
    APIError,
    get,
    post,
    delete,
    upload_document,
)


st.set_page_config(
    page_title="Documents | Loan Assistant",
    page_icon="📄",
    layout="wide",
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


def extract_list(response):
    if isinstance(response, list):
        return response

    if isinstance(response, dict):
        for key in ("items", "data", "results"):
            if isinstance(response.get(key), list):
                return response[key]

    return []


def load_applications():
    response = get("/api/v1/applications/")
    return extract_list(response)


def load_documents(application_id):
    response = get(
        f"/api/v1/documents/applications/{application_id}/documents"
    )
    return extract_list(response)


def display_date(value):
    if not value:
        return "—"

    return str(value).replace("T", " ")[:19]


def format_currency(value):
    if value is None or value == "":
        return "—"

    try:
        amount = float(value)
        return f"₹{amount:,.2f}"
    except (ValueError, TypeError):
        return str(value)


def parse_structured_data(response):
    if not response:
        return None

    extracted_data = response.get("extracted_data")

    if isinstance(extracted_data, dict):
        return extracted_data

    if isinstance(extracted_data, str):
        try:
            return json.loads(extracted_data)
        except json.JSONDecodeError:
            return None

    return None


def display_evidence(data, evidence_fields):
    evidence_found = False

    with st.expander("View Source Evidence"):
        for field, label in evidence_fields.items():
            evidence = data.get(field)

            if evidence:
                evidence_found = True
                st.markdown(f"**{label}**")
                st.text(evidence)

        if not evidence_found:
            st.info("No source evidence is available.")


def display_payslip(data):
    st.markdown("#### Salary Information")

    employee_name = data.get("employee_name")
    gross_salary = data.get("gross_salary")
    total_deductions = data.get("total_deductions")
    net_salary = data.get("net_salary")

    if employee_name:
        st.markdown(f"**Employee:** {employee_name}")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Gross Salary",
        format_currency(gross_salary),
    )

    col2.metric(
        "Total Deductions",
        format_currency(total_deductions),
    )

    col3.metric(
        "Net Salary",
        format_currency(net_salary),
    )

    evidence_fields = {
        "employee_name_evidence": "Employee Name",
        "gross_salary_evidence": "Gross Salary",
        "total_deductions_evidence": "Total Deductions",
        "net_salary_evidence": "Net Salary",
    }

    display_evidence(data, evidence_fields)


def display_bank_statement(data):
    st.markdown("#### Bank Account Information")

    extraction = data.get("extraction", {})

    if not isinstance(extraction, dict):
        st.warning("Bank extraction data has an invalid format.")
        return

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(
            f"**Bank Name:** {extraction.get('bank_name') or '—'}"
        )

        st.markdown(
            "**Account Last Four Digits:** "
            f"{extraction.get('account_last_four') or '—'}"
        )

        st.markdown(
            "**Statement Start:** "
            f"{extraction.get('statement_start_date') or '—'}"
        )

    with col2:
        st.markdown(
            "**Statement End:** "
            f"{extraction.get('statement_end_date') or '—'}"
        )

        st.metric(
            "Opening Balance",
            format_currency(extraction.get("opening_balance")),
        )

        st.metric(
            "Closing Balance",
            format_currency(extraction.get("closing_balance")),
        )

    st.divider()

    transactions = extraction.get("transactions", [])

    st.markdown("#### Transaction Summary")

    total_transactions = data.get(
        "total_transactions",
        len(transactions),
    )

    credits = sum(
        1
        for transaction in transactions
        if transaction.get("transaction_type") == "credit"
    )

    debits = sum(
        1
        for transaction in transactions
        if transaction.get("transaction_type") == "debit"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Transactions", total_transactions)
    col2.metric("Credit Transactions", credits)
    col3.metric("Debit Transactions", debits)

    if transactions:
        transaction_rows = []

        for transaction in transactions:
            transaction_rows.append(
                {
                    "Date": transaction.get("transaction_date", "—"),
                    "Description": transaction.get("description", "—"),
                    "Type": str(
                        transaction.get("transaction_type", "unknown")
                    ).title(),
                    "Amount": format_currency(
                        transaction.get("amount")
                    ),
                    "Balance": format_currency(
                        transaction.get("balance")
                    ),
                }
            )

        st.dataframe(
            pd.DataFrame(transaction_rows),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No transactions were extracted.")

    reconciliation_issues = data.get(
        "reconciliation_issues",
        [],
    )

    st.markdown("#### Reconciliation")

    if reconciliation_issues:
        st.warning(
            f"{len(reconciliation_issues)} reconciliation issue(s) found."
        )

        st.dataframe(
            pd.DataFrame(reconciliation_issues),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.success("No reconciliation issues found.")


def display_identity(data):
    st.markdown("#### Identity Information")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(
            f"**Full Name:** {data.get('full_name') or '—'}"
        )

        st.markdown(
            f"**Date of Birth:** {data.get('date_of_birth') or '—'}"
        )

    with col2:
        st.markdown(
            f"**Document Type:** {data.get('document_type') or '—'}"
        )

        st.markdown(
            "**Masked PAN Reference:** "
            f"{data.get('pan_reference_masked') or '—'}"
        )

        st.markdown(
            "**Masked Aadhaar Reference:** "
            f"{data.get('aadhaar_reference_masked') or '—'}"
        )

    evidence_fields = {
        "full_name_evidence": "Full Name",
        "date_of_birth_evidence": "Date of Birth",
    }

    display_evidence(data, evidence_fields)


def display_structured_extraction(document_id, document_type):
    try:
        response = get(
            f"/api/v1/documents/{document_id}/structured-extraction"
        )

        if not response:
            st.info(
                "Structured extraction is not available for this document yet."
            )
            return

        extraction_status = response.get(
            "extraction_status",
            "unknown",
        )

        extraction_method = response.get(
            "extraction_method",
            "unknown",
        )

        col1, col2 = st.columns(2)

        col1.metric(
            "Extraction Status",
            extraction_status.replace("_", " ").title(),
        )

        col2.metric(
            "Extraction Method",
            extraction_method.replace("_", " ").title(),
        )

        if extraction_status != "completed":
            st.warning(
                "Structured extraction has not completed successfully."
            )
            return

        data = parse_structured_data(response)

        if data is None:
            st.error("Could not parse the structured extraction JSON.")
            return

        document_type = document_type.lower()

        if document_type == "payslip":
            display_payslip(data)

        elif document_type == "bank_statement":
            display_bank_statement(data)

        elif document_type in {
            "pan",
            "aadhaar",
            "identity_profile",
        }:
            display_identity(data)

        else:
            st.json(data)

        with st.expander("View Complete Structured JSON"):
            st.json(data)

    except APIError as error:
        st.error(
            f"Could not load structured extraction: {error}"
        )


def display_raw_extractions(document_id):
    try:
        extractions = get(
            f"/api/v1/documents/{document_id}/extractions"
        )

        if not extractions:
            st.info("No extracted text available.")
            return

        st.caption(
            f"{len(extractions)} page(s) extracted"
        )

        for page in extractions:
            page_number = page["page_number"]
            extraction_method = page["extraction_method"]

            st.markdown(f"**Page {page_number}**")

            st.caption(
                f"Extraction method: {extraction_method.title()}"
            )

            st.text_area(
                f"Extracted text - Page {page_number}",
                value=page["extracted_text"],
                height=300,
                key=(
                    f"extracted_{document_id}_{page_number}"
                ),
                disabled=True,
            )

    except APIError as error:
        st.error(
            f"Could not load extracted text: {error}"
        )


st.markdown(
    '<div class="page-title">Document Management</div>',
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="page-subtitle">'
    'Upload, manage and process applicant documents.'
    '</div>',
    unsafe_allow_html=True,
)


# Load applications

try:
    applications = load_applications()

except APIError as error:
    st.error(str(error))
    st.stop()


if not applications:
    st.info(
        "No applications found. Create an application before uploading documents."
    )
    st.stop()


application_lookup = {
    str(application["id"]): application
    for application in applications
    if application.get("id")
}


def application_label(application):
    applicant_name = application.get("applicant_name")

    if not applicant_name:
        applicant_name = (
            f"Applicant {str(application.get('applicant_id', ''))[:8]}"
        )

    loan_type = application.get("loan_type", "Loan")
    amount = application.get("requested_amount", "—")

    return (
        f"{applicant_name} | {loan_type} | "
        f"₹{amount} | {str(application['id'])[:8]}"
    )


st.markdown(
    '<div class="section-heading">Select Application</div>',
    unsafe_allow_html=True,
)

selected_application_id = st.selectbox(
    "Choose an application",
    options=list(application_lookup.keys()),
    format_func=lambda application_id: application_label(
        application_lookup[application_id]
    ),
)

selected_application = application_lookup[selected_application_id]


# Load documents

try:
    documents = load_documents(selected_application_id)

except APIError as error:
    st.error(str(error))
    documents = []


# Summary metrics

total_documents = len(documents)

processed_documents = sum(
    1
    for document in documents
    if str(document.get("status", "")).lower() == "processed"
)

pending_documents = total_documents - processed_documents

metric1, metric2, metric3 = st.columns(3)

metric1.metric("Total Documents", total_documents)
metric2.metric("Processed", processed_documents)
metric3.metric("Other Statuses", pending_documents)


st.divider()


# Upload section

st.markdown(
    '<div class="section-heading">Upload New Document</div>',
    unsafe_allow_html=True,
)

document_types = {
    "Payslip": "payslip",
    "Bank Statement": "bank_statement",
    "PAN Card": "pan",
    "Aadhaar Card": "aadhaar",
    "Identity Profile": "identity_profile",
    "Other": "other",
}


with st.form("document_upload_form", clear_on_submit=True):
    document_type_label = st.selectbox(
        "Document Type",
        options=list(document_types.keys()),
    )

    uploaded_file = st.file_uploader(
        "Choose a document",
        type=["pdf", "jpg", "jpeg", "png"],
        help="Accepted formats: PDF, JPG, JPEG and PNG. Maximum size: 10 MB.",
    )

    upload_submitted = st.form_submit_button(
        "Upload Document",
        type="primary",
        use_container_width=True,
    )

    if upload_submitted:
        if uploaded_file is None:
            st.warning("Please select a document first.")

        elif uploaded_file.size > 10 * 1024 * 1024:
            st.error("File size exceeds the 10 MB limit.")

        else:
            try:
                with st.spinner("Uploading document..."):
                    result = upload_document(
                        application_id=selected_application_id,
                        document_type=document_types[document_type_label],
                        uploaded_file=uploaded_file,
                    )

                st.success("Document uploaded successfully.")

                if isinstance(result, dict):
                    st.json(result)

                st.rerun()

            except APIError as error:
                error_message = str(error)

                if "API Error (409)" in error_message:
                    st.warning(
                        "This document has already been uploaded "
                        "for the selected application."
                    )
                    st.caption(error_message)

                else:
                    st.error(error_message)


st.divider()


# Existing documents

st.markdown(
    '<div class="section-heading">Uploaded Documents</div>',
    unsafe_allow_html=True,
)


if not documents:
    st.info("No documents uploaded for this application yet.")

else:
    document_rows = []

    for document in documents:
        document_rows.append(
            {
                "File Name": document.get("original_filename", "—"),
                "Document Type": document.get(
                    "document_type",
                    "—",
                ).replace("_", " ").title(),
                "Status": document.get("status", "—").title(),
                "Size (KB)": round(
                    document.get("file_size_bytes", 0) / 1024,
                    2,
                ),
                "Uploaded At": display_date(
                    document.get("created_at")
                ),
            }
        )

    st.dataframe(
        pd.DataFrame(document_rows),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("### Document Actions")

    for document in documents:
        document_id = document.get("id")

        if not document_id:
            continue

        filename = document.get("original_filename", "Document")
        status = document.get("status", "unknown")
        document_type = document.get("document_type", "other")

        with st.container(border=True):
            col1, col2, col3 = st.columns([5, 2, 2])

            with col1:
                st.markdown(f"**{filename}**")

                st.caption(
                    f"Type: {document_type} | Status: {status}"
                )

            with col2:
                if st.button(
                    "Process",
                    key=f"process_{document_id}",
                    use_container_width=True,
                ):
                    try:
                        with st.spinner("Processing document..."):
                            result = post(
                                f"/api/v1/documents/{document_id}/process",
                                timeout=300,
                            )

                        st.success("Document processed successfully.")

                        if isinstance(result, dict):
                            st.json(result.get("structured_data", {}))

                        st.rerun()

                    except APIError as error:
                        st.error(str(error))

            with col3:
                if st.button(
                    "Delete",
                    key=f"delete_{document_id}",
                    use_container_width=True,
                ):
                    st.session_state[
                        f"confirm_delete_{document_id}"
                    ] = True

            if st.session_state.get(
                f"confirm_delete_{document_id}",
                False,
            ):
                st.warning(
                    f"Are you sure you want to delete {filename}?"
                )

                confirm_col, cancel_col = st.columns(2)

                with confirm_col:
                    if st.button(
                        "Confirm Delete",
                        key=f"confirm_{document_id}",
                        type="primary",
                    ):
                        try:
                            delete(
                                f"/api/v1/documents/{document_id}"
                            )

                            st.session_state[
                                f"confirm_delete_{document_id}"
                            ] = False

                            st.success("Document deleted successfully.")
                            st.rerun()

                        except APIError as error:
                            st.error(str(error))

                with cancel_col:
                    if st.button(
                        "Cancel",
                        key=f"cancel_{document_id}",
                    ):
                        st.session_state[
                            f"confirm_delete_{document_id}"
                        ] = False

                        st.rerun()

            if str(status).lower() in {
                "processed",
                "review_required",
            }:
                with st.expander("View Structured Extraction"):
                    display_structured_extraction(
                        document_id=document_id,
                        document_type=document_type,
                    )

                with st.expander("View Raw Extracted Text"):
                    display_raw_extractions(document_id)
