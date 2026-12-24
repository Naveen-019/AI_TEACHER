"""Upload page and document history page."""
from pathlib import Path

import streamlit as st
from documents import service

FORMATS = ["pdf", "ppt", "pptx", "doc", "docx", "png", "mp3", "wav", "m4a"]
AUDIO_MIME = {"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4"}
TRANSCRIPTION_LANGUAGES = {"Auto-detect": None, "English": "en", "Telugu": "te"}


def upload(student: dict):
    st.header("Upload a document")
    file = st.file_uploader(
        "PDF, PPT, PPTX, DOC, DOCX, PNG, MP3, WAV or M4A, up to 20 MB", type=FORMATS)
    file_type = Path(file.name).suffix.lower().lstrip(".") if file else ""
    audio_language = None
    if file_type in AUDIO_MIME:
        choice = st.radio("Transcription language", list(TRANSCRIPTION_LANGUAGES), horizontal=True)
        audio_language = TRANSCRIPTION_LANGUAGES[choice]
    if file and st.button("Process document", type="primary"):
        data = file.getvalue()
        with st.status("Reading your document...") as box:
            def report(i, n):
                if file_type == "png":
                    label = "Running OCR on your image..."
                elif file_type in AUDIO_MIME:
                    label = f"Transcribing audio part {i} of {n}..."
                else:
                    label = f"Scanned page found. Running OCR on page {i} of {n}..."
                box.update(label=label)
            try:
                status, notes = service.add_document(
                    student["id"], file.name, data, progress=report,
                    audio_language=audio_language,
                )
            except ValueError as error:
                box.update(label="Upload failed", state="error")
                st.error(str(error))
                return
            box.update(label="Document saved", state="complete")
        for note in notes:
            st.warning(note)
        if status == "ready":
            st.success("Done. Open it under My documents.")
        else:
            st.warning("Saved, but some pages have no readable text.")
        if file_type in AUDIO_MIME:
            st.subheader("Original audio")
            st.audio(data, format=AUDIO_MIME[file_type])
        uploaded = service.list_documents(student["id"])
        pages = service.get_pages(student["id"], uploaded[0].document_id) if uploaded else []
        if pages:
            heading = ("OCR text" if file_type == "png" else
                       "Transcript" if file_type in AUDIO_MIME else "Extracted text")
            st.subheader(heading)
            for page in pages:
                st.text(page.extracted_text or "No readable text found.")


def history(student: dict):
    st.header("My documents")
    documents = service.list_documents(student["id"])
    if not documents:
        st.info("No documents yet. Use Upload to add your first one.")
        return
    chosen = st.selectbox(
        "Open a document", documents,
        format_func=lambda d: f"{d.document_name} ({d.upload_date:%d %b %Y, %H:%M})",
    )
    pages = service.get_pages(student["id"], chosen.document_id)
    word = chosen.unit
    if chosen.file_type == "png":
        st.caption("Text read from this image with OCR (English and Telugu) may contain mistakes.")
    elif chosen.file_type in AUDIO_MIME:
        st.caption("Transcript made with Groq Whisper (English and Telugu) may contain mistakes.")
    else:
        st.caption(f"{len(pages)} {word.lower()}(s). Lines starting with ## are headings. "
                   "Pages marked OCR were read from images and may contain mistakes.")
    content = service.get_file_bytes(student["id"], chosen.document_id)
    if content:
        if chosen.file_type in AUDIO_MIME:
            st.audio(content, format=AUDIO_MIME[chosen.file_type])
        elif chosen.file_type == "png":
            st.image(content, caption=chosen.document_name)
    for page in pages:
        tag = (" (OCR)" if page.extraction_method == "ocr" else
               " (Transcript)" if page.extraction_method == "transcript" else "")
        label = f"{word.title()} {page.page_number}{tag}"
        with st.expander(label, expanded=page.page_number == 1):
            st.text(page.extracted_text or "No readable text on this page.")

    with st.expander("Delete this document"):
        st.warning("This removes the file, its lessons, quizzes, chats and progress. It cannot be undone.")
        sure = st.checkbox("I understand", key=f"sure_{chosen.document_id}")
        if st.button("Delete document", disabled=not sure, key=f"delete_{chosen.document_id}"):
            try:
                service.delete_document(student["id"], chosen.document_id)
            except ValueError as error:
                st.error(str(error))
            else:
                st.rerun()
