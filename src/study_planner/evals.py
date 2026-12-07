"""Measure how well syllabus parsing works, against hand-labelled syllabi.

A dataset is a folder of pairs: `<id>.md` (the syllabus text) and `<id>.json` (labels):

    {"id": "...", "description": "...", "synthetic": true,
     "expected": {"topics": ["Graphs", ...],
                  "assessments": [{"title": "Final", "due": "2027-05-14", "weight": 50}]}}

Run:  python -m study_planner.evals evals/data --max-usd 1.00 --out evals/results/run.json

Scores: topic precision / recall / F1 (names matched leniently, each label at most once),
assessment dates (exact match), mean absolute weight error, plus cost and seconds.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .llm import LLMClient, LLMError
from .syllabus import PROMPT_VERSION, SyllabusParseError, parse_syllabus

__all__ = ["PROMPT_VERSION", "same_topic", "score_topics", "score_assessments", "cost_usd", "load_dataset", "run"]

# USD per million tokens (input, output). Update when prices change.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

_STOPWORDS = {"and", "the", "of", "to", "in", "a", "an", "for", "with", "on", "introduction", "intro",
              "basics", "overview", "part", "unit", "week", "lecture"}
_ALIASES = {
    "bst": "binary search tree", "dp": "dynamic programming", "bfs": "breadth first search",
    "dfs": "depth first search", "ml": "machine learning", "nn": "neural network",
    "csp": "constraint satisfaction problem", "mdp": "markov decision process",
    "rl": "reinforcement learning", "nlp": "natural language processing",
}
JACCARD_MATCH = 0.6


def _tokens(name: str) -> frozenset[str]:
    words = []
    for word in re.findall(r"[a-z0-9]+", name.lower()):
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.extend(_ALIASES.get(word, word).split())
    stemmed = {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words}
    return frozenset(stemmed - _STOPWORDS)


def same_topic(a: str, b: str) -> bool:
    """Lenient name match: same content words, one name contained in the other, or a
    large overlap. Abbreviations such as BST and DP are expanded first."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    if ta <= tb or tb <= ta:
        return True
    return len(ta & tb) / len(ta | tb) >= JACCARD_MATCH


def _prf(matched: int, n_expected: int, n_predicted: int) -> tuple[float, float, float]:
    precision = matched / n_predicted if n_predicted else 0.0
    recall = matched / n_expected if n_expected else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def score_topics(expected: list[str], predicted: list[str]) -> dict[str, Any]:
    """One-to-one matching. Pairs are taken closest first (identical content words, then
    by word overlap), so a short label such as "Search" cannot take the prediction that
    a more specific label needs."""
    pairs = []
    for i, want in enumerate(expected):
        for j, got in enumerate(predicted):
            if same_topic(want, got):
                a, b = _tokens(want), _tokens(got)
                pairs.append((-(len(a & b) / len(a | b)), i, j))
    used_expected: set[int] = set()
    used_predicted: set[int] = set()
    for _, i, j in sorted(pairs):
        if i not in used_expected and j not in used_predicted:
            used_expected.add(i)
            used_predicted.add(j)
    matched = len(used_expected)
    precision, recall, f1 = _prf(matched, len(expected), len(predicted))
    return {"matched": matched, "precision": precision, "recall": recall, "f1": f1,
            "missed": [n for i, n in enumerate(expected) if i not in used_expected],
            "extra": [n for j, n in enumerate(predicted) if j not in used_predicted]}


def score_assessments(expected: list[dict], predicted: list[dict]) -> dict[str, Any]:
    unused = list(predicted)
    matched = 0
    weight_errors = []
    for want in expected:
        hit = next((p for p in unused if str(p.get("due")) == str(want.get("due"))), None)
        if hit is None:
            continue
        unused.remove(hit)
        matched += 1
        if want.get("weight") is not None and hit.get("weight") is not None:
            weight_errors.append(abs(float(want["weight"]) - float(hit["weight"])))
    precision, recall, _ = _prf(matched, len(expected), len(predicted))
    return {"dates_matched": matched, "date_precision": precision, "date_recall": recall,
            "mean_weight_error": sum(weight_errors) / len(weight_errors) if weight_errors else None}


def cost_usd(usage: list[dict]) -> float | None:
    """Cost of the recorded API calls, or None if a model's price is not known."""
    total = 0.0
    for call in usage:
        if call["model"] not in PRICES:
            return None
        price_in, price_out = PRICES[call["model"]]
        total += call["input_tokens"] / 1e6 * price_in + call["output_tokens"] / 1e6 * price_out
    return total


@dataclass(frozen=True)
class EvalItem:
    id: str
    syllabus: str
    expected: dict
    description: str = ""
    synthetic: bool = False


