import streamlit as st

from frontend.services.api_client import get, post, APIError

from frontend.services.auth import require_auth

current_user = require_auth(["admin", "credit_officer", "reviewer"])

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


def format_sources(sources):
    grouped_sources = {}

    for source in sources:
        document_id = source.get("document_id")

        key = document_id or source.get(
            "file_name",
            "Unknown document",
        )

        if key not in grouped_sources:
            grouped_sources[key] = {
                "file_name": source.get(
                    "file_name",
                    "Unknown document",
                ),
                "document_type": source.get(
                    "document_type",
                    "Unknown",
                ),
                "chunks": [],
            }

        grouped_sources[key]["chunks"].append(source)

    for document in grouped_sources.values():
        chunks = document["chunks"]

        pages = sorted({
            chunk.get("page_number")
            for chunk in chunks
            if chunk.get("page_number") is not None
        })

        page_labels = ", ".join(str(page) for page in pages)
        page_labels = page_labels or "N/A"

        with st.container(border=True):
            st.markdown(f"**{document['file_name']}**")

            st.caption(
                f"Type: {document['document_type']} "
                f"| Pages: {page_labels} "
                f"| Evidence chunks: {len(chunks)}"
            )

            for index, chunk in enumerate(chunks, start=1):
                page_number = chunk.get("page_number", "N/A")
                similarity = chunk.get("similarity_score")

                with st.expander(
                    f"Evidence {index} · Page {page_number}"
                ):
                    if similarity is not None:
                        st.caption(
                            f"Similarity score: {similarity}"
                        )

                    evidence = chunk.get("evidence_text")

                    if evidence:
                        st.text(evidence)
                    else:
                        st.info("No evidence text available.")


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
        timeout=180,
    )


try:
    if current_user.get("role") == "reviewer":

        # Reviewers can only see applications linked to their assigned cases.
        assigned_data = get("/api/v1/reviews/assigned")

        if not isinstance(assigned_data, dict):
            raise ValueError("Unexpected assigned reviews response.")

        assigned_reviews = assigned_data.get("reviews", [])

        if not assigned_reviews:
            st.info("You do not have any assigned reviews yet.")
            st.stop()

        # Build application options from assigned review cases.
        application_options = {}

        for review in assigned_reviews:
            application_id = review.get("application_id")

            if application_id:
                application_options[
                    f"Application ({application_id})"
                ] = application_id

    else:
        # Admin and Credit Officer retain access to all applications.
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

    if not application_options:
        st.info("No applications are available for your assigned reviews.")
        st.stop()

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

    # Keep chat history separate for each logged-in user.
    user_id = current_user.get("id")
    chat_history_key = f"rag_chat_history_{user_id}"

    if chat_history_key not in st.session_state:
        st.session_state[chat_history_key] = []

    if st.button("Clear Chat"):
        st.session_state[chat_history_key] = []
        st.rerun()

    for message in st.session_state[chat_history_key]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant":
                sources = message.get("sources", [])

                if sources:
                    st.markdown("**Supporting Sources**")

                    format_sources(sources)

    question = st.chat_input(
        "Ask something about the selected documents..."
    )

    if question:
        st.session_state[chat_history_key].append(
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

                        format_sources(sources)
                    else:
                        st.info("No supporting sources were returned.")

                    st.session_state[chat_history_key].append(
                        {
                            "role": "assistant",
                            "content": answer,
                            "sources": sources,
                        }
                    )

                except APIError as error:
                    st.error(str(error))

                except (ValueError, TypeError, AttributeError):
                    st.error(
                        "We couldn't process your question. "
                        "Please try again or contact support if the problem continues."
                    )

except APIError as error:
    st.error(str(error))

except (ValueError, TypeError, AttributeError):
    st.error(
        "We couldn't load the AI Assistant. "
        "Please refresh the page and try again."
    )
