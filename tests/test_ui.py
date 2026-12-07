"""HTML building blocks for the page: structure, numbers and escaping."""

import re
from datetime import date

from study_planner import ui
from study_planner.adaptive import Answer
from study_planner.planner import StudyPlan, StudySession
from study_planner.quiz import Question
from study_planner.syllabus import Course

EVIL = '<script>alert("x")</script>'
COURSE = Course.model_validate({
    "title": "CS 201",
    "topics": [{"name": "Graphs", "weight": 3, "readings": ["Ch. 3"]}, {"name": "Heaps", "weight": 1}],
    "assessments": [{"title": "Midterm", "kind": "exam", "due": "2027-02-10", "weight": 30, "topics": ["Graphs"]}],
})
# Mon 02-01 (two sessions), Wed 02-03, Mon 02-08, Wed 02-10: two calendar weeks, 6 hours.
PLAN = StudyPlan(sessions=[
    StudySession(date(2027, 2, 1), "Graphs", 1.5), StudySession(date(2027, 2, 1), "Graphs", 0.5),
    StudySession(date(2027, 2, 3), "Graphs", 1.0), StudySession(date(2027, 2, 8), "Heaps", 2.0),
    StudySession(date(2027, 2, 10), "Heaps", 1.0),
])
COLORS = ui.topic_colors(["Graphs", "Heaps"])


def count(html, cls):
    """How many elements carry exactly this class name."""
    return sum(cls in value.split() for value in re.findall(r'class="([^"]*)"', html))


# --- colours ----------------------------------------------------------------------


def test_topics_get_palette_colours_in_fixed_order():
    assert COLORS == {"Graphs": ui.TOPIC_PALETTE[0], "Heaps": ui.TOPIC_PALETTE[1]}


def test_colour_follows_the_topic_not_its_position_in_a_shorter_list():
    full = ui.topic_colors(["A", "B", "C"])
    assert ui.topic_colors(["A", "B", "C"])["C"] == full["C"] == ui.TOPIC_PALETTE[2]


def test_topics_beyond_the_palette_share_a_neutral_colour_instead_of_cycling():
    colors = ui.topic_colors([f"T{i}" for i in range(10)])
    assert colors["T7"] == ui.TOPIC_PALETTE[7]
    assert colors["T8"] == colors["T9"] == ui.OTHER_COLOR and ui.OTHER_COLOR not in ui.TOPIC_PALETTE


# --- numbers ----------------------------------------------------------------------


def test_plan_stats_totals_weeks_and_next_assessment():
    s = ui.plan_stats(COURSE, PLAN, today=date(2027, 2, 1))
    assert (s.sessions, s.hours, s.weeks, s.hours_per_week) == (5, 6.0, 2, 3.0)
    assert (s.next_title, s.next_days) == ("Midterm", 9)


def test_plan_stats_ignores_assessments_already_past():
    s = ui.plan_stats(COURSE, PLAN, today=date(2027, 2, 11))
    assert s.next_title is None and s.next_days is None


def test_week_starts_are_the_mondays_from_first_to_last_session():
    assert ui.week_starts(PLAN) == [date(2027, 2, 1), date(2027, 2, 8)]


def test_streak_counts_correct_answers_since_the_last_wrong_one():
    history = [Answer("A", 2, True), Answer("A", 2, False), Answer("B", 2, True), Answer("A", 1, True)]
    assert ui.streak(history) == 2 and ui.streak([]) == 0 and ui.streak(history[:2]) == 0


# --- week view --------------------------------------------------------------------


def test_week_view_has_seven_days_and_only_that_weeks_sessions():
    html = ui.week_html(COURSE, PLAN, date(2027, 2, 1), COLORS, today=date(2027, 2, 3))
    assert count(html, "sp-day") == 7
    assert count(html, "sp-session") == 3                      # 02-01 x2 and 02-03
    assert count(html, "sp-today") == 1
    assert "1.5 h" in html and "Graphs" in html and "Heaps" not in html


