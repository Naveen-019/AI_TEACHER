"""Answers a student's doubts using their own document first."""
import json
import re

from sqlalchemy import select

from ai import llm
from database.connection import SessionLocal
from database.models import ChatMessage
from documents import service

LANGUAGES = {"en": "English", "te": "Telugu (తెలుగు)"}
SPLIT = re.compile(r"[\s.,;:!?()\[\]{}\"'“”‘’/\\|–—-]+")

PROMPT = """A student asks a doubt about their study document. Answer in {language}, in very simple words,
like a friendly teacher. Give a small example when it helps.
Fill three fields:
- "document_answer": what the material below says about the question, using only the material.
  Use "" if the material does not cover the question.
- "pages": the page numbers (integers) you used for document_answer.
- "extra": use "" whenever document_answer answers the question. Fill it only for the part the
  material leaves unanswered, with short general knowledge about that missing part. Never repeat
  the document answer, and never add a closing remark or comparison.
Reply as {{"document_answer": "...", "pages": [1], "extra": ""}}.

Earlier conversation:
{history}

Question: {question}

Material:
{material}"""


def stems(text: str) -> set:
    """Rough word roots (first 5 letters) so endings do not stop a match."""
    return {word[:5] for word in SPLIT.split(text.lower()) if len(word) > 2}


def retrieve(pages, question: str, limit: int = 4):
    wanted = stems(question)
    scored = [(len(wanted & stems(p.extracted_text)), p) for p in pages]
    best = [p for score, p in sorted(scored, key=lambda item: -item[0])[:limit] if score > 0]
    return sorted(best or pages[:limit], key=lambda p: p.page_number)


def load_history(student_id: int, document_id: int, limit: int = 50):
    query = (select(ChatMessage)
             .where(ChatMessage.student_id == student_id, ChatMessage.document_id == document_id)
             .order_by(ChatMessage.chat_id.desc()).limit(limit))
    with SessionLocal() as db:
        rows = list(reversed(db.scalars(query).all()))
    out = []
    for row in rows:
        try:
            result = json.loads(row.answer)
        except ValueError:
            result = {"document_answer": row.answer, "pages": [], "extra": ""}
        out.append((row.question, result))
    return out


def ask(student_id: int, document_id: int, question: str, language: str) -> dict:
    question = question.strip()[:1000]
    if not question:
        raise ValueError("Type a question first.")
    pages = service.get_pages(student_id, document_id)  # also checks the document is yours
    if not pages:
        raise ValueError("Document not found.")
    earlier = load_history(student_id, document_id, 4)
    search = question
    if earlier and len(question.split()) < 10:  # a short follow-up: include the last questions
        search = " ".join(q for q, _ in earlier[-2:]) + " " + question
    chosen = retrieve(pages, search, 5)
    material = "\n".join(f"[Page {p.page_number}]\n{p.extracted_text[:3000]}" for p in chosen)
    history = "\n".join(
        f"Student: {q}\nTeacher: {(r['document_answer'] + ' ' + r['extra'])[:500]}"
        for q, r in earlier) or "None"

    data = llm.ask_json(PROMPT.format(language=LANGUAGES[language], history=history,
                                      question=question, material=material))
    allowed = {p.page_number for p in chosen}
    used = set()
    for number in data.get("pages") or []:
        try:
            used.add(int(number))
        except (TypeError, ValueError):
            pass
    result = {"document_answer": str(data.get("document_answer") or "").strip(),
              "pages": sorted(used & allowed),
              "extra": str(data.get("extra") or "").strip()}
    if not result["document_answer"] and not result["extra"]:
        raise llm.AiError("The AI did not write an answer. Please try again.")

    with SessionLocal() as db:
        db.add(ChatMessage(student_id=student_id, document_id=document_id, question=question,
                           answer=json.dumps(result, ensure_ascii=False)))
        db.commit()
    return result