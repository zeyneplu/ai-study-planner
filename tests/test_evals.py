"""Evaluation harness: scorers (hand-computed), cost, and the runner with a budget cap."""

import json
from types import SimpleNamespace

import pytest

from study_planner import evals
from study_planner.llm import AnthropicLLM, MockLLM

# --- topic matching ---------------------------------------------------------------


@pytest.mark.parametrize("a, b, same", [
    ("Graphs", "graphs", True),
    ("Graphs", "Graphs: BFS, DFS, shortest paths", True),          # one name contains the other
    ("Trees and BSTs", "Trees and binary search trees", True),
    ("Dynamic programming", "Dynamic Programming (DP)", True),
    ("Heaps", "Hashing", False),
    ("Graphs", "Greedy algorithms", False),
    ("Linear regression", "Logistic regression", False),
])
def test_topic_names_match_when_they_mean_the_same_unit(a, b, same):
    assert evals.same_topic(a, b) is same


def test_topic_scores_are_precision_recall_and_f1():
    # 4 expected, 3 predicted, 2 of them correct: P = 2/3, R = 2/4, F1 = 4/7.
    expected = ["Graphs", "Heaps", "Sorting", "Hashing"]
    predicted = ["graphs", "Heaps and priority queues", "Recursion"]
    s = evals.score_topics(expected, predicted)
    assert (s["matched"], s["precision"], s["recall"]) == (2, pytest.approx(2 / 3), 0.5)
    assert s["f1"] == pytest.approx(4 / 7)


def test_each_expected_topic_can_be_matched_only_once():
    s = evals.score_topics(["Graphs"], ["Graphs", "Graphs: BFS"])
    assert (s["matched"], s["precision"], s["recall"]) == (1, 0.5, 1.0)


def test_one_predicted_topic_cannot_be_credited_to_two_labels():
    s = evals.score_topics(["Graphs", "Graph algorithms"], ["Graphs"])
    assert (s["matched"], s["recall"], s["missed"]) == (1, 0.5, ["Graph algorithms"])


def test_empty_prediction_scores_zero_without_dividing_by_zero():
    s = evals.score_topics(["Graphs"], [])
    assert (s["precision"], s["recall"], s["f1"]) == (0.0, 0.0, 0.0)


# --- assessments ------------------------------------------------------------------


def test_assessment_scores_use_exact_dates_and_weight_error():
    expected = [{"title": "Midterm", "due": "2027-03-10", "weight": 30},
                {"title": "Final", "due": "2027-05-14", "weight": 50},
                {"title": "Project", "due": "2027-04-20", "weight": 20}]
    predicted = [{"title": "Midterm exam", "due": "2027-03-10", "weight": 25},     # weight off by 5
                 {"title": "Final exam", "due": "2027-05-15", "weight": 50}]       # date off by a day
    s = evals.score_assessments(expected, predicted)
    assert (s["dates_matched"], s["date_precision"], s["date_recall"]) == (1, 0.5, pytest.approx(1 / 3))
    assert s["mean_weight_error"] == 5.0


def test_weight_error_is_none_when_no_weights_can_be_compared():
    s = evals.score_assessments([{"title": "Final", "due": "2027-05-14", "weight": None}],
                                [{"title": "Final", "due": "2027-05-14", "weight": 40}])
    assert s["dates_matched"] == 1 and s["mean_weight_error"] is None


# --- cost -------------------------------------------------------------------------


def test_cost_uses_the_price_per_million_tokens():
    usage = [{"model": "claude-opus-5-5", "input_tokens": 1_000_000, "output_tokens": 100_000}]
    assert evals.cost_usd(usage) == pytest.approx(4.0 + 2.0)      # $4/M in, $20/M out


def test_cost_of_an_unknown_model_is_not_guessed():
    assert evals.cost_usd([{"model": "mystery", "input_tokens": 10, "output_tokens": 10}]) is None


