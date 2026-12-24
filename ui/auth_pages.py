"""Login and registration screen: picture panel on the left, form on the right."""
import streamlit as st
from auth import service

STYLE = """<style>
header[data-testid="stHeader"] {display: none;}
[data-testid="stMainBlockContainer"] {max-width: 100%; padding: 1rem;}
.hero {min-height: calc(100vh - 2rem); border-radius: 14px; display: flex;
  flex-direction: column; align-items: center; justify-content: center;
  text-align: center; padding: 2rem; color: #fff;
  background: radial-gradient(ellipse at 15% 75%, #1f9d8a 0, transparent 55%),
              radial-gradient(ellipse at 90% 20%, #4c5fd5 0, transparent 50%),
              #060b1a;}
.hero p {font-size: 2rem; font-weight: 700; line-height: 1.3; max-width: 16ch;}
.logo {width: 46px; height: 46px; border-radius: 50%; display: grid;
  place-items: center; margin: 0 auto; font-weight: 700;
  background: #030712; color: #fff;}
.hero .logo {background: #fff; color: #030712;}
.head {text-align: center;}
.head h2 {padding-bottom: .2rem;}
.st-key-panel {max-width: 390px; margin: 0 auto;}
@media (max-width: 640px) {.hero {display: none;}}
</style>"""


def google_is_configured() -> bool:
    try:
        return "auth" in st.secrets
    except FileNotFoundError:  # no secrets.toml yet
        return False


def sign_in(student):
    st.session_state.student = {"id": student.student_id, "name": student.name, "email": student.email}
    st.rerun()


def switch_to(mode: str):
    st.session_state.mode = mode


def show():
    st.markdown(STYLE, unsafe_allow_html=True)
    creating = st.session_state.get("mode") == "register"
    left, right = st.columns([2, 3], gap="large", vertical_alignment="center")

    left.markdown(
        '<div class="hero"><div class="logo">AI</div>'
        "<p>Your documents, explained like a teacher would</p></div>",
        unsafe_allow_html=True,
    )

    with right, st.container(key="panel"):
        subtitle = "Create your student account" if creating else "Log in to your account"
        st.markdown(
            '<div class="head"><div class="logo">AI</div>'
            f"<h2>Welcome to AI TUTOR</h2><p>{subtitle}</p></div>",
            unsafe_allow_html=True,
        )
        if google_is_configured():
            st.button("Sign in with Google", on_click=st.login, use_container_width=True)
            st.markdown('<p class="head">or use your email</p>', unsafe_allow_html=True)

        with st.form("register" if creating else "login", border=False):
            name = st.text_input("Name*") if creating else ""
            email = st.text_input("Email*", placeholder="student@example.com")
            password = st.text_input("Password*", type="password", placeholder="Enter your password")
            label = "Create account" if creating else "Sign in"
            if st.form_submit_button(label, type="primary", use_container_width=True):
                try:
                    if creating:
                        sign_in(service.register(name, email, password))
                    else:
                        sign_in(service.login(email, password))
                except ValueError as error:
                    st.error(str(error))

        st.button(
            "Already have an account? Sign in" if creating else "Don't have an account? Create one",
            type="tertiary",
            on_click=switch_to,
            args=("login" if creating else "register",),
            use_container_width=True,
        )
