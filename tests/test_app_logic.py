"""Non-UI helpers behind the Streamlit app."""

from datetime import date

from study_planner import app_logic
from study_planner.config import Settings
from study_planner.demo import DEMO_SYLLABUS, demo_course
from study_planner.ingest import Document
from study_planner.planner import StudyPlan, StudySession


def test_mock_mode_message_says_mock_and_names_the_missing_key():
    kind, text = app_logic.mode_message(Settings(api_key=None))
    assert kind == "warning"
    assert "Mock mode" in text and "ANTHROPIC_API_KEY" in text


def test_live_mode_message_names_the_model():
    kind, text = app_logic.mode_message(Settings(api_key="sk-x", model="claude-opus-5-5"))
    assert kind == "caption"
    assert "claude-opus-5-5" in text and "Mock" not in text


def test_documents_are_combined_with_a_header_per_file():
    text = app_logic.combine_documents([Document("a.md", "alpha"), Document("b.pdf", "beta")])
    assert text.index("a.md") < text.index("alpha") < text.index("b.pdf") < text.index("beta")


def test_plan_rows_give_date_weekday_topic_and_hours():
    plan = StudyPlan([StudySession(date(2027, 2, 1), "Graphs", 1.5)])
    assert app_logic.plan_rows(plan) == [
        {"Date": "2027-02-01", "Day": "Mon", "Topic": "Graphs", "Hours": 1.5}
    ]


def test_demo_course_is_consistent_with_the_demo_syllabus():
    course = demo_course()
    assert course.topics and course.assessments
    for a in course.assessments:
        assert a.due.isoformat() in DEMO_SYLLABUS, f"{a.title} date not in the demo syllabus"


def test_cost_estimate_uses_four_characters_per_token_and_the_models_input_price():
    # 40,000 characters -> about 10,000 tokens -> $0.04 of input on Opus 5.5 ($4 per million).
    tokens, usd = app_logic.estimate_input("x" * 40_000, "claude-opus-5-5")
    assert (tokens, usd) == (10_000, 0.04)


def test_cost_estimate_has_no_price_for_an_unknown_model():
    assert app_logic.estimate_input("x" * 400, "mystery-model") == (100, None)
