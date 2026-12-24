"""Summary and quiz shown under each lesson."""
import streamlit as st
from ai import study
from ai.llm import AiError

LABELS = {
    "en": ["Summary", "Important definitions", "Key points", "Important concepts", "Examples", "Quiz"],
    "te": ["సారాంశం", "ముఖ్యమైన నిర్వచనాలు", "ముఖ్యమైన అంశాలు", "ముఖ్యమైన భావనలు", "ఉదాహరణలు", "క్విజ్"],
}


def bullets(items):
    return "\n".join(f"- {item}" for item in items)


def show_summary(summary: dict, labels: list):
    st.subheader(labels[0])
    st.write(summary["short"])
    if summary["definitions"]:
        st.markdown(f"**{labels[1]}**")
        st.markdown(bullets(f"**{d['term']}**: {d['meaning']}" for d in summary["definitions"]))
    for label, key in zip(labels[2:5], ["key_points", "concepts", "examples"]):
        if summary[key]:
            st.markdown(f"**{label}**")
            st.markdown(bullets(summary[key]))


def show_result(result: dict):
    st.subheader(f"Score: {result['right']} of {result['total']} ({result['score']:.0f}%)")
    for number, item in enumerate(result["details"], start=1):
        options = item["options"]
        if item["is_correct"]:
            st.success(f"**{number}. {item['question']}**\n\nCorrect: {options[item['correct']]}")
        else:
            yours = options[item["chosen"]] if item["chosen"] is not None else "no answer"
            st.error(f"**{number}. {item['question']}**\n\nYour answer: {yours}\n\n"
                     f"Correct answer: {options[item['correct']]}")
        if item["explanation"]:
            st.caption(item["explanation"])


def show(student: dict, topic, language: str) -> bool:
    """Shows the summary and quiz. Returns True once the student has taken the quiz."""
    sid, tid = student["id"], topic.topic_id
    key = f"study_{tid}_{language}"
    done = study.has_result(sid, tid)
    if not done and not st.session_state.get(key):
        st.button("Finish this topic: summary and quiz", type="primary",
                  on_click=st.session_state.__setitem__, args=(key, True))
        return False
    try:
        with st.spinner("Preparing your summary and quiz..."):
            study.prepare(sid, topic, language)
        summary = study.get_summary(sid, tid, language)
        questions = study.get_questions(sid, tid, language)
    except (AiError, ValueError) as error:
        st.session_state[key] = False  # the button comes back so the student can retry
        st.error(str(error))
        return done

    labels = LABELS[language]
    show_summary(summary, labels)
    st.subheader(labels[5])
    result_key = f"result_{tid}_{language}"
    result = st.session_state.get(result_key)
    if result:
        show_result(result)
        st.button("Retake quiz", on_click=st.session_state.pop, args=(result_key, None))
        return done

    with st.form(f"quiz_{tid}_{language}"):
        picks = {}
        for number, q in enumerate(questions, start=1):
            picks[q["id"]] = st.radio(f"{number}. {q['question']}", range(4), index=None,
                                      format_func=lambda n, q=q: q["options"][n], key=f"pick_{q['id']}")
        sent = st.form_submit_button("Submit answers", type="primary")
    if sent:
        if any(choice is None for choice in picks.values()):
            st.warning("Please answer every question.")
        else:
            try:
                st.session_state[result_key] = study.grade(sid, tid, language, picks)
            except ValueError as error:
                st.error(str(error))
            else:
                st.rerun()
    return done