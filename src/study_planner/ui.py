"""Look and feel: the stylesheet and the HTML building blocks of the page.

Everything here is a pure function returning an HTML string, so structure, numbers and
escaping are unit-tested without a browser. Any text that comes from uploaded files or
from the model goes through `_e()` (html.escape) before it is placed in markup.

Colour roles:
- Brand (indigo) for navigation and the primary action; amber as the single highlight.
- Topic colours identify topics. They are a fixed, validated categorical palette
  assigned in topic order and never cycled; topics beyond the palette share a neutral.
  Identity is never colour alone: every coloured mark carries the topic's name.
- Status colours (good / critical) are reserved for feedback and always come with a
  word and an icon.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from .adaptive import Answer
from .planner import StudyPlan
from .quiz import Question
from .syllabus import Course

# Categorical palette (light surface), validated for colour-vision deficiency with
# adjacent-pair checks; below 3:1 contrast on white for four of them, so marks always
# carry a text label and a table view exists.
TOPIC_PALETTE = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
OTHER_COLOR = "#8a8f98"
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _e(text: object) -> str:
    return html.escape(str(text), quote=True)


def _hours(value: float) -> str:
    return f"{value:g} h"


# --- data helpers -----------------------------------------------------------------


def topic_colors(topics: Sequence[str]) -> dict[str, str]:
    """Colour per topic, by position in the course's topic list (fixed order)."""
    return {name: (TOPIC_PALETTE[i] if i < len(TOPIC_PALETTE) else OTHER_COLOR) for i, name in enumerate(topics)}


@dataclass(frozen=True)
class PlanStats:
    sessions: int
    hours: float
    weeks: int
    hours_per_week: float
    next_title: str | None
    next_days: int | None


def week_starts(plan: StudyPlan) -> list[date]:
    """The Monday of every calendar week from the first to the last session."""
    if not plan.sessions:
        return []
    first = min(s.day for s in plan.sessions)
    last = max(s.day for s in plan.sessions)
    monday = first - timedelta(days=first.weekday())
    weeks = []
    while monday <= last:
        weeks.append(monday)
        monday += timedelta(days=7)
    return weeks


def plan_stats(course: Course, plan: StudyPlan, today: date) -> PlanStats:
    hours = sum(s.hours for s in plan.sessions)
    weeks = len(week_starts(plan))
    upcoming = sorted((a for a in course.assessments if a.due >= today), key=lambda a: a.due)
    nxt = upcoming[0] if upcoming else None
    return PlanStats(
        sessions=len(plan.sessions),
        hours=hours,
        weeks=weeks,
        hours_per_week=round(hours / weeks, 1) if weeks else 0.0,
        next_title=nxt.title if nxt else None,
        next_days=(nxt.due - today).days if nxt else None,
    )


def streak(history: Sequence[Answer]) -> int:
    """Correct answers in a row, counting back from the latest answer."""
    run = 0
    for answer in reversed(history):
        if not answer.correct:
            break
        run += 1
    return run


def _countdown(days: int) -> str:
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    return f"in {days} days" if days > 0 else f"{-days} days ago"


# --- components -------------------------------------------------------------------


def banner_html(kind: str, title: str, text: str) -> str:
    """A notice. `kind` is demo, live, warn, good or bad; the icon and title carry the
    meaning together with the colour."""
    icon = {"demo": "i", "live": "✓", "warn": "!", "good": "✓", "bad": "✕"}.get(kind, "i")
    return (f'<div class="sp-banner sp-banner-{_e(kind)}" role="status"><span class="sp-banner-icon" '
            f'aria-hidden="true">{icon}</span><div><strong>{_e(title)}</strong> {_e(text)}</div></div>')


