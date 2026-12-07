"""Quiz session state machine and question sources. Pure code, no Streamlit, no network."""

import json

import pytest

from study_planner.demo import DEMO_QUESTIONS, demo_course
from study_planner.llm import MockLLM
from study_planner.quiz import Question, QuizGenerationError
from study_planner.quiz_session import DemoQuestionSource, LLMQuestionSource, QuizSession


def make_q(topic, level, n=0, answer=1):
    return Question(topic=topic, difficulty=level, prompt=f"{topic} L{level} #{n}?",
                    options=["w0", "right", "w2", "w3"], answer_index=answer, explanation="why")


class Bank:
    """A source with unlimited questions; records every request."""

    def __init__(self, missing=()):
        self.requests, self.missing, self.count = [], set(missing), 0

    def get(self, topic, difficulty, seen, *, nearest=False):
        self.requests.append((topic, difficulty, set(seen)))
        if topic in self.missing:
            return None
        self.count += 1
        return make_q(topic, difficulty, self.count)


# --- QuizSession ------------------------------------------------------------------


def test_first_question_is_first_topic_at_start_level():
    q = QuizSession(["A", "B"], Bank()).next_question()
    assert (q.topic, q.difficulty) == ("A", 2)


def test_unquizzed_topic_comes_next():
    s = QuizSession(["A", "B"], Bank())
    s.next_question(); s.answer(1)
    assert s.next_question().topic == "B"


def test_answer_gives_feedback_and_records_history():
    s = QuizSession(["A"], Bank())
    s.next_question()
    fb = s.answer(0)
    assert (fb.correct, fb.correct_option, fb.explanation) == (False, "right", "why")
    assert [(a.topic, a.difficulty, a.correct) for a in s.history] == [("A", 2, False)]
    assert s.current is None


def test_two_correct_answers_raise_the_level():
    s = QuizSession(["A"], Bank())
    for _ in range(2):
        s.next_question(); s.answer(1)
    assert s.next_question().difficulty == 3


def test_a_wrong_answer_lowers_the_level():
    s = QuizSession(["A"], Bank())
    s.next_question(); s.answer(0)
    assert s.next_question().difficulty == 1


def test_seen_questions_are_passed_to_the_source():
    bank = Bank()
    s = QuizSession(["A"], bank)
    first = s.next_question(); s.answer(1)
    s.next_question()
    assert bank.requests[1][2] == {first.prompt}


def test_answering_without_a_question_is_an_error():
    with pytest.raises(ValueError):
        QuizSession(["A"], Bank()).answer(0)


def test_topic_without_questions_is_skipped():
    s = QuizSession(["A", "B"], Bank(missing={"A"}))
    assert s.next_question().topic == "B"


def test_returns_none_when_no_topic_has_questions_left():
    assert QuizSession(["A", "B"], Bank(missing={"A", "B"})).next_question() is None


def test_progress_rows_report_level_answers_and_accuracy():
    s = QuizSession(["A", "B"], Bank())
    s.next_question(); s.answer(1)          # A correct
    rows = {r["Topic"]: r for r in s.progress_rows()}
    assert rows["A"] == {"Topic": "A", "Level": 2, "Answered": 1, "Recent accuracy": "100%"}
    assert rows["B"] == {"Topic": "B", "Level": 2, "Answered": 0, "Recent accuracy": "-"}


# --- DemoQuestionSource -----------------------------------------------------------


def test_demo_bank_covers_every_demo_topic_at_every_level():
    have = {(q.topic, q.difficulty) for q in DEMO_QUESTIONS}
    for topic in demo_course().topics:
        for level in range(1, 6):
            assert (topic.name, level) in have, (topic.name, level)


def test_demo_bank_does_not_always_put_the_answer_first():
    assert len({q.answer_index for q in DEMO_QUESTIONS}) == 4


def test_demo_source_returns_a_question_at_the_requested_level():
    src = DemoQuestionSource([make_q("A", 1), make_q("A", 3)])
    assert src.get("A", 3, set()).difficulty == 3


def test_demo_source_gives_only_the_exact_level_unless_asked_for_nearest():
    l1, l3, l4 = make_q("A", 1), make_q("A", 3), make_q("A", 4)
    src = DemoQuestionSource([l1, l3, l4])
    assert src.get("A", 2, set()) is None
    assert src.get("A", 3, {l3.prompt}) is None
    assert src.get("A", 3, {l3.prompt}, nearest=True).difficulty == 4   # |4-3| = 1 beats |1-3| = 2
    assert src.get("A", 2, set(), nearest=True).difficulty == 1         # tie 1 vs 3: easier first
    assert src.get("A", 3, {l1.prompt, l3.prompt, l4.prompt}, nearest=True) is None


