"""LLM response parser and guardrails (L-04 … L-09, L-12)."""

from __future__ import annotations

import json

import pytest

from src.llm.response_parser import ParseError, parse_recommendations
from tests.conftest import make_candidate


def _raw(**payload) -> str:
    return json.dumps(payload)


def test_parse_happy_path(sample_candidates):
    raw = _raw(
        summary="Great South Indian picks nearby.",
        recommendations=[
            {"name": "Dosa House", "explanation": "Quick bites with strong dosa reviews."},
            {"name": "Spice Garden", "explanation": "High rating and family-friendly dining."},
        ],
    )
    result = parse_recommendations(raw, sample_candidates, top_k=5)
    assert result.used_fallback is False
    assert result.summary.startswith("Great South Indian")
    assert [item.name for item in result.recommendations] == ["Dosa House", "Spice Garden"]
    assert [item.rank for item in result.recommendations] == [1, 2]
    dosa = result.recommendations[0]
    assert dosa.cuisine == "South Indian"
    assert dosa.rating == 4.3
    assert dosa.estimated_cost == 250
    assert dosa.source_fields["rest_type"] == "Quick Bites"


def test_markdown_fenced_json_is_accepted(sample_candidates):
    inner = _raw(
        recommendations=[
            {"name": "Spice Garden", "explanation": "Top rated match."},
        ]
    )
    raw = f"```json\n{inner}\n```"
    result = parse_recommendations(raw, sample_candidates, top_k=1)
    assert result.recommendations[0].name == "Spice Garden"


def test_hallucinated_names_are_dropped(sample_candidates):
    raw = _raw(
        recommendations=[
            {"name": "Invented Famous Place", "explanation": "Not real."},
            {"name": "Spice Garden", "explanation": "Real candidate."},
        ]
    )
    result = parse_recommendations(raw, sample_candidates, top_k=5)
    assert [item.name for item in result.recommendations] == ["Spice Garden"]


def test_duplicates_are_deduped_and_top_k_enforced(sample_candidates):
    raw = _raw(
        recommendations=[
            {"name": "Spice Garden", "explanation": "First."},
            {"name": "Spice Garden", "explanation": "Dup."},
            {"name": "Dosa House", "explanation": "Second."},
            {"name": "Cafe Corner", "explanation": "Third."},
        ]
    )
    result = parse_recommendations(raw, sample_candidates, top_k=2)
    assert [item.name for item in result.recommendations] == ["Spice Garden", "Dosa House"]
    assert [item.rank for item in result.recommendations] == [1, 2]


def test_display_fields_come_from_candidate_not_llm(sample_candidates):
    raw = _raw(
        recommendations=[
            {
                "name": "Spice Garden",
                "cuisine": "Martian",
                "rating": 9.9,
                "estimated_cost": 1,
                "explanation": "Ignore invented facts.",
            }
        ]
    )
    result = parse_recommendations(raw, sample_candidates, top_k=1)
    item = result.recommendations[0]
    assert item.cuisine == "South Indian"
    assert item.rating == 4.5
    assert item.estimated_cost == 350


def test_all_invalid_rows_raise(sample_candidates):
    raw = _raw(
        recommendations=[
            {"name": "Nobody", "explanation": "Missing."},
            {"name": "Spice Garden", "explanation": "   "},
            {"rank": 1},
        ]
    )
    with pytest.raises(ParseError, match="No recommendations matched"):
        parse_recommendations(raw, sample_candidates, top_k=3)


def test_invalid_json_raises(sample_candidates):
    with pytest.raises(ParseError, match="valid JSON"):
        parse_recommendations("not-json", sample_candidates, top_k=1)


def test_wrong_schema_raises(sample_candidates):
    with pytest.raises(ParseError, match="recommendations array"):
        parse_recommendations('{"summary": "hi"}', sample_candidates, top_k=1)


def test_empty_candidate_set_raises():
    with pytest.raises(ParseError, match="No candidates"):
        parse_recommendations(
            _raw(recommendations=[{"name": "X", "explanation": "Y"}]),
            [],
            top_k=1,
        )


def test_explanation_is_truncated():
    candidate = make_candidate("Long Talk")
    long_text = "word " * 200
    raw = _raw(recommendations=[{"name": "Long Talk", "explanation": long_text}])
    result = parse_recommendations(raw, [candidate], top_k=1)
    assert len(result.recommendations[0].explanation) <= 600
