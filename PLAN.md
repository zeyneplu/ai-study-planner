# Build plan

**v2 goal** (see [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)): upload a course's
syllabus, slides and past assignments, set a learning profile, and get an explainable
estimate of the weekly hours needed, a plan that fits the week, and checkpoint quizzes
grounded in the course material, all adapting to logged time and quiz results.

## How to work (unchanged from v1)

- One step at a time, one commit per step. Each step is a small, runnable, tested increment, written test
  first (`.claude/skills/test-driven-development`) and verified before it is called done
  (`.claude/skills/verification-before-completion`). Tick it here when done.
- Work on branch `build` only; commit and push after every step; no pull requests.
- Do not stop to ask: pick a sensible default and record it under "Decisions". Anything
  only the owner can provide goes under "Needs from owner"; build it so that tests pass
  without it (mock model, no key).
- **Every step keeps the no-key demo working.** A step that adds an AI feature also adds
  labelled, hand-written demo data for it.
- **AI only where it earns its place** (REQUIREMENTS section 4): model for reading and
  writing language; code for estimates, schedules, adaptivity; validation on every
  model output.
- Keep the README honest: only what works and what has been measured.
- End each step with: what was done, how it was verified (commands and results), what
  is next, which skills were used, and any decisions for the owner with options,
  numbers and a recommendation.

## v2 roadmap

Each step lists what "done" means. FR/NFR numbers refer to docs/REQUIREMENTS.md.
Steps marked **[key]** need an `ANTHROPIC_API_KEY` to run for real; build them with the
mock first, and skip to the next step if no key is available.

### Phase A: close the known v1 gaps

- [x] 12. **Deadline-window allocation** (FR-8). The time before each assessment goes to
      the topics it covers, by weight; later topics share the rest.
      Done when: the demo course with Mon 2h / Wed 2h / Sat 3h, 1.5h sessions from
      2027-01-18 has no early-exam warning; tests with hand-computed windows; the
      warning still fires when time really is too short.
- [x] 13. **Demo quiz stays at the right level.** When the demo bank has no unused
      question at the student's level for a topic, move to another topic before
      serving a different level. Done when: a test reproduces the "Heaps level 1 gets a
      level-3 question" case and passes.

### Phase B: measure before building more AI

- [x] 14. **Evaluation harness** (section 7, NFR-8). `evals/` with a labelled-data
      format, scorers (topic precision/recall/F1 with fuzzy matching, date exact-match,
      weight error), a runner that records model, prompt version, date, cost and
      latency, and `python -m study_planner.evals`. Prompts move into versioned files.
      Done when: scorers are unit-tested with hand-computed scores and a full run works
      offline on the mock with the demo course as a one-item dataset.
- [x] 15. **Labelled syllabi.** Six synthetic syllabi with exact labels under
      `evals/data/` (AI course in tables, statistics in prose, OS by week number, biology
      as PDF-extracted text, a very short economics outline, history with day-first
      dates). Still wanted: real syllabi, starting with the owner's CS 4365 file.
- [x] 16. **[key] v1 baseline.** Run the current parser on the labelled set; write
      `docs/EVAL.md` with the scores, cost and latency; update the README's
      "unmeasured" lines with the real numbers.

