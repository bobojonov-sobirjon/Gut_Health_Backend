"""Optional OpenAI wording for the insight and the next-month suggestion.

The counted cards stay as they are. The model only rewrites those two
paragraphs from the verified summary. With no key, or if the call fails,
the rule-written text is kept.
"""

import json
import logging
import urllib.error
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

_KEY_FILE = Path("/srv/apps/guthealth/secrets/openai.key")
_MODEL = "gpt-4o-mini"
_URL = "https://api.openai.com/v1/chat/completions"

_SYSTEM = (
    "You write two short sections of a personal gut-diary report in English. "
    "Use only the patterns, cases, and counts in the JSON. Do not add foods, dates, "
    "symptoms, or numbers that are not there. Do not say a food or factor caused a result. "
    "Do not diagnose, prescribe, or tell the person to stop eating something. "
    "Start the insight with the repeated patterns, in plain language. "
    "Name the food or factor and what was recorded with it, such as no bowel movement "
    "on the same day or the next day. Say that the match is worth watching in the next period. "
    "Do not open by repeating the tracked-day count or the total number of bowel movements. "
    "If patterns is empty, say plainly that no food or factor repeated with the same outcome "
    "on three different dates. "
    "suggestion is 2 or 3 sentences about what is worth logging next, based on those patterns "
    "and the blank days. "
    'Return JSON only: {"insight": "...", "suggestion": "..."}.'
)


def apply_narrative(composed: dict) -> dict:
    """Replace insight and suggestion when OpenAI returns usable text."""

    key = _api_key()
    snapshot = composed.get("input_snapshot")
    analysis = snapshot.get("analysis") if isinstance(snapshot, dict) else None
    if not key or not isinstance(analysis, dict):
        return composed
    wording = _wording(key, analysis)
    if wording is None:
        return composed
    updated = dict(analysis)
    updated["insight"] = wording["insight"]
    updated["suggestion"] = wording["suggestion"]
    updated["narrative_source"] = "openai"
    next_snapshot = dict(snapshot)
    next_snapshot["analysis"] = updated
    next_composed = dict(composed)
    next_composed["input_snapshot"] = next_snapshot
    return next_composed


def _api_key() -> str:
    try:
        if _KEY_FILE.is_file():
            return _KEY_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        logger.exception("OpenAI key file could not be read")
    return ""


def _brief(analysis: dict) -> dict:
    patterns = []
    for item in analysis.get("patterns") or []:
        if not isinstance(item, dict):
            continue
        cases = []
        for case in (item.get("cases") or [])[:8]:
            if not isinstance(case, dict):
                continue
            cases.append(
                {
                    "source_date": case.get("source_date"),
                    "outcome_date": case.get("outcome_date"),
                    "outcome": case.get("outcome_label"),
                    "matched": case.get("matched"),
                }
            )
        patterns.append(
            {
                "name": item.get("name"),
                "timing": item.get("timing_label"),
                "headline": item.get("headline"),
                "summary": item.get("summary"),
                "matches": item.get("matches"),
                "eligible": item.get("eligible"),
                "cases": cases,
            }
        )
    return {
        "period": analysis.get("period_label"),
        "start_date": analysis.get("start_date"),
        "end_date": analysis.get("end_date"),
        "tracked_days": analysis.get("tracked_days"),
        "bowel_movements": analysis.get("bowel_movements"),
        "days_with_bm": analysis.get("days_with_bm"),
        "no_bm_days": analysis.get("no_bm_days"),
        "days_not_logged": analysis.get("days_not_logged"),
        "consistency": analysis.get("consistency"),
        "symptoms": analysis.get("symptoms"),
        "patterns": patterns,
        "review_days": analysis.get("review_days"),
        "limitations": analysis.get("limitations"),
    }


def _wording(key: str, analysis: dict) -> dict[str, str] | None:
    payload = {
        "model": _MODEL,
        "temperature": 0.4,
        "max_tokens": 500,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": json.dumps(_brief(analysis), ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request(
        _URL,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode())
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        logger.exception("OpenAI report wording failed")
        return None
    try:
        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        logger.exception("OpenAI report wording was not usable JSON")
        return None
    return _accept(parsed)


def _accept(parsed: object) -> dict[str, str] | None:
    if not isinstance(parsed, dict):
        return None
    insight = parsed.get("insight")
    suggestion = parsed.get("suggestion")
    if not isinstance(insight, str) or not isinstance(suggestion, str):
        return None
    insight = " ".join(insight.split())
    suggestion = " ".join(suggestion.split())
    if not (40 <= len(insight) <= 1200 and 40 <= len(suggestion) <= 1200):
        return None
    return {"insight": insight, "suggestion": suggestion}