def hero_html() -> str:
    steps = [("1", "Add your course", "Upload the syllabus and notes. The model reads out topics, weights and exam dates."),
             ("2", "Get a plan that fits", "Tell it your free hours. Plain, tested code schedules every session before the exam it is for."),
             ("3", "Check what sticks", "Short quizzes get harder as you get them right and ease off when you miss.")]
    cards = "".join(f'<div class="sp-step"><span class="sp-step-n">{n}</span><h4>{_e(t)}</h4><p>{_e(d)}</p></div>'
                    for n, t, d in steps)
    return ('<section class="sp-hero"><p class="sp-eyebrow">AI Study Planner</p>'
            '<h1>Know what your course will take, <em>before</em> the exam does.</h1>'
            '<p class="sp-lede">Turn a syllabus into a dated study plan and adaptive quizzes. '
            'The AI reads and writes; the scheduling and scoring are code you can check.</p>'
            f'<div class="sp-steps">{cards}</div></section>')


def course_header_html(course: Course, source: str) -> str:
    chip = ("Demo course", "sp-chip-demo") if source == "demo" else ("From your files", "sp-chip-live")
    return (f'<div class="sp-course-head"><p class="sp-eyebrow">Your course '
            f'<span class="sp-chip {chip[1]}">{chip[0]}</span></p>'
            f'<h2 class="sp-course-title">{_e(course.title)}</h2></div>')


def stat_cards_html(cards: Sequence[tuple[str, str, str]]) -> str:
    """Cards of (label, value, hint)."""
    body = "".join(f'<div class="sp-stat"><span class="sp-stat-label">{_e(label)}</span>'
                   f'<span class="sp-stat-value">{_e(value)}</span><span class="sp-stat-hint">{_e(hint)}</span></div>'
                   for label, value, hint in cards)
    return f'<div class="sp-stats">{body}</div>'


def _swatch(color: str) -> str:
    return f'<span class="sp-swatch" style="background:{color}" aria-hidden="true"></span>'


def topic_bars_html(rows: Sequence[tuple[str, float, str]], colors: Mapping[str, str]) -> str:
    """Horizontal bars of (topic, value, value label), scaled to the largest value."""
    top = max((value for _, value, _ in rows), default=0) or 1
    items = []
    for name, value, label in rows:
        width = round(100 * value / top, 1)
        color = colors.get(name, OTHER_COLOR)
        items.append(
            f'<div class="sp-bar-row" title="{_e(name)}: {_e(label)}"><span class="sp-bar-name">{_swatch(color)}{_e(name)}</span>'
            f'<span class="sp-bar-track"><span class="sp-bar-fill" style="width:{width}%;background:{color}"></span></span>'
            f'<span class="sp-bar-value">{_e(label)}</span></div>')
    return f'<div class="sp-bars">{"".join(items)}</div>'


def topics_html(course: Course, colors: Mapping[str, str]) -> str:
    """Topics with their share of study time and any suggested readings."""
    total = sum(t.weight for t in course.topics) or 1
    top = max(t.weight for t in course.topics)
    items = []
    for t in course.topics:
        color = colors.get(t.name, OTHER_COLOR)
        share = round(100 * t.weight / total)
        readings = (f'<span class="sp-readings">{_e("; ".join(t.readings))}</span>' if t.readings else "")
        items.append(
            f'<div class="sp-topic"><div class="sp-topic-top"><span class="sp-bar-name">{_swatch(color)}{_e(t.name)}</span>'
            f'<span class="sp-bar-value">{share}% of study time</span></div>'
            f'<span class="sp-bar-track"><span class="sp-bar-fill" style="width:{round(100 * t.weight / top, 1)}%;'
            f'background:{color}"></span></span>{readings}</div>')
    return f'<div class="sp-topics">{"".join(items)}</div>'


