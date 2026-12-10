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
    initial_sidebar_state=(
        "expanded" if is_authenticated() else "collapsed"
    ),
)

# Hide sidebar immediately for logged-out users.
if not is_authenticated():
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] {
            display: none !important;
        }

        [data-testid="collapsedControl"] {
            display: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


st.markdown(
    """
    <style>
    /* =========================================
       GLOBAL THEME
    ========================================= */

    :root {
        --primary: #7047EB;
        --primary-dark: #5934CE;
        --navy: #142B55;
        --navy-light: #203D70;
        --background: #F5F7FC;
        --surface: #FFFFFF;
        --text: #172B4D;
        --muted: #75829A;
        --border: #E4E9F3;
        --success: #16A36A;
        --warning: #F2A93B;
        --danger: #E94B68;
        --cyan: #27B9D6;
    }

    .stApp {
        background: var(--background);
        color: var(--text);
    }

    .main .block-container {
        max-width: 1600px;
        padding: 2rem 2.3rem 3rem;
    }

    /* =========================================
       SIDEBAR
    ========================================= */

    [data-testid="stSidebar"] {
        background: linear-gradient(
            180deg,
            #142B55 0%,
            #203D70 100%
        );
        border-right: 1px solid #294675;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF;
    }

    [data-testid="stSidebar"] .sidebar-brand {
        font-size: 23px;
        font-weight: 800;
        letter-spacing: -0.5px;
        padding: 12px 0 5px;
    }

    [data-testid="stSidebar"] .sidebar-caption {
        color: #B9C9E5;
        font-size: 12px;
        margin-bottom: 22px;
    }

    [data-testid="stSidebarNav"] {
        padding-top: 12px;
    }

    [data-testid="stSidebarNavLink"] {
        border-radius: 9px;
        padding: 9px 12px;
        margin: 3px 0;
        transition: background 0.2s ease;
    }

    [data-testid="stSidebarNavLink"]:hover {
        background: rgba(255, 255, 255, 0.12);
    }

    [data-testid="stSidebarNavLink"][aria-current="page"] {
        background: linear-gradient(
            90deg,
            #7047EB,
            #8965F2
        );
        font-weight: 700;
    }

    [data-testid="stSidebar"] hr {
        border-color: rgba(255, 255, 255, 0.18);
        margin: 18px 0;
    }

    /* =========================================
       PAGE HEADINGS
    ========================================= */

    .dashboard-header {
        padding: 8px 0 22px;
    }

    .dashboard-title {
        color: var(--text);
        font-size: 32px;
        font-weight: 800;
        letter-spacing: -0.8px;
    }

    .dashboard-subtitle {
        color: var(--muted);
        font-size: 14px;
        margin-top: 5px;
    }

    .section-heading {
        color: var(--text);
        font-size: 19px;
        font-weight: 750;
        margin: 12px 0 15px;
    }

    h1, h2, h3, h4 {
        color: var(--text);
        letter-spacing: -0.4px;
    }

    /* =========================================
       METRIC CARDS
    ========================================= */

    .metric-card {
        min-height: 120px;
        padding: 19px 20px;
        border-radius: 15px;
        background: var(--surface);
        border: 1px solid var(--border);
        border-left: 5px solid var(--accent);
        box-shadow: 0 5px 18px rgba(36, 48, 80, 0.06);
        margin-bottom: 12px;
    }

    .metric-icon {
        font-size: 23px;
        margin-bottom: 9px;
    }

    .metric-label {
        color: var(--muted);
        font-size: 13px;
        font-weight: 650;
    }

    .metric-value {
        color: var(--text);
        font-size: 31px;
        font-weight: 800;
        margin-top: 3px;
    }

    /* =========================================
       CONTAINERS AND CARDS
    ========================================= */

    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 15px;
        box-shadow: 0 4px 16px rgba(36, 48, 80, 0.045);
    }

    /* =========================================
       BUTTONS
    ========================================= */

    div[data-testid="stButton"] button,
    div[data-testid="stFormSubmitButton"] button {
        background: var(--primary);
        color: #FFFFFF;
        border: 1px solid var(--primary);
        border-radius: 9px;
        font-weight: 650;
        padding: 8px 17px;
        transition: all 0.2s ease;
    }

    div[data-testid="stButton"] button:hover,
    div[data-testid="stFormSubmitButton"] button:hover {
        background: var(--primary-dark);
        color: #FFFFFF;
        border-color: var(--primary-dark);
        box-shadow: 0 4px 12px rgba(112, 71, 235, 0.2);
    }

    /* =========================================
       INPUTS
    ========================================= */

    div[data-testid="stTextInput"] input,
    div[data-testid="stTextArea"] textarea,
    div[data-testid="stNumberInput"] input {
        border-radius: 9px;
        border: 1px solid #DCE3EF;
        background: #FFFFFF;
    }

    div[data-testid="stSelectbox"] div[data-baseweb="select"] {
        border-radius: 9px;
    }

    div[data-testid="stTextInput"] input:focus,
    div[data-testid="stTextArea"] textarea:focus {
        border-color: var(--primary);
        box-shadow: 0 0 0 1px var(--primary);
    }

    /* =========================================
       TABLES
    ========================================= */

    div[data-testid="stDataFrame"],
    div[data-testid="stTable"] {
        border: 1px solid var(--border);
        border-radius: 11px;
        overflow: hidden;
    }

    /* =========================================
       ALERTS AND STATUS
    ========================================= */

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }

    .review-title {
        color: var(--text);
        font-size: 16px;
        font-weight: 750;
    }

    .review-detail {
        color: var(--muted);
        font-size: 13px;
        margin-top: 7px;
    }

    /* =========================================
       GENERAL
    ========================================= */

    hr {
        border-color: var(--border);
    }

    [data-testid="stCaptionContainer"] {
        color: var(--muted);
    }

    /* Login page sidebar remains hidden by
       the existing authentication condition. */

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
    show_login()
    st.stop()

current_user = get_current_user()
current_role = current_user.get("role")

# Define pages available to every authenticated user.
dashboard_page = st.Page(
    "pages/0_Dashboard.py",
    title="Dashboard",
    icon=":material/dashboard:",
    default=True,
)

reviews_page = st.Page(
    "pages/4_Reviews.py",
    title="Reviews",
    icon=":material/rate_review:",
)

assistant_page = st.Page(
    "pages/5_Assistant.py",
    title="AI Assistant",
    icon=":material/smart_toy:",
)

# Define pages available only to Admin.
user_management_page = st.Page(
    "pages/6_User_Management.py",
    title="User Management",
    icon=":material/manage_accounts:",
)

# Define pages available to Admin and Credit Officer.
applicants_page = st.Page(
    "pages/1_Applicants.py",
    title="Applicants",
    icon=":material/group:",
)

applications_page = st.Page(
    "pages/2_Applications.py",
    title="Applications",
    icon=":material/description:",
)

documents_page = st.Page(
    "pages/3_Documents.py",
    title="Documents",
    icon=":material/folder:",
)

# Build navigation according to the authenticated role.
if current_role == "admin":
    navigation_pages = {
        "Workspace": [
            dashboard_page,
            applicants_page,
            applications_page,
            documents_page,
            reviews_page,
            assistant_page,
        ],
        "Administration": [
            user_management_page,
        ],
    }

elif current_role == "credit_officer":
    navigation_pages = {
        "Workspace": [
            dashboard_page,
            applicants_page,
            applications_page,
            documents_page,
            reviews_page,
            assistant_page,
        ],
    }

elif current_role == "reviewer":
    navigation_pages = {
        "My Workspace": [
            dashboard_page,
            reviews_page,
            assistant_page,
        ],
    }

else:
    st.error("Your account has an unsupported role.")
    st.stop()

# Create Streamlit's central navigation.
pg = st.navigation(
    navigation_pages,
    position="sidebar",
)

# Sidebar branding and account information.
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

    st.caption("SIGNED IN AS")

    st.markdown(
        f"**{current_user.get('full_name', 'User')}**"
    )

    st.caption(
        current_role.replace("_", " ").title()
    )

    if st.button("Logout", use_container_width=True):
        logout()
        st.rerun()

    st.divider()

    st.caption("WORKSPACE")
    st.markdown("Loan Document Review Assistant")

    st.divider()

    st.caption("Backend")
    st.markdown("FastAPI · Connected")

# Execute the selected page.
pg.run()