def test_week_view_marks_the_assessment_day_and_uses_topic_colours():
    html = ui.week_html(COURSE, PLAN, date(2027, 2, 8), COLORS, today=date(2027, 1, 1))
    assert count(html, "sp-exam") == 1 and "Midterm" in html
    assert COLORS["Heaps"] in html and COLORS["Graphs"] not in html


def test_days_without_sessions_say_so():
    html = ui.week_html(COURSE, PLAN, date(2027, 2, 1), COLORS, today=date(2027, 1, 1))
    assert count(html, "sp-free") == 5                          # Tue, Thu, Fri, Sat, Sun


# --- other components -------------------------------------------------------------


def test_topic_bars_scale_to_the_largest_value():
    html = ui.topic_bars_html([("Graphs", 6.0, "6 h"), ("Heaps", 1.5, "1.5 h")], COLORS)
    assert "width:100.0%" in html and "width:25.0%" in html and "6 h" in html


def test_level_dots_fill_as_many_dots_as_the_level():
    html = ui.level_dots_html(3)
    assert count(html, "sp-dot-on") == 3 and count(html, "sp-dot") == 5
    assert "Level 3 of 5" in html                               # not conveyed by dots alone


def test_progress_rows_show_level_answers_and_accuracy():
    rows = [{"Topic": "Graphs", "Level": 3, "Answered": 4, "Recent accuracy": "75%"},
            {"Topic": "Heaps", "Level": 2, "Answered": 0, "Recent accuracy": "-"}]
    html = ui.progress_html(rows, COLORS)
    assert "width:75%" in html and "4 answered" in html and "Not started" in html


def test_assessments_show_date_weight_countdown_and_topics():
    html = ui.assessments_html(COURSE, COLORS, today=date(2027, 2, 1))
    assert "Midterm" in html and "30%" in html and "in 9 days" in html and "Graphs" in html


def test_stat_cards_render_label_value_and_hint():
    html = ui.stat_cards_html([("Planned", "6 h", "over 2 weeks")])
    assert count(html, "sp-stat") == 1 and "6 h" in html and "over 2 weeks" in html


def test_question_card_shows_topic_level_and_prompt():
    q = Question(topic="Graphs", difficulty=4, prompt="Which is fastest?", options=list("abcd"),
                 answer_index=0, explanation="e")
    html = ui.question_html(q, COLORS)
    assert "Which is fastest?" in html and "Graphs" in html and count(html, "sp-dot-on") == 4


def test_banner_carries_its_kind_as_a_class_and_an_icon_label():
    html = ui.banner_html("demo", "Demo mode", "No key set.")
    assert count(html, "sp-banner-demo") == 1 and "Demo mode" in html and "No key set." in html


# --- escaping ---------------------------------------------------------------------


def test_text_from_files_and_the_model_is_always_escaped():
    course = Course.model_validate({
        "title": EVIL, "topics": [{"name": EVIL, "readings": [EVIL]}],
        "assessments": [{"title": EVIL, "kind": "exam", "due": "2027-02-10", "topics": [EVIL]}]})
    plan = StudyPlan(sessions=[StudySession(date(2027, 2, 1), EVIL, 1.0)])
    colors = ui.topic_colors([EVIL])
    q = Question(topic=EVIL, difficulty=1, prompt=EVIL, options=list("abcd"), answer_index=0, explanation="e")
    pieces = [
        ui.week_html(course, plan, date(2027, 2, 1), colors, today=date(2027, 2, 1)),
        ui.week_html(course, plan, date(2027, 2, 8), colors, today=date(2027, 2, 1)),
        ui.topic_bars_html([(EVIL, 1.0, EVIL)], colors),
        ui.progress_html([{"Topic": EVIL, "Level": 1, "Answered": 1, "Recent accuracy": "0%"}], colors),
        ui.assessments_html(course, colors, today=date(2027, 2, 1)),
        ui.topics_html(course, colors),
        ui.stat_cards_html([(EVIL, EVIL, EVIL)]),
        ui.question_html(q, colors),
        ui.banner_html("demo", EVIL, EVIL),
        ui.course_header_html(course, "files"),
    ]
    for html in pieces:
        assert "<script>" not in html and "&lt;script&gt;" in html
