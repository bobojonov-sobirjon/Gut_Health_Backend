"""Food and factor patterns for a saved 30-day report."""

from datetime import date, time
from uuid import uuid4

from app.models.diary import BowelMovement, DiaryEntry, FoodDrinkKind, FoodDrinkLog
from app.services.report_analysis import build_report


def _bm(when: time, bristol: int, **flags) -> BowelMovement:
    return BowelMovement(
        id=uuid4(),
        diary_entry_id=uuid4(),
        occurred_at=when,
        bristol_type=bristol,
        pain_level=flags.get("pain", 0),
        blood_present=flags.get("blood", False),
        straining=flags.get("straining"),
        urgency=flags.get("urgency"),
        mucus=flags.get("mucus"),
    )


def _food(name: str, when: time | None) -> FoodDrinkLog:
    return FoodDrinkLog(
        id=uuid4(),
        diary_entry_id=uuid4(),
        kind=FoodDrinkKind.FOOD,
        name=name,
        consumed_at=when,
    )


def _day(when: date, *, foods=(), bms=(), no_bm=False, factors=None, other=None) -> DiaryEntry:
    entry = DiaryEntry(
        id=uuid4(),
        user_id=uuid4(),
        entry_date=when,
        no_bowel_movement=no_bm,
        factors=list(factors or []),
        other_factors=other,
    )
    entry.food_drinks = list(foods)
    entry.bowel_movements = list(bms)
    return entry


def test_fast_food_next_day_no_bm_is_a_pattern():
    entries = [
        _day(date(2026, 10, 22), foods=[_food("Fast food", time(18, 30))]),
        _day(date(2026, 10, 23), no_bm=True),
        _day(date(2026, 10, 26), foods=[_food("Fast food", time(18, 30))]),
        _day(date(2026, 10, 27), no_bm=True),
        _day(date(2026, 10, 30), foods=[_food("Fast food", time(18, 30))]),
        _day(date(2026, 10, 31), no_bm=True),
        _day(date(2026, 11, 3), foods=[_food("Fast food", time(18, 30))]),
        _day(date(2026, 11, 4), bms=[_bm(time(8, 30), 4)]),
    ]
    report = build_report(date(2026, 10, 21), 1, entries)
    analysis = report["input_snapshot"]["analysis"]
    food = [item for item in analysis["patterns"] if item["name"] == "Fast food"]
    assert len(food) == 1
    assert food[0]["matches"] == 3
    assert food[0]["eligible"] == 4
    assert food[0]["timing"] == "next_day"
    assert food[0]["headline"] == "3 of 4 next days had No BM"
    assert sum(1 for case in food[0]["cases"] if not case["matched"]) == 1
    assert "Fast food" in report["food_patterns"]
    assert "No clear pattern found" not in report["food_patterns"]


def test_same_day_fast_food_and_no_bm_is_a_pattern():
    days = (
        date(2026, 10, 22),
        date(2026, 10, 26),
        date(2026, 10, 30),
        date(2026, 11, 3),
    )
    entries = [
        _day(day, foods=[_food("Fast food", None)], no_bm=True)
        for day in days
    ]
    analysis = build_report(date(2026, 10, 21), 1, entries)["input_snapshot"]["analysis"]
    food = next(item for item in analysis["patterns"] if item["name"] == "Fast food")
    assert food["timing"] == "same_day"
    assert food["outcome"] == "no_bm"
    assert food["matches"] == 4
    assert food["eligible"] == 4
    assert food["headline"] == "4 of 4 same days had No BM"
    assert "same day" in food["summary"]