def assessments_html(course: Course, colors: Mapping[str, str], today: date) -> str:
    if not course.assessments:
        return '<p class="sp-muted">No dated assessments were found in the course materials.</p>'
    items = []
    for a in sorted(course.assessments, key=lambda a: a.due):
        weight = f'<span class="sp-chip sp-chip-plain">{a.weight:g}%</span>' if a.weight is not None else ""
        chips = "".join(f'<span class="sp-tag">{_swatch(colors.get(t, OTHER_COLOR))}{_e(t)}</span>' for t in a.topics)
        past = " sp-past" if a.due < today else ""
        items.append(
            f'<li class="sp-assess{past}"><div class="sp-date"><span>{a.due.strftime("%b")}</span>'
            f'<strong>{a.due.day}</strong></div><div class="sp-assess-body"><div class="sp-assess-top">'
            f'<strong>{_e(a.title)}</strong>{weight}<span class="sp-muted">{a.due.strftime("%a %d %b %Y")} · '
            f'{_countdown((a.due - today).days)}</span></div><div class="sp-tags">{chips}</div></div></li>')
    return f'<ul class="sp-timeline">{"".join(items)}</ul>'


def week_html(course: Course, plan: StudyPlan, monday: date, colors: Mapping[str, str], *, today: date) -> str:
    """One calendar week as seven day columns with session blocks and assessment markers."""
    columns = []
    for offset in range(7):
        day = monday + timedelta(days=offset)
        blocks = [
            f'<div class="sp-exam" title="{_e(a.title)}"><span aria-hidden="true">◆</span> {_e(a.title)}</div>'
            for a in course.assessments if a.due == day
        ]
        sessions = [s for s in plan.sessions if s.day == day]
        for s in sessions:
            color = colors.get(s.topic, OTHER_COLOR)
            blocks.append(
                f'<div class="sp-session" style="--c:{color}" title="{_e(s.topic)}: {_hours(s.hours)}">'
                f'<span class="sp-session-topic">{_e(s.topic)}</span><span class="sp-session-h">{_hours(s.hours)}</span></div>')
        if not sessions:
            blocks.append('<div class="sp-free">Free</div>')
        total = sum(s.hours for s in sessions)
        today_cls = " sp-today" if day == today else ""
        columns.append(
            f'<div class="sp-day{today_cls}"><div class="sp-day-head"><span>{WEEKDAYS[offset]}</span>'
            f'<strong>{day.day}</strong><em>{_hours(total) if total else ""}</em></div>{"".join(blocks)}</div>')
    return f'<div class="sp-week" role="group" aria-label="Week of {monday.isoformat()}">{"".join(columns)}</div>'


def level_dots_html(level: int, top: int = 5, *, compact: bool = False) -> str:
    """Filled dots for the level. The level is always also there as text: visible, or in
    the compact form as a tooltip and for screen readers."""
    dots = "".join(f'<span class="sp-dot{" sp-dot-on" if i < level else ""}"></span>' for i in range(top))
    cls = "sp-level sp-level-compact" if compact else "sp-level"
    return f'<span class="{cls}" title="Level {level} of {top}">{dots}<span class="sp-level-text">Level {level} of {top}</span></span>'


def legend_html(colors: Mapping[str, str]) -> str:
    return '<div class="sp-legend">' + "".join(f'<span class="sp-tag">{_swatch(c)}{_e(name)}</span>' for name, c in colors.items()) + "</div>"


def question_html(question: Question, colors: Mapping[str, str]) -> str:
    color = colors.get(question.topic, OTHER_COLOR)
    return (f'<div class="sp-question"><div class="sp-question-meta"><span class="sp-tag">{_swatch(color)}'
            f'{_e(question.topic)}</span>{level_dots_html(question.difficulty)}</div>'
            f'<p class="sp-question-text">{_e(question.prompt)}</p></div>')


def progress_html(rows: Sequence[Mapping[str, object]], colors: Mapping[str, str]) -> str:
    """Per-topic mastery from QuizSession.progress_rows()."""
    items = []
    for row in rows:
        name, accuracy, answered = str(row["Topic"]), str(row["Recent accuracy"]), int(row["Answered"])  # type: ignore[call-overload]
        color = colors.get(name, OTHER_COLOR)
        level = int(row["Level"])  # type: ignore[call-overload]
        if answered:
            detail = f"Level {level} · {answered} answered · {_e(accuracy)} right lately"
            bar = f'<span class="sp-bar-track"><span class="sp-bar-fill" style="width:{_e(accuracy)};background:{color}"></span></span>'
        else:
            detail, bar = f"Level {level} · Not started", '<span class="sp-bar-track"></span>'
        items.append(
            f'<div class="sp-progress-row"><div class="sp-topic-top"><span class="sp-bar-name">{_swatch(color)}{_e(name)}</span>'
            f'{level_dots_html(level, compact=True)}</div>{bar}<span class="sp-muted">{detail}</span></div>')
    return f'<div class="sp-progress">{"".join(items)}</div>'


