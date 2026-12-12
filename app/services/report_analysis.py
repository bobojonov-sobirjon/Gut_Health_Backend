"""Structured 30-day report built only from saved diary rows.

A repeated match needs the same food or factor with the same recorded
outcome on at least three different dates. Counts are not causes.
"""

from collections import defaultdict
from datetime import date, timedelta

from app.models.diary import DiaryEntry

_PATTERN_DATES = 3

_OUTCOME_LABEL = {
    "no_bm": "No BM",
    "hard": "Hard stool",
    "formed": "Formed stool",
    "soft": "Soft stool",
    "loose": "Loose stool",
}

_GROUP_LABEL = {
    "hard": "Hard · Types 1–2",
    "formed": "Formed · Types 3–4",
    "soft": "Soft · Type 5",
    "loose": "Loose · Types 6–7",
}

_SYMPTOM_LABEL = {
    "pain": "Pain",
    "urgency": "Urgency",
    "straining": "Strong straining",
    "blood": "Blood",
    "mucus": "Mucus",
    "bloating": "Bloating",
}


def _bristol_group(bristol: int) -> str:
    if bristol <= 2:
        return "hard"
    if bristol <= 4:
        return "formed"
    if bristol == 5:
        return "soft"
    return "loose"


def _clock(value) -> str | None:
    if value is None:
        return None
    return value.strftime("%H:%M")


def _title_name(name: str) -> str:
    cleaned = " ".join(name.split())
    return cleaned[:80]


def _factor_names(entry: DiaryEntry) -> set[str]:
    names: set[str] = set()
    for chip in entry.factors or []:
        key = str(chip).strip().lower()
        if key == "stress":
            names.add("Stress")
        elif key == "sleep":
            names.add("Poor sleep")
        elif key == "exercise":
            names.add("Exercise")
        elif key == "low_water":
            names.add("Low water")
        elif key:
            names.add(_title_name(str(chip)))
    if (entry.stress_level or 0) > 0:
        names.add("Stress")
    if entry.sleep_hours is not None:
        names.add("Poor sleep")
    if (entry.exercise_minutes or 0) > 0:
        names.add("Exercise")
    text = entry.other_factors or ""
    for part in text.replace(",", ";").split(";"):
        label = _title_name(part)
        if label:
            names.add(label)
    return names


def _symptoms(entry: DiaryEntry) -> set[str]:
    found: set[str] = set()
    for bm in entry.bowel_movements:
        if bm.pain_level > 0:
            found.add("pain")
        if bm.urgency is True:
            found.add("urgency")
        if bm.straining == "strong":
            found.add("straining")
        if bm.blood_present:
            found.add("blood")
        if bm.mucus is True:
            found.add("mucus")
    blob = (entry.other_factors or "").lower()
    if "bloating" in blob or any(str(item).lower() == "bloating" for item in (entry.factors or [])):
        found.add("bloating")
    return found


def _day_status(entry: DiaryEntry | None) -> str:
    if entry is None:
        return "unknown"
    if entry.bowel_movements:
        return "bm"
    if entry.no_bowel_movement:
        return "no_bm"
    return "unknown"


def _food_key(name: str) -> str:
    return " ".join(name.lower().split())


def _case(
    source: date,
    source_time: str | None,
    outcome_day: date,
    outcome_time: str | None,
    outcome: str,
    bristol: int | None,
    matched: bool,
) -> dict:
    return {
        "source_date": source.isoformat(),
        "source_time": source_time,
        "outcome_date": outcome_day.isoformat(),
        "outcome_time": outcome_time,
        "outcome": outcome,
        "outcome_label": _OUTCOME_LABEL.get(outcome, outcome),
        "bristol": bristol,
        "matched": matched,
    }


def _headline(timing: str, outcome: str, matches: int, eligible: int) -> str:
    label = _OUTCOME_LABEL[outcome].lower()
    if timing == "next_day" and outcome == "no_bm":
        return f"{matches} of {eligible} next days had No BM"
    if timing == "next_day":
        return f"{matches} of {eligible} next days had {label}"
    if outcome == "no_bm":
        return f"{matches} of {eligible} same days had No BM"
    return f"{matches} of {eligible} same days had {label}"


