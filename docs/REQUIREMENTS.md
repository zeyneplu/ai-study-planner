# AI Study Planner: requirements (v2)

> Upload a course's syllabus, slides and past homework, tell it how you like to study,
> and get back an honest estimate of the weekly hours the course will take, a study plan
> that fits your week, and checkpoint quizzes built from your own course material. The
> plan adapts as you log time and take quizzes.

**Owner:** Zeynep · **Status:** draft for implementation · **Builds on:** the v1 app on
branch `build` (see [PLAN.md](../PLAN.md))

---

## 1. Why this project exists

Students get a syllabus that lists *what* is covered and *when* it is assessed, but not
*how much work* it is or *how to spread it out*. Most AI study tools answer that by
handing everything to a chat model. This project takes a different position, and that
position is the point of the portfolio piece:

> **Use the model for what it is good at (reading messy documents, writing questions,
> judging free-text answers) and use plain, tested code for everything that must be
> correct, explainable and repeatable (estimates, schedules, adaptivity).** Every AI
> output is validated, cites its source, can be corrected by the student, and is measured
> against hand-labelled data.

### What the finished project should prove about its author

| Trait | Concrete evidence in this repo |
|---|---|
| **Learns fast** | A new stack (Anthropic SDK, Streamlit, pydantic, evaluation methods) taken from zero to a working, tested product in small, dated steps (git history + PLAN.md). |
| **Adaptable** | A decision log that records what changed and why; the app itself re-plans when reality differs from the plan. |
| **Technical expertise** | Typed schemas, a pure-logic core with high test coverage, CI, a reproducible evaluation harness, explicit cost and latency budgets. |
| **Uses AI efficiently, not instead of thinking** | A written division of labour (section 4), a transparent workload model with stated assumptions (FR-5), verification of generated questions (FR-8), and measured quality numbers (section 7) instead of "the AI does it". |

---

## 2. Users and core scenarios

**Primary user:** a university student taking 3–6 courses, who has the course files as
PDFs/slides and wants to know how much time to commit and whether they are on track.

**Secondary user:** a reviewer (recruiter, interviewer) who opens the repo and wants to
see it working in 5 minutes, without an API key.

| # | Scenario | Success looks like |
|---|---|---|
| S1 | Set up a course | Upload syllabus + slides + 2 past assignments, review the extracted course in under 10 minutes, fix one wrong date by hand. |
| S2 | "How much time does this course need?" | See an expected weekly load with a range (e.g. 6–9 h/week, expected 7.5), the breakdown behind it, and the assumptions, all editable. |
| S3 | Plan the term | Get a week-by-week plan that fits the hours available, with review sessions and checkpoints before each assessment, or a clear warning that it does not fit and what to cut first. |
| S4 | Check understanding | Take a 5–8 question checkpoint quiz built from that week's slides and the style of past homework; every question shows where it comes from. |
| S5 | Fall behind, recover | Log that two sessions were missed and a checkpoint went badly; the plan rebalances and says what changed and why. |
| S6 | Reviewer demo | Run `streamlit run app.py` with no key and walk through S1–S5 on a labelled demo course. |

---

## 3. Functional requirements

Priority: **Must** (needed for v2 to count as done), **Should** (strongly wanted),
**Could** (stretch). Status: **exists** (in v1), **partial** (v1 has a basic version),
**new**.

### Materials and course model

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-1 | **Upload course materials**: syllabus, lecture slides, past assignments/homework and other notes, as `.pdf`, `.pptx`, `.docx`, `.md`, `.txt`. Text is extracted per page or slide and kept with a stable source reference (`lecture3.pdf#p12`, `week2.pptx#s7`). Scanned PDFs without a text layer are reported, not silently skipped. | Must | partial (pdf/md/txt, whole-file text) |
| FR-2 | **Classify each document's role** (syllabus / slides / assignment / other) automatically; the student can change it with one click. | Must | new |
| FR-3 | **Extract a course model**: title; topics in teaching order with subtopics and learning objectives; dated assessments (kind, weight, covered topics); for each topic, the slides and assignment pages that cover it (evidence links); a difficulty rating 1–4 with a one-sentence rationale. Every extracted fact carries a source reference. If the student names their textbook and edition, each topic gets suggested chapters, labelled as model suggestions to check. Output is schema-validated and retried once on failure. | Must | partial (topics, weights, assessments, textbook readings; no subtopics, evidence, sources or difficulty) |
| FR-4 | **Review and correct** the extracted course before anything is built on it: edit topics, weights, dates and coverage in a table; click a source reference to see the original text. Corrections are kept and win over re-extraction. | Must | new |

