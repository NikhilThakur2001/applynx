import pytest

from app.screener import ScreenResult, assign_tier, parse_screener_response


def test_assign_tier_strong():
    assert assign_tier(90, 85, 70) == "strong"


def test_assign_tier_strong_boundary():
    assert assign_tier(85, 85, 70) == "strong"


def test_assign_tier_maybe():
    assert assign_tier(75, 85, 70) == "maybe"


def test_assign_tier_maybe_boundary():
    assert assign_tier(70, 85, 70) == "maybe"


def test_assign_tier_skip():
    assert assign_tier(69, 85, 70) == "skip"


def test_assign_tier_zero():
    assert assign_tier(0, 85, 70) == "skip"


def test_parse_valid_json():
    raw = '{"score": 87, "tier": "strong", "reasoning": "Great fit.", "cover_note": "I bring 3 years..."}'
    result = parse_screener_response(raw)
    assert result.score == 87
    assert result.tier == "strong"
    assert result.reasoning == "Great fit."
    assert "3 years" in result.cover_note


def test_parse_json_with_preamble():
    raw = 'Sure! Here is my evaluation:\n{"score": 72, "tier": "maybe", "reasoning": "Decent fit.", "cover_note": "I am keen..."}'
    result = parse_screener_response(raw)
    assert result.score == 72
    assert result.tier == "maybe"


def test_parse_no_json_raises():
    with pytest.raises(ValueError, match="No JSON found"):
        parse_screener_response("I cannot evaluate this role.")
