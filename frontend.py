import streamlit as st
import requests
from pathlib import Path
import base64

BASE_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="Enterprise Knowledge Copilot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

def load_css():

    css_path = Path(__file__).parent / "assets" / "style.css"

    with open(css_path, encoding="utf-8") as file:
        st.html(f"<style>{file.read()}</style>")

load_css()

def load_svg(filename):

    path = Path(__file__).parent / "assets" / filename

    encoded = base64.b64encode(
        path.read_bytes()
    ).decode("utf-8")

    return f"data:image/svg+xml;base64,{encoded}"


brand_logo = load_svg("bluepeak_logo.svg")
welcome_icon = load_svg("welcome_icon.svg")


def login(email, password):
    try:
        response = requests.post(
            f"{BASE_URL}/auth/login",
            json={
                "email": email,
                "password": password
            },
            timeout=10
        )
        if response.status_code == 200:
            result = response.json()
            st.session_state.access_token = (
                result["access_token"]
            )
            return True
        elif response.status_code == 401:
            st.error("Invalid email or password.")
        else:
            st.error("Unable to login. Please try again.")
    except requests.exceptions.RequestException:
        st.error("Unable to connect to the backend.")
    return False

def get_headers():
    return {
        "Authorization": (
            f"Bearer {st.session_state.access_token}"
        )
    }

def logout():
    st.session_state.clear()
    st.rerun()


def handle_auth_error(response):
    if response.status_code == 401:
        st.session_state.clear()
        st.session_state.session_expired = True
        st.rerun()
    if response.status_code == 403:
        st.error(
            "You do not have permission to perform this action."
        )
        return True
    return False


def login_page():
    _, center, _ = st.columns([1, 1.3, 1])
    with center:
        st.write("")
        st.write("")
        st.write("")
        st.title("BluePeak Solutions")
        st.subheader("Enterprise Knowledge Copilot")
        st.caption(
            "Sign in with your employee account."
        )
        if st.session_state.pop("session_expired", False):
            st.warning(
                "Your session has expired. Please login again."
            )
        with st.form("login_form", clear_on_submit=True):
            email = st.text_input(
                "Email",
                placeholder="Enter your company email"
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password"
            )

            submitted = st.form_submit_button(
                "Sign In",
                use_container_width=True,
                type="primary"
            )
            if submitted:
                if not email.strip() or not password:
                    st.error("Email and password are required.")
                else:
                    with st.spinner("Signing in..."):
                        success = login(
                            email.strip(),
                            password
                        )
                    if success:
                        st.rerun()


def create_conversation():

    try:
        response = requests.post(
            f"{BASE_URL}/conversations",
            headers=get_headers(),
            timeout=10
        )
        if handle_auth_error(response):
            return None

        result = response.json()

        if response.status_code == 200:
            return result["thread_id"]

        st.error(
            result.get("error", "Unable to create conversation.")
        )

    except requests.exceptions.Timeout:
        st.error("Connection timed out. Please try again.")

    except requests.exceptions.ConnectionError:
        st.error("Unable to connect to the backend.")

    except requests.exceptions.JSONDecodeError:
        st.error("Invalid response received from the backend.")

    except requests.exceptions.RequestException:
        st.error("An unexpected connection error occurred.")

    return None


def send_message(thread_id, user_query):

    try:
        response = requests.post(
            f"{BASE_URL}/chat",
            headers=get_headers(),
            json={
                "thread_id": thread_id,
                "query": user_query
            },
            timeout=120
        )
        if handle_auth_error(response):
            return None

        result = response.json()

        if response.status_code == 200:

            if result.get("memory_saved") is False:
                st.warning(
                    "Response generated, but conversation memory could not be saved."
                )

            return result["response"]

        st.error(
            result.get("error", "Something went wrong.")
        )

    except requests.exceptions.Timeout:
        st.error("The request took too long. Please try again.")

    except requests.exceptions.ConnectionError:
        st.error("Unable to connect to the backend.")

    except requests.exceptions.JSONDecodeError:
        st.error("Invalid response received from the backend.")

    except requests.exceptions.RequestException:
        st.error("An unexpected connection error occurred.")

    return None


def reset_chat():

    new_thread_id = create_conversation()

    if new_thread_id is not None:

        st.session_state.thread_id = new_thread_id
        st.session_state.messages = []

        st.rerun()


if "access_token" not in st.session_state:
    login_page()
    st.stop()

if "thread_id" not in st.session_state:
    st.session_state.thread_id = create_conversation()

