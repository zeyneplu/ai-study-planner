# Evaluation results

How well the AI parts work, measured. Method and metrics are in
[REQUIREMENTS.md](REQUIREMENTS.md) section 7; the harness is `study_planner.evals`; the
labelled data is in `evals/data/`; full reports are in `evals/results/`.

## Run 1: syllabus parsing baseline (2026-12-07)

Prompt `syllabus-v1`, six synthetic syllabi (46 topics, 29 dated assessments), one
run per model, default settings.

| Model | Topic F1 | Topic precision / recall | Dates recall / precision | Weight error | Failed | Mean seconds | Cost, 6 syllabi |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 0.0 | 0 of 6 | 6.6 | $0.131 |
| claude-sonnet-5-5 | 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 0.0 | 0 of 6 | 4.0 | $0.054 |
| claude-haiku-5-5 | 0.98 | 0.98 / 0.98 | 1.00 / 1.00 | 0.0 | 0 of 6 | 4.2 | $0.004 |

What the numbers say:

- Every model parsed every syllabus on the first attempt (no retries), found every
  dated assessment with the right date and weight, and invented no dates for the
  assessments that have none ("to be announced").
- Format traps were handled: dates without a year, US month/day and day-first dates,
  weights written as words, PDF line breaks ("macromol-ecules" came back as
  "macromolecules"), holiday and drop-deadline dates left out.
- Opus: 36 of 46 topic names identical to the label; the other 10 differ only by added
  detail (label "Synchronization", model "Synchronization: locks, semaphores, monitors").
- Haiku's one miss: it named a unit "Course overview and OS structure" where the label
  is "OS structure and system calls"; the matcher counts that as a different topic.

What they do not say:

- **The set is too easy to rank the models.** Two of three score a perfect 1.00, so
  this run cannot show whether Opus is worth 2.4 times the price of Sonnet.
- **The syllabi are synthetic** (written for this project by a model). Real syllabi
  are longer and messier, so treat these scores as an upper estimate (see run 2 for
  the first real one).
- One run per model; no repeat runs, so no variance estimate.
- Topic *weights* (relative study time) and the topic lists of assessments are not
  scored yet.

Cost in practice: about $0.02 per syllabus on Opus, $0.009 on Sonnet, under $0.001 on
Haiku, for syllabi of 500 to 1,500 characters.

## Run 2: a real syllabus, and two prompt changes (2026-12-07)

The owner's course syllabus was added: 7 pages, three overlapping topic lists (course
description, learning outcomes, per-lecture schedule), month/day dates without a year,
"discussion" days next to the exams, homework, project and final without dates, and
five pages of policy text. It is kept out of this public repository (it is a
university document with a person's contact details); only scores are reported.
Labels: the 8 units of the lecture schedule and the 2 dated midterms.

Topic F1 on the real syllabus, one run each:

| Prompt | Change | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|---|
| `syllabus-v1` | baseline | 0.94 | 0.78 | 0.94 |
| `syllabus-v2` | leave out administrative and overview sessions | 1.00 | 0.78 | 1.00 |
| `syllabus-v3` | adds optional textbook readings (not requested in this run) | 1.00 | not run | 0.94 |

All nine runs found both midterms with the right date (year inferred from the term)
and weight, and none invented a date for the final, the homework or the project.

- **v1 finding:** Opus and Haiku listed "Introduction to AI" (one administrative
  lecture) as a unit to study. v2 tells the model that a topic must have content to
  study; that removed it and kept the synthetic set at 1.00 for all three models
  (Haiku's one miss in run 1 also went away).
- **Sonnet's 0.78 is about granularity, not mistakes:** it splits logic into
  propositional and first-order, and game theory into two units, which the scorer counts
  against the 8-unit labels.
- **Variance is visible:** Haiku scored 1.00 with v2 and 0.94 with v3 on the same
  syllabus (one extra unit). With one run per cell, differences of this size are noise.
- Opus also set topic weights to the number of lectures per unit (7 for probabilistic
  reasoning, 4 for logic, 23 in total, matching the schedule) and assigned topics to
  each midterm by lecture date. Weights and coverage are not scored yet.

On the six synthetic syllabi with `syllabus-v3`: Opus 1.00 and Haiku 1.00 (topic F1),
all dates and weights right, no retries.

### Textbook readings (new in v3)

The student can name the textbook and edition they use; the model then suggests
chapters per topic from its memory of that book. For the real syllabus with *Artificial
Intelligence: A Modern Approach*, 3rd edition, it returned for the 8 units: Ch. 3.1-3.4;
3.5-3.6; 4.1 and 7.6; 6; 5.1-5.3; 7, 8, 9; 13, 14.1-14.5, 15.1-15.3; 17.5-17.6. These
were checked by the developer against memory of the book's contents, not against a
physical copy, so the app labels them as suggestions to verify. One prompt fix was
needed: the first version made the model split the course along chapter lines
(12 topics instead of 8); telling it to choose topics from the syllabus first
restored the 8 units.

## Check: live quiz generation (2026-12-07)

Not a measurement, a first live run: 2 questions at level 1 and 2 at level 4 for
"Constraint satisfaction problems" on claude-opus-5-5. All 4 were valid (4 distinct
options, one marked answer, explanation) on the first attempt; the marked answers were
checked by hand and are correct. Level 1 asked for definitions; level 4 asked to trace
AC-3 and to find an ordering bug in the tree-CSP algorithm. Cost $0.048 for the two
calls (4.2 s and 18.5 s). Difficulty calibration on a proper sample is still open
(roadmap step 30).

## Scorer change (2026-12-07)

A code review found that topic matching took the first match in label order, which can
understate recall when a short label ("Search") takes the prediction a more specific
label needed. Matching is now closest first. Re-scoring every saved result with the new
matcher changed no score, so the tables above stand.

## Spend log

| Date | What | Cost |
|---|---|---|
| 2026-12-07 | Run 1, synthetic set, three models | $0.189 |
| 2026-12-07 | Live quiz check | $0.048 |
| 2026-12-07 | Run 2: real syllabus and synthetic re-runs for prompts v1-v3, readings checks | $0.642 |
| | **Total** | **$0.879** of a $3.00 budget |

## Next

1. More real syllabi (one so far), and repeat runs to estimate variance.
2. Score topic weights and assessment coverage.
3. Question quality and difficulty calibration on 100 questions (step 30).
