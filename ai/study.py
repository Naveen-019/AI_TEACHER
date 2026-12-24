"""Summary and MCQ quiz for one topic. One AI request makes both; they are saved and reused."""
import json
import random

from progress import tracker
from sqlalchemy import select

from ai import llm
from ai.teacher import LANGUAGES
from database.connection import SessionLocal
from database.models import (DocumentTopic, QuizQuestion, QuizResult, TopicExplanation,
                             UploadedDocument)
from documents import service

PROMPT = """Prepare revision material for the topic "{topic}" in {language}, using only the material below.
Reply as {{"summary": {{"short": "2 or 3 sentences", "definitions": [{{"term": "...", "meaning": "..."}}],
"key_points": ["..."], "concepts": ["..."], "examples": ["..."]}},
"questions": [{{"question": "...", "options": ["...", "...", "...", "..."], "correct": 0, "explanation": "..."}}]}}
Rules: very simple words; 3 to 5 key points; exactly 5 multiple-choice questions; each has 4 different
options and one correct answer; "correct" is the position (0 to 3) of the right option; the explanation
is short and simple; do not invent facts; use an empty list when nothing applies.

Material:
{material}"""


def as_list(value):
    return value if isinstance(value, list) else []


def clean_summary(data) -> dict:
    s = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    texts = lambda key: [str(x).strip() for x in as_list(s.get(key)) if str(x).strip()][:6]
    definitions = [{"term": str(d.get("term", "")).strip(), "meaning": str(d.get("meaning", "")).strip()}
                   for d in as_list(s.get("definitions")) if isinstance(d, dict) and str(d.get("term", "")).strip()]
    return {"short": str(s.get("short", "")).strip(), "definitions": definitions[:6],
            "key_points": texts("key_points"), "concepts": texts("concepts"), "examples": texts("examples")}


def clean_questions(data) -> list:
    out = []
    for q in as_list(data.get("questions")):
        if not isinstance(q, dict):
            continue
        options = [str(o).strip()[:500] for o in as_list(q.get("options"))]
        question = str(q.get("question", "")).strip()
        try:
            correct = int(q.get("correct"))
        except (TypeError, ValueError):
            continue
        if (not question or len(options) != 4 or not all(options)
                or len({o.lower() for o in options}) < 4 or not 0 <= correct <= 3):
            continue
        order = random.sample(range(4), 4)  # shuffle so the answer is not always first
        out.append({"question": question, "options": [options[i] for i in order],
                    "correct": order.index(correct), "explanation": str(q.get("explanation", "")).strip()})
    return out[:5]


def check_owner(db, student_id: int, topic_id: int):
    topic = db.scalar(select(DocumentTopic)
                      .join(UploadedDocument, UploadedDocument.document_id == DocumentTopic.document_id)
                      .where(DocumentTopic.topic_id == topic_id, UploadedDocument.student_id == student_id))
    if topic is None:
        raise ValueError("Topic not found.")


def lesson_row(db, topic_id: int, language: str):
    row = db.scalar(select(TopicExplanation).where(
        TopicExplanation.topic_id == topic_id, TopicExplanation.language == language))
    if row is None:
        raise ValueError("Open the lesson first.")
    return row


def has_quiz(db, topic_id: int, language: str) -> bool:
    return db.scalar(select(QuizQuestion.question_id).where(
        QuizQuestion.topic_id == topic_id, QuizQuestion.language == language).limit(1)) is not None


def prepare(student_id: int, topic, language: str):
    """Makes the summary and quiz once, then reuses them."""
    with SessionLocal() as db:
        check_owner(db, student_id, topic.topic_id)
        if lesson_row(db, topic.topic_id, language).summary and has_quiz(db, topic.topic_id, language):
            return
    start, end = (int(n) for n in topic.page_references.split("-"))
    pages = service.get_pages(student_id, topic.document_id)
    material = "\n".join(f"[Page {p.page_number}]\n{p.extracted_text}"
                         for p in pages if start <= p.page_number <= end)[:12000]
    data = llm.ask_json(PROMPT.format(topic=topic.topic_name, language=LANGUAGES[language], material=material))
    summary, questions = clean_summary(data), clean_questions(data)
    if not summary["short"] or len(questions) < 3:
        raise llm.AiError("The AI did not prepare a proper summary and quiz. Please try again.")
    with SessionLocal() as db:
        lesson_row(db, topic.topic_id, language).summary = json.dumps(summary, ensure_ascii=False)
        if not has_quiz(db, topic.topic_id, language):
            db.add_all(QuizQuestion(
                topic_id=topic.topic_id, language=language, question=q["question"],
                option_a=q["options"][0], option_b=q["options"][1], option_c=q["options"][2],
                option_d=q["options"][3], correct_option="abcd"[q["correct"]],
                explanation=q["explanation"]) for q in questions)
        db.commit()


def get_summary(student_id: int, topic_id: int, language: str) -> dict:
    with SessionLocal() as db:
        check_owner(db, student_id, topic_id)
        return json.loads(lesson_row(db, topic_id, language).summary)


def get_questions(student_id: int, topic_id: int, language: str) -> list:
    with SessionLocal() as db:
        check_owner(db, student_id, topic_id)
        rows = db.scalars(select(QuizQuestion).where(
            QuizQuestion.topic_id == topic_id, QuizQuestion.language == language)
            .order_by(QuizQuestion.question_id)).all()
    return [{"id": r.question_id, "question": r.question,
             "options": [r.option_a, r.option_b, r.option_c, r.option_d],
             "correct": "abcd".index(r.correct_option), "explanation": r.explanation or ""} for r in rows]


def grade(student_id: int, topic_id: int, language: str, answers: dict) -> dict:
    """answers maps a question id to the chosen option position (0 to 3). Saves the score."""
    questions = get_questions(student_id, topic_id, language)
    if not questions:
        raise ValueError("This quiz is not ready.")
    details = [{**q, "chosen": answers.get(q["id"]), "is_correct": answers.get(q["id"]) == q["correct"]}
               for q in questions]
    right = sum(d["is_correct"] for d in details)
    score = round(right * 100 / len(details), 2)
    with SessionLocal() as db:
        db.add(QuizResult(student_id=student_id, topic_id=topic_id, score=score))
        db.commit()
        tracker.mark(student_id, topic_id, completed=True)
    return {"right": right, "total": len(details), "score": score, "details": details}


def has_result(student_id: int, topic_id: int) -> bool:
    with SessionLocal() as db:
        return db.scalar(select(QuizResult.result_id).where(
            QuizResult.student_id == student_id, QuizResult.topic_id == topic_id).limit(1)) is not None