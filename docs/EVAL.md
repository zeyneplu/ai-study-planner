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
  are longer and messier, so treat these scores as an upper estimate.
- One run per model; no repeat runs, so no variance estimate.
- Topic *weights* (relative study time) and the topic lists of assessments are not
  scored yet.

Cost in practice: about $0.02 per syllabus on Opus, $0.009 on Sonnet, under $0.001 on
Haiku, for syllabi of 500 to 1,500 characters.

## Check: live quiz generation (2026-12-07)

Not a measurement, a first live run: 2 questions at level 1 and 2 at level 4 for
"Constraint satisfaction problems" on claude-opus-5-5. All 4 were valid (4 distinct
options, one marked answer, explanation) on the first attempt; the marked answers were
checked by hand and are correct. Level 1 asked for definitions; level 4 asked to trace
AC-3 and to find an ordering bug in the tree-CSP algorithm. Cost $0.048 for the two
calls (4.2 s and 18.5 s). Difficulty calibration on a proper sample is still open
(roadmap step 30).

## Spend log

| Date | What | Cost |
|---|---|---|
| 2026-12-07 | Run 1, three models | $0.189 |
| 2026-12-07 | Live quiz check | $0.048 |
| | **Total** | **$0.237** of a $3.00 budget |

## Next

1. Add real syllabi (starting with the owner's CS 4365), longer and messier ones, so
   the set can tell models apart.
2. Score topic weights and assessment coverage.
3. Question quality and difficulty calibration on 100 questions (step 30).
