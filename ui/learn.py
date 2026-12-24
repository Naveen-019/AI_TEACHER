"""The teaching page: starts at the first topic automatically."""
import streamlit as st
from ai import teacher, topics
from ai.llm import AiError
from documents import service
from progress import tracker
from ui import player, quiz, video_player
from voice import tts


def move(key: str, step: int):
    st.session_state[key] = st.session_state.get(key, 0) + step


def voice_settings(language: str):
    """Returns (voice code, speed, pitch, autoplay) chosen by the student."""
    voices = tts.VOICES[language]
    with st.expander("Voice settings"):
        with st.form(f"voice_form_{language}", border=False):
            st.selectbox("Voice", list(voices), key=f"voice_{language}")
            st.slider("Speed", 0.5, 1.5, 1.0, 0.1, key="speed")
            st.slider("Pitch (Hz)", -30, 30, 0, 5, key="pitch")
            st.checkbox("Play automatically", value=True, key="autoplay")
            st.form_submit_button("Apply")
    state = st.session_state
    return voices[state[f"voice_{language}"]], state["speed"], state["pitch"], state["autoplay"]


def listen(lesson: dict, language: str):
    voice, speed, pitch, autoplay = voice_settings(language)
    try:
        with st.spinner("Preparing the voice..."):
            audio, marks = tts.synthesize(
                tts.speech_text(lesson["explanation"], lesson["example"]), voice, speed, pitch)
    except tts.VoiceError as error:
        st.warning(f"Voice is not available right now. {error}")
        return
    player.show(audio, marks, autoplay)

def video_lesson(student: dict, topic, language: str):
    voice, speed, pitch, autoplay = voice_settings(language)
    try:
        with st.spinner("Making your video lesson. The first time takes up to a minute..."):
            scenes = teacher.get_storyboard(student["id"], topic, language)
            texts = tuple(tts.speech_text(step["say"]) for scene in scenes for step in scene["steps"])
            clips = tts.synthesize_clips(texts, voice, speed, pitch)
    except AiError as error:
        st.error(str(error))
        return
    except tts.VoiceError as error:
        st.warning(f"Voice is not available right now. {error}")
        return
    video_player.show(topic.topic_name, scenes, clips, autoplay)

def show(student: dict):
    st.header("Learn")
    documents = service.list_documents(student["id"])
    if not documents:
        st.info("Upload a document first.")
        return
    if "open_doc" in st.session_state:  # sent here from the dashboard
        st.session_state.learn_doc = st.session_state.pop("open_doc")
    names = {d.document_id: d.document_name for d in documents}
    document_id = st.selectbox("Document", list(names), format_func=names.get, key="learn_doc")
    document = next(d for d in documents if d.document_id == document_id)
    language = st.radio("Language", ["en", "te"], horizontal=True,
                        format_func=lambda code: "English" if code == "en" else "తెలుగు")
    key = f"topic_{document.document_id}"
    try:
        with st.spinner("Finding the topics in your document..."):
            items = topics.get_topics(student["id"], document.document_id)
        if key not in st.session_state:  # continue where the student stopped
            st.session_state[key] = tracker.resume_index(student["id"], document.document_id, items)
        index = max(0, min(st.session_state[key], len(items) - 1))
        topic = items[index]
        st.progress((index + 1) / len(items), text=f"Topic {index + 1} of {len(items)}")
        st.subheader(topic.topic_name)
        st.caption(f"Pages or slides {topic.page_references}")
        with st.spinner("Your teacher is preparing the lesson..."):
            lesson = teacher.get_lesson(student["id"], topic, language)
    except (AiError, ValueError) as error:
        st.error(str(error))
        return
    tracker.mark(student["id"], topic.topic_id)  # saves that this topic was studied

    style = st.radio("Lesson style", ["Video lesson", "Text lesson"], horizontal=True, key="style")
    if style == "Video lesson":
        video_lesson(student, topic, language)
    else:
        listen(lesson, language)
        st.markdown(lesson["explanation"])
        if lesson["example"]:
            st.subheader("Real-life example" if language == "en" else "నిజ జీవిత ఉదాహరణ")
            st.markdown(lesson["example"])
        if lesson["diagram"]:
            st.graphviz_chart(lesson["diagram"])

    st.divider()
    done = quiz.show(student, topic, language)

    last = index == len(items) - 1
    if not done and not last:
        st.caption("Submit the quiz once to unlock the next topic.")
    back, forward = st.columns(2)
    back.button("Previous topic", disabled=index == 0, on_click=move, args=(key, -1))
    forward.button("Next topic", type="primary", disabled=last or not done,
                   on_click=move, args=(key, 1))