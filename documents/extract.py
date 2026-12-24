"""Turns a document or image into a list of (text, method) pairs, one per page.
method is 'text', 'ocr', 'transcript' or 'none'. Lines starting with '## ' are headings."""
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import pymupdf
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from pptx import Presentation

from documents import audio
from ocr import engine

MIN_TEXT = 20  # a page with fewer characters is treated as scanned


def clean(text: str) -> str:
    lines = (re.sub(r"\s+", " ", line.replace("\x00", "")).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def read_pdf(path: Path, notes: list, progress=None):
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass:
            raise ValueError("This PDF is password-protected. Remove the password and upload it again.")
        raw, sizes = [], Counter()
        for page in pdf:
            lines = []
            for block in page.get_text("dict", sort=True)["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(span["text"] for span in line["spans"]).strip()
                    if text:
                        size = round(max(span["size"] for span in line["spans"]))
                        sizes[size] += len(text)
                        lines.append((text, size))
            raw.append(lines)
        body = sizes.most_common(1)[0][0] if sizes else 0  # the usual text size

        results, ocr_works = [], True
        for number, (page, lines) in enumerate(zip(pdf, raw), start=1):
            text = clean("\n".join(f"## {t}" if s >= body * 1.15 and len(t) < 120 else t for t, s in lines))
            method = "text"
            if len(text) < MIN_TEXT and ocr_works:
                if progress:
                    progress(number, len(raw))
                try:
                    found, warnings = engine.ocr_page(page)
                except engine.OcrError as error:
                    ocr_works = False
                    notes.append(f"OCR could not run: {error}")
                else:
                    notes.extend(f"Page {number}: {w}." for w in warnings)
                    found = clean(found)
                    if len(found) > len(text):
                        text, method = found, "ocr"
            if len(text) < MIN_TEXT and method != "ocr":
                method = "none" if not text else "text"
                if not text and ocr_works:
                    notes.append(f"Page {number}: no readable text found.")
            results.append((text, method))
    return results


def shape_texts(shapes):
    for shape in sorted(shapes, key=lambda s: (s.top or 0, s.left or 0)):
        if shape.shape_type == 6:  # a group of shapes
            yield from shape_texts(shape.shapes)
        elif shape.has_text_frame:
            yield shape.text_frame.text.replace("\v", "\n")
        elif getattr(shape, "has_table", False):
            for row in shape.table.rows:
                yield " | ".join(cell.text for cell in row.cells)


def read_pptx(path: Path, notes: list, progress=None):
    results = []
    for slide in Presentation(path).slides:
        title = slide.shapes.title
        parts = []
        if title is not None and title.text.strip():
            parts.append("## " + " ".join(title.text.split()))
        others = [s for s in slide.shapes if title is None or s.shape_id != title.shape_id]
        parts.extend(shape_texts(others))
        text = clean("\n".join(parts))
        results.append((text, "text" if text else "none"))
    return results


def read_ppt(path: Path, notes: list, progress=None):
    """Old .ppt files are first converted to .pptx with the free LibreOffice."""
    office = shutil.which("soffice") or r"C:\Program Files\LibreOffice\program\soffice.exe"
    if not Path(office).exists():
        raise ValueError("Old .ppt files need LibreOffice. Install it, or save the file as .pptx.")
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(
            [office, "--headless", "--convert-to", "pptx", "--outdir", folder, str(path.resolve())],
            check=True, capture_output=True, timeout=120,
        )
        return read_pptx(Path(folder) / f"{path.stem}.pptx", notes)


def read_docx(path: Path, notes: list, progress=None):
    """Reads paragraphs, headings and tables from a .docx file in document order."""
    document = Document(path)
    parts = []
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            paragraph = Paragraph(child, document)
            text = " ".join(paragraph.text.split())
            if not text:
                continue
            style = (paragraph.style.name if paragraph.style is not None else "") or ""
            if style.startswith("Heading") or style in ("Title", "Subtitle"):
                parts.append("## " + text)
            else:
                parts.append(text)
        elif child.tag == qn("w:tbl"):
            table = Table(child, document)
            for row in table.rows:
                parts.append(" | ".join(" ".join(cell.text.split()) for cell in row.cells))
    text = clean("\n".join(parts))
    return [(text, "text" if text else "none")]


def read_doc(path: Path, notes: list, progress=None):
    """Old .doc files are first converted to .docx with LibreOffice."""
    office = (shutil.which("soffice") or shutil.which("libreoffice")
              or r"C:\Program Files\LibreOffice\program\soffice.exe")
    if not (Path(office).exists() or shutil.which(office)):
        raise ValueError("Old .doc files need LibreOffice. Install it, or save the file as .docx.")
    with tempfile.TemporaryDirectory() as folder:
        try:
            subprocess.run(
                [office, "--headless", "--convert-to", "docx", "--outdir", folder, str(path.resolve())],
                check=True, capture_output=True, timeout=120,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError("Could not read this .doc file. It may be damaged or password-protected.") from error
        converted = Path(folder) / f"{path.stem}.docx"
        if not converted.is_file():
            raise ValueError("Could not read this .doc file. LibreOffice did not produce a .docx file.")
        return read_docx(converted, notes, progress)


def read_png(path: Path, notes: list, progress=None):
    """Reads text from a PNG image using the existing Tesseract OCR engine."""
    if progress:
        progress(1, 1)
    try:
        found, warnings = engine.ocr_image(path)
    except engine.OcrError as error:
        raise ValueError(str(error)) from error
    notes.extend(w[0].upper() + w[1:] + "." for w in warnings)
    text = clean(found)
    return [(text, "ocr" if text else "none")]


READERS = {
    "pdf": read_pdf, "pptx": read_pptx, "ppt": read_ppt,
    "doc": read_doc, "docx": read_docx, "png": read_png,
    "mp3": audio.read_audio, "wav": audio.read_audio, "m4a": audio.read_audio,
}
