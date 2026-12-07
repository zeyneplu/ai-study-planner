"""Streamlit UI, part 1: upload course files, get a course, build a study plan.

Run with:  streamlit run app.py
"""

from datetime import date, time

import streamlit as st

from study_planner import app_logic
from study_planner.config import load_settings
from study_planner.demo import DEMO_QUESTIONS, demo_course
from study_planner.ingest import extract_text, Document
from study_planner.llm import LLMError
from study_planner.persistence import ProgressFileError, dump_progress, load_progress, plan_to_markdown
from study_planner.planner import Availability, build_plan
from study_planner.quiz import QuizGenerationError
from study_planner.quiz_session import DemoQuestionSource, LLMQuestionSource, QuizSession
from study_planner.syllabus import SyllabusParseError, parse_syllabus

st.set_page_config(page_title="AI Study Planner", layout="wide")
st.title("AI Study Planner")

settings = load_settings()
kind, message = app_logic.mode_message(settings)
getattr(st, kind)(message)

# --- 1. Course materials ---------------------------------------------------------
st.header("1. Course materials")
uploads = st.file_uploader(
    "Upload your syllabus and course notes (.txt, .md, .pdf)",
    accept_multiple_files=True,
    key="uploads",
)
docs: list[Document] = []
for f in uploads or []:
    try:
        docs.append(Document(f.name, extract_text(f.name, f.getvalue())))
    except ValueError as exc:
        st.error(str(exc))
for d in docs:
    with st.expander(f"Text read from {d.name} ({len(d.text):,} characters)"):
        st.code(d.text[:5000] + ("\n..." if len(d.text) > 5000 else ""), language=None)

col_parse, col_demo = st.columns(2)
with col_parse:
    if settings.use_mock:
        st.caption("Turning your files into a course needs ANTHROPIC_API_KEY.")
        reference = None
    else:
        reference = st.text_input(
            "Textbook you use (optional)", key="reference",
            placeholder="e.g. Artificial Intelligence: A Modern Approach, 3rd edition",
            help="The model suggests matching chapters per topic from its memory of the book. Check them against your copy.",
        )
        if st.button("Parse syllabus", key="parse", disabled=not docs, type="primary"):
            with st.spinner("Reading the syllabus..."):
                try:
                    llm = app_logic.make_llm(settings)
                    text = app_logic.combine_documents(docs)
                    st.session_state.course = parse_syllabus(text, llm, reference=reference)
                    st.session_state.course_source = "files"
                    st.session_state.course_text = text
                    st.session_state.pop("quiz", None)
                except (SyllabusParseError, LLMError, ValueError) as exc:
                    st.error(f"Could not read a course from your files: {exc}")
with col_demo:
    if st.button("Use the built-in demo course", key="demo"):
        st.session_state.course = demo_course()
        st.session_state.course_source = "demo"
        st.session_state.course_text = None
        st.session_state.pop("quiz", None)

with st.expander("Continue from a saved progress file"):
    saved = st.file_uploader("Progress file (.json) downloaded from this app", key="progress_upload")
    if st.button("Load progress", key="load_progress", disabled=saved is None):
        try:
            progress = load_progress(saved.getvalue().decode("utf-8", errors="replace"))
        except ProgressFileError as exc:
            st.error(f"Could not load the progress file: {exc}")
        else:
            st.session_state.course = progress.course
            st.session_state.course_source = progress.source
            st.session_state.course_text = None
            st.session_state.pop("quiz", None)
            st.session_state.restore = (progress.history, progress.seen)

course = st.session_state.get("course")
if course is None:
    st.stop()

# --- 2. Course -------------------------------------------------------------------
st.header("2. Course")
if st.session_state.get("course_source") == "demo":
    st.info("This is the built-in demo course (CS 201), not a course parsed from your files.")
st.subheader(course.title)
left, right = st.columns(2)
with left:
    st.markdown("**Topics** (weight = relative study time)")
    topic_rows = [{"Topic": t.name, "Weight": t.weight} for t in course.topics]
    if any(t.readings for t in course.topics):
        for row, t in zip(topic_rows, course.topics):
            row["Readings"] = "; ".join(t.readings)
        st.caption("Readings are the model's suggestions from memory of the textbook; check them against your copy.")
    st.dataframe(topic_rows, hide_index=True)
with right:
    st.markdown("**Dated assessments**")
    st.dataframe(
        [{"Due": a.due.isoformat(), "Assessment": a.title, "Kind": a.kind, "Covers": ", ".join(a.topics)}
         for a in course.assessments],
        hide_index=True,
    )

