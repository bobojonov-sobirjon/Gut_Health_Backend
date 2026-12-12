"""OpenAI wording stays optional and cannot replace the counted report."""

from app.services.report_narrative import _accept, apply_narrative


def test_missing_key_keeps_the_rule_text(monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.report_narrative._KEY_FILE", tmp_path / "missing.key")
    composed = {
        "input_snapshot": {
            "analysis": {
                "insight": "Counted insight.",
                "suggestion": "Counted suggestion.",
            }
        }
    }
    assert apply_narrative(composed)["input_snapshot"]["analysis"]["insight"] == "Counted insight."


def test_short_model_text_is_rejected():
    assert _accept({"insight": "Too short.", "suggestion": "Also too short to use."}) is None


def test_model_text_is_kept_when_it_is_long_enough():
    insight = "Your diary shows Fast food on three of four next days with no bowel movement."
    suggestion = "Keep logging Fast food and bowel status on the blank days for the next 30 days."
    assert _accept({"insight": insight, "suggestion": suggestion}) == {
        "insight": insight,
        "suggestion": suggestion,
    }
