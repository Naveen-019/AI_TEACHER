"""Turns PDF pages and PNG images into clean grayscale images for Tesseract."""
import re

import cv2
import numpy as np
import pymupdf
import pytesseract
from PIL import Image, ImageOps

from config import settings

DPI = 300
MIN_OCR_SIDE = 1600
MAX_OCR_SIDE = 4000


def render(page):
    zoom = min(DPI / 72, 4000 / max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    rows = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)
    return rows[:, : pix.width].copy()


def flatten(gray):
    """Evens out uneven light, shadows and patterned backgrounds (photos of paper)."""
    small = cv2.resize(gray, None, fx=0.1, fy=0.1, interpolation=cv2.INTER_AREA)
    background = cv2.medianBlur(small, 21)
    background = cv2.resize(background, (gray.shape[1], gray.shape[0]))
    return cv2.divide(gray, background, scale=255)


def fix_orientation(gray):
    """Turns pages that are sideways or upside down. Skips if Tesseract is unsure."""
    try:
        info = pytesseract.image_to_osd(gray)
        angle = int(re.search(r"Rotate: (\d+)", info).group(1))
        confidence = float(re.search(r"Orientation confidence: ([\d.]+)", info).group(1))
    except Exception:
        return gray
    if confidence < 2:
        return gray
    turns = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
    return cv2.rotate(gray, turns[angle]) if angle in turns else gray


def best_rotation(gray):
    """Turns a sideways or upside-down image upright, even when OSD has too little text."""
    turns = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
             270: cv2.ROTATE_90_COUNTERCLOCKWISE}
    try:
        info = pytesseract.image_to_osd(gray)
        angle = int(re.search(r"Rotate: (\d+)", info).group(1))
        confidence = float(re.search(r"Orientation confidence: ([\d.]+)", info).group(1))
        if confidence >= 2 and angle in turns:
            return cv2.rotate(gray, turns[angle])
    except Exception:
        pass
    best, best_score = gray, -1.0
    for angle in (0, 90, 180, 270):
        candidate = gray if angle == 0 else cv2.rotate(gray, turns[angle])
        try:
            data = pytesseract.image_to_data(
                candidate, lang=settings.OCR_LANGS,
                output_type=pytesseract.Output.DICT, timeout=30,
            )
        except Exception:
            continue
        scores = [float(c) for c, t in zip(data["conf"], data["text"])
                  if t.strip() and float(c) >= 0]
        score = (sum(scores) / len(scores)) * min(len(scores), 20) if scores else -1.0
        if score > best_score:
            best, best_score = candidate, score
    return best


def deskew(gray):
    """Straightens a slightly tilted page by trying small angles and keeping the best."""
    small = cv2.resize(gray, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    ink = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    h, w = ink.shape

    def score(angle):  # straight text lines give sharp peaks in the row sums
        matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        return np.var(cv2.warpAffine(ink, matrix, (w, h)).sum(axis=1))

    best = max(np.arange(-8, 8.1, 0.5), key=score)
    if abs(best) < 0.5:
        return gray
    height, width = gray.shape
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), best, 1)
    return cv2.warpAffine(gray, matrix, (width, height), flags=cv2.INTER_CUBIC, borderValue=255)


def load_image(path):
    """Reads a PNG as an 8-bit grayscale array, compositing transparency on white."""
    with Image.open(path) as img:
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            img = background
        return np.array(ImageOps.grayscale(img), dtype=np.uint8)


def upscale(gray):
    height, width = gray.shape
    longest = max(height, width)
    if longest >= MIN_OCR_SIDE:
        return gray
    scale = min(MIN_OCR_SIDE / longest, MAX_OCR_SIDE / longest)
    return cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)


def sharpen(gray):
    blur = cv2.GaussianBlur(gray, (0, 0), 1.2)
    return cv2.addWeighted(gray, 1.6, blur, -0.6, 0)


def prepare_gray(gray, label="page", orient=True):
    if gray.std() < 5:
        return None, [f"this {label} is empty"]
    warnings = []
    if cv2.Laplacian(gray, cv2.CV_64F).var() < 30:
        warnings.append(f"this {label} looks blurry, so the text may be wrong")
    gray = flatten(cv2.medianBlur(gray, 3))
    return deskew(fix_orientation(gray) if orient else gray), warnings


def prepare(page):
    """Returns (image, warnings). The image is None for an empty page."""
    return prepare_gray(render(page))


def prepare_image(path):
    """Prepares a PNG for OCR: rotates, upscales and sharpens when needed."""
    gray = load_image(path)
    if gray.size == 0 or gray.std() < 5:
        return None, ["this image is empty"]
    blurry = cv2.Laplacian(gray, cv2.CV_64F).var() < 100
    gray = upscale(gray)
    if blurry:
        gray = sharpen(gray)
    return prepare_gray(best_rotation(gray), "image", orient=False)
