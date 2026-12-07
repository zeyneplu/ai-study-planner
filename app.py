"""AI Study Planner: the Streamlit page.

Run with:  streamlit run app.py

The page is a thin layer: logic lives in the `study_planner` package, and the visual
building blocks (HTML and the stylesheet) in `study_planner.ui`.
"""

from datetime import date, time, timedelta

import streamlit as st

from study_planner import app_logic, ui
from study_planner.config import load_settings
from study_planner.demo import DEMO_QUESTIONS, demo_course
from study_planner.ingest import Document, extract_text
from study_planner.llm import LLMError
from study_planner.persistence import ProgressFileError, dump_progress, load_progress, plan_to_markdown
from study_planner.planner import Availability, build_plan
from study_planner.quiz import QuizGenerationError
from study_planner.quiz_session import DemoQuestionSource, LLMQuestionSource, QuizSession
from study_planner.syllabus import SyllabusParseError, parse_syllabus

st.set_page_config(page_title="AI Study Planner", page_icon="📘", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

settings = load_settings()
today = date.today()


def show(html: str) -> None:
    st.markdown(html, unsafe_allow_html=True)


def notice(kind: str, title: str, text: str) -> None:
    show(ui.banner_html(kind, title, text))


def mode_banner() -> None:
    kind, text = app_logic.mode_message(settings)
    if kind == "warning":
        notice("demo", "Mock mode (demo):", text.removeprefix("Mock mode: "))
    else:
        notice("live", "Live.", text)


def set_course(course, source: str, text: str | None = None, restore=None) -> None:
    st.session_state.course = course
    st.session_state.course_source = source
    st.session_state.course_text = text
    st.session_state.pop("quiz", None)
    st.session_state.pop("week_idx", None)
    if restore is not None:
        st.session_state.restore = restore


def materials_panel() -> None:
    """Upload and parse course files, load the demo, or restore saved progress."""
    left, right = st.columns([3, 2], gap="large")
    with left, st.container(border=True, key="card_files"):
        show('<p class="sp-section-title">Start from your course files</p>')
        uploads = st.file_uploader("Syllabus and course notes (.txt, .md, .pdf)", accept_multiple_files=True, key="uploads")
        docs: list[Document] = []
        for f in uploads or []:
            try:
                docs.append(Document(f.name, extract_text(f.name, f.getvalue())))
            except ValueError as exc:
                notice("bad", "Could not read a file.", str(exc))
        for d in docs:
            with st.expander(f"Text read from {d.name} ({len(d.text):,} characters)"):
                st.code(d.text[:5000] + ("\n..." if len(d.text) > 5000 else ""), language=None)
        if settings.use_mock:
            st.caption("Turning your files into a course needs ANTHROPIC_API_KEY. Without it you can still try the demo course.")
        else:
            reference = st.text_input(
                "Textbook you use (optional)", key="reference",
                placeholder="e.g. Artificial Intelligence: A Modern Approach, 3rd edition",
                help="The model suggests matching chapters per topic from its memory of the book. Check them against your copy.",
            )
            if st.button("Parse syllabus", key="parse", disabled=not docs, type="primary"):
                with st.spinner("Reading the syllabus..."):
                    try:
                        text = app_logic.combine_documents(docs)
                        course = parse_syllabus(text, app_logic.make_llm(settings), reference=reference)
                    except (SyllabusParseError, LLMError, ValueError) as exc:
                        notice("bad", "Could not read a course from your files.", str(exc))
                    else:
                        set_course(course, "files", text)
                        st.rerun()
    with right:
        with st.container(border=True, key="card_demo"):
            show('<p class="sp-section-title">Just looking? Try the demo</p>'
                 '<p class="sp-muted">A built-in course (CS 201, Data Structures and Algorithms) with '
                 'hand-written quiz questions. No key, no upload.</p>')
            if st.button("Use the built-in demo course", key="demo", type="primary" if settings.use_mock else "secondary"):
                set_course(demo_course(), "demo")
                st.rerun()
        with st.expander("Continue from a saved progress file"):
            saved = st.file_uploader("Progress file (.json) downloaded from this app", key="progress_upload")
            if st.button("Load progress", key="load_progress", disabled=saved is None):
                try:
                    progress = load_progress(saved.getvalue().decode("utf-8", errors="replace"))
                except ProgressFileError as exc:
                    notice("bad", "Could not load the progress file.", str(exc))
                else:
                    set_course(progress.course, progress.source, restore=(progress.history, progress.seen))
                    st.rerun()


# --- Landing: no course yet ----------------------------------------------------------
course = st.session_state.get("course")
if course is None:
    show(ui.hero_html())
    mode_banner()
    materials_panel()
    st.stop()

source = st.session_state.get("course_source", "demo")
colors = ui.topic_colors([t.name for t in course.topics])

# --- Sidebar: your week ---------------------------------------------------------------
with st.sidebar:
    show('<p class="sp-eyebrow">Your week</p>')
    st.markdown("### When can you study?")
    start = st.date_input("Start studying on", value=today, key="start")
    hours = {}
    cols = st.columns(2)
    for day in range(7):
        with cols[day % 2]:
            hours[day] = st.number_input(app_logic.WEEKDAYS[day], min_value=0.0, max_value=12.0,
                                         value=1.0 if day < 5 else 0.0, step=0.5, key=f"hours_{day}")
    session_hours = st.number_input("Session length (hours)", min_value=0.25, max_value=4.0,
                                    value=1.0, step=0.25, key="session_hours")
    end = None
    if not course.assessments:
        end = st.date_input("Study until (no dated assessments found)", key="end")
    st.caption(f"{sum(hours.values()):g} hours a week available. The plan updates as you change these.")

plan, plan_error = None, None
try:
    plan = build_plan(course, Availability(start=start, hours_by_weekday=hours, session_hours=session_hours, end=end))
except ValueError as exc:
    plan_error = str(exc)

if "quiz" not in st.session_state:
    if settings.use_mock:
        question_source = DemoQuestionSource(DEMO_QUESTIONS)
    else:
        question_source = LLMQuestionSource(app_logic.make_llm(settings), course=course.title,
                                            context=(st.session_state.get("course_text") or "")[:8000] or None)
    history, seen = st.session_state.pop("restore", ((), set()))
    st.session_state.quiz = QuizSession([t.name for t in course.topics], question_source, history=history, seen=seen)
    st.session_state.feedback = None
quiz = st.session_state.quiz

# --- Header ---------------------------------------------------------------------------
show(ui.course_header_html(course, source))
cards = []
stats = ui.plan_stats(course, plan, today) if plan is not None else None
upcoming = sorted((a for a in course.assessments if a.due >= today), key=lambda a: a.due)
if upcoming:
    days = (upcoming[0].due - today).days
    value = "Today" if days == 0 else "Tomorrow" if days == 1 else f"{days} days"
    cards.append(("Next up in", value, f"{upcoming[0].title} · {upcoming[0].due.strftime('%d %b %Y')}"))
else:
    cards.append(("Topics", str(len(course.topics)), "no dated assessments ahead"))
if stats is not None:
    cards.append(("Study time", f"{stats.hours:g} h", f"{stats.sessions} sessions planned"))
    cards.append(("Per week", f"{stats.hours_per_week:g} h", f"on average over {stats.weeks} weeks"))
answered = len(quiz.history)
cards.append(("Quiz", f"{answered} answered", f"{ui.streak(quiz.history)} right in a row" if answered else "not started yet"))
show(ui.stat_cards_html(cards))

tab_course, tab_plan, tab_quiz, tab_export = st.tabs(["Course", "Plan", "Quiz", "Save & export"])

# --- Course ---------------------------------------------------------------------------
with tab_course:
    if source == "demo":
        notice("demo", "Demo course.", "This is the built-in demo course (CS 201), not a course parsed from your files.")
    else:
        mode_banner()
    left, right = st.columns([3, 2], gap="large")
    with left, st.container(border=True, key="card_topics"):
        show('<p class="sp-section-title">Topics and their share of your study time</p>' + ui.topics_html(course, colors))
        if any(t.readings for t in course.topics):
            st.caption("Readings are the model's suggestions from memory of the textbook; check them against your copy.")
    with right, st.container(border=True, key="card_assessments"):
        show('<p class="sp-section-title">Dated assessments</p>' + ui.assessments_html(course, colors, today))
    with st.expander("Use a different course"):
        materials_panel()

# --- Plan -----------------------------------------------------------------------------
with tab_plan:
    if plan is None:
        notice("bad", "Cannot build a plan.", f"{plan_error} Change the start date or your hours in the sidebar.")
    else:
        for warning in plan.warnings:
            notice("warn", "Tight before an assessment.", warning)
        weeks = ui.week_starts(plan)
        if "week_idx" not in st.session_state:
            this_monday = today - timedelta(days=today.weekday())
            st.session_state.week_idx = weeks.index(this_monday) if this_monday in weeks else 0
        idx = st.session_state.week_idx = max(0, min(st.session_state.week_idx, len(weeks) - 1))
        prev_col, label_col, next_col = st.columns([1, 4, 1], vertical_alignment="center")
        with prev_col:
            if st.button("← Earlier", key="week_prev", disabled=idx == 0, use_container_width=True):
                st.session_state.week_idx = idx - 1
                st.rerun()
        with next_col:
            if st.button("Later →", key="week_next", disabled=idx >= len(weeks) - 1, use_container_width=True):
                st.session_state.week_idx = idx + 1
                st.rerun()
        monday = weeks[idx]
        with label_col:
            sunday = monday + timedelta(days=6)
            show(f'<p class="sp-section-title" style="text-align:center;margin:0">Week {idx + 1} of {len(weeks)} · '
                 f'{monday.strftime("%d %b")} to {sunday.strftime("%d %b %Y")}</p>')
        show(ui.week_html(course, plan, monday, colors, today=today))
        show(ui.legend_html(colors))

        left, right = st.columns([3, 2], gap="large")
        with left, st.container(border=True, key="card_hours"):
            by_topic = plan.hours_by_topic()
            rows = [(t.name, by_topic.get(t.name, 0.0), f"{by_topic.get(t.name, 0.0):g} h") for t in course.topics]
            show('<p class="sp-section-title">Planned hours by topic</p>' + ui.topic_bars_html(rows, colors))
        with right, st.container(border=True, key="card_how"):
            first, last = plan.sessions[0].day, plan.sessions[-1].day
            show('<p class="sp-section-title">How this plan is built</p>'
                 f'<p class="sp-muted">{len(plan.sessions)} sessions from {first.strftime("%d %b %Y")} to '
                 f'{last.strftime("%d %b %Y")}. Time is shared by topic weight, and the sessions before each '
                 'assessment go to the topics it covers. No AI is involved in the scheduling.</p>')
        with st.expander("All sessions as a table"):
            st.dataframe(app_logic.plan_rows(plan), hide_index=True, use_container_width=True)

# --- Quiz -----------------------------------------------------------------------------
with tab_quiz:
    left, right = st.columns([3, 2], gap="large")
    with left:
        if settings.use_mock:
            notice("demo", "Demo questions:", "written by hand for the demo course, not AI-generated. "
                   "With an API key, questions are generated for your own course.")
        else:
            st.caption(f"Questions are AI-generated by {settings.model} and may contain mistakes. "
                       "Difficulty adapts per topic: two right in a row moves up a level, a wrong answer moves down.")

        feedback = st.session_state.get("feedback")
        if feedback is not None and quiz.current is None:
            if feedback.correct:
                notice("good", "Correct!", feedback.explanation)
            else:
                notice("bad", "Not quite.", f"The answer is: {feedback.correct_option}. {feedback.explanation}")

        if quiz.current is None:
            label = "Next question" if quiz.history else "Start the quiz"
            if st.button(label, key="next_question", type="primary"):
                st.session_state.feedback = None
                st.session_state.pop("choice", None)
                try:
                    question = quiz.next_question()
                except (QuizGenerationError, LLMError) as exc:
                    notice("bad", "Could not get a question.", str(exc))
                else:
                    if question is None:
                        notice("demo", "All done.", "There are no more questions for this course.")
                    else:
                        st.rerun()  # redraw without the button

        q = quiz.current
        if q is not None:
            with st.container(border=True, key="card_question"):
                show(ui.question_html(q, colors))
                choice = st.radio("Your answer", q.options, index=None, key="choice", label_visibility="collapsed",
                                  width="stretch")
                if st.button("Submit answer", key="submit_answer", disabled=choice is None, type="primary"):
                    st.session_state.feedback = quiz.answer(q.options.index(choice))
                    st.rerun()
    with right, st.container(border=True, key="card_progress"):
        show('<p class="sp-section-title">Progress by topic</p>' + ui.progress_html(quiz.progress_rows(), colors))
        st.caption("Two right in a row moves a topic up a level; a wrong answer moves it down. The weakest topic is asked first.")

# --- Save & export --------------------------------------------------------------------
with tab_export:
    st.caption("The app does not keep your progress after you close the page: download it here and load it again next time.")
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1, st.container(border=True, key="card_save"):
        show('<p class="sp-section-title">Progress</p><p class="sp-muted">Your course, quiz answers and levels, '
             'to continue later.</p>')
        st.download_button("Download progress (JSON)", key="save_progress", file_name="study-progress.json",
                           mime="application/json", data=dump_progress(course, quiz.history, quiz.seen, source=source))
    with c2, st.container(border=True, key="card_document"):
        show('<p class="sp-section-title">Plan as a document</p><p class="sp-muted">Every session, the assessments '
             'and hours per topic, as Markdown.</p>')
        if plan is not None:
            st.download_button("Download plan (Markdown)", key="export_plan", file_name="study-plan.md",
                               mime="text/markdown", data=plan_to_markdown(course, plan))
    with c3, st.container(border=True, key="card_calendar"):
        show('<p class="sp-section-title">Plan in your calendar</p><p class="sp-muted">A calendar file you can '
             'switch on and off in Google Calendar.</p>')
        if plan is not None:
            cal_start = st.time_input("Sessions start at", value=time(18, 0), key="calendar_start",
                                      help="Sessions on the same day follow each other from this time.")
            try:
                ics = app_logic.calendar_file(course, plan, cal_start)
            except ValueError as exc:
                notice("bad", "Cannot make the calendar.", str(exc))
            else:
                slug = "".join(ch if ch.isalnum() else "-" for ch in course.title.lower()).strip("-")[:40] or "course"
                st.download_button("Download calendar (.ics)", key="export_calendar", file_name=f"study-{slug}.ics",
                                   mime="text/calendar", data=ics)
    if plan is not None:
        with st.expander("How to add it to Google Calendar as a calendar you can switch on and off"):
            st.markdown(app_logic.GOOGLE_IMPORT_STEPS)
