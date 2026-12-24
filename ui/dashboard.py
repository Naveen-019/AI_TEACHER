"""Signed-in area: sidebar menu and dashboard."""
import streamlit as st
from progress import tracker
from ui import chat, documents, learn, profile_page, progress_page


def overview(student: dict):
    st.header(f"Welcome, {student['name']}")
    s = tracker.stats(student["id"])
    a, b, c, d = st.columns(4)
    a.metric("Documents", len(s["documents"]))
    b.metric("Topics", s["total"])
    c.metric("Completed", s["done"])
    d.metric("Remaining", s["total"] - s["done"])
    if not s["documents"]:
        st.info("Choose Upload in the menu to add your first document.")
        return
    if not s["total"]:
        st.info("Open a document in Learn so its topics can be found. Your progress will appear here.")
    else:
        st.progress(s["percent"] / 100, text=f"Overall progress: {s['percent']}%")
        if s["average"] is not None:
            st.metric("Average quiz score", f"{s['average']}%")
        progress_page.continue_button(s)
        progress_page.charts(s)
        progress_page.weak_topics(s, "weak_dash")
        st.subheader("Recent activity")
        for r in s["history"][:5]:
            st.text(f"{r['studied']:%d %b, %H:%M}  {r['name']} ({'completed' if r['completed'] else 'in progress'})")
    st.subheader("Previous documents")
    for document in s["documents"][:6]:
        rows = [r for r in s["rows"] if r["doc_id"] == document.document_id]
        detail = f"{sum(r['completed'] for r in rows)} of {len(rows)} topics done" if rows else "not opened yet"
        st.text(f"{document.document_name}: {detail}")


def show(student: dict):
    st.sidebar.title("AI TUTOR")
    choice = st.sidebar.radio("Menu", ["Dashboard", "Upload", "Learn", "Ask doubts", "Progress", "My documents", "Profile"],
                              key="menu")
    st.sidebar.caption(student["email"])
    if st.sidebar.button("Log out"):
        st.session_state.clear()
        if st.user.to_dict().get("is_logged_in"):
            st.logout()
        else:
            st.rerun()
    pages = {"Dashboard": overview, "Upload": documents.upload, "Learn": learn.show,
             "Ask doubts": chat.show, "Progress": progress_page.show, "My documents": documents.history, "Profile": profile_page.show}
    pages[choice](student)