def test_quiz_moves_to_another_topic_rather_than_change_level():
    # The case seen in the browser: A's level-2 question is answered wrongly (A drops to
    # level 1), its level-1 question is then used, and only a level-3 question is left
    # for A. B still has a question at its own level (2), so B must come next.
    bank = [make_q("A", 2), make_q("A", 1), make_q("A", 3), make_q("B", 2, 1), make_q("B", 2, 2)]
    s = QuizSession(["A", "B"], DemoQuestionSource(bank))
    asked = []
    for choice in (0, 1, 1):           # A L2 wrong, B L2 right, A L1 right
        q = s.next_question(); asked.append((q.topic, q.difficulty)); s.answer(choice)
    assert asked == [("A", 2), ("B", 2), ("A", 1)]
    q = s.next_question()              # A is weakest but has no level-1 question left
    assert (q.topic, q.difficulty) == ("B", 2)


def test_quiz_uses_the_nearest_level_only_when_no_topic_has_the_right_one():
    s = QuizSession(["A"], DemoQuestionSource([make_q("A", 4)]))
    assert s.next_question().difficulty == 4


def test_a_topic_is_asked_again_once_its_level_has_questions():
    # A has nothing at level 2, so B is asked first; A's level-3 question is not used
    # while B has a level-2 one. After B's are gone, A comes back via the nearest level.
    s = QuizSession(["A", "B"], DemoQuestionSource([make_q("A", 3), make_q("B", 2)]))
    first = s.next_question(); s.answer(1)
    second = s.next_question()
    assert (first.topic, second.topic) == ("B", "A")


# --- LLMQuestionSource ------------------------------------------------------------


def reply(*prompts):
    return json.dumps({"questions": [
        {"prompt": p, "options": ["a", "b", "c", "d"], "answer_index": 2, "explanation": "e"} for p in prompts]})


def test_llm_source_asks_for_topic_and_level_and_passes_seen_questions():
    llm = MockLLM([reply("q1?", "q2?", "q3?")])
    q = LLMQuestionSource(llm, course="CS 201").get("Graphs", 4, {"old?"})
    assert (q.topic, q.difficulty) == ("Graphs", 4)
    prompt = llm.calls[0]["prompt"]
    assert "Graphs" in prompt and "4 of 5" in prompt and "old?" in prompt


def test_llm_source_serves_buffered_questions_before_calling_again():
    llm = MockLLM([reply("q1?", "q2?", "q3?")])
    src = LLMQuestionSource(llm, course="CS 201")
    prompts = [src.get("Graphs", 2, set()).prompt for _ in range(3)]
    assert prompts == ["q1?", "q2?", "q3?"] and len(llm.calls) == 1


def test_llm_source_does_not_serve_a_buffered_question_already_seen():
    llm = MockLLM([reply("q1?", "q2?", "q3?"), reply("q4?", "q5?", "q6?")])
    src = LLMQuestionSource(llm, course="CS 201")
    src.get("Graphs", 2, set())
    assert src.get("Graphs", 2, {"q2?", "q3?"}).prompt == "q4?"


def test_llm_source_lets_generation_errors_through():
    with pytest.raises(QuizGenerationError):
        LLMQuestionSource(MockLLM(["junk", "junk"]), course="C").get("Graphs", 2, set())


def test_restored_session_continues_from_saved_history_and_seen():
    from study_planner.adaptive import Answer

    bank = Bank()
    s = QuizSession(["A"], bank, history=[Answer("A", 2, True), Answer("A", 2, True)], seen={"old?"})
    q = s.next_question()
    assert q.difficulty == 3                 # two correct answers already on record
    assert "old?" in bank.requests[0][2]     # saved questions are still avoided


# --- Demo bank is large enough for the staircase ----------------------------------


def test_demo_bank_has_two_questions_per_topic_and_level():
    from collections import Counter

    counts = Counter((q.topic, q.difficulty) for q in DEMO_QUESTIONS)
    for topic in demo_course().topics:
        for level in range(1, 6):
            assert counts[(topic.name, level)] >= 2, (topic.name, level)


def test_demo_question_prompts_are_unique():
    prompts = [q.prompt for q in DEMO_QUESTIONS]
    assert len(prompts) == len(set(prompts))     # "seen" tracking relies on this


def test_a_student_who_answers_everything_right_never_gets_an_off_level_demo_question():
    # Per topic: two right at level 2, 3, 4 and 5 = 8 questions; 6 topics = 48 questions.
    from study_planner.adaptive import difficulty_for

    s = QuizSession([t.name for t in demo_course().topics], DemoQuestionSource(DEMO_QUESTIONS))
    for _ in range(48):
        q = s.next_question()
        assert q.difficulty == difficulty_for(q.topic, s.history), (q.topic, q.difficulty)
        s.answer(q.answer_index)


# --- review fix: generated questions are checked against what was already seen -----


def test_llm_source_skips_a_generated_question_the_student_has_seen():
    llm = MockLLM([reply("old?", "new 1?", "new 2?")])
    q = LLMQuestionSource(llm, course="C").get("Graphs", 2, {"old?"})
    assert q.prompt == "new 1?"


def test_llm_source_returns_none_when_the_model_only_repeats_itself():
    llm = MockLLM([reply("a?", "b?", "c?")])
    assert LLMQuestionSource(llm, course="C").get("Graphs", 2, {"a?", "b?", "c?"}) is None
