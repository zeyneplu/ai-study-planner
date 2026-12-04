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
- [x] 3. LLM layer: a small `LLMClient` interface with a deterministic `MockLLM`
      (used when no API key is set and in all tests) and an Anthropic SDK implementation.
- [x] 4. Syllabus parsing: LLM extracts a structured `Course` (topics, weights, exam and
      deadline dates) from ingested text, validated with pydantic.
- [x] 5. Study plan generator: turn a `Course` + student availability (hours/week,
      start date) into a dated schedule of study sessions.
- [x] 6. Quiz generation: multiple-choice questions per topic at a requested difficulty (1-5).
- [x] 7. Adaptive difficulty engine: pure-logic module that raises/lowers difficulty per
      topic from the answer history and picks the next topic to quiz.
- [x] 8. Streamlit UI, part 1: upload files, show parsed course and study plan.
- [x] 9. Streamlit UI, part 2: adaptive quiz flow with per-topic progress.
- [x] 10. Persistence and export: save/load progress as JSON; export the plan as Markdown.
- [x] 11. Polish: GitHub Actions CI running the tests, final README pass. (The no-key
      demo course and questions were already added in steps 8 and 9.)

## Decisions

- **Stack**: Python 3.11+, Anthropic SDK, Streamlit - as suggested; no reason to change.
- **Layout**: `src/` layout, package name `study_planner`, packaged with `pyproject.toml`
  (setuptools). Tests with pytest.
- **Config**: read only from environment variables (`.env` loaded via python-dotenv for
  local dev). `ANTHROPIC_API_KEY` is optional: without it the app runs in mock mode.
- **Model**: default `claude-opus-5-5`, overridable with `ANTHROPIC_MODEL` (a cheaper
  model is a one-line env change). Checked against the Claude API reference in step 3.
- **LLM interface** (step 3): one method, `complete(system=, prompt=) -> str`. Callers that
  need structure (steps 4 and 6) will ask for JSON and validate it with pydantic, so the
  mock can stand in by returning canned JSON. Non-streaming requests with
  `max_tokens=16000`; effort is left at the model default. A refusal or a reply cut off
  at `max_tokens` raises `LLMError` instead of returning partial text.
- **Refusal fallback**: for models that support it (Opus 5.5 among them) requests go
  through `client.beta.messages.create` with the server-side fallback beta and
  `fallbacks: "default"`, so a safety decline is retried on another model inside the
  same call. Other models use the plain endpoint.
- **Testing the real client**: unit tests use a fake SDK client (the API is paid and
  external). A one-off check in step 3 ran the real SDK against an in-process HTTP
  transport to confirm the request it sends; no live API call has been made yet.
- **Mock-first**: all tests run offline against `MockLLM`; no test needs a key or network.
- **Scheduling is deterministic code, not LLM output** (step 5): the LLM extracts
  structure, plain Python does the date arithmetic so it is testable and reproducible.
- **Ingestion** (step 2): PDFs are read with `pypdf` (pure Python, no system packages).
  File type is chosen by extension. Text files are decoded as UTF-8 with a latin-1
  fallback. Files with no extractable text (e.g. scanned PDFs) are rejected with a clear
  error rather than OCR'd; `.docx`/`.pptx` are out of scope for now.
- **Syllabus parsing** (step 4): the model is asked for JSON matching the pydantic
  `Course` schema (title, weighted topics, dated assessments with kind and covered
  topics); the reply is validated, and on failure the model gets exactly one retry that
  shows its reply and the validation error, then `SyllabusParseError`. Assessment topics
  must name course topics (matched case-insensitively, normalised to the canonical name),
  which catches invented topics. Only dated assessments are kept. Prompted JSON was chosen
  over the API's structured-outputs feature so the same code path works with `MockLLM`;
  switching the live client to structured outputs is a possible later improvement.
- **Study plan** (step 5): study days run from the start date up to, not including, the
  last assessment (or an explicit end date). Each weekday's hours are cut into sessions
  of a fixed length (last one shorter). Sessions are shared by topic weight with
  largest-remainder rounding (ties to the earlier topic), every topic gets at least one
  session when there are enough, and topics are studied in order of their first
  assessment deadline, then teaching order. Allocation counts sessions, not hours, so a
  shorter last-of-day session counts as a full one. No review sessions yet; review is
  meant to come from the adaptive quizzes (steps 6-7).
- **Known limitation, open for the owner**: weight is spread over the whole term, so when
  an early exam covers several topics they can run past it. On the sample syllabus
  (Mon 2h, Wed 2h, Sat 3h, 1.5h sessions) "Trees and BSTs" gets 15 sessions, only 12
  before the midterm. The plan reports this as a warning. A fix (allocating the time
  before each deadline to the topics due then) is proposed as a possible step 5a.
