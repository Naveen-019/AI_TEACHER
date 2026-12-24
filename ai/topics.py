"""Finds the topics of a document, in order, and saves them."""
from sqlalchemy import select

from ai import llm
from database.connection import SessionLocal
from database.models import DocumentTopic
from documents import service

PROMPT = """Split this study material into topics for teaching, in the original order.
Rules: no duplicate topics; a topic covering more than 5 pages must be split into smaller topics;
together the topics must cover every page; names are short and in the language of the material.
Reply as {"topics": [{"name": "...", "start": 1, "end": 2}]} where start and end are page numbers.

Material:
"""


def fallback(pages):
    """Used when the AI gives no usable list: groups of 3 pages, named by a heading."""
    out = []
    for i in range(0, len(pages), 3):
        chunk = pages[i:i + 3]
        first, last = chunk[0].page_number, chunk[-1].page_number
        name = next((line[3:] for p in chunk for line in p.extracted_text.splitlines()
                     if line.startswith("## ")), f"Pages {first}-{last}")
        out.append((name, first, last))
    return out


def find(pages):
    per_page = max(150, 40000 // len(pages))
    material = "\n".join(f"[Page {p.page_number}] {p.extracted_text[:per_page]}" for p in pages)
    first, last = pages[0].page_number, pages[-1].page_number
    found, seen = [], set()
    for item in llm.ask_json(PROMPT + material).get("topics", []):
        try:
            name = str(item["name"]).strip()
            start = max(first, min(last, int(item["start"])))
            end = max(start, min(last, int(item["end"])))
        except (KeyError, TypeError, ValueError):
            continue
        if name and name.lower() not in seen:
            seen.add(name.lower())
            found.append((name, start, end))
    return found or fallback(pages)


def get_topics(student_id: int, document_id: int):
    pages = service.get_pages(student_id, document_id)  # also checks the document is yours
    if not pages:
        raise ValueError("Document not found.")
    with SessionLocal() as db:
        rows = db.scalars(select(DocumentTopic).where(DocumentTopic.document_id == document_id)
                          .order_by(DocumentTopic.topic_order)).all()
        if rows:
            return rows
        rows = [DocumentTopic(document_id=document_id, topic_name=name[:255], topic_order=i,
                              page_references=f"{a}-{b}")
                for i, (name, a, b) in enumerate(find(pages), start=1)]
        db.add_all(rows)
        db.commit()
        return rows