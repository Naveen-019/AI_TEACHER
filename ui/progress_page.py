"""Progress charts, weak topics, Continue Learning, and the Progress page."""
import plotly.graph_objects as go
import streamlit as st

from progress import tracker


def open_topic(doc_id: int, order: int):
    st.session_state["open_doc"] = doc_id
    st.session_state[f"topic_{doc_id}"] = order - 1
    st.session_state["menu"] = "Learn"


def continue_button(s: dict):
    r = s["resume"]
    if r:
        st.button(f"Continue learning: {r['name']}", type="primary", key="continue",
                  on_click=open_topic, args=(r["doc_id"], r["order"]))


def charts(s: dict):
    left, right = st.columns(2)
    pie = go.Figure(go.Pie(labels=["Completed", "Remaining"], values=[s["done"], s["total"] - s["done"]],
                           hole=0.6, marker_colors=["#1F6F5C", "#D5DDE3"]))
    pie.update_layout(title="Topics completed", height=300, margin=dict(t=50, b=10, l=10, r=10))
    left.plotly_chart(pie)
    scored = [r for r in s["rows"] if r["score"] is not None]
    if scored:
        bar = go.Figure(go.Bar(
            x=[r["name"][:18] for r in scored], y=[r["score"] for r in scored],
            marker_color=["#C0392B" if r["score"] < tracker.WEAK_BELOW else "#1F6F5C" for r in scored]))
        bar.update_layout(title="Latest quiz score by topic (%)", height=300, yaxis_range=[0, 100],
                          margin=dict(t=50, b=10, l=10, r=10))
        right.plotly_chart(bar)
    else:
        right.info("Take a quiz to see your scores here.")


def weak_topics(s: dict, prefix: str):
    st.subheader("Weak topics")
    if not s["weak"]:
        st.caption("None yet. Topics with a latest quiz score under 60% appear here.")
    for r in s["weak"]:
        a, b = st.columns([4, 1])
        a.write(f"**{r['name']}** ({r['doc_name']}): {r['score']:.0f}%")
        b.button("Revisit", key=f"{prefix}_{r['topic_id']}", on_click=open_topic, args=(r["doc_id"], r["order"]))


def show(student: dict):
    st.header("Learning progress")
    s = tracker.stats(student["id"])
    if not s["total"]:
        st.info("Open a document in Learn first, so its topics can be found.")
        return
    st.progress(s["percent"] / 100, text=f"Overall progress: {s['percent']}%")
    continue_button(s)
    for document in s["documents"]:
        rows = [r for r in s["rows"] if r["doc_id"] == document.document_id]
        if rows:
            done = sum(r["completed"] for r in rows)
            st.subheader(document.document_name)
            st.progress(done / len(rows), text=f"{done} of {len(rows)} topics completed")
            st.dataframe([{"Topic": r["name"], "Status": "Completed" if r["completed"] else "Not finished",
                           "Latest score": f"{r['score']:.0f}%" if r["score"] is not None else "-"}
                          for r in rows], hide_index=True)
    if len(s["attempts"]) > 1:
        line = go.Figure(go.Scatter(x=[a[0] for a in s["attempts"]], y=[a[2] for a in s["attempts"]],
                                    mode="lines+markers", text=[a[1] for a in s["attempts"]],
                                    line_color="#1F6F5C"))
        line.update_layout(title="Quiz scores over time (%)", height=300, yaxis_range=[0, 100])
        st.plotly_chart(line)
    weak_topics(s, "weak_page")
    st.subheader("Learning history")
    st.dataframe([{"Topic": r["name"], "Document": r["doc_name"], "Last studied": f"{r['studied']:%d %b %Y, %H:%M}",
                   "Completed": "Yes" if r["completed"] else "No"} for r in s["history"]], hide_index=True)