### Learner profile and workload estimate

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-5 | **Learning profile**: preferred study methods, ranked (practice problems, active recall/flashcards, summaries and concept maps, teach-back, reading and annotating slides); typical session length; hours available per weekday; familiarity per topic (new / seen before / confident); target grade. | Must | partial (hours per weekday and session length only) |
| FR-6 | **Estimate the weekly time commitment** with a transparent model (section 5): per-topic and per-assignment hours from material volume, rated difficulty and familiarity, plus review and quiz time. Shown as low / expected / high, with the full breakdown and every assumption editable. A second, independent check uses the credit-hour rule of thumb and the app flags a large disagreement. | Must | new |
| FR-7 | **Feasibility check**: compare the estimate with the hours available. If it does not fit, say by how much and propose what to trim first (lowest assessment weight per hour, topics already rated "confident"). | Should | new |

### Plan and checkpoints

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-8 | **Study plan**: dated sessions that fit the availability, with session types (learn, practice, review, checkpoint) chosen from the preferred methods. Time before each assessment goes first to the topics it covers. Spaced review sessions revisit earlier topics. Every assessment is preceded by a checkpoint. | Must | partial (dated sessions by weight within deadline windows; no session types, spacing or checkpoints) |
| FR-9 | **Checkpoint quizzes** at the end of each topic block and before each assessment: 5–8 questions mixing multiple choice, short answer and homework-style problems, generated from that topic's evidence (slides and past assignments). Every question cites its sources. | Must | partial (adaptive MCQ per topic, not grounded in sources, no checkpoints) |
| FR-10 | **Question verification**: each generated question is answered independently by a second model call without seeing the key; disagreements are regenerated or dropped, and the drop rate is recorded. | Must | new |
| FR-11 | **Short-answer grading** against a rubric written with the question; the student sees the rubric, the grade and the reasoning, and can flag a grade they disagree with. | Should | new |
| FR-12 | **Adaptive difficulty** per topic (two right in a row: up a level; one wrong: down a level, levels 1–5), and the weakest topic is quizzed first. | Must | exists |

