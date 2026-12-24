"""Doubt clarification chat."""
import streamlit as st
from ai import chat
from ai.llm import AiError
from documents import service


def show_answer(result: dict, word: str):
    if result["document_answer"]:
        st.markdown(result["document_answer"])
        if result["pages"]:
            st.caption(f"From your document: {word} " + ", ".join(map(str, result["pages"])))
    if result["extra"]:
        st.info("**Additional information (not from your document)**\n\n" + result["extra"])


def show(student: dict):
    st.header("Ask your doubts")
    documents = service.list_documents(student["id"])
    if not documents:
        st.info("Upload a document first.")
        return
    document = st.selectbox("Document", documents, format_func=lambda d: d.document_name)
    language = st.radio("Answer language", ["en", "te"], horizontal=True,
                        format_func=lambda code: "English" if code == "en" else "తెలుగు")
    word = document.unit

    for question, result in chat.load_history(student["id"], document.document_id):
        st.chat_message("user").write(question)
        show_answer(result, word)
    if not st.session_state.get("seen_chat_hint"):
        st.caption("Type your doubt below. You can write in English or Telugu.")

    question = st.chat_input("Ask a question about this document")
    if question:
        st.session_state.seen_chat_hint = True
        st.chat_message("user").write(question)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Your teacher is thinking..."):
                    result = chat.ask(student["id"], document.document_id, question, language)
                show_answer(result, word)
            except (AiError, ValueError) as error:
                st.error(str(error))