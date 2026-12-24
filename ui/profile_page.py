"""Profile and settings."""
import streamlit as st
from auth import service


def show(student: dict):
    st.header("Profile and settings")
    try:
        info = service.account_info(student["id"])
    except ValueError as error:
        st.error(str(error))
        return
    methods = [name for name, on in (("Email and password", info["has_password"]), ("Google", info["google"])) if on]
    st.write(f"**Email:** {student['email']}")
    st.write("**Sign-in methods:** " + ", ".join(methods))
    st.write(f"**Member since:** {info['created']:%d %b %Y}")
    st.caption("Voice, speed, pitch and language are chosen on the Learn page.")

    with st.form("name_form"):
        name = st.text_input("Name", value=student["name"])
        if st.form_submit_button("Save name"):
            try:
                st.session_state.student["name"] = service.update_name(student["id"], name)
                st.success("Name updated.")
            except ValueError as error:
                st.error(str(error))

    st.subheader("Change password" if info["has_password"] else "Set a password")
    with st.form("password_form", clear_on_submit=True):
        current = st.text_input("Current password", type="password") if info["has_password"] else ""
        new = st.text_input("New password (8 to 72 characters)", type="password")
        again = st.text_input("Repeat new password", type="password")
        if st.form_submit_button("Save password"):
            if new != again:
                st.error("The two new passwords do not match.")
            else:
                try:
                    service.change_password(student["id"], current, new)
                    st.success("Password updated.")
                except ValueError as error:
                    st.error(str(error))