# --- stylesheet -------------------------------------------------------------------

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700&family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&display=swap');

:root {
  --sp-bg: #fbf8f3; --sp-surface: #ffffff; --sp-sunk: #f4efe6; --sp-line: #e8e1d5;
  --sp-ink: #1e2233; --sp-muted: #5f6677; --sp-brand: #35308a; --sp-brand-soft: #ecebfa;
  --sp-accent: #e8890c; --sp-accent-soft: #fdf1dc; --sp-good: #0aac23; --sp-good-soft: #e9f7ec;
  --sp-bad: #dc3c3d; --sp-bad-soft: #fcecec;
  --sp-display: 'Fraunces', 'Iowan Old Style', 'Palatino Linotype', Georgia, serif;
  --sp-text: 'DM Sans', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
  --sp-radius: 14px; --sp-shadow: 0 1px 2px rgba(30,34,51,.04), 0 8px 24px -12px rgba(30,34,51,.12);
}
/* Fonts are set in .streamlit/config.toml (font, headingFont). Do not set font-family on
   span or button here: Streamlit's icons are spans in an icon font. */
.stApp { background: var(--sp-bg); color: var(--sp-ink); }
.stApp h1, .stApp h2, .stApp h3, .stApp h4 { letter-spacing: -0.015em; color: var(--sp-ink); }
[data-testid="stHeaderActionElements"] { display: none; }
.block-container { max-width: 1120px; padding-top: 2.2rem; padding-bottom: 5rem; }
#MainMenu, footer, [data-testid="stDecoration"] { visibility: hidden; }

/* Streamlit widgets */
.stButton > button, .stDownloadButton > button { border-radius: 999px; padding: .5rem 1.15rem; font-weight: 600;
  border: 1px solid var(--sp-line); background: var(--sp-surface); color: var(--sp-ink);
  transition: transform .08s ease, box-shadow .15s ease, border-color .15s ease; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color: var(--sp-brand); color: var(--sp-brand);
  box-shadow: 0 6px 18px -10px rgba(53,48,138,.55); transform: translateY(-1px); }