# --- 3. Availability and plan ----------------------------------------------------
st.header("3. Study plan")
start = st.date_input("Start studying on", value=date.today(), key="start")
cols = st.columns(7)
hours = {}
for day, col in enumerate(cols):
    with col:
        hours[day] = st.number_input(
            app_logic.WEEKDAYS[day], min_value=0.0, max_value=12.0,
            value=1.0 if day < 5 else 0.0, step=0.5, key=f"hours_{day}",
        )
session_hours = st.number_input("Session length (hours)", min_value=0.25, max_value=4.0,
                                value=1.0, step=0.25, key="session_hours")
end = None
if not course.assessments:
    end = st.date_input("Study until (no dated assessments found)", key="end")

plan = None
try:
    plan = build_plan(course, Availability(start=start, hours_by_weekday=hours,
                                           session_hours=session_hours, end=end))
except ValueError as exc:
    st.error(f"Cannot build a plan: {exc}")
else:
    for warning in plan.warnings:
        st.warning(warning)
    total = sum(s.hours for s in plan.sessions)
    st.markdown(f"**{len(plan.sessions)} sessions, {total:g} hours** from {plan.sessions[0].day} "
                f"to {plan.sessions[-1].day}.")
    st.dataframe(app_logic.plan_rows(plan), hide_index=True)

# --- 4. Adaptive quiz ------------------------------------------------------------
st.header("4. Quiz")
if "quiz" not in st.session_state:
    topics = [t.name for t in course.topics]
    if settings.use_mock:
        source = DemoQuestionSource(DEMO_QUESTIONS)
    else:
        source = LLMQuestionSource(app_logic.make_llm(settings), course=course.title,
                                   context=(st.session_state.get("course_text") or "")[:8000] or None)
    history, seen = st.session_state.pop("restore", ((), set()))
    st.session_state.quiz = QuizSession(topics, source, history=history, seen=seen)
    st.session_state.feedback = None
quiz = st.session_state.quiz

if settings.use_mock:
    st.info("Demo questions: written by hand for the demo course, not AI-generated. "
            "With an API key, questions are generated for your own course.")
else:
    st.caption(f"Questions are AI-generated by {settings.model} and may contain mistakes. "
               "Difficulty adapts per topic: two right in a row moves up a level, a wrong answer moves down.")

if quiz.current is None and st.button("Next question", key="next_question", type="primary"):
    st.session_state.feedback = None
    st.session_state.pop("choice", None)
    try:
        question = quiz.next_question()
    except (QuizGenerationError, LLMError) as exc:
        st.error(f"Could not get a question: {exc}")
    else:
        if question is None:
            st.info("There are no more questions for this course.")
        else:
            st.rerun()  # redraw without the "Next question" button

feedback = st.session_state.get("feedback")
if feedback is not None:
    if feedback.correct:
        st.success(f"Correct! {feedback.explanation}")
    else:
        st.error(f"Not quite. The answer is: {feedback.correct_option}. {feedback.explanation}")

q = quiz.current
if q is not None:
    st.markdown(f"**{q.topic}** · level {q.difficulty} of 5")
    st.markdown(q.prompt)
    choice = st.radio("Your answer", q.options, index=None, key="choice")
    if st.button("Submit answer", key="submit_answer", disabled=choice is None):
        st.session_state.feedback = quiz.answer(q.options.index(choice))
        st.rerun()

st.markdown("**Progress by topic**")
st.dataframe(quiz.progress_rows(), hide_index=True)

# --- 5. Save and export ----------------------------------------------------------
st.header("5. Save and export")
st.caption("The app does not keep your progress after you close the page: download it here and load it again next time.")
left, right = st.columns(2)
with left:
    st.download_button(
        "Download progress (JSON)",
        data=dump_progress(course, quiz.history, quiz.seen, source=st.session_state.get("course_source", "demo")),
        file_name="study-progress.json", mime="application/json", key="save_progress",
    )
with right:
    if plan is not None:
        st.download_button(
            "Download plan (Markdown)", data=plan_to_markdown(course, plan),
            file_name="study-plan.md", mime="text/markdown", key="export_plan",
        )

if plan is not None:
    st.subheader("Calendar")
    cal_left, cal_right = st.columns([1, 2])
    with cal_left:
        cal_start = st.time_input("Sessions start at", value=time(18, 0), key="calendar_start",
                                  help="Sessions on the same day follow each other from this time.")
        try:
            ics = app_logic.calendar_file(course, plan, cal_start)
        except ValueError as exc:
            st.error(str(exc))
        else:
            slug = "".join(ch if ch.isalnum() else "-" for ch in course.title.lower()).strip("-")[:40] or "course"
            st.download_button("Download calendar (.ics)", data=ics, file_name=f"study-{slug}.ics",
                               mime="text/calendar", key="export_calendar")
    with cal_right:
        st.markdown(app_logic.GOOGLE_IMPORT_STEPS)
