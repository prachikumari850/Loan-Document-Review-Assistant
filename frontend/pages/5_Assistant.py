import streamlit as st

from frontend.services.api_client import get, post, APIError


st.set_page_config(
    page_title="RAG Assistant",
    page_icon="🤖",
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


st.markdown(
    """
    <div class="assistant-title">RAG Document Assistant</div>
    <div class="assistant-subtitle">
        Ask questions about uploaded loan documents and view
        the supporting evidence behind each answer.
    </div>
    """,
    unsafe_allow_html=True,
)


def load_applications():
    applications = get("/api/v1/applications/")

    if not isinstance(applications, list):
        raise ValueError("Unexpected applications response.")

    return applications


def load_documents(application_id):
    documents = get(
        f"/api/v1/documents/applications/{application_id}/documents"
    )

    if not isinstance(documents, list):
        raise ValueError("Unexpected documents response.")

    return documents


def format_source(source):
    filename = source.get("file_name", "Unknown document")
    document_type = source.get("document_type", "Unknown")
    page_number = source.get("page_number", "N/A")
    similarity = source.get("similarity_score")

    st.markdown(
        f"""
        <div class="source-card">
            <div class="source-title">{filename}</div>
            <div class="source-detail">
                Type: {document_type} |
                Page: {page_number}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if similarity is not None:
        st.caption(f"Similarity score: {similarity}")

    evidence = source.get("evidence_text")

    if evidence:
        with st.expander("View supporting evidence"):
            st.text(evidence)


def ask_assistant(question, scope, application_id, document_id=None):
    payload = {
        "question": question,
    }

    if scope == "Application":
        payload["application_id"] = application_id
    else:
        payload["document_id"] = document_id

    return post(
        "/api/v1/assistant/ask",
        json=payload,
    )


try:
    applications = load_applications()

    if not applications:
        st.info("Create an application before using the assistant.")
        st.stop()

    application_options = {
        (
            f"{application.get('loan_type', 'Application')} "
            f"({application.get('id')})"
        ): application.get("id")
        for application in applications
    }

    st.markdown("### Search Scope")

    scope = st.radio(
        "Where should the assistant search?",
        ["Application", "Single Document"],
        horizontal=True,
    )

    selected_application_label = st.selectbox(
        "Select Application",
        list(application_options.keys()),
    )

    application_id = application_options[
        selected_application_label
    ]

    document_id = None

    if scope == "Single Document":
        documents = load_documents(application_id)

        if not documents:
            st.warning(
                "No documents are available for this application."
            )
            st.stop()

        document_options = {
            (
                f"{document.get('original_filename', 'Unknown file')} "
                f"({document.get('document_type', 'unknown')})"
            ): document.get("id")
            for document in documents
        }

        selected_document_label = st.selectbox(
            "Select Document",
            list(document_options.keys()),
        )

        document_id = document_options[
            selected_document_label
        ]

    st.divider()

    st.markdown("### Ask a Question")

    if "rag_chat_history" not in st.session_state:
        st.session_state.rag_chat_history = []

    if st.button("Clear Chat"):
        st.session_state.rag_chat_history = []
        st.rerun()

    for message in st.session_state.rag_chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant":
                sources = message.get("sources", [])

                if sources:
                    st.markdown("**Supporting Sources**")

                    for source in sources:
                        format_source(source)

    question = st.chat_input(
        "Ask something about the selected documents..."
    )

    if question:
        st.session_state.rag_chat_history.append(
            {
                "role": "user",
                "content": question,
            }
        )

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("Searching documents and generating answer..."):
                try:
                    result = ask_assistant(
                        question=question,
                        scope=scope,
                        application_id=application_id,
                        document_id=document_id,
                    )

                    if not isinstance(result, dict):
                        raise ValueError(
                            "Unexpected assistant response."
                        )

                    answer = result.get(
                        "answer",
                        "No answer was returned.",
                    )

                    sources = result.get("sources", [])

                    st.markdown(answer)

                    if sources:
                        st.markdown("**Supporting Sources**")

                        for source in sources:
                            format_source(source)
                    else:
                        st.info("No supporting sources were returned.")

                    st.session_state.rag_chat_history.append(
                        {
                            "role": "assistant",
                            "content": answer,
                            "sources": sources,
                        }
                    )

                except APIError as error:
                    st.error(str(error))

                except (ValueError, TypeError, AttributeError) as error:
                    st.error(
                        f"Unable to process the question: {error}"
                    )

except APIError as error:
    st.error(str(error))

except (ValueError, TypeError, AttributeError) as error:
    st.error(f"Unable to load assistant data: {error}")