.stButton > button[kind="primary"] { background: var(--sp-brand); border-color: var(--sp-brand); color: #fff; }
.stButton > button[kind="primary"]:hover { background: #2a2670; color: #fff; }
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible { outline: 3px solid var(--sp-accent); outline-offset: 2px; }
.stButton > button:disabled { opacity: .45; transform: none; box-shadow: none; }
[role="tablist"] { gap: .4rem; border-bottom: 1px solid var(--sp-line); margin-bottom: .9rem; }
[data-testid="stTab"] { padding: .7rem 1.1rem; border-radius: 12px 12px 0 0; color: var(--sp-muted); }
[data-testid="stTab"] p { font-size: 1rem; font-weight: 600; }
[data-testid="stTab"]:hover { color: var(--sp-brand); background: var(--sp-brand-soft); }
[data-testid="stTab"][aria-selected="true"] { color: var(--sp-brand); background: var(--sp-surface);
  box-shadow: inset 0 -3px 0 var(--sp-brand); }
[data-testid="stExpander"] details { border: 1px solid var(--sp-line); border-radius: var(--sp-radius); background: var(--sp-surface); }
[data-testid="stFileUploaderDropzone"] { background: var(--sp-surface); border: 1.5px dashed #cfc6b6; border-radius: var(--sp-radius); }
[data-testid="stSidebar"] { background: var(--sp-sunk); border-right: 1px solid var(--sp-line); }
[data-testid="stSidebar"] h3 { font-size: 1.05rem; margin-bottom: .2rem; }
/* cards: every bordered container in app.py has a key starting with card_ */
[class*="st-key-card_"] { background: var(--sp-surface); border-radius: var(--sp-radius) !important;
  border-color: var(--sp-line) !important; box-shadow: var(--sp-shadow); padding: 1.15rem 1.25rem !important; }
/* answer options as selectable cards */
[data-testid="stRadio"], [data-testid="stRadio"] > div { width: 100% !important; }
[data-testid="stRadioGroup"] { gap: .55rem !important; width: 100% !important; display: flex !important; flex-direction: column !important;
  align-items: stretch !important; }
[data-testid="stRadioGroup"] > div { width: 100% !important; display: block !important; }
label[data-testid="stRadioOption"] { border: 1.5px solid var(--sp-line); border-radius: 12px; padding: .75rem .95rem; width: 100% !important;
  box-sizing: border-box; display: flex !important;
  background: var(--sp-surface); cursor: pointer; transition: border-color .12s ease, background .12s ease; margin: 0; }
label[data-testid="stRadioOption"]:hover { border-color: var(--sp-brand); }
label[data-testid="stRadioOption"][data-selected="true"] { border-color: var(--sp-brand); background: var(--sp-brand-soft);
  box-shadow: 0 0 0 1px var(--sp-brand); }
label[data-testid="stRadioOption"][data-focus-visible="true"] { outline: 3px solid var(--sp-accent); outline-offset: 2px; }
label[data-testid="stRadioOption"] p { font-size: 1rem; }

/* own components */
.sp-hero h1, .sp-course-title, .sp-stat-value, .sp-date strong, .sp-day-head strong, .sp-question-text, .sp-section-title,
.sp-step h4 { font-family: var(--sp-display); }
.sp-eyebrow { font-size: .78rem; letter-spacing: .12em; text-transform: uppercase; font-weight: 700; color: var(--sp-brand); margin: 0 0 .35rem; }
.sp-muted { color: var(--sp-muted); font-size: .88rem; }
.sp-hero { padding: 1.2rem 0 .4rem; }
.sp-hero h1 { font-size: clamp(2rem, 4.4vw, 3.1rem); line-height: 1.08; margin: 0 0 .7rem; max-width: 18ch; padding: 0; }
.sp-hero h1 em { font-style: italic; color: var(--sp-brand); }
.sp-lede { font-size: 1.1rem; color: var(--sp-muted); max-width: 58ch; margin-bottom: 1.4rem; }
.sp-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: .9rem; margin-bottom: 1.3rem; }
.sp-step { background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: var(--sp-radius); padding: 1rem 1.1rem; box-shadow: var(--sp-shadow); }
.sp-step h4 { margin: .5rem 0 .2rem; font-size: 1.08rem; padding: 0; }
.sp-step p { margin: 0; color: var(--sp-muted); font-size: .92rem; line-height: 1.45; }
.sp-step-n { display: inline-grid; place-items: center; width: 1.8rem; height: 1.8rem; border-radius: 50%; background: var(--sp-accent-soft);
  color: #8a4d00; font-weight: 700; font-size: .9rem; }
.sp-banner { display: flex; gap: .7rem; align-items: flex-start; padding: .75rem 1rem; border-radius: 12px; border: 1px solid var(--sp-line);
  background: var(--sp-surface); font-size: .93rem; line-height: 1.45; margin: .3rem 0 .6rem; }
.sp-banner-icon { flex: none; display: inline-grid; place-items: center; width: 1.45rem; height: 1.45rem; border-radius: 50%; font-weight: 700; font-size: .8rem; color: #fff; }
.sp-banner-demo { background: var(--sp-accent-soft); border-color: #f3d9a6; } .sp-banner-demo .sp-banner-icon { background: var(--sp-accent); }
.sp-banner-live { background: var(--sp-good-soft); border-color: #c5e8cb; } .sp-banner-live .sp-banner-icon { background: var(--sp-good); }
.sp-banner-warn { background: var(--sp-accent-soft); border-color: #f3d9a6; } .sp-banner-warn .sp-banner-icon { background: var(--sp-accent); }
.sp-banner-good { background: var(--sp-good-soft); border-color: #c5e8cb; } .sp-banner-good .sp-banner-icon { background: var(--sp-good); }
.sp-banner-bad { background: var(--sp-bad-soft); border-color: #f3c6c6; } .sp-banner-bad .sp-banner-icon { background: var(--sp-bad); }
.sp-course-head { margin: 0 0 1rem; }
.sp-course-head .sp-eyebrow { display: flex; align-items: center; gap: .6rem; }
.sp-course-head .sp-chip { letter-spacing: 0; text-transform: none; }
.sp-course-title { margin: 0; padding: 0; font-size: clamp(1.5rem, 3vw, 2.1rem); line-height: 1.15; }
.sp-chip { display: inline-flex; align-items: center; padding: .22rem .7rem; border-radius: 999px; font-size: .78rem; font-weight: 700; white-space: nowrap; }
.sp-chip-demo { background: var(--sp-accent-soft); color: #8a4d00; } .sp-chip-live { background: var(--sp-good-soft); color: #0b6b1c; }
.sp-chip-plain { background: var(--sp-sunk); color: var(--sp-ink); }
.sp-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: .8rem; margin: .2rem 0 1.1rem; }
.sp-stat { background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: var(--sp-radius); padding: .85rem 1rem; display: flex; flex-direction: column; box-shadow: var(--sp-shadow); }
.sp-stat-label { font-size: .74rem; letter-spacing: .08em; text-transform: uppercase; font-weight: 700; color: var(--sp-muted); }
.sp-stat-value { font-size: 1.75rem; font-weight: 600; line-height: 1.2; color: var(--sp-ink); }
.sp-stat-hint { font-size: .84rem; color: var(--sp-muted); }
.sp-swatch { display: inline-block; width: .7rem; height: .7rem; border-radius: 3px; margin-right: .5rem; flex: none; }
.sp-bars, .sp-topics, .sp-progress { display: flex; flex-direction: column; gap: .95rem; padding-bottom: 1.1rem; }
.sp-timeline { padding-bottom: 1.1rem !important; }
.sp-bar-row { display: grid; grid-template-columns: minmax(120px, 34%) 1fr auto; gap: .8rem; align-items: center; }
.sp-bar-name { display: inline-flex; align-items: center; font-weight: 600; font-size: .93rem; min-width: 0; }
.sp-bar-value { font-size: .86rem; color: var(--sp-muted); font-variant-numeric: tabular-nums; white-space: nowrap; }
.sp-bar-track { display: block; height: 8px; background: var(--sp-sunk); border-radius: 4px; overflow: hidden; }
.sp-bar-fill { display: block; height: 100%; border-radius: 0 4px 4px 0; }
.sp-topic, .sp-progress-row { display: flex; flex-direction: column; gap: .35rem; }
.sp-topic-top { display: flex; justify-content: space-between; align-items: center; gap: .8rem; flex-wrap: wrap; }
.sp-readings { font-size: .82rem; color: var(--sp-muted); } .sp-readings::before { content: "Read: "; font-weight: 600; }
.sp-timeline { list-style: none; margin: 0 !important; padding-left: 0 !important; display: flex; flex-direction: column; gap: .9rem; }
.sp-timeline li { margin: 0 !important; padding: 0 !important; }
.sp-assess { display: flex; gap: .9rem; align-items: flex-start; } .sp-assess.sp-past { opacity: .55; }
.sp-date { flex: none; width: 3.3rem; text-align: center; border: 1px solid var(--sp-line); border-radius: 12px; background: var(--sp-surface); overflow: hidden; }
.sp-date span { display: block; background: var(--sp-brand); color: #fff; font-size: .7rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; padding: .12rem 0; }
.sp-date strong { display: block; font-size: 1.25rem; padding: .1rem 0 .2rem; }
.sp-assess-top { display: flex; gap: .55rem; align-items: center; flex-wrap: wrap; }
.sp-tags { display: flex; gap: .35rem; flex-wrap: wrap; margin-top: .35rem; }
.sp-tag { display: inline-flex; align-items: center; font-size: .8rem; font-weight: 600; padding: .16rem .55rem; border-radius: 8px; background: var(--sp-sunk); }
.sp-week { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: .5rem; margin: .6rem 0 1.4rem; }
.sp-legend { display: flex; flex-wrap: wrap; gap: .35rem; margin: 0 0 1.2rem; }
.sp-day { background: var(--sp-surface); border: 1px solid var(--sp-line); border-radius: 12px; padding: .5rem; min-height: 9.5rem; display: flex; flex-direction: column; gap: .35rem; }
.sp-day.sp-today { border-color: var(--sp-accent); box-shadow: 0 0 0 2px var(--sp-accent-soft); }
.sp-day-head { display: flex; align-items: baseline; gap: .35rem; padding-bottom: .3rem; border-bottom: 1px solid var(--sp-line); margin-bottom: .1rem; }
.sp-day-head span { font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--sp-muted); }
.sp-day-head strong { font-size: 1.05rem; }
.sp-day-head em { margin-left: auto; font-style: normal; font-size: .74rem; color: var(--sp-muted); font-variant-numeric: tabular-nums; }
.sp-session { border-left: 4px solid var(--c); background: color-mix(in srgb, var(--c) 13%, white); border-radius: 4px 8px 8px 4px; padding: .32rem .45rem;
  display: flex; flex-direction: column; line-height: 1.25; }
.sp-session-topic { font-size: .8rem; font-weight: 600; color: var(--sp-ink); overflow-wrap: anywhere; }
.sp-session-h { font-size: .72rem; color: var(--sp-muted); font-variant-numeric: tabular-nums; }
.sp-session:hover { background: color-mix(in srgb, var(--c) 22%, white); }
.sp-exam { background: var(--sp-ink); color: #fff; border-radius: 8px; padding: .3rem .45rem; font-size: .78rem; font-weight: 700; overflow-wrap: anywhere; }
.sp-exam span { color: var(--sp-accent); }
.sp-free { font-size: .76rem; color: #a39b8b; margin: auto; }
.sp-level { display: inline-flex; align-items: center; gap: 3px; }
.sp-dot { width: .55rem; height: .55rem; border-radius: 50%; background: var(--sp-line); display: inline-block; }
.sp-dot-on { background: var(--sp-brand); }
.sp-level-text { font-size: .78rem; color: var(--sp-muted); margin-left: .4rem; font-weight: 600; }
.sp-level-compact .sp-level-text { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.sp-topic-top { flex-wrap: nowrap !important; } .sp-topic-top .sp-bar-name { overflow-wrap: anywhere; }
.sp-question { margin-bottom: .2rem; }
.sp-question-meta { display: flex; gap: .7rem; align-items: center; flex-wrap: wrap; margin-bottom: .6rem; }
.sp-question-text { font-size: 1.4rem !important; line-height: 1.3; margin: 0 0 .9rem !important; color: var(--sp-ink); font-weight: 600; }
.sp-section-title { font-size: 1.2rem !important; font-weight: 600; margin: 0 0 .8rem !important; color: var(--sp-ink); }
@media (max-width: 760px) {
  .sp-week { grid-template-columns: repeat(2, minmax(0, 1fr)); } .sp-day { min-height: 0; }
  .sp-bar-row { grid-template-columns: 1fr auto; } .sp-bar-row .sp-bar-track { grid-column: 1 / -1; order: 3; }
}
@media (prefers-reduced-motion: reduce) { .stButton > button, .stDownloadButton > button { transition: none; transform: none !important; } }
</style>
"""