### Tracking and adaptation

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-13 | **Log study time** per session (done / partly / skipped, minutes). After a few sessions the estimator learns a personal pace factor and updates the remaining estimate. | Must | new |
| FR-14 | **Re-plan** when sessions are missed or a checkpoint is failed: keep what is done, rebalance the rest, add review for weak topics, and show a short "what changed and why". | Must | new |
| FR-15 | **Progress view**: mastery per topic (level and recent accuracy), hours logged vs estimated, on-track status per assessment. | Should | partial (quiz progress table) |
| FR-16 | **Save, load and export**: progress file (versioned JSON, older versions still load), plan as Markdown, plan as calendar file (`.ics`). | Must | partial (JSON v1, Markdown) |
| FR-17 | **Several courses at once.** The student adds each course with its own syllabus and materials; each has its own course model, plan, quizzes and progress, and can be switched between, removed or exported separately. One availability is shared: the weekly hours are split across courses by their estimated workload (FR-6), never double-booked, and a combined weekly view shows the total load. | Must | new |
| FR-20 | **Study plan in Google Calendar, switchable on and off.** Each course's plan (sessions with times, plus assessment dates) goes into its own calendar named like "Study: CS 4365", so the student can show or hide it with Google Calendar's own checkbox. Two ways in: (a) an `.ics` file per course to import into a calendar the student creates (works with Google, Apple and Outlook; no setup; a re-plan means re-importing); (b) optional direct sync after Google sign-in, where the app creates and updates the course calendar itself, using the narrowest Google permission that allows it (only calendars the app created; exact scope to be confirmed against Google's documentation), and can remove it again. Session times come from a preferred start time per weekday. | Must (a), Should (b) | new |

### Keys and access

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-19 | **Local-first, bring your own key.** The app is meant to run on the student's own machine with their own Anthropic credentials (API key in `.env`, or the `ant auth login` browser sign-in). The page also accepts a key pasted for the current session. Safeguards: the key lives only in that browser session's state, is never logged, cached, written to disk or included in any export; the field is a password input; the page advises a dedicated key with a spend limit and says that document text is sent to the Anthropic API. A hosted demo, if any, runs in no-key demo mode and never uses the owner's key. | Should | new |

### Demo mode

| ID | Requirement | Priority | Status |
|---|---|---|---|
| FR-18 | **Works without an API key** on a built-in demo course (syllabus, slides and an assignment as files) with hand-written extraction, questions and grading examples, all labelled as demo content on screen. | Must | partial (demo course + 60 demo questions) |

---

## 4. Division of labour: model, code, student

This table is the design principle in one place. It should stay true as the code grows.

| Task | Done by | Why |
|---|---|---|
| Reading syllabi, slides, homework; finding topics, dates, objectives, evidence | **Model** | Messy, varied natural-language documents. |
| Rating a topic's difficulty (with a cited rationale) | **Model**, overridable | A judgement call that needs reading; the rationale makes it checkable. |
| Writing questions and rubrics; grading short answers | **Model**, verified | Language generation and judgement; verified by an independent answer (FR-10). |
| Validating every model output against a schema; retrying | **Code** | Correctness must not depend on the model behaving. |
| Workload estimate, ranges, pace calibration | **Code** | Must be explainable, editable and repeatable. |
| Scheduling, spacing, checkpoints, re-planning | **Code** | Constraint arithmetic; deterministic and testable. |
| Difficulty adaptation and next-topic choice | **Code** | A simple rule with known behaviour (simulated in v1). |
| Confirming the course model, the assumptions and the targets | **Student** | The student knows their course and themselves best. |
| Measuring how good the model's work is | **Code + hand labels** | Evaluation harness (section 7), not impressions. |

Not used, on purpose: a vector database or embeddings pipeline (a course's material fits
in the model's context, and evidence links from FR-3 select the right pages), agent
frameworks, or any model call where plain code is enough.

---

## 5. The workload model (FR-6), stated up front

The estimate must be explainable on one screen. First version:

```
topic hours      = (slides × min_per_slide + pages × min_per_page) / 60
                   × difficulty factor (rating 1-4 → 0.8, 1.0, 1.3, 1.6)
                   × familiarity factor (new 1.0, seen 0.7, confident 0.4)
assignment hours = problems × min_per_problem / 60 × difficulty factor
                   (problem counts and types read from past assignments)
total            = Σ topic hours + Σ assignment hours, + review share (default 20 %)
weekly           = total spread over the weeks left, front-loaded before assessments
range            = low / high from the assumption ranges (default ±25 %)
personal pace    = logged minutes ÷ estimated minutes, smoothed over recent
                   sessions and clipped to 0.5–2.0, applied to what is left
```

- Every constant is a **default assumption**, shown and editable in the app, and
  documented with where it came from. They are starting points to be calibrated, not
  facts.
- **Sanity check:** the common rule of thumb of about 2 hours of out-of-class work per
  credit hour per week. A disagreement of more than 50 % is flagged with both numbers.
- **Validation:** the owner logs real study time on at least one real course for 3 or
  more weeks; the report compares estimated and actual weekly hours (section 7).

### On "learning methods"

The app respects the student's preferred methods when choosing session types (FR-8), but
it does **not** claim that matching a "learning style" improves results: reviews of that
idea found little support (Pashler et al., 2008). Whatever the preference, every plan
includes retrieval practice (checkpoint quizzes) and spaced review, the two techniques
rated most useful in Dunlosky et al. (2013). The app says this in one line where the
profile is set.

---

## 6. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 **Correctness** | Every model output is parsed into a typed schema and validated; invalid output is retried once, then reported. No unvalidated model text reaches the plan or the grade. |
| NFR-2 **Traceability** | Every extracted fact and every question links to its source page or slide. |
| NFR-3 **Testability** | All non-UI logic is pure Python with unit tests; the page is tested headlessly; every test runs offline against a mock model; CI on every push. |
| NFR-4 **Cost** | Course material is sent once per course setup and reused with prompt caching for question generation. Targets, to be measured: under $1 to set up a typical course, under $0.05 per checkpoint quiz. Spend per run is logged. |
| NFR-5 **Latency** | Targets, to be measured: course setup under 3 minutes for a syllabus + 300 slides + 5 assignments; a checkpoint quiz ready in under 30 seconds (generated ahead while the student studies). |
| NFR-6 **Privacy** | Files are processed in memory and not stored by the app. In live mode, document text is sent to the Anthropic API, and the app says so. No keys or personal data in the repo. |
| NFR-7 **Honesty** | The README states only what works and what has been measured. Demo content is always labelled. Estimates are always shown as ranges with their assumptions. |
| NFR-8 **Reproducibility** | Prompts are versioned files; evaluation runs record model, prompt version, date, cost and scores. |

---

## 7. How quality is measured

A small, hand-labelled evaluation set is part of the project, not an afterthought.

| What | Data | Metric | Target |
|---|---|---|---|
| Topic extraction | 8–10 public syllabi, topics labelled by hand | precision / recall / F1 (fuzzy name match) | F1 ≥ 0.8 |
| Assessment dates and weights | same | exact date match; weight error | ≥ 95 % dates exact |
| Evidence links | 2 courses with slides, topic ↔ slide labelled | precision of linked slides | ≥ 0.8 |
| Question validity | 100 generated questions | independent-answer agreement; share citing a real source | report; ≥ 90 % agreement after filtering |
| Difficulty calibration | 100 questions, 5 levels | Spearman correlation between requested level and blind-rated difficulty | ρ ≥ 0.6 |
| Workload estimate | owner's logged weeks | mean absolute % error of weekly hours, before and after pace calibration | report honestly |
| Cost and latency | every eval run | $ and seconds per course and per quiz | NFR-4, NFR-5 |

Results go to `docs/EVAL.md` with the model, prompt version and date. The targets are
goals: if one is missed, the report says so and the next step addresses it.

---

## 8. Scope

**In scope for v2:** FR-1 to FR-16, FR-18 and FR-19, the evaluation harness, a portfolio-quality
README with an architecture diagram and measured results.

**Out of scope (for now):** accounts and multi-user hosting, LMS integrations (Canvas,
Moodle), OCR for scanned documents, mobile apps, grade prediction, sharing between
students.

**Open questions for the owner**

1. API key and monthly budget for development and evaluation runs.
2. Which real course(s) to use this term for dogfooding and time logging.
3. Source of the 8–10 evaluation syllabi (own courses, public university pages).
4. ~~Public deployment or local-only~~ Decided 2026-12-06: local-first with bring-your-own-key
   (FR-19); any public demo runs in no-key demo mode only.
5. Merge v1 into `main` now, or after phase A of the roadmap.

---

## 9. Definition of done for v2

- A reviewer can run the no-key demo and walk through scenarios S1–S6 in 5 minutes.
- The owner has used it on a real course for at least 3 weeks, with logged time.
- `docs/EVAL.md` reports every metric in section 7 from a real run, including misses.
- CI is green; the README says only what is true.

**References:** Dunlosky, J. et al. (2013). Improving students' learning with effective
learning techniques. *Psychological Science in the Public Interest*, 14(1). · Pashler, H.
et al. (2008). Learning styles: concepts and evidence. *Psychological Science in the
Public Interest*, 9(3).
