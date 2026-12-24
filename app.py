"""Start the app with: streamlit run app.py"""
import logging
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from auth import service
from ui import auth_pages, dashboard

st.set_page_config(page_title="AI TUTOR", page_icon="🎓", layout="wide")


def main():
    google = st.user.to_dict()  # empty unless Google login is set up
    if "student" not in st.session_state and google.get("is_logged_in"):
        if not google.get("email_verified"):
            st.error("Your Google email is not verified.")
            st.button("Log out", on_click=st.logout)
            return
        auth_pages.sign_in(
            service.google_login(google["sub"], google["email"], google.get("name") or "Student")
        )

    if "student" in st.session_state:
        dashboard.show(st.session_state.student)
    else:
        auth_pages.show()


try:
    main()
except SQLAlchemyError:
    logging.exception("Database error")  # details stay in the terminal
    st.error("Cannot reach the database. Check that MySQL is running and your .env values are correct.")