- [x] 16a. **Real syllabus and textbook readings** (added from the owner's input).
      The owner's CS 4365 syllabus is in the evaluation (kept private); prompt v2 leaves
      out administrative sessions; v3 adds an optional "textbook you use" input and
      `readings` per topic. Results in docs/EVAL.md run 2.

### Phase B2: your courses, your calendar (owner request, 2026-12-07)

- [x] 16b. **Calendar file per course** (FR-20a). `.ics` export of the plan: timed
      sessions from a preferred start time, assessments as all-day events, stable event
      ids, standard escaping and line folding; a download on the page with step-by-step
      instructions for importing into a separate Google calendar that can be switched on
      and off. Done when: the file parses with an independent iCalendar parser and the
      tests check times, stacking, escaping, folding and ids.
- [x] 16b2. **Interface redesign** (owner request). Own visual identity instead of the
      default Streamlit look: landing screen, sidebar for the week's hours, course header
      with stat cards, four tabs (Course, Plan, Quiz, Save & export), week-by-week
      calendar view, hours-per-topic bars, assessment timeline, question cards, progress
      panel. Checked in a real browser at desktop and phone width.
- [x] 16b3. **Code review fixes and page structure.** API failures become readable
      errors; an input size limit and a cost estimate before parsing; generated questions
      checked against those already seen; closest-first topic matching in the evaluation;
      any PDF library failure reported as an unreadable file; the difficulty rule takes
      the answered question's level into account; `app.py` split into one function per
      screen.
- [ ] 16c. **Several courses** (FR-17). A course list in the session: add a course from
      its own files (or the demo), switch, remove; each course keeps its own plan, quiz
      and progress. Progress file version 2 holds all courses; version 1 files still load
      as a single course. Done when: page tests add two courses, switch, quiz in both,
      save and reload.
- [ ] 16d. **Shared weekly hours across courses** (FR-17). Split the available hours
      between courses (by estimated workload once FR-6 exists; by syllabus weight until
      then), with no time slot used twice; a combined week view. Done when: tests show
      no overlapping sessions and hand-computed splits.
- [ ] 16e. **Google Calendar sync** (FR-20b). Sign in with Google from the local app;
      create one calendar per course, write and update its events on re-plan, remove it
      on request; tokens stored only locally and never committed. Needs the owner to
      create a Google Cloud OAuth client (desktop app). Done when: sync logic is tested
      against a fake Calendar service and one real sync is checked on the owner's
      calendar.

### Phase C: richer materials and course model

- [ ] 17. **More file types, page-level sources** (FR-1). `.pptx` and `.docx` support;
      every document becomes a list of chunks with stable ids (`file.pdf#p12`,
      `deck.pptx#s7`); scanned PDFs reported. Done when: fixture files of each type
      (generated in tests) give the expected chunks and ids.
- [ ] 18. **Document roles** (FR-2). Classify each file as syllabus / slides /
      assignment / other: filename and structure rules first, the model only when the
      rules are unsure; the role is editable in the UI. Done when: rules are tested on
      fixtures and the UI override is tested.
- [ ] 19. **Course model v2** (FR-3). Subtopics, learning objectives, evidence links
      (chunk ids) per topic, difficulty 1-4 with rationale, a source reference on every
      fact; unknown chunk ids rejected by validation. Progress file version 2 with a
      loader for version 1. Demo course gets slide and assignment files and a
      hand-written v2 extraction. Done when: validation, migration and demo tests pass.
- [ ] 20. **Review and edit** (FR-4). Editable tables for topics, weights, dates and
      coverage; clicking a source shows the chunk text; edits are kept and win over
      re-extraction. Done when: page tests cover edit, source view and persistence.
- [ ] 21. **[key] Extraction v2 measured.** Rerun the evaluation with evidence-link
      labels for 2 courses; record in `docs/EVAL.md` next to the v1 baseline.

### Phase D: learner profile and workload estimate

- [ ] 22. **Learning profile** (FR-5). Ranked preferred methods, session length, hours
      per weekday, familiarity per topic, target grade; saved in the progress file; one
      line in the UI on what the method preference does and does not do
      (REQUIREMENTS 5).
- [ ] 23. **Workload estimator** (FR-6). Pure code implementing the model in
      REQUIREMENTS section 5: per-topic and per-assignment hours, low/expected/high,
      a breakdown, editable assumptions, and the credit-hour check. Done when: every
      formula has a hand-computed test and the demo course gives a documented result.
- [ ] 24. **Estimate and feasibility in the UI** (FR-6, FR-7). Weekly hours with range
      and breakdown; assumption editor; "does it fit?" with the shortfall and
      suggested trims. Done when: page tests cover fits / does not fit / edited
      assumptions.

### Phase E: plan v2 and checkpoint quizzes

- [ ] 25. **Planner v2** (FR-8). Session types from the preferred methods, retrieval
      practice in every plan, spaced reviews of earlier topics, a checkpoint at the end
      of each topic block and before each assessment (calendar export from 16b carries
      the session types). Done when:
      tests check spacing intervals and checkpoint placement.
- [ ] 26. **Grounded questions** (FR-9). Questions for a topic are generated from its
      evidence chunks only, with source references; types: multiple choice, short
      answer with rubric, homework-style problem; course material sent with prompt
      caching (NFR-4). Demo bank extended with hand-written grounded questions. Done
      when: tests check that every question cites chunks of its own topic.
- [ ] 27. **Independent verification** (FR-10). A second call answers each question
      without the key; mismatches are regenerated once, then dropped; drop rate kept.
      Done when: mock tests cover agree, disagree-then-fixed and disagree-then-dropped.
- [ ] 28. **Short-answer grading** (FR-11). Grade against the rubric with a reason;
      student can flag a grade. Done when: tests cover the grading schema, the flag and
      the demo examples.
- [ ] 29. **Checkpoint flow in the UI** (FR-9, FR-12). A 5-8 question checkpoint with a
      pass mark (default 70 %); results update mastery and adaptive levels. Done when:
      page tests pass a checkpoint and fail one.
- [ ] 30. **[key] Question quality measured.** 100 generated questions: verification
      agreement, source-grounded share, difficulty calibration (Spearman), cost per
      quiz; results in `docs/EVAL.md`.

### Phase F: adaptation loop

- [ ] 31. **Time logging and personal pace** (FR-13). Mark sessions done / partly /
      skipped with minutes; pace factor as in REQUIREMENTS 5; remaining estimate
      updates. Done when: pace tests with hand-computed values pass.
- [ ] 32. **Re-planning with explanations** (FR-14). Missed sessions or a failed
      checkpoint rebuild the rest of the plan (done sessions kept), add review for weak
      topics, and list what changed and why. Done when: tests cover both triggers and
      the change list.
- [ ] 33. **Progress view** (FR-15). Mastery per topic, hours logged vs estimated,
      on-track status per assessment.

### Phase G: evidence and presentation

- [ ] 34. **Dogfooding report.** The owner uses the app on a real course for 3+ weeks
      and logs time; `docs/EVAL.md` gets estimate-vs-actual error before and after pace
      calibration. Needs the owner.
- [ ] 35. **Bring your own key** (FR-19). Session-only key field (password input) with
      the safeguards in FR-19; `ant auth login` credentials accepted when no key is set;
      spend-limit advice and data notice on the page. Done when: tests show the key
      reaches the client, is absent from exports, logs and cached state, and that one
      session's key is not visible to another.
- [ ] 36. **Portfolio README.** Problem, approach, architecture diagram, the division
      of labour table, measured results with dates, a short demo recording, honest
      limitations. CI actions pinned to commit SHAs. Any public demo runs in no-key demo
      mode only (owner decision, 2026-12-06).

## v1 (done)

Built Dec 2026 in 11 steps: scaffold and config; text ingestion (.txt/.md/.pdf); LLM
layer with an offline mock; syllabus parsing into a validated course; deterministic study
plan; quiz generation by difficulty; 2-up/1-down adaptive engine; Streamlit UI for
upload, course and plan; adaptive quiz UI with a hand-written demo bank; progress
save/load (JSON) and Markdown export; GitHub Actions CI. Also a Claude Code Stop hook that
runs the tests, and three working-method skills from obra/superpowers. Details of each
choice are in "Decisions" below.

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
- **Deadline windows** (step 12, replaces the v1 early-exam limitation): topics are
  grouped by their first assessment still ahead (past assessments are ignored) and
  handled in deadline order. A group gets its weight-based share unless fewer sessions
  exist before its assessment; then it gets all of them, split by weight, and the
  remaining topics share what is left. No topic is scheduled on or after its assessment.
  A warning is shown only when a topic gets under 75 % of its weight-based share
  (threshold `SHORTFALL_WARNING`, a judgement call) or no time at all. On the demo
  course with the sample availability the plan now has no warning.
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
- **Demo quiz levels** (step 13): the quiz tries every topic for a question at that
  topic's own level before it accepts a question from another level
  (`QuestionSource.get(..., nearest=True)` is the fallback). That alone did not help on
  the real bank: with one question per level, nobody could answer two at a level, so
  the fallback fired from question 8 (18 of the first 30 off-level in a replay). The
  bank now has two questions per topic and level (60). Replay with a fixed seed: always
  right, 0 of 30 off-level; right 70 % of the time, first off-level at question 24;
  right 40 %, at question 22. Longer demo sessions still run out of easy questions.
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
- **Evaluation harness** (step 14): `study_planner.evals`, run with
  `python -m study_planner.evals <folder> --max-usd X --out file.json`. Topic names are
  matched leniently (same content words, one name contained in the other, or word
  overlap of 0.6 or more, with common abbreviations expanded) and one-to-one; assessment
  dates must match exactly. The Claude client records tokens and seconds per call; cost
  comes from a price table in the module. Budget guard: an item is skipped when the
  spend so far plus the dearest item so far would pass the cap. Prompts stay in their
  modules with a `PROMPT_VERSION` constant recorded in every report, instead of being
  moved into separate files as first planned (less churn, same traceability).
- **Evaluation data** (step 15): the six syllabi are written for this project, not
  copied from real courses, so nothing third-party is republished and the labels are
  exact. Each one stresses something different (tables, prose, week numbers, PDF line
  breaks, US and day-first dates, undated assessments that must not get invented dates,
  distractor dates such as holidays). Known weakness: text written by a model is
  probably easier for a model to read than real syllabi, so scores on this set are an
  upper estimate until real syllabi are added.
- **Review fixes** (16b3):
  - `AnthropicLLM.complete` turns the SDK's API errors (bad key, unknown model, rate
    limit, server error, no connection) into `LLMError` with a plain message; other
    exceptions are not caught, so real bugs still surface. Usage is recorded under the
    model that answered (`response.model`), which can differ from the configured one
    when the server-side fallback is used.
  - `parse_syllabus` refuses input over `MAX_INPUT_CHARS` (200,000 characters, about
    50,000 tokens) without calling the model; the page shows an estimate first (four
    characters per token, input price only, so a lower bound).
  - `LLMQuestionSource` drops generated questions the student has already seen and
    returns none if nothing new is left, so the session moves to another topic.
  - `evals.score_topics` matches pairs closest first (identical content words, then by
    word overlap) instead of first match in label order; re-scoring all saved results
    changed no score. `load_dataset` ignores JSON files without an `expected` key, and
    a run's cost counts only that run's calls.
  - Difficulty rule: a correct answer counts toward moving up only if the question was
    at or above the topic's level; a wrong answer lowers the level only if the question
    was at or below it, and always ends the streak. At-level sessions behave as before.
  - `app.py` is now `main()` plus one function per screen, with a `View` dataclass
    carrying the run's state to the tabs.
  - Left as is: the list of questions to avoid sent to the model still grows with the
    session, and quiz context is still the first 8,000 characters of the upload (both
    belong with grounded questions, step 26).
