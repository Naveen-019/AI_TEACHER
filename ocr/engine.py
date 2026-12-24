"""Runs Tesseract on a PDF page or a PNG image."""
import logging
from pathlib import Path

import pytesseract

from config import settings
from ocr import preprocess


class OcrError(Exception):
    """Tesseract or a language file is missing."""


_ready = False


def check_ready():
    global _ready
    if _ready:
        return
    pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    try:
        installed = pytesseract.get_languages()
    except Exception:
        raise OcrError("Tesseract is not installed, or TESSERACT_CMD in .env is wrong.")
    missing = [lang for lang in settings.OCR_LANGS.split("+") if lang not in installed]
    if missing:
        raise OcrError(f"Tesseract is missing language data: {', '.join(missing)}.")
    _ready = True


def _recognize(image, warnings, label):
    try:
        text = pytesseract.image_to_string(image, lang=settings.OCR_LANGS, timeout=120)
    except Exception:
        logging.exception("OCR failed on a %s", label)
        return "", warnings + [f"OCR failed on this {label}"]
    return text, warnings


def ocr_page(page):
    """Returns (text, warnings). Raises OcrError only when OCR cannot run at all."""
    check_ready()
    image, warnings = preprocess.prepare(page)
    if image is None:
        return "", warnings
    return _recognize(image, warnings, "page")


def ocr_image(path):
    """Returns (text, warnings) for a PNG image. Raises OcrError when OCR cannot run."""
    check_ready()
    try:
        image, warnings = preprocess.prepare_image(Path(path))
    except Exception as error:
        raise OcrError(f"Could not read this image: {error}") from error
    if image is None:
        return "", warnings
    return _recognize(image, warnings, "image")
