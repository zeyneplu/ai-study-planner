"""Adaptive difficulty: pure functions over the answer history. Expected values by hand."""

import pytest

from study_planner.adaptive import Answer, difficulty_for, next_topic, progress


def answers(topic, pattern):
    """'CCW' -> correct, correct, wrong on `topic`, each asked at the topic's level at
    that moment, as a real quiz session does."""
    history = []
    for c in pattern:
        history.append(Answer(topic=topic, difficulty=difficulty_for(topic, history), correct=c == "C"))
    return history


# --- difficulty_for: 2-up / 1-down staircase, start 2, range 1-5 -----------------


@pytest.mark.parametrize("pattern, expected", [
    ("", 2),          # new topic starts at 2
    ("C", 2),         # one correct is not enough to move up
    ("CC", 3),        # two in a row -> up
    ("W", 1),         # any wrong -> down
    ("CW", 1),        # streak broken by a wrong answer -> down from 2
    ("CCC", 3),       # streak resets after moving up: needs two more at level 3
    ("CCCC", 4),
    ("CCWCC", 3),     # 2 -> 3 -> 2 -> 3
    ("C" * 20, 5),    # capped at 5
    ("W" * 5, 1),     # floored at 1
    ("WCC", 2),       # 1 -> 2
])
def test_staircase(pattern, expected):
    assert difficulty_for("Graphs", answers("Graphs", pattern)) == expected


def test_answers_on_other_topics_do_not_count():
    history = answers("Heaps", "CCCC") + answers("Graphs", "W")
    assert difficulty_for("Graphs", history) == 1
    assert difficulty_for("Heaps", history) == 4


def test_topic_names_match_exactly():
    assert difficulty_for("graphs", answers("Graphs", "CC")) == 2


# --- progress ---------------------------------------------------------------------


def test_progress_reports_level_count_and_recent_accuracy():
    # WWCCCC: 2 -> 1 -> 1 -> (C) 1 -> (C) 2 -> (C) 2 -> (C) 3
    p = progress("Graphs", answers("Graphs", "WWCCCC"))
    assert (p.difficulty, p.answered, p.recent_accuracy) == (3, 6, 4 / 6)


def test_recent_accuracy_uses_only_the_last_six_answers():
    # The last six of WWWWCCCCCC are CCCCCC.
    p = progress("Graphs", answers("Graphs", "WWWWCCCCCC"))
    assert p.recent_accuracy == 1.0      # last six are all correct
    assert p.answered == 10


def test_progress_of_unseen_topic():
    p = progress("Graphs", [])
    assert (p.difficulty, p.answered, p.recent_accuracy) == (2, 0, None)


# --- next_topic -------------------------------------------------------------------


def test_unquizzed_topics_come_first_in_given_order():
    history = answers("A", "CC")
    assert next_topic(["A", "B", "C"], history) == "B"


def test_weakest_topic_is_chosen_when_all_have_been_quizzed():
    # A at level 3, B at level 1, C at level 2
    history = answers("A", "CC") + answers("B", "W") + answers("C", "C")
    assert next_topic(["A", "B", "C"], history) == "B"


def test_lower_recent_accuracy_breaks_a_level_tie():
    # Both at level 2. A "WCC": 2 -> 1 -> 1 -> 2, accuracy 2/3. B "C": level 2, accuracy 1/1.
    history = answers("B", "C") + answers("A", "WCC")
    assert next_topic(["A", "B"], history) == "A"


def test_full_tie_goes_to_the_topic_quizzed_least_recently():
    history = answers("A", "C") + answers("B", "C")   # same level, same accuracy
    assert next_topic(["A", "B"], history) == "A"
    assert next_topic(["B", "A"], history) == "A"     # not just list order


def test_next_topic_needs_at_least_one_topic():
    with pytest.raises(ValueError):
        next_topic([], [])


def test_answer_difficulty_must_be_1_to_5():
    with pytest.raises(ValueError):
        Answer(topic="A", difficulty=6, correct=True)


# --- answers at a level other than the student's (review fix) ----------------------


def test_right_answers_on_easier_questions_do_not_raise_the_level():
    history = [Answer("T", 1, True), Answer("T", 1, True), Answer("T", 1, True)]     # level is 2
    assert difficulty_for("T", history) == 2


def test_right_answers_on_harder_questions_count_towards_moving_up():
    assert difficulty_for("T", [Answer("T", 4, True), Answer("T", 5, True)]) == 3


def test_a_wrong_answer_on_a_harder_question_does_not_lower_the_level():
    assert difficulty_for("T", [Answer("T", 4, False)]) == 2


def test_a_wrong_answer_on_a_harder_question_still_breaks_the_streak():
    history = [Answer("T", 2, True), Answer("T", 4, False), Answer("T", 2, True)]
    assert difficulty_for("T", history) == 2          # one right, a miss, one right: no two in a row


def test_a_wrong_answer_on_an_easier_question_lowers_the_level():
    assert difficulty_for("T", [Answer("T", 1, False)]) == 1