- **Interface** (16b2): still Streamlit, restyled. `study_planner.ui` holds the
  stylesheet and pure functions that return HTML for each component, so structure,
  numbers and escaping are unit-tested; all text from files or the model is escaped
  before it reaches markup. Palette: warm paper background, indigo brand, amber as the
  one highlight; Fraunces for headings and DM Sans for text (loaded from Google Fonts,
  with system fallbacks offline). Topic colours are a fixed eight-colour categorical
  palette checked with a colour-vision-deficiency validator, assigned in topic order
  and never cycled (later topics share a neutral); because four of the eight are below
  3:1 contrast on white, every coloured mark also carries the topic name and the full
  table remains available. Good/bad feedback colours are reserved for feedback and
  always come with an icon and a word. Cards are bordered containers with keys starting
  `card_`, which the stylesheet targets. Light theme only. Requires Streamlit 1.68+.
- **Calendar export** (16b): `calendar_export.plan_to_ics` writes RFC 5545 by hand (no
  runtime dependency); `icalendar` is a dev-only dependency used by the tests as an
  independent parser. Session times are floating local times; one start time for every
  day on the page for now (per-weekday times are supported by the function). Event ids
  are derived from course title, date and position, so they are stable between exports
  but change if the plan changes; that is why the page says to re-import into a fresh
  calendar. The Google import steps on the page were written from knowledge of Google
  Calendar's settings and not checked against a live account in this environment.