def _summary(name: str, timing: str, outcome: str, matches: int, eligible: int) -> str:
    label = _OUTCOME_LABEL[outcome].lower()
    if timing == "next_day" and outcome == "no_bm":
        return (
            f"{name} was logged on {eligible} days with a recorded bowel status "
            f"the following day. No bowel movement was explicitly recorded on "
            f"{matches} of those days."
        )
    if timing == "next_day":
        return (
            f"{name} was logged on {eligible} days followed by a recorded bowel "
            f"movement the next day. { _OUTCOME_LABEL[outcome] } was recorded on "
            f"{matches} of those days."
        )
    if outcome == "no_bm":
        return (
            f"{name} and an explicit no-bowel-movement mark were recorded on the same day "
            f"{matches} times, out of {eligible} days where this food had a same-day bowel status. "
            "This is a repeated match in the diary, not proof of a cause."
        )
    return (
        f"{name} was logged before a bowel movement on {eligible} days. "
        f"{_OUTCOME_LABEL[outcome]} was recorded later that day on {matches} of those days."
    )


def _slug(text: str) -> str:
    keep = [ch.lower() if ch.isalnum() else "-" for ch in text]
    slug = "".join(keep).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "pattern"


def build_report(anchor: date, period_index: int, entries: list[DiaryEntry]) -> dict:
    start = anchor + timedelta(days=(period_index - 1) * 30)
    end = start + timedelta(days=29)
    by_date = {entry.entry_date: entry for entry in entries}

    strip: list[str] = []
    day = start
    while day <= end:
        strip.append(_day_status(by_date.get(day)))
        day += timedelta(days=1)

    tracked_dates = [start + timedelta(days=i) for i, status in enumerate(strip) if status != "unknown"]
    bm_events = [bm for entry in entries for bm in entry.bowel_movements]
    days_with_bm = sum(1 for status in strip if status == "bm")
    no_bm_days = sum(1 for status in strip if status == "no_bm")
    unknown_days = sum(1 for status in strip if status == "unknown")
    tracked = len(tracked_dates)

    groups = {"hard": 0, "formed": 0, "soft": 0, "loose": 0}
    for bm in bm_events:
        groups[_bristol_group(bm.bristol_type)] += 1
    total_bm = len(bm_events)
    consistency = []
    for key in ("hard", "formed", "soft", "loose"):
        count = groups[key]
        if total_bm == 0:
            continue
        consistency.append(
            {
                "id": key,
                "label": _GROUP_LABEL[key],
                "count": count,
                "total": total_bm,
                "percent": round(count * 100 / total_bm),
            }
        )

    weeks = []
    spans = ((0, 7, "Days 1–7"), (7, 14, "Days 8–14"), (14, 21, "Days 15–21"), (21, 28, "Days 22–28"), (28, 30, "Days 29–30"))
    for begin, stop, label in spans:
        chunk = strip[begin:stop]
        weeks.append(
            {
                "label": label,
                "bm": chunk.count("bm"),
                "no_bm": chunk.count("no_bm"),
                "unknown": chunk.count("unknown"),
            }
        )

    symptom_days: dict[str, list[str]] = defaultdict(list)
    review: list[dict] = []
    for offset, status in enumerate(strip):
        current = start + timedelta(days=offset)
        entry = by_date.get(current)
        if entry is None:
            continue
        marks = _symptoms(entry)
        labels = []
        for key in ("pain", "urgency", "straining", "blood", "mucus", "bloating"):
            if key in marks:
                symptom_days[key].append(current.isoformat())
                labels.append(_SYMPTOM_LABEL[key])
        if labels and status != "unknown":
            review.append({"date": current.isoformat(), "label": " + ".join(labels)})
        elif labels:
            review.append({"date": current.isoformat(), "label": " + ".join(labels)})

    symptoms = [
        {"id": key, "label": _SYMPTOM_LABEL[key], "days": len(symptom_days[key])}
        for key in ("pain", "urgency", "straining", "blood", "mucus", "bloating")
        if symptom_days[key]
    ]

    display_names: dict[str, str] = {}
    same_cases: dict[str, list[dict]] = defaultdict(list)
    next_cases: dict[str, list[dict]] = defaultdict(list)
    same_seen: set[tuple[str, date]] = set()
    next_seen: set[tuple[str, date]] = set()

    for entry in entries:
        foods = sorted(entry.food_drinks, key=lambda item: (item.consumed_at is None, item.consumed_at or 0))
        for food in foods:
            key = _food_key(food.name)
            if not key:
                continue
            display_names.setdefault(key, _title_name(food.name))
            nxt = by_date.get(entry.entry_date + timedelta(days=1))
            nxt_status = _day_status(nxt)
            if nxt is not None and nxt_status != "unknown" and (key, entry.entry_date) not in next_seen:
                next_seen.add((key, entry.entry_date))
                if nxt_status == "no_bm":
                    next_cases[key].append(
                        _case(entry.entry_date, _clock(food.consumed_at), nxt.entry_date, None, "no_bm", None, False)
                    )
                else:
                    first = nxt.bowel_movements[0]
                    group = _bristol_group(first.bristol_type)
                    next_cases[key].append(
                        _case(
                            entry.entry_date,
                            _clock(food.consumed_at),
                            nxt.entry_date,
                            _clock(first.occurred_at),
                            group,
                            first.bristol_type,
                            False,
                        )
                    )
            if (key, entry.entry_date) in same_seen:
                continue
            if entry.no_bowel_movement and not entry.bowel_movements:
                same_seen.add((key, entry.entry_date))
                same_cases[key].append(
                    _case(
                        entry.entry_date,
                        _clock(food.consumed_at),
                        entry.entry_date,
                        None,
                        "no_bm",
                        None,
                        False,
                    )
                )
                continue
            if food.consumed_at is None:
                continue
            later = [bm for bm in entry.bowel_movements if bm.occurred_at > food.consumed_at]
            if not later:
                continue
            same_seen.add((key, entry.entry_date))
            chosen = later[0]
            group = _bristol_group(chosen.bristol_type)
            same_cases[key].append(
                _case(
                    entry.entry_date,
                    _clock(food.consumed_at),
                    entry.entry_date,
                    _clock(chosen.occurred_at),
                    group,
                    chosen.bristol_type,
                    False,
                )
            )

    patterns: list[dict] = []
    for key, shown in sorted(display_names.items()):
        for timing, bucket in (("next_day", next_cases), ("same_day", same_cases)):
            cases = bucket.get(key) or []
            if len(cases) < _PATTERN_DATES:
                continue
            by_outcome: dict[str, list[dict]] = defaultdict(list)
            for item in cases:
                by_outcome[item["outcome"]].append(item)
            for outcome, hits in by_outcome.items():
                if len(hits) < _PATTERN_DATES:
                    continue
                matched_keys = {(item["source_date"], item["outcome_date"]) for item in hits}
                full = []
                for item in cases:
                    copied = dict(item)
                    copied["matched"] = (item["source_date"], item["outcome_date"]) in matched_keys
                    full.append(copied)
                timing_label = "Next-day" if timing == "next_day" else "Same-day"
                patterns.append(
                    {
                        "id": _slug(f"{shown}-{timing}-{outcome}"),
                        "kind": "food",
                        "name": shown,
                        "timing": timing,
                        "timing_label": timing_label,
                        "outcome": outcome,
                        "headline": _headline(timing, outcome, len(hits), len(cases)),
                        "summary": _summary(shown, timing, outcome, len(hits), len(cases)),
                        "matches": len(hits),
                        "eligible": len(cases),
                        "cases": full,
                    }
                )

    factor_hits: dict[tuple[str, str], list[str]] = defaultdict(list)
    for entry in entries:
        marks = _symptoms(entry)
        for factor in _factor_names(entry):
            for symptom in marks:
                if factor.lower() == _SYMPTOM_LABEL[symptom].lower():
                    continue
                factor_hits[(factor, symptom)].append(entry.entry_date.isoformat())
            if entry.no_bowel_movement and not entry.bowel_movements:
                factor_hits[(factor, "no_bm")].append(entry.entry_date.isoformat())

    for (factor, symptom), days in sorted(factor_hits.items()):
        unique = sorted(set(days))
        if len(unique) < _PATTERN_DATES:
            continue
        symptom_label = "No BM" if symptom == "no_bm" else _SYMPTOM_LABEL[symptom]
        together = (
            f"{factor} and no bowel movement were both recorded on {len(unique)} days"
            if symptom == "no_bm"
            else f"{factor} and {symptom_label.lower()} were both recorded on {len(unique)} days"
        )
        patterns.append(
            {
                "id": _slug(f"{factor}-factor-{symptom}"),
                "kind": "factor",
                "name": factor,
                "timing": "same_day",
                "timing_label": "Same-day",
                "outcome": symptom,
                "headline": together,
                "summary": (
                    f"{together}. "
                    "These are marks on the same day. Order and cause are not known."
                ),
                "matches": len(unique),
                "eligible": len(unique),
                "cases": [
                    {
                        **_case(
                            date.fromisoformat(day),
                            None,
                            date.fromisoformat(day),
                            None,
                            symptom,
                            None,
                            True,
                        ),
                        "outcome_label": symptom_label,
                    }
                    for day in unique
                ],
            }
        )

    food_patterns = [item for item in patterns if item["kind"] == "food"]
    factor_patterns = [item for item in patterns if item["kind"] == "factor"]
    food_patterns.sort(key=lambda item: (-item["matches"], item["name"]))
    factor_patterns.sort(key=lambda item: (-item["matches"], item["name"]))
    ordered = food_patterns + factor_patterns

    findings = []
    if food_patterns:
        findings.append(
            f"{len(food_patterns)} repeated food pattern"
            f"{'' if len(food_patterns) == 1 else 's'} found."
        )
    if factor_patterns:
        findings.append(
            f"{len(factor_patterns)} lifestyle pattern"
            f"{'' if len(factor_patterns) == 1 else 's'} found."
        )
    for key in ("pain", "straining", "urgency", "blood", "mucus", "bloating"):
        count = len(symptom_days[key])
        if count:
            findings.append(f"{_SYMPTOM_LABEL[key]} was recorded on {count} days.")
    if not findings:
        findings.append("No repeated food or factor pattern met the three-date rule.")

    if ordered:
        bits = []
        for item in ordered[:4]:
            if item["kind"] == "food":
                bits.append(f"{item['headline'][0].lower()}{item['headline'][1:]} after {item['name']}")
            else:
                bits.append(item["headline"][0].lower() + item["headline"][1:])
        insight = (
            "Your diary shows "
            + "; ".join(bits)
            + ". These are observations from what you logged, not proof of a cause."
        )
    else:
        insight = (
            f"{tracked} of 30 days have a bowel movement or an explicit no-bowel-movement mark. "
            "No food or factor repeated with the same recorded outcome on three different dates."
        )

    suggestion_parts = []
    food_names = []
    for item in food_patterns:
        if item["name"] not in food_names:
            food_names.append(item["name"])
    factor_names = []
    for item in factor_patterns:
        if item["name"] not in factor_names:
            factor_names.append(item["name"])
    if food_names:
        suggestion_parts.append(f"Keep tracking {', '.join(food_names[:4])} in the next 30 days.")
    if factor_names:
        suggestion_parts.append(f"Keep marking {', '.join(factor_names[:3])} on the days they apply.")
    if unknown_days:
        suggestion_parts.append(
            "Record bowel status on the blank days too, including days with no bowel movement."
        )
    suggestion_parts.append("Add food on more days when you can, so the next report has more to compare.")
    suggestion = " ".join(suggestion_parts)

    limitations = [
        f"{unknown_days} days have no recorded bowel status. A missing status is not a no-bowel-movement day.",
        "A missing food log does not prove that food was absent.",
        "Repeated matches are counts of saved entries. They do not show that one entry caused another.",
        "This report does not diagnose a condition or recommend treatment.",
        "A saved report stays as it was if you later edit the diary. Opening a day shows the diary as it is now.",
    ]
    if not food_patterns:
        limitations.insert(
            2,
            "No food category had the same recorded outcome on three different dates.",
        )

    analysis = {
        "period_label": f"Days {(period_index - 1) * 30 + 1}–{period_index * 30}",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "tracked_days": tracked,
        "coverage_percent": round(tracked * 100 / 30),
        "bowel_movements": total_bm,
        "days_with_bm": days_with_bm,
        "no_bm_days": no_bm_days,
        "days_not_logged": unknown_days,
        "day_strip": strip,
        "key_findings": findings,
        "consistency": consistency,
        "weeks": weeks,
        "symptoms": symptoms,
        "patterns": ordered,
        "insight": insight,
        "suggestion": suggestion,
        "review_days": review,
        "limitations": limitations,
    }

    food_text = (
        " ".join(item["summary"] for item in food_patterns)
        if food_patterns
        else "No clear pattern found in this period."
    )
    stood = " ".join(findings)
    review_text = (
        "Days worth a closer look: "
        + ", ".join(f"{item['date']} ({item['label']})" for item in review)
        + "."
        if review
        else "No saved day in this period has pain, blood, urgency, strong straining, mucus, or bloating marked."
    )
    picture = (
        f"{analysis['period_label']} ({start.isoformat()} to {end.isoformat()}). "
        f"{tracked} of 30 days have a bowel movement or an explicit no-bowel-movement mark. "
        f"{total_bm} bowel movements were logged across {days_with_bm} days. "
        f"{unknown_days} days have no bowel status."
    )
    return {
        "tracked_days": tracked,
        "gut_picture": picture,
        "stood_out": stood,
        "food_patterns": food_text,
        "days_worth_reviewing": review_text,
        "limitations": " ".join(limitations),
        "evidence_dates": [item.isoformat() for item in tracked_dates],
        "input_snapshot": {
            "period_index": period_index,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "tracked_days": tracked,
            "bowel_movements": total_bm,
            "days_with_bm": days_with_bm,
            "explicit_no_bm_days": no_bm_days,
            "unknown_dates": [
                (start + timedelta(days=i)).isoformat()
                for i, status in enumerate(strip)
                if status == "unknown"
            ],
            "review_dates": [item["date"] for item in review],
            "analysis": analysis,
        },
    }