if "messages" not in st.session_state:
    st.session_state.messages = []



with st.sidebar:

    st.html(f"""
    <div class="brand">

        <div class="brand-logo">
            <img src="{brand_logo}" alt="BluePeak logo">
        </div>

        <div>
            <div class="brand-name">BluePeak Solutions</div>
            <div class="brand-subtitle">Enterprise AI</div>
        </div>

    </div>
    """)

    st.divider()

    if st.button(
        "Reset Chat",
        use_container_width=True,
        icon=":material/refresh:"
    ):
        reset_chat()

    if st.button(
        "Logout",
        use_container_width=True,
        icon=":material/logout:"
    ):
        logout()

    st.divider()

    st.html("""
    <div class="sidebar-card">
        <div class="card-heading">ⓘ &nbsp; About</div>
        <div class="card-description">
            BluePeak Solutions' intelligent knowledge assistant,
            designed to help employees access company information,
            policies and procedures.
        </div>
    </div>

    <div class="sidebar-card quick-access">

        <div class="card-heading">Quick Access</div>

        <div class="info-row">
            <div class="info-icon">🏢</div>
            <div>
                <div class="info-label">Company</div>
                <div class="info-value">BluePeak Solutions</div>
            </div>
        </div>

        <div class="info-row">
            <div class="info-icon">◈</div>
            <div>
                <div class="info-label">Industry</div>
                <div class="info-value">IT Services & Consulting</div>
            </div>
        </div>

        <div class="info-row">
            <div class="info-icon">📍</div>
            <div>
                <div class="info-label">Headquarters</div>
                <div class="info-value">Bengaluru, India</div>
            </div>
        </div>

    </div>
    """)

    st.markdown("""
    <div class="system-status">
        <span class="status-dot"></span>
        Knowledge Assistant
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    st.markdown("""
    <div class="support-section">
        <div class="info-label">Contact Support</div>
        <div class="info-value">IT Support Team</div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    st.markdown("""
    <div class="sidebar-footer">
        Powered by <strong>BluePeak Solutions</strong>
    </div>
    """, unsafe_allow_html=True)
    

st.html("""
<div class="main-header">
    <div class="header-accent"></div>
    <div>
        <div class="main-title">
            Enterprise Knowledge Copilot
        </div>
        <div class="main-subtitle">
            Your intelligent company knowledge assistant for BluePeak Solutions
        </div>
    </div>
</div>
""")


if st.session_state.thread_id is None:
    if st.button("Retry connection"):
        del st.session_state["thread_id"]
        st.rerun()

    st.stop()


welcome = st.empty()
selected_query = None

if not st.session_state.messages:

    with welcome.container():

        st.html(f"""
        <div class="welcome-section">

            <div class="welcome-icon">
                <img src="{welcome_icon}" alt="Knowledge Assistant">
            </div>

            <div class="welcome-title">
                How can I help you today?
            </div>

            <div class="welcome-underline"></div>

            <div class="welcome-subtitle">
                Ask questions about your company's policies,
                procedures, and knowledge.
            </div>

        </div>
        """)

        with st.container(key="suggested_questions"):

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "What is the company's leave policy?",
                    icon=":material/calendar_month:",
                    use_container_width=True,
                    key="leave_policy"
                ):
                    selected_query = "What is the company's leave policy?"

                if st.button(
                    "Explain the employee onboarding process.",
                    icon=":material/groups:",
                    use_container_width=True,
                    key="onboarding"
                ):
                    selected_query = "Explain the employee onboarding process."

            with col2:

                if st.button(
                    "What are the remote work guidelines?",
                    icon=":material/laptop_mac:",
                    use_container_width=True,
                    key="remote_work"
                ):
                    selected_query = "What are the remote work guidelines?"

                if st.button(
                    "What employee benefits are available?",
                    icon=":material/redeem:",
                    use_container_width=True,
                    key="benefits"
                ):
                    selected_query = "What employee benefits are available?"


for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])


typed_query = st.chat_input(
    "Ask anything about your company..."
)
user_query = selected_query or typed_query

if user_query:
    welcome.empty()

    st.session_state.messages.append({
        "role": "user",
        "content": user_query
    })

    with st.chat_message("user"):
        st.markdown(user_query)

    with st.chat_message("assistant"):
        with st.spinner("Processing your query....."):
            response = send_message(
                st.session_state.thread_id,
                user_query
            )

        if response is not None:
            st.session_state.messages.append({
                "role": "assistant",
                "content": response
            })

            st.markdown(response)

