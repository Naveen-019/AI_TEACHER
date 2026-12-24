"""Learning progress: what a student has studied, completed and scored."""
from statistics import mean

from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert

from database.connection import SessionLocal
from database.models import DocumentTopic, LearningProgress, QuizResult, UploadedDocument

WEAK_BELOW = 60  # a topic whose latest quiz score is under this is "weak"


def mark(student_id: int, topic_id: int, completed: bool = False):
    """Records that the student studied a topic, and finished it when completed=True."""
    with SessionLocal() as db:
        document_id = db.scalar(
            select(DocumentTopic.document_id)
            .join(UploadedDocument, UploadedDocument.document_id == DocumentTopic.document_id)
            .where(DocumentTopic.topic_id == topic_id, UploadedDocument.student_id == student_id))
        if document_id is None:  # not this student's topic
            return
        row = insert(LearningProgress).values(
            student_id=student_id, document_id=document_id, topic_id=topic_id,
            is_completed=completed, last_studied=func.now())
        changes = {"last_studied": func.now()}
        if completed:
            changes["is_completed"] = True
        db.execute(row.on_duplicate_key_update(**changes))
        db.commit()


def resume_index(student_id: int, document_id: int, items) -> int:
    """Position of the topic to open: where the student stopped, or the next one if it was finished."""
    with SessionLocal() as db:
        last = db.scalar(select(LearningProgress).where(
            LearningProgress.student_id == student_id, LearningProgress.document_id == document_id)
            .order_by(LearningProgress.last_studied.desc()).limit(1))
    if last is None:
        return 0
    for position, topic in enumerate(items):
        if topic.topic_id == last.topic_id:
            return min(position + 1, len(items) - 1) if last.is_completed else position
    return 0


def stats(student_id: int) -> dict:
    with SessionLocal() as db:
        topics = db.execute(
            select(DocumentTopic, UploadedDocument.document_name)
            .join(UploadedDocument, UploadedDocument.document_id == DocumentTopic.document_id)
            .where(UploadedDocument.student_id == student_id)
            .order_by(UploadedDocument.document_id, DocumentTopic.topic_order)).all()
        progress = {p.topic_id: p for p in db.scalars(
            select(LearningProgress).where(LearningProgress.student_id == student_id))}
        results = db.scalars(select(QuizResult).where(QuizResult.student_id == student_id)
                             .order_by(QuizResult.attempt_date, QuizResult.result_id)).all()
        documents = db.scalars(select(UploadedDocument).where(UploadedDocument.student_id == student_id)
                               .order_by(UploadedDocument.document_id.desc())).all()

    latest = {r.topic_id: float(r.score) for r in results}  # the last attempt wins
    rows = []
    for topic, doc_name in topics:
        p = progress.get(topic.topic_id)
        rows.append({"topic_id": topic.topic_id, "name": topic.topic_name, "doc_id": topic.document_id,
                     "doc_name": doc_name, "order": topic.topic_order,
                     "completed": bool(p and p.is_completed),
                     "studied": p.last_studied if p else None, "score": latest.get(topic.topic_id)})
    names = {t.topic_id: t.topic_name for t, _ in topics}
    history = sorted((r for r in rows if r["studied"]), key=lambda r: r["studied"], reverse=True)
    resume = None
    if history:
        last = history[0]
        following = next((r for r in rows if r["doc_id"] == last["doc_id"] and r["order"] == last["order"] + 1), None)
        resume = following if last["completed"] and following else last
    done = sum(r["completed"] for r in rows)
    return {
        "rows": rows, "total": len(rows), "done": done,
        "percent": round(done * 100 / len(rows)) if rows else 0,
        "average": round(mean(latest.values())) if latest else None,
        "weak": [r for r in rows if r["score"] is not None and r["score"] < WEAK_BELOW],
        "history": history[:8], "resume": resume, "documents": documents,
        "attempts": [(r.attempt_date, names.get(r.topic_id, "Topic"), float(r.score)) for r in results],
    }