- **Private evaluation data**: real course documents go in `evals/private/`, which is
  git-ignored, because they are university documents and can contain personal contact
  details. Only scores are published. Result files must not be saved in a dataset
  folder (the loader treats every `.json` there as a label file).
- **Textbook readings** (16a): chapters come from the model's memory of the named book,
  not from an uploaded copy, so the page labels them as suggestions to check. The model
  is told to choose topics from the syllabus first, because asking for readings
  otherwise made it split the course along chapter lines (12 topics instead of 8).
- **Baseline measured** (step 16, 2026-12-07): on the six synthetic syllabi Opus 5.5
  and Sonnet 5.5 score topic F1 1.00 and Haiku 5.5 0.98, all with every date and weight
  right; details and caveats in docs/EVAL.md. The default model stays `claude-opus-5-5`
  because this set cannot separate the models; revisit when real syllabi are in the set
  (Sonnet costs 0.4 times as much here, Haiku 0.03 times). On the one real syllabus Opus
  and Haiku reach 1.00 and Sonnet 0.78 (finer units). Owner's budget: $3.00, spend
  tracked in docs/EVAL.md.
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
  Provided 2026-12-07 with a $3.00 budget; kept in a local, git-ignored `.env` only.
  The key was pasted into a chat and should be replaced with a new one.
- Answers to the open questions in docs/REQUIREMENTS.md section 8: budget, which real
  course to dogfood (step 34), sources for the 8-10 evaluation syllabi (step 15),
  and when to merge `build` into `main`.
- For Google Calendar sync (16e): a Google Cloud project with the Calendar API enabled and an
  OAuth client of type "Desktop app"; its client file stays local and git-ignored.
