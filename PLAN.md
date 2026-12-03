# Build plan

Goal: an AI agent that turns uploaded syllabi and course materials into a
personalised study plan and quizzes whose difficulty adapts to the student's answers.

Each step is a small, runnable, tested increment. One step per turn; committed and
pushed to `build`.

## Steps

- [x] 1. Scaffold: `pyproject.toml`, `study_planner` package, env-based config,
      `.env.example`, `.gitignore`, pytest smoke tests.
- [x] 2. Document ingestion: extract plain text from uploaded `.txt`, `.md` and `.pdf` files.
- [x] 2a. Test gate (added at the coordinator's request): a Claude Code Stop hook
      (`.claude/settings.json` -> `.claude/hooks/run-tests.sh`) that runs pytest and blocks
      the end of a turn while tests fail.
- [x] 2b. Working-method skills (added at the coordinator's request): three skills from
      `obra/superpowers` live in `.claude/skills/` (`test-driven-development`,
      `verification-before-completion`, `systematic-debugging`). The coordinator committed
      the files (368cfcd); the build session could not fetch that repository itself.
- [ ] 3. LLM layer: a small `LLMClient` interface with a deterministic `MockLLM`
      (used when no API key is set and in all tests) and an Anthropic SDK implementation.
- [ ] 4. Syllabus parsing: LLM extracts a structured `Course` (topics, weights, exam and
      deadline dates) from ingested text, validated with pydantic.
- [ ] 5. Study plan generator: turn a `Course` + student availability (hours/week,
      start date) into a dated schedule of study sessions.
- [ ] 6. Quiz generation: multiple-choice questions per topic at a requested difficulty (1-5).
- [ ] 7. Adaptive difficulty engine: pure-logic module that raises/lowers difficulty per
      topic from the answer history and picks the next topic to quiz.
- [ ] 8. Streamlit UI, part 1: upload files, show parsed course and study plan.
- [ ] 9. Streamlit UI, part 2: adaptive quiz flow with per-topic progress.
- [ ] 10. Persistence and export: save/load progress as JSON; export the plan as Markdown.
- [ ] 11. Polish: sample syllabus for a no-key demo, GitHub Actions CI running the tests,
      final README pass.

## Decisions

- **Stack**: Python 3.11+, Anthropic SDK, Streamlit - as suggested; no reason to change.
- **Layout**: `src/` layout, package name `study_planner`, packaged with `pyproject.toml`
  (setuptools). Tests with pytest.
- **Config**: read only from environment variables (`.env` loaded via python-dotenv for
  local dev). `ANTHROPIC_API_KEY` is optional: without it the app runs in mock mode.
- **Model**: default `claude-opus-5-5`, overridable with `ANTHROPIC_MODEL` (a cheaper
  model is a one-line env change). To be re-checked against the SDK docs in step 3.
- **Mock-first**: all tests run offline against `MockLLM`; no test needs a key or network.
- **Scheduling is deterministic code, not LLM output** (step 5): the LLM extracts
  structure, plain Python does the date arithmetic so it is testable and reproducible.
- **Ingestion** (step 2): PDFs are read with `pypdf` (pure Python, no system packages).
  File type is chosen by extension. Text files are decoded as UTF-8 with a latin-1
  fallback. Files with no extractable text (e.g. scanned PDFs) are rejected with a clear
  error rather than OCR'd; `.docx`/`.pptx` are out of scope for now.
- **Test gate**: the Stop hook exits 0 immediately when `stop_hook_active` is true (no
  loops), caps the run at 110 s, and skips (exit 0, with a warning) when pytest is not
  installed so a fresh clone is not blocked by a missing tool. It uses `.venv/bin/python`
  when present, otherwise `python3`.
- **Skills**: from step 3 on, each step follows `test-driven-development` and
  `verification-before-completion`, and `systematic-debugging` on unexpected failures.
  They are working method only: where a skill conflicts with the build rules (one step per
  turn, `build` branch only, no pull request, do not stop to ask the owner), the build
  rules win. Where a skill says to ask a human partner, pick a default and record it here.
- **Dependencies are added in the step that first uses them**, to keep each step small.

## Needs from owner

- `ANTHROPIC_API_KEY` to run against the real model (get one at console.anthropic.com
  and put it in a local `.env`; never commit it). Everything runs in mock mode without it.
