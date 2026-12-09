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
