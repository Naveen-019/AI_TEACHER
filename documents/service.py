"""Validates, stores and reads documents. Every query checks the student ID."""
import logging
import uuid
from functools import partial
from pathlib import Path

from sqlalchemy import select

from database.connection import SessionLocal
from database.models import DocumentPage, UploadedDocument
from documents import audio
from documents.extract import MIN_TEXT, READERS

ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = 20 * 1024 * 1024
SIGNATURES = {
    "pdf": b"%PDF-", "pptx": b"PK\x03\x04", "ppt": b"\xd0\xcf\x11\xe0",
    "docx": b"PK\x03\x04", "doc": b"\xd0\xcf\x11\xe0", "png": b"\x89PNG\r\n\x1a\n",
}


def add_document(student_id: int, filename: str, data: bytes, progress=None, audio_language=None):
    """Returns (status, notes). Status is 'ready' or 'partial'; notes are warnings."""
    file_type = Path(filename).suffix.lower().lstrip(".")
    if file_type not in SIGNATURES and file_type not in audio.AUDIO_TYPES:
        raise ValueError("Upload a PDF, PPT, PPTX, DOC, DOCX, PNG, MP3, WAV or M4A file.")
    if not data:
        raise ValueError("This file is empty.")
    if len(data) > MAX_BYTES:
        raise ValueError("The file is larger than 20 MB.")
    if file_type in SIGNATURES:
        valid = data.startswith(SIGNATURES[file_type])
    else:
        valid = audio.matches_signature(file_type, data)
    if not valid:
        raise ValueError("The file is damaged, password-protected, or not really this type.")

    # A random name stops one upload overwriting another or escaping the folder
    path = ROOT / "uploads" / str(student_id) / f"{uuid.uuid4().hex}.{file_type}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    saved, notes = False, []
    try:
        try:
            reader = (partial(audio.read_audio, language=audio_language)
                      if file_type in audio.AUDIO_TYPES else READERS[file_type])
            pages = reader(path, notes, progress)
        except ValueError:
            raise
        except Exception:
            logging.exception("Could not read %s", path.name)
            raise ValueError("Could not read this file. It may be damaged.")
        if not pages:
            raise ValueError("This document has no pages.")
        if not any(len(text) >= MIN_TEXT for text, _ in pages):
            detail = " ".join(notes[:2])
            raise ValueError(f"No readable text was found in this document. {detail}")
        status = "partial" if any(method == "none" for _, method in pages) else "ready"
        with SessionLocal() as db:
            document = UploadedDocument(
                student_id=student_id, document_name=filename[-255:], file_type=file_type,
                file_path=path.relative_to(ROOT).as_posix(), processing_status=status,
            )
            db.add(document)
            db.flush()  # gives us the new document_id
            db.add_all(
                DocumentPage(document_id=document.document_id, page_number=number,
                             extracted_text=text, extraction_method=method)
                for number, (text, method) in enumerate(pages, start=1)
            )
            db.commit()
        saved = True
        return status, notes
    finally:
        if not saved:
            path.unlink(missing_ok=True)


def list_documents(student_id: int):
    query = (select(UploadedDocument).where(UploadedDocument.student_id == student_id)
             .order_by(UploadedDocument.document_id.desc()))
    with SessionLocal() as db:
        return db.scalars(query).all()


def get_pages(student_id: int, document_id: int):
    query = (select(DocumentPage)
             .join(UploadedDocument, UploadedDocument.document_id == DocumentPage.document_id)
             .where(UploadedDocument.student_id == student_id,
                    DocumentPage.document_id == document_id)
             .order_by(DocumentPage.page_number))
    with SessionLocal() as db:
        return db.scalars(query).all()


def get_file_bytes(student_id: int, document_id: int):
    """Returns the stored file only when it belongs to this student."""
    query = select(UploadedDocument).where(
        UploadedDocument.document_id == document_id, UploadedDocument.student_id == student_id)
    with SessionLocal() as db:
        document = db.scalar(query)
    if document is None:
        return None
    path = (ROOT / document.file_path).resolve()
    if not path.is_relative_to((ROOT / "uploads").resolve()) or not path.is_file():
        return None
    return path.read_bytes()


def delete_document(student_id: int, document_id: int):
    """Deletes the file and, through MySQL cascades, everything saved for it."""
    with SessionLocal() as db:
        document = db.scalar(select(UploadedDocument).where(
            UploadedDocument.document_id == document_id, UploadedDocument.student_id == student_id))
        if document is None:
            raise ValueError("Document not found.")
        path = (ROOT / document.file_path).resolve()
        db.delete(document)
        db.commit()
    if path.is_relative_to((ROOT / "uploads").resolve()):
        path.unlink(missing_ok=True)