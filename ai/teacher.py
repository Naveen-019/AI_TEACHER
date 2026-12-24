"""Writes a lesson for one topic in English or Telugu and remembers it."""
import json
import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ai import llm
from database.connection import SessionLocal
from database.models import TopicExplanation
from documents import service

LANGUAGES = {"en": "English", "te": "Telugu (తెలుగు)"}

PROMPT = """Teach the topic "{topic}" to a student like a friendly classroom teacher, in {language}.
Rules: use very simple words; explain step by step; give one real-life example that fits the material;
use only facts found in the material and do not invent anything.
Diagram: if a process, cycle, hierarchy or relationship would help, give a Graphviz DOT diagram
(digraph, at most 12 nodes, short double-quoted labels in {language}); otherwise use an empty string.
Reply as {{"explanation": "...", "example": "...", "diagram": "..."}}.

Material:
{material}"""


def clean_diagram(dot) -> str:
    dot = re.sub(r"```\w*", "", str(dot or "")).strip()
    ok = re.match(r"(di)?graph\b", dot) and len(dot) < 3000 and not re.search(r"<|href|URL", dot, re.I)
    return dot if ok else ""


def get_lesson(student_id: int, topic, language: str) -> dict:
    with SessionLocal() as db:
        saved = db.scalar(select(TopicExplanation).where(
            TopicExplanation.topic_id == topic.topic_id, TopicExplanation.language == language))
    if saved:
        return json.loads(saved.explanation)

    start, end = (int(n) for n in topic.page_references.split("-"))
    pages = service.get_pages(student_id, topic.document_id)
    material = "\n".join(f"[Page {p.page_number}]\n{p.extracted_text}"
                         for p in pages if start <= p.page_number <= end)[:12000]
    data = llm.ask_json(PROMPT.format(topic=topic.topic_name, language=LANGUAGES[language],
                                      material=material))
    if not str(data.get("explanation", "")).strip():
        raise llm.AiError("The AI did not write a lesson. Please try again.")
    lesson = {"explanation": str(data["explanation"]), "example": str(data.get("example", "")),
              "diagram": clean_diagram(data.get("diagram"))}
    with SessionLocal() as db:
        db.add(TopicExplanation(topic_id=topic.topic_id, language=language,
                                explanation=json.dumps(lesson, ensure_ascii=False)))
        try:
            db.commit()
        except IntegrityError:  # another click saved it first
            pass
    return lesson
STORY = """Turn the topic "{topic}" into a short explainer video script in {language}, for a student.
Make 3 to 5 scenes. Each scene shows ONE idea as a sequence of 2 to 5 steps that appear one after
another on screen as connected boxes (a process, cycle, hierarchy or cause and effect).
For every step give: "say" (one short, simple sentence the narrator speaks, under 25 words),
"label" (the box text, at most 4 words) and "note" (at most 8 words, or "").
Each scene has "title" (1 to 3 words) and "subtitle" (a few words). Use only facts from the material
and do not invent anything. Keep the scenes in the order of the material.
Reply as {{"scenes": [{{"title": "...", "subtitle": "...", "steps": [{{"say": "...", "label": "...", "note": ""}}]}}]}}.

Material:
{material}"""


def clean_storyboard(data) -> list:
    scenes = []
    raw = data.get("scenes")
    for scene in (raw if isinstance(raw, list) else [])[:5]:
        if not isinstance(scene, dict):
            continue
        steps = []
        raw_steps = scene.get("steps")
        for step in (raw_steps if isinstance(raw_steps, list) else [])[:5]:
            if not isinstance(step, dict):
                continue
            say, label = str(step.get("say") or "").strip()[:300], str(step.get("label") or "").strip()[:40]
            if say and label:
                steps.append({"say": say, "label": label, "note": str(step.get("note") or "").strip()[:60]})
        if steps:
            scenes.append({"title": str(scene.get("title") or "").strip()[:40],
                           "subtitle": str(scene.get("subtitle") or "").strip()[:80], "steps": steps})
    return scenes


def _row(db, topic_id: int, language: str):
    return db.scalar(select(TopicExplanation).where(
        TopicExplanation.topic_id == topic_id, TopicExplanation.language == language))


def get_storyboard(student_id: int, topic, language: str) -> list:
    """The video script for a topic. Made once, then saved with the lesson."""
    get_lesson(student_id, topic, language)  # makes sure the lesson exists
    with SessionLocal() as db:
        saved = json.loads(_row(db, topic.topic_id, language).explanation)
    if saved.get("storyboard"):
        return saved["storyboard"]
    start, end = (int(n) for n in topic.page_references.split("-"))
    pages = service.get_pages(student_id, topic.document_id)
    material = "\n".join(f"[Page {p.page_number}]\n{p.extracted_text}"
                         for p in pages if start <= p.page_number <= end)[:12000]
    scenes = clean_storyboard(llm.ask_json(
        STORY.format(topic=topic.topic_name, language=LANGUAGES[language], material=material)))
    if not scenes:
        raise llm.AiError("The AI did not prepare the video lesson. Please try again.")
    with SessionLocal() as db:
        row = _row(db, topic.topic_id, language)
        row.explanation = json.dumps({**json.loads(row.explanation), "storyboard": scenes}, ensure_ascii=False)
        db.commit()
    return scenes