def load_dataset(folder: str | Path) -> list[EvalItem]:
    items = []
    for label_file in sorted(Path(folder).glob("*.json")):
        labels = json.loads(label_file.read_text())
        if not isinstance(labels, dict) or "expected" not in labels:
            continue  # some other JSON file, e.g. a saved report
        text_file = label_file.with_suffix(".md")
        if not text_file.exists():
            raise FileNotFoundError(f"{label_file.name} has no syllabus file {text_file.name}")
        items.append(EvalItem(id=labels["id"], syllabus=text_file.read_text(), expected=labels["expected"],
                              description=labels.get("description", ""), synthetic=labels.get("synthetic", False)))
    return items


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def run(items: list[EvalItem], llm: LLMClient, *, max_usd: float | None = None) -> dict[str, Any]:
    """Parse every syllabus with `llm` and score it. With `max_usd`, an item is skipped
    when the spend so far plus the most expensive item so far would exceed the cap
    (the first item always runs)."""
    usage: list[dict] = getattr(llm, "usage", [])
    first_call = len(usage)  # an llm reused across runs keeps earlier calls in its log
    results, skipped = [], []
    spent, dearest = 0.0, 0.0
    for item in items:
        if max_usd is not None and results and spent + dearest > max_usd:
            skipped.append(item.id)
            continue
        calls_before, started = len(usage), time.perf_counter()
        result: dict[str, Any] = {"id": item.id}
        try:
            course = parse_syllabus(item.syllabus, llm)
        except (SyllabusParseError, LLMError) as exc:
            result["error"] = str(exc)[:500]
            topics, assessments = [], []
        else:
            topics = [t.name for t in course.topics]
            assessments = [a.model_dump(mode="json") for a in course.assessments]
        result["topics"] = score_topics(item.expected["topics"], topics)
        result["assessments"] = score_assessments(item.expected.get("assessments", []), assessments)
        result["predicted_topics"] = topics
        result["seconds"] = time.perf_counter() - started
        result["calls"] = len(usage) - calls_before
        result["cost_usd"] = cost_usd(usage[calls_before:])
        item_cost = result["cost_usd"] or 0.0
        spent, dearest = spent + item_cost, max(dearest, item_cost)
        results.append(result)

    weight_errors = [r["assessments"]["mean_weight_error"] for r in results
                     if r["assessments"]["mean_weight_error"] is not None]
    summary = {
        "items": len(results),
        "failed": sum(1 for r in results if "error" in r),
        "topic_precision": _mean([r["topics"]["precision"] for r in results]),
        "topic_recall": _mean([r["topics"]["recall"] for r in results]),
        "topic_f1": _mean([r["topics"]["f1"] for r in results]),
        "date_precision": _mean([r["assessments"]["date_precision"] for r in results]),
        "date_recall": _mean([r["assessments"]["date_recall"] for r in results]),
        "mean_weight_error": _mean(weight_errors),
        "mean_seconds": _mean([r["seconds"] for r in results]),
        "cost_usd": cost_usd(usage[first_call:]),
    }
    return {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": getattr(llm, "model", "mock"),
        "prompt_version": PROMPT_VERSION,
        "items": results,
        "skipped_for_budget": skipped,
        "summary": summary,
    }


def format_report(report: dict[str, Any]) -> str:
    lines = [f"model {report['model']} | prompt {report['prompt_version']} | {report['date']}", "",
             f"{'item':28s} {'topic P':>8s} {'R':>6s} {'F1':>6s} {'dates R':>8s} {'sec':>6s} {'$':>7s}"]
    for r in report["items"]:
        t, a = r["topics"], r["assessments"]
        cost = "?" if r["cost_usd"] is None else f"{r['cost_usd']:.3f}"
        flag = "  PARSE FAILED" if "error" in r else ""
        lines.append(f"{r['id'][:28]:28s} {t['precision']:8.2f} {t['recall']:6.2f} {t['f1']:6.2f} "
                     f"{a['date_recall']:8.2f} {r['seconds']:6.1f} {cost:>7s}{flag}")
    s = report["summary"]
    total = "?" if s["cost_usd"] is None else f"{s['cost_usd']:.3f}"
    lines += ["", f"mean topic F1 {s['topic_f1']:.2f} (P {s['topic_precision']:.2f}, R {s['topic_recall']:.2f}) | "
                  f"date recall {s['date_recall']:.2f}, precision {s['date_precision']:.2f} | "
                  f"failed {s['failed']}/{s['items']} | total ${total}"]
    if report["skipped_for_budget"]:
        lines.append(f"skipped for budget: {', '.join(report['skipped_for_budget'])}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from .config import load_settings
    from .llm import get_llm

    parser = argparse.ArgumentParser(description="Score syllabus parsing against labelled syllabi.")
    parser.add_argument("data", help="folder with <id>.md and <id>.json pairs")
    parser.add_argument("--max-usd", type=float, default=0.50, help="spending cap for this run (default 0.50)")
    parser.add_argument("--out", help="write the full report as JSON to this file")
    args = parser.parse_args(argv)

    settings = load_settings()
    if settings.use_mock:
        print("No ANTHROPIC_API_KEY is set: the mock model cannot parse syllabi, so there is nothing to measure.")
        return 2
    report = run(load_dataset(args.data), get_llm(settings), max_usd=args.max_usd)
    print(format_report(report))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