def test_stress_and_same_day_no_bm_is_a_pattern():
    entries = [
        _day(date(2026, 10, 22), factors=["stress"], no_bm=True),
        _day(date(2026, 10, 26), factors=["stress"], no_bm=True),
        _day(date(2026, 10, 30), factors=["stress"], no_bm=True),
    ]
    analysis = build_report(date(2026, 10, 21), 1, entries)["input_snapshot"]["analysis"]
    stress = next(item for item in analysis["patterns"] if item["name"] == "Stress")
    assert stress["outcome"] == "no_bm"
    assert stress["matches"] == 3
    assert "no bowel movement" in stress["headline"]


def test_two_dates_do_not_make_a_pattern():
    entries = [
        _day(date(2026, 10, 22), foods=[_food("Fast food", time(18, 30))]),
        _day(date(2026, 10, 23), no_bm=True),
        _day(date(2026, 10, 26), foods=[_food("Fast food", time(18, 30))]),
        _day(date(2026, 10, 27), no_bm=True),
    ]
    built = build_report(date(2026, 10, 21), 1, entries)
    assert built["input_snapshot"]["analysis"]["patterns"] == []
    assert "No clear pattern found" in built["food_patterns"]


def test_same_day_food_before_bowel_movement_counts():
    entries = [
        _day(day, foods=[_food("Dairy", time(7, 45))], bms=[_bm(time(10, 15), 2)])
        for day in (date(2026, 10, 26), date(2026, 11, 1), date(2026, 11, 11))
    ]
    analysis = build_report(date(2026, 10, 21), 1, entries)["input_snapshot"]["analysis"]
    dairy = next(item for item in analysis["patterns"] if item["name"] == "Dairy")
    assert dairy["timing"] == "same_day"
    assert dairy["matches"] == 3
    assert dairy["eligible"] == 3
    assert dairy["cases"][0]["bristol"] == 2


def test_food_logged_twice_on_one_day_is_one_case():
    entries = []
    for day, nxt in (
        (date(2026, 10, 22), date(2026, 10, 23)),
        (date(2026, 10, 26), date(2026, 10, 27)),
        (date(2026, 10, 30), date(2026, 10, 31)),
    ):
        entries.append(
            _day(day, foods=[_food("Coffee", time(8, 0)), _food("Coffee", time(15, 0))])
        )
        entries.append(_day(nxt, bms=[_bm(time(8, 30), 6)]))
    analysis = build_report(date(2026, 10, 21), 1, entries)["input_snapshot"]["analysis"]
    coffee = [item for item in analysis["patterns"] if item["name"] == "Coffee"]
    assert len(coffee) == 1
    assert coffee[0]["eligible"] == 3
    assert coffee[0]["matches"] == 3


def test_stress_and_pain_on_three_days_is_a_lifestyle_pattern():
    entries = [
        _day(date(2026, 10, 24), factors=["stress"], bms=[_bm(time(9, 0), 4, pain=2)]),
        _day(date(2026, 11, 5), factors=["stress"], bms=[_bm(time(9, 0), 4, pain=1)]),
        _day(
            date(2026, 11, 9),
            factors=["stress"],
            other="Bloating",
            bms=[_bm(time(9, 0), 4, pain=3, blood=True)],
        ),
    ]
    analysis = build_report(date(2026, 10, 21), 1, entries)["input_snapshot"]["analysis"]
    stress = next(item for item in analysis["patterns"] if item["name"] == "Stress")
    assert stress["kind"] == "factor"
    assert stress["matches"] == 3
    review = {item["date"]: item["label"] for item in analysis["review_days"]}
    assert "Blood" in review["2026-11-09"]
    assert any(item["label"] == "Pain" for item in analysis["symptoms"])


def test_unanswered_urgency_is_not_a_symptom_day():
    entries = [_day(date(2026, 10, 22), bms=[_bm(time(8, 0), 4, urgency=None)])]
    analysis = build_report(date(2026, 10, 21), 1, entries)["input_snapshot"]["analysis"]
    assert all(item["id"] != "urgency" for item in analysis["symptoms"])
    assert analysis["day_strip"][1] == "bm"
    assert analysis["days_not_logged"] == 29
