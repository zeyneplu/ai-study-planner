"""Quiz generation: LLM text -> validated multiple-choice questions. Offline (MockLLM)."""

import json

import pytest
from pydantic import ValidationError

from study_planner.llm import MockLLM
from study_planner.quiz import Question, QuizGenerationError, generate_questions


def q(prompt, options=("right", "wrong 1", "wrong 2", "wrong 3"), answer_index=0):
    return {"prompt": prompt, "options": list(options), "answer_index": answer_index,
            "explanation": f"Because of {prompt}."}


def reply(*questions):
    return json.dumps({"questions": list(questions)})


def gen(llm, **kw):
    args = {"course": "CS 201", "topic": "Graphs", "difficulty": 3, "n": 2} | kw
    return generate_questions(llm, **args)


def test_returns_requested_number_of_questions_stamped_with_topic_and_difficulty():
    questions = gen(MockLLM([reply(q("BFS uses?"), q("DFS uses?"))]))
    assert [x.prompt for x in questions] == ["BFS uses?", "DFS uses?"]
    assert all(x.topic == "Graphs" and x.difficulty == 3 for x in questions)


def test_shuffling_keeps_the_marked_answer_correct():
    options = ("a queue", "a stack", "a heap", "a trie")
    (question,) = gen(MockLLM([reply(q("BFS uses?", options, answer_index=0))]), n=1)
    assert sorted(question.options) == sorted(options)
    assert question.options[question.answer_index] == "a queue"


def test_shuffling_spreads_answer_positions_and_is_repeatable():
    many = reply(*[q(f"Question {i}?") for i in range(10)])
    first = gen(MockLLM([many]), n=10)
    again = gen(MockLLM([many]), n=10)
    positions = [x.answer_index for x in first]
    assert len(set(positions)) > 1            # not always the first option
    assert positions == [x.answer_index for x in again]


def test_prompt_carries_topic_difficulty_count_material_and_questions_to_avoid():
    llm = MockLLM([reply(q("x?"), q("y?"))])
    gen(llm, context="Dijkstra fails with negative edges.", avoid=["What is BFS?"])
    text = llm.calls[0]["system"] + llm.calls[0]["prompt"]
    for expected in ("Graphs", "CS 201", "Dijkstra fails with negative edges.", "What is BFS?"):
        assert expected in text
    assert "2" in llm.calls[0]["prompt"] and "3" in llm.calls[0]["prompt"]


def test_difficulty_levels_produce_different_instructions():
    easy, hard = MockLLM([reply(q("x?"))]), MockLLM([reply(q("x?"))])
    gen(easy, difficulty=1, n=1)
    gen(hard, difficulty=5, n=1)
    assert easy.calls[0]["prompt"] != hard.calls[0]["prompt"]


@pytest.mark.parametrize("kw", [{"difficulty": 0}, {"difficulty": 6}, {"n": 0}, {"n": 11}])
def test_out_of_range_arguments_are_rejected_without_calling_the_llm(kw):
    llm = MockLLM()
    with pytest.raises(ValueError):
        gen(llm, **kw)
    assert llm.calls == []


def test_too_few_questions_triggers_one_retry():
    llm = MockLLM([reply(q("only one?")), reply(q("x?"), q("y?"))])
    assert len(gen(llm)) == 2
    assert len(llm.calls) == 2
    assert "only one?" in llm.calls[1]["prompt"]


def test_extra_questions_are_dropped():
    assert len(gen(MockLLM([reply(q("a?"), q("b?"), q("c?"))]))) == 2


def test_gives_up_after_one_retry():
    llm = MockLLM(["not json", reply(q("a?"))])
    with pytest.raises(QuizGenerationError):
        gen(llm)
    assert len(llm.calls) == 2


# --- Question validation ---------------------------------------------------------


def make(**changes):
    return Question.model_validate({"topic": "Graphs", "difficulty": 3} | q("x?") | changes)


def test_question_needs_exactly_four_options():
    with pytest.raises(ValidationError):
        make(options=["a", "b", "c"])


def test_duplicate_options_are_rejected():
    with pytest.raises(ValidationError, match="[Dd]uplicate"):
        make(options=["Queue", "stack", "queue ", "heap"])


def test_answer_index_must_point_at_an_option():
    with pytest.raises(ValidationError):
        make(answer_index=4)


@pytest.mark.parametrize("level", [1, 2, 3, 4, 5])
def test_prompt_explains_the_requested_difficulty_level_only(level):
    from study_planner.quiz import DIFFICULTY_RUBRIC

    llm = MockLLM([reply(q("x?"))])
    gen(llm, difficulty=level, n=1)
    prompt = llm.calls[0]["prompt"]
    assert DIFFICULTY_RUBRIC[level] in prompt
    assert not any(DIFFICULTY_RUBRIC[other] in prompt for other in DIFFICULTY_RUBRIC if other != level)
