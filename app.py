"""Streamlit UI, part 1: upload course files, get a course, build a study plan.

Run with:  streamlit run app.py
"""

from datetime import date

import streamlit as st

from study_planner import app_logic
from study_planner.config import load_settings
from study_planner.demo import demo_course
from study_planner.ingest import extract_text, Document
from study_planner.llm import LLMError
from study_planner.planner import Availability, build_plan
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
    elif st.button("Parse syllabus", key="parse", disabled=not docs, type="primary"):
        with st.spinner("Reading the syllabus..."):
            try:
                llm = app_logic.make_llm(settings)
                st.session_state.course = parse_syllabus(app_logic.combine_documents(docs), llm)
                st.session_state.course_source = "files"
            except (SyllabusParseError, LLMError, ValueError) as exc:
                st.error(f"Could not read a course from your files: {exc}")
with col_demo:
    if st.button("Use the built-in demo course", key="demo"):
        st.session_state.course = demo_course()
        st.session_state.course_source = "demo"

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
    st.dataframe([{"Topic": t.name, "Weight": t.weight} for t in course.topics], hide_index=True)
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

try:
    plan = build_plan(course, Availability(start=start, hours_by_weekday=hours,
                                           session_hours=session_hours, end=end))
except ValueError as exc:
    st.error(f"Cannot build a plan: {exc}")
    st.stop()

for warning in plan.warnings:
    st.warning(warning)
total = sum(s.hours for s in plan.sessions)
st.markdown(f"**{len(plan.sessions)} sessions, {total:g} hours** from {plan.sessions[0].day} "
            f"to {plan.sessions[-1].day}.")
st.dataframe(app_logic.plan_rows(plan), hide_index=True)