- **Quiz generation** (step 6): `generate_questions` asks for n (1-10) multiple-choice
  questions on one topic at difficulty 1-5; each level has a one-line rubric in the
  prompt (1 recall ... 5 evaluation). Questions have exactly 4 distinct options. Topic
  and difficulty are set by our code, not taken from the model. Options are shuffled
  with a seed from the question text (repeatable, and the correct answer is not always
  first). An `avoid` list of earlier questions is passed to limit repeats; an optional
  `context` excerpt grounds questions in uploaded material. Too few questions or invalid
  JSON gets one retry; extra questions are dropped.
- **Shared LLM helper**: `llm.extract_json` and `llm.complete_validated` (ask, parse,
  retry once with the error, then raise a caller-chosen error) are used by both the
  syllabus parser and the quiz generator.
- **Difficulty calibration is unmeasured**: nothing yet checks that the live model's
  level-4 questions are harder than its level-2 ones; the adaptive engine (step 7)
  assumes they are. Open for the owner.
- **Adaptive difficulty** (step 7): pure functions over the answer history, no stored
  state. Per topic, a 2-up/1-down staircase: start at level 2, two correct in a row
  move up, one wrong moves down, range 1-5. In a seeded simulation (400 answers per
  simulated student, logistic answer model) accuracy settled at 0.69-0.71 for abilities
  2.5-4.5 and the most frequent level tracked ability; a student weaker than level 1 sits
  at the floor (0.56 at ability 1.5). Simulated students only, no real data.
- **Next topic**: unquizzed topics first (in the order the caller gives, e.g. plan
  order), then the weakest topic (lowest level, then lowest accuracy over the last six
  answers), ties to the topic quizzed least recently. The caller decides which topics
  are eligible (e.g. only those already studied in the plan).
- **UI, part 1** (step 8): `app.py` is a thin Streamlit page; logic it needs lives in
  `study_planner.app_logic` (no Streamlit import) so it is unit-tested. The page itself is
  tested headlessly with `streamlit.testing.v1.AppTest`; live-mode tests replace
  `app_logic.make_llm` with `MockLLM`, so no test calls the API.
- **Mock mode is explicit**: without a key the page shows a warning banner, reads and
  displays uploaded files, but offers no "parse" button: it cannot turn your files into a
  course. A built-in demo course (`study_planner.demo`, a hand-written extraction of the
  sample syllabus) can be loaded instead and is labelled as the demo wherever shown. This
  pulls part of step 11 (no-key demo) forward.
- **Plan warnings are shown directly above the plan table**, including the early-exam
  warning (step 5 limitation, still open for the owner).
- **Uploads**: any file type can be chosen; unsupported ones get a clear error message
  instead of being blocked silently by the file picker.
- **Quiz flow** (step 9): `study_planner.quiz_session.QuizSession` (no Streamlit) picks
  the topic with `next_topic` and the level with `difficulty_for`, avoids questions
  already seen, and records answers. All course topics are eligible from the start (not
  only those already studied in the plan). Loading a new course starts a fresh quiz.
- **Question sources**: live mode uses `LLMQuestionSource` (generates 3 at a time per
  topic and level, grounded in up to 8,000 characters of the uploaded files) and labels
  questions as AI-generated. Mock mode uses `DemoQuestionSource` over 30 hand-written
  questions (6 demo topics x 5 levels), labelled "written by hand ..., not AI-generated".
- **Known demo limitation**: the demo bank has one question per topic and level. When
  the question at the student's level has been used, the nearest unused level is served
  (easier first on a tie) and labelled with its true level, so a struggling student can
  be shown a harder question (seen in a browser run: Heaps at staircase level 1 got a
  level-3 question). Live mode generates at the exact level. Open for the owner.
- **Persistence** (step 10): progress is a JSON file the user downloads and uploads
  again (no server-side storage, no accounts). It holds a format marker and version (1),
  the course, its source (demo or files), the answer history and the questions seen;
  loading validates all of it and rejects other files, newer versions, and answers for
  topics not in the course. Study-time settings (start date, hours) are not saved; the
  plan is rebuilt from the page inputs. In live mode the uploaded files' text is not
  saved, so a restored course's quiz questions are generated without that context.
- **Plan export**: Markdown with totals, warnings, assessments, hours by topic and a
  session table (pipes in names escaped).
- **CI** (step 11): `.github/workflows/tests.yml` runs `pytest` on pushes to `main` and
  `build` and on pull requests, Python 3.11 and 3.13, with `permissions: contents: read`,
  no secrets, `ANTHROPIC_API_KEY` set empty (tests always run on the mock) and checkout
  credentials not persisted. Actions are pinned to major tags (`checkout@v4`,
  `setup-python@v5`), not commit SHAs.
- **README**: leads with what is not true yet (mock mode = hand-written demo content, live
  path never run against the API, accuracy and calibration unmeasured, nothing deployed)
  and lists known limitations.
- **Accuracy is unmeasured**: all parsing tests use hand-written model replies. How well
  the real model extracts real syllabi has not been measured (needs the API key).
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
