# ai-study-planner

An AI agent that will take uploaded syllabi and course materials and generate a
personalised study plan plus quizzes that adapt in difficulty as the student answers.

**Status: early scaffold.** The planning and quiz features are not built yet. See
[PLAN.md](PLAN.md) for the step-by-step build plan and what is done so far.

## What works right now

- A Streamlit page (`streamlit run app.py`): upload a syllabus and notes (.txt, .md,
  .pdf), turn them into a course (topics, weights, dated exams; needs an API key and has
  not yet been tried against the real API), set your weekly study
  hours, and get a dated study plan with warnings where time runs short. Without an
  `ANTHROPIC_API_KEY` the page says it is in mock mode: it shows the text of your files
  but cannot parse them, and offers a clearly labelled built-in demo course instead.
  Quizzes are not in the UI yet.
- An installable Python package (`study_planner`) with environment-based configuration.
- Text extraction from `.txt`, `.md` and `.pdf` files (`study_planner.ingest`). Scanned
  PDFs without a text layer are not supported.
- An LLM layer (`study_planner.llm`): `get_llm()` returns a Claude client via the
  Anthropic SDK when `ANTHROPIC_API_KEY` is set, or a deterministic offline mock when it is
  not. It has not been run against the live API.
- Syllabus parsing (`study_planner.syllabus.parse_syllabus`): asks the LLM to turn
  syllabus text into a validated `Course` (weighted topics, dated assessments), with one
  automatic retry on invalid output. Tested only with canned model replies; extraction
  quality on real syllabi with the live model has not been measured.
- Study plan generation (`study_planner.planner.build_plan`): plain, deterministic code
  that turns a `Course` and weekly availability into dated study sessions, split by topic
  weight and ordered by assessment deadlines. It warns when a topic cannot be finished
  before its assessment, which currently happens for early exams covering several
  topics (see PLAN.md).
- Quiz generation (`study_planner.quiz.generate_questions`): asks the LLM for
  multiple-choice questions on a topic at difficulty 1-5 and validates them (4 distinct
  options, one correct answer, explanation). Tested with canned replies only; whether the
  live model's difficulty levels match the labels has not been measured.
- Adaptive difficulty (`study_planner.adaptive`): pure functions that set each topic's
  quiz level (1-5) from the student's answers (two right in a row: harder; one wrong:
  easier) and pick which topic to quiz next. Checked with unit tests and a simulation of
  made-up students, not with real students. Not yet wired to quiz generation or a UI.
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
streamlit run app.py      # opens the app in your browser
python -m study_planner   # prints version, model and whether it is in mock or live mode
pytest                    # run the tests
```

## Test gate for Claude Code sessions

This repo is built with Claude Code. `.claude/settings.json` registers a Stop hook,
`.claude/hooks/run-tests.sh`, that runs `pytest` when a Claude Code turn is about to end
and sends Claude back to work (exit code 2) if any test fails. It only affects Claude Code
sessions in this repo; it is not CI and does not run on `git commit` or `git push`. If
pytest is not installed in the environment, the gate skips itself.

## Credits

The Claude Code skills in `.claude/skills/` (`test-driven-development`,
`verification-before-completion`, `systematic-debugging`) come from
[obra/superpowers](https://github.com/obra/superpowers) by Jesse Vincent, MIT licensed; see
`.claude/skills/SUPERPOWERS-LICENSE`. They guide how the code is written and are not part
of the application.

## Stack

Python, the Anthropic SDK and Streamlit.