def test_anthropic_client_records_token_usage_per_call():
    reply = SimpleNamespace(content=[SimpleNamespace(type="text", text="ok")], stop_reason="end_turn",
                            usage=SimpleNamespace(input_tokens=120, output_tokens=30))
    create = lambda **kw: reply  # noqa: E731
    client = SimpleNamespace(messages=SimpleNamespace(create=create),
                             beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    llm = AnthropicLLM(client=client, model="claude-opus-5-5")
    llm.complete(system="s", prompt="p")
    assert len(llm.usage) == 1
    assert (llm.usage[0]["model"], llm.usage[0]["input_tokens"], llm.usage[0]["output_tokens"]) == (
        "claude-opus-5-5", 120, 30)
    assert llm.usage[0]["seconds"] >= 0


# --- dataset and runner -------------------------------------------------------------

GOOD = {"title": "CS 1", "topics": [{"name": "Graphs"}, {"name": "Heaps"}],
        "assessments": [{"title": "Final", "kind": "exam", "due": "2027-05-14", "weight": 50, "topics": []}]}


def write_item(folder, name, topics=("Graphs", "Heaps")):
    (folder / f"{name}.md").write_text(f"# {name}\nTopics: {', '.join(topics)}\nFinal exam 2027-05-14 (50%)")
    (folder / f"{name}.json").write_text(json.dumps({
        "id": name, "description": "test item", "synthetic": True,
        "expected": {"topics": list(topics),
                     "assessments": [{"title": "Final", "due": "2027-05-14", "weight": 50}]}}))


def test_dataset_loads_every_labelled_syllabus_in_name_order(tmp_path):
    write_item(tmp_path, "b"); write_item(tmp_path, "a")
    items = evals.load_dataset(tmp_path)
    assert [i.id for i in items] == ["a", "b"]
    assert "Final exam 2027-05-14" in items[0].syllabus and items[0].expected["topics"] == ["Graphs", "Heaps"]


def test_label_file_without_its_syllabus_is_an_error(tmp_path):
    write_item(tmp_path, "a"); (tmp_path / "a.md").unlink()
    with pytest.raises(FileNotFoundError, match="a.md"):
        evals.load_dataset(tmp_path)


def test_run_scores_each_item_and_averages(tmp_path):
    write_item(tmp_path, "a"); write_item(tmp_path, "b", topics=("Graphs", "Heaps", "Sorting", "Hashing"))
    llm = MockLLM([json.dumps(GOOD), json.dumps(GOOD)])
    report = evals.run(evals.load_dataset(tmp_path), llm)
    assert [r["id"] for r in report["items"]] == ["a", "b"]
    assert report["items"][0]["topics"]["f1"] == 1.0
    assert report["items"][1]["topics"]["recall"] == 0.5          # found 2 of 4
    assert report["summary"]["topic_f1"] == pytest.approx((1.0 + 2 / 3) / 2)
    assert report["summary"]["date_recall"] == 1.0
    assert report["prompt_version"] == evals.PROMPT_VERSION


def test_run_records_a_parse_failure_and_scores_it_as_zero(tmp_path):
    write_item(tmp_path, "a")
    report = evals.run(evals.load_dataset(tmp_path), MockLLM(["junk", "junk"]))
    item = report["items"][0]
    assert "error" in item and item["topics"]["f1"] == 0.0
    assert report["summary"]["failed"] == 1


class MeteredLLM(MockLLM):
    """A mock that reports usage like the real client: 100k output tokens per call ($2)."""

    def __init__(self, responses):
        super().__init__(responses)
        self.usage = []

    def complete(self, *, system, prompt):
        self.usage.append({"model": "claude-opus-5-5", "input_tokens": 0, "output_tokens": 100_000, "seconds": 1.0})
        return super().complete(system=system, prompt=prompt)


def test_run_stops_before_exceeding_the_budget(tmp_path):
    for name in "abc":
        write_item(tmp_path, name)
    llm = MeteredLLM([json.dumps(GOOD)] * 3)
    report = evals.run(evals.load_dataset(tmp_path), llm, max_usd=3.0)
    # Item a costs $2. Another item like it would bring the total to $4 > $3, so b and c
    # are skipped and the spend stays under the cap.
    assert [r["id"] for r in report["items"]] == ["a"]
    assert report["skipped_for_budget"] == ["b", "c"]
    assert report["summary"]["cost_usd"] == pytest.approx(2.0)


def test_run_continues_while_the_next_item_still_fits(tmp_path):
    for name in "abc":
        write_item(tmp_path, name)
    report = evals.run(evals.load_dataset(tmp_path), MeteredLLM([json.dumps(GOOD)] * 3), max_usd=4.0)
    assert [r["id"] for r in report["items"]] == ["a", "b"] and report["skipped_for_budget"] == ["c"]


def test_shipped_dataset_is_well_formed():
    from datetime import date
    from pathlib import Path

    folder = Path(__file__).parents[1] / "evals" / "data"
    items = evals.load_dataset(folder)
    assert len(items) >= 6
    for item in items:
        assert (folder / f"{item.id}.md").exists(), item.id          # id matches the file name
        assert 4 <= len(item.expected["topics"]) <= 15
        for a in item.expected["assessments"]:
            date.fromisoformat(a["due"])                              # labels use ISO dates


# --- review fixes -------------------------------------------------------------------


def test_a_short_label_does_not_steal_the_match_of_a_more_specific_one():
    s = evals.score_topics(["Search", "Heuristic search"], ["Heuristic search", "Uninformed search"])
    assert (s["matched"], s["recall"], s["missed"]) == (2, 1.0, [])


def test_exact_names_are_matched_before_looser_ones():
    s = evals.score_topics(["Graphs", "Graph algorithms"], ["Graph algorithms", "Graphs"])
    assert s["matched"] == 2


def test_run_cost_counts_only_this_runs_calls(tmp_path):
    write_item(tmp_path, "a")
    llm = MeteredLLM([json.dumps(GOOD)] * 2)
    evals.run(evals.load_dataset(tmp_path), llm)
    second = evals.run(evals.load_dataset(tmp_path), llm)
    assert second["summary"]["cost_usd"] == pytest.approx(2.0)      # not 4.0


def test_json_files_that_are_not_label_files_are_ignored(tmp_path):
    write_item(tmp_path, "a")
    (tmp_path / "result.json").write_text(json.dumps({"summary": {}, "items": []}))
    assert [i.id for i in evals.load_dataset(tmp_path)] == ["a"]
