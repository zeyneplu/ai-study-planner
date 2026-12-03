# ai-study-planner

An AI agent that will take uploaded syllabi and course materials and generate a
personalised study plan plus quizzes that adapt in difficulty as the student answers.

**Status: early scaffold.** The planning and quiz features are not built yet. See
[PLAN.md](PLAN.md) for the step-by-step build plan and what is done so far.

## What works right now

- An installable Python package (`study_planner`) with environment-based configuration.
- Text extraction from `.txt`, `.md` and `.pdf` files (`study_planner.ingest`). Scanned
  PDFs without a text layer are not supported. This is a library function only; there is
  no upload UI yet.
- A status command that reports whether an API key is configured.
- A small test suite.

## Setup

Requires Python 3.11+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # optional: add your ANTHROPIC_API_KEY
```

## Run

```bash
python -m study_planner   # prints version, model and whether it is in mock or live mode
pytest                    # run the tests
```

## Planned stack

Python, the Anthropic SDK for LLM calls, and a Streamlit UI.
