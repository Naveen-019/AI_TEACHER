"""Registration, login and account rules."""
import re
import time

import bcrypt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database.connection import SessionLocal
from database.models import Student

FAILS: dict[str, list[float]] = {}  # recent wrong passwords per email, kept in memory
MAX_FAILS, WINDOW = 5, 300


def check_name(name: str) -> str:
    name = name.strip()
    if not name or len(name) > 100:
        raise ValueError("Enter your name (up to 100 characters).")
    return name


def check_password(password: str):
    if len(password) < 8 or len(password.encode()) > 72:  # bcrypt stops at 72 bytes
        raise ValueError("Password must be 8 to 72 characters (fewer for Telugu letters).")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def register(name: str, email: str, password: str) -> Student:
    name, email = check_name(name), email.strip().lower()
    if len(email) > 255 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter a valid email address.")
    check_password(password)
    student = Student(name=name, email=email, password_hash=hash_password(password))
    with SessionLocal() as db:
        db.add(student)
        try:
            db.commit()
        except IntegrityError:
            raise ValueError("This email is already registered. Please log in.")
    return student


def login(email: str, password: str) -> Student:
    email, now = email.strip().lower(), time.time()
    if len(FAILS) > 1000:
        FAILS.clear()
    recent = [t for t in FAILS.get(email, []) if now - t < WINDOW]
    if len(recent) >= MAX_FAILS:
        FAILS[email] = recent
        raise ValueError("Too many wrong attempts. Please wait 5 minutes and try again.")
    with SessionLocal() as db:
        student = db.scalar(select(Student).where(Student.email == email))
    ok = (
        student is not None
        and student.password_hash is not None
        and len(password.encode()) <= 72
        and bcrypt.checkpw(password.encode(), student.password_hash.encode())
    )
    if not ok:
        FAILS[email] = recent + [now]
        raise ValueError("Wrong email or password.")
    FAILS.pop(email, None)
    return student


def google_login(sub: str, email: str, name: str) -> Student:
    """Find or create the student for a Google account with a verified email."""
    email = email.lower()
    with SessionLocal() as db:
        student = db.scalar(select(Student).where(Student.google_sub == sub))
        if student is None:
            student = db.scalar(select(Student).where(Student.email == email))
            if student is None:
                student = Student(name=name[:100], email=email)
                db.add(student)
            # Sign-up does not verify emails, so someone else may have set this
            # password. Google proves ownership, so the old password is removed.
            student.password_hash = None
            student.google_sub = sub
            db.commit()
    return student


def account_info(student_id: int) -> dict:
    with SessionLocal() as db:
        student = db.get(Student, student_id)
    if student is None:
        raise ValueError("Account not found.")
    return {"has_password": bool(student.password_hash), "google": bool(student.google_sub),
            "created": student.created_at}


def update_name(student_id: int, name: str) -> str:
    name = check_name(name)
    with SessionLocal() as db:
        student = db.get(Student, student_id)
        if student is None:
            raise ValueError("Account not found.")
        student.name = name
        db.commit()
    return name


def change_password(student_id: int, current: str, new: str):
    check_password(new)
    with SessionLocal() as db:
        student = db.get(Student, student_id)
        if student is None:
            raise ValueError("Account not found.")
        if student.password_hash:  # Google-only accounts have none to check
            if not current or len(current.encode()) > 72 or not bcrypt.checkpw(
                    current.encode(), student.password_hash.encode()):
                raise ValueError("Your current password is wrong.")
        student.password_hash = hash_password(new)
        db.commit()