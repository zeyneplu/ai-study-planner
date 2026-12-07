"""The Streamlit page, driven headlessly with streamlit.testing.v1.AppTest. No network:
mock mode uses no LLM, and live-mode tests replace app_logic.make_llm with MockLLM."""

import json
from datetime import date
from html import escape
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from study_planner import app_logic
from study_planner.llm import MockLLM
from test_syllabus import GOOD

APP = str(Path(__file__).parents[1] / "app.py")
SYLLABUS = (Path(__file__).parent / "fixtures" / "sample_syllabus.md").read_bytes()


def run_app():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


@pytest.fixture
def mock_mode(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")


@pytest.fixture
def live_mode(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")


def texts(elements):
    return " | ".join(str(e.value) for e in elements)


def page(at):
    """Everything the page renders as its own HTML (the stylesheet excluded)."""
    return " | ".join(str(m.value) for m in at.markdown if "<style>" not in str(m.value))


def notices(at, kind):
    """Text of the notices of one kind: demo, live, warn, good or bad."""
    return " | ".join(v for v in (str(m.value) for m in at.markdown)
                      if f"sp-banner-{kind}" in v and "<style>" not in v)


def set_sample_availability(at):
    # Same inputs as the step-5 run that produced the early-exam warning.
    at.date_input(key="start").set_value(date(2027, 1, 18))
    for day in range(7):
        at.number_input(key=f"hours_{day}").set_value({0: 2.0, 2: 2.0, 5: 3.0}.get(day, 0.0))
    at.number_input(key="session_hours").set_value(1.5)
    at.run()


def test_mock_mode_is_announced_plainly(mock_mode):
    at = run_app()
    assert "Mock mode" in notices(at, "demo") and "ANTHROPIC_API_KEY" in notices(at, "demo")


def test_mock_mode_reads_uploads_but_does_not_pretend_to_parse_them(mock_mode):
    at = run_app()
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    assert "Week 9-11: Graphs" in texts(at.code)            # extracted text is shown
    assert not any(b.key == "parse" for b in at.button)    # no parse button without a key


def test_demo_course_shows_course_and_plan_without_warnings(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    assert "not a course parsed from your files" in notices(at, "demo")
    set_sample_availability(at)
    assert not at.exception
    assert "CS 201" in page(at)
    plan = next(d.value for d in at.dataframe if "Date" in d.value.columns)
    assert len(plan) == 100 and set(plan.columns) >= {"Date", "Topic", "Hours"}
    assert "100 sessions planned" in page(at)                 # header stat card
    assert notices(at, "warn") == ""


def test_plan_warning_is_shown_when_the_midterm_is_too_close(mock_mode):
    # Starting on 2027-03-01 leaves 8 sessions before the 03-10 midterm for three topics.
    at = run_app()
    at.button(key="demo").click().run()
    set_sample_availability(at)
    at.date_input(key="start").set_value(date(2027, 3, 1)).run()
    assert not at.exception
    assert "Trees and BSTs" in notices(at, "warn") and "Midterm exam" in notices(at, "warn")


def test_start_after_last_assessment_shows_an_error_not_a_crash(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    at.date_input(key="start").set_value(date(2027, 6, 1)).run()
    assert not at.exception
    assert "no study time" in notices(at, "bad")


def test_live_mode_parses_uploaded_syllabus(live_mode, monkeypatch):
    llm = MockLLM([json.dumps(GOOD)])
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: llm)
    at = run_app()
    assert "Mock mode" not in page(at) and "Live." in notices(at, "live")
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    at.button(key="parse").click().run()
    assert not at.exception
    assert "Week 9-11: Graphs" in llm.calls[0]["prompt"]
    assert "CS 201" in page(at) and "From your files" in page(at)
    assert "not a course parsed from your files" not in page(at)


def test_live_mode_shows_parse_failure_as_an_error(live_mode, monkeypatch):
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: MockLLM(["junk", "junk"]))
    at = run_app()
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    at.button(key="parse").click().run()
    assert not at.exception
    assert "invalid" in notices(at, "bad").lower()


def test_unsupported_upload_is_reported(mock_mode):
    at = run_app()
    at.file_uploader(key="uploads").upload("slides.docx", b"x", "application/octet-stream").run()
    assert not at.exception
    assert ".docx" in notices(at, "bad")


# --- Step 9: quiz ------------------------------------------------------------------


def start_quiz(at):
    at.button(key="next_question").click().run()
    assert not at.exception, at.exception
    return at.session_state["quiz"].current


def test_mock_quiz_is_labelled_as_hand_written_demo_content(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    assert "not AI-generated" in notices(at, "demo")


def test_mock_quiz_correct_answer_updates_progress(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    q = start_quiz(at)
    assert escape(q.prompt) in page(at)
    at.radio(key="choice").set_value(q.options[q.answer_index]).run()
    at.button(key="submit_answer").click().run()
    assert "Correct!" in notices(at, "good")
    row = next(r for r in at.session_state["quiz"].progress_rows() if r["Topic"] == q.topic)
    assert (row["Answered"], row["Recent accuracy"]) == (1, "100%")
    assert "1 answered · 100% right lately" in page(at)       # progress panel
    assert "1 right in a row" in page(at)                     # header stat card


def test_mock_quiz_wrong_answer_shows_the_right_one_and_why(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    q = start_quiz(at)
    wrong = next(o for i, o in enumerate(q.options) if i != q.answer_index)
    at.radio(key="choice").set_value(wrong).run()
    at.button(key="submit_answer").click().run()
    feedback = notices(at, "bad")
    assert escape(q.options[q.answer_index]) in feedback and escape(q.explanation) in feedback


def test_live_quiz_uses_the_model_and_says_so(live_mode, monkeypatch):
    llm = MockLLM([json.dumps({"questions": [
        {"prompt": f"Generated question {i}?", "options": ["a", "b", "c", "d"],
         "answer_index": 1, "explanation": "e"} for i in range(3)]})])
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: llm)
    at = run_app()
    at.button(key="demo").click().run()
    assert "AI-generated" in texts(at.caption) and "not AI-generated" not in page(at)
    q = start_quiz(at)
    assert q.prompt.startswith("Generated question")
    assert "Asymptotic analysis" in llm.calls[0]["prompt"]


def answer_current_question(at):
    q = start_quiz(at)
    at.radio(key="choice").set_value(q.options[q.answer_index]).run()
    at.button(key="submit_answer").click().run()


def test_reloading_the_demo_course_starts_a_fresh_quiz(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    answer_current_question(at)
    assert len(at.session_state["quiz"].history) == 1
    at.button(key="demo").click().run()
    assert at.session_state["quiz"].history == []


def test_parsing_a_new_course_starts_a_fresh_quiz(live_mode, monkeypatch):
    quiz_reply = json.dumps({"questions": [
        {"prompt": f"Q{i}?", "options": ["a", "b", "c", "d"], "answer_index": 0, "explanation": "e"}
        for i in range(3)]})
    llm = MockLLM([quiz_reply, json.dumps(GOOD)])
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: llm)
    at = run_app()
    at.button(key="demo").click().run()
    answer_current_question(at)
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    at.button(key="parse").click().run()
    assert not at.exception
    assert at.session_state["quiz"].history == []


def test_next_question_button_is_hidden_while_a_question_is_open(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    start_quiz(at)
    assert not any(b.key == "next_question" for b in at.button)
    assert any(b.key == "submit_answer" for b in at.button)


# --- Step 10: save, load, export ---------------------------------------------------


def labels(at):
    return [b.proto.label for b in at.get("download_button")]


def test_save_and_export_buttons_are_offered(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    assert "Download progress (JSON)" in labels(at)
    assert "Download plan (Markdown)" in labels(at)


def test_loading_a_progress_file_restores_course_and_quiz(mock_mode):
    from study_planner.adaptive import Answer
    from study_planner.demo import demo_course
    from study_planner.persistence import dump_progress

    data = dump_progress(demo_course(), [Answer("Heaps", 2, False)], {"x?"}, source="demo")
    at = run_app()
    at.file_uploader(key="progress_upload").upload("p.json", data.encode(), "application/json").run()
    at.button(key="load_progress").click().run()
    assert not at.exception
    assert "CS 201" in page(at)
    quiz = at.session_state["quiz"]
    assert [a.topic for a in quiz.history] == ["Heaps"] and "x?" in quiz.seen
    assert next(r for r in quiz.progress_rows() if r["Topic"] == "Heaps")["Level"] == 1
    assert "1 answered · 0% right lately" in page(at)


def test_a_bad_progress_file_shows_an_error(mock_mode):
    at = run_app()
    at.file_uploader(key="progress_upload").upload("p.json", b"{}", "application/json").run()
    at.button(key="load_progress").click().run()
    assert not at.exception
    assert "progress file" in notices(at, "bad")


# --- reference textbook -------------------------------------------------------------


def test_live_mode_passes_the_textbook_and_shows_readings(live_mode, monkeypatch):
    with_readings = json.loads(json.dumps(GOOD))
    with_readings["topics"][4]["readings"] = ["Ch. 3", "Ch. 4.1"]
    llm = MockLLM([json.dumps(with_readings)])
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: llm)
    at = run_app()
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    at.text_input(key="reference").set_value("AIMA, 3rd edition").run()
    at.button(key="parse").click().run()
    assert not at.exception
    assert "AIMA, 3rd edition" in llm.calls[0]["prompt"]
    assert 'class="sp-readings">Ch. 3; Ch. 4.1<' in page(at)
    assert "check them against your copy" in texts(at.caption)


def test_readings_column_is_hidden_when_no_topic_has_readings(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    assert 'class="sp-readings"' not in page(at)


# --- calendar export ----------------------------------------------------------------


def test_calendar_download_and_import_instructions_are_offered(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    assert "Download calendar (.ics)" in labels(at)
    assert "Import & export" in texts(at.markdown)          # step-by-step Google instructions
    assert not at.exception


def test_calendar_start_time_is_used_for_the_export(mock_mode, monkeypatch):
    from datetime import time

    seen = {}
    real = app_logic.calendar_file

    def spy(course, plan, start):
        seen["start"] = start
        return real(course, plan, start)

    monkeypatch.setattr(app_logic, "calendar_file", spy)
    at = run_app()
    at.button(key="demo").click().run()
    at.time_input(key="calendar_start").set_value(time(7, 30)).run()
    assert not at.exception
    assert seen["start"] == time(7, 30)


def test_calendar_file_helper_uses_one_start_time_for_every_day():
    from datetime import date, time

    from study_planner.calendar_export import plan_to_ics
    from study_planner.demo import demo_course
    from study_planner.planner import StudyPlan, StudySession

    plan = StudyPlan([StudySession(date(2027, 2, 1), "Heaps", 1.0), StudySession(date(2027, 2, 6), "Heaps", 1.0)])
    text = app_logic.calendar_file(demo_course(), plan, time(7, 30))
    assert "DTSTART:20270201T073000" in text and "DTSTART:20270206T073000" in text
    assert text.count("BEGIN:VEVENT") == plan_to_ics(demo_course(), plan).count("BEGIN:VEVENT")


# --- redesign: landing, navigation ----------------------------------------------------


def test_landing_explains_the_app_before_any_course_is_loaded(mock_mode):
    at = run_app()
    assert "sp-hero" in page(at) and "sp-week" not in page(at)
    assert len(at.tabs) == 0


def test_course_view_has_four_tabs(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    assert [t.label for t in at.tabs] == ["Course", "Plan", "Quiz", "Save & export"]


def test_week_buttons_move_through_the_plan(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    set_sample_availability(at)                               # plan starts Mon 2027-01-18
    assert 'aria-label="Week of 2027-01-18"' in page(at) and "Week 1 of 17" in page(at)
    assert at.button(key="week_prev").disabled
    at.button(key="week_next").click().run()
    assert 'aria-label="Week of 2027-01-25"' in page(at) and "Week 2 of 17" in page(at)
    at.button(key="week_prev").click().run()
    assert 'aria-label="Week of 2027-01-18"' in page(at)


def test_week_view_never_points_past_the_end_when_the_plan_shrinks(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    set_sample_availability(at)
    for _ in range(16):
        at.button(key="week_next").click().run()
    assert "Week 17 of 17" in page(at)
    at.date_input(key="start").set_value(date(2027, 5, 3)).run()   # plan now spans 2 weeks
    assert not at.exception and "Week 2 of 2" in page(at)


# --- review fixes on the page ---------------------------------------------------------


def test_live_mode_shows_size_and_rough_cost_before_parsing(live_mode, monkeypatch):
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: MockLLM([json.dumps(GOOD)]))
    at = run_app()
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    tokens, usd = app_logic.estimate_input(app_logic.combine_documents(
        [app_logic.Document("syllabus.md", SYLLABUS.decode().strip())]), "claude-opus-5-5")
    assert f"about {tokens:,} tokens" in texts(at.caption) and "$" in texts(at.caption)


def test_oversized_upload_is_refused_with_a_message_and_no_model_call(live_mode, monkeypatch):
    llm = MockLLM([json.dumps(GOOD)])
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: llm)
    at = run_app()
    at.file_uploader(key="uploads").upload("book.txt", b"x" * 200_001, "text/plain").run()
    at.button(key="parse").click().run()
    assert not at.exception
    assert "too long" in notices(at, "bad") and llm.calls == []


def test_api_failure_while_parsing_is_shown_as_a_message(live_mode, monkeypatch):
    from study_planner.llm import LLMError

    class Failing:
        def complete(self, *, system, prompt):
            raise LLMError("The Anthropic API rejected the API key. Check ANTHROPIC_API_KEY.")

    monkeypatch.setattr(app_logic, "make_llm", lambda settings: Failing())
    at = run_app()
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    at.button(key="parse").click().run()
    assert not at.exception and "rejected the API key" in notices(at, "bad")
