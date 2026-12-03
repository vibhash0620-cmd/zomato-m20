"""Prompt builder coverage (P-02 … P-06)."""

from __future__ import annotations

import json

import pytest

from src.llm.prompt_builder import (
    SYSTEM_PROMPT,
    build_messages,
    build_user_prompt,
    effective_top_k,
)
from src.models.preferences import UserPreferences
from tests.conftest import make_candidate


def test_system_prompt_forbids_invented_restaurants():
    lowered = SYSTEM_PROMPT.casefold()
    assert "only from the candidate" in lowered or "rank only from the candidate" in lowered
    assert "never invent" in lowered
    assert "json" in lowered


def test_user_prompt_is_valid_json_with_escaped_quotes(sample_preferences, sample_candidates):
    weird = make_candidate('Joe\'s "Dosa" Spot', dish_liked="Dosa\nwith chutney")
    candidates = (*sample_candidates, weird)
    text = build_user_prompt(sample_preferences, candidates, top_k=3)
    payload = json.loads(text)
    assert payload["top_k"] == 3
    assert payload["preferences"]["location"] == "Banashankari"
    assert payload["preferences"]["additional_preferences"] == (
        "family friendly, quick service"
    )
    names = [row["name"] for row in payload["candidates"]]
    assert 'Joe\'s "Dosa" Spot' in names
    assert "reviews_list" not in payload["candidates"][0]
    assert "menu_item" not in payload["candidates"][0]


def test_top_k_capped_to_candidate_count(sample_preferences, sample_candidates):
    text = build_user_prompt(sample_preferences, sample_candidates, top_k=50)
    payload = json.loads(text)
    assert payload["top_k"] == len(sample_candidates)
    assert effective_top_k(50, 3) == 3


def test_empty_soft_preferences_omitted():
    prefs = UserPreferences(location="BTM", budget="medium")
    candidate = make_candidate("Only Place")
    payload = json.loads(build_user_prompt(prefs, [candidate], top_k=1))
    assert "additional_preferences" not in payload["preferences"]
    assert payload["preferences"]["budget"] == "medium"


def test_zero_candidates_rejected(sample_preferences):
    with pytest.raises(ValueError, match="zero candidates"):
        build_user_prompt(sample_preferences, [], top_k=3)


def test_build_messages_has_system_and_user(sample_preferences, sample_candidates):
    messages = build_messages(sample_preferences, sample_candidates, top_k=2)
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == SYSTEM_PROMPT
    assert json.loads(messages[1]["content"])["top_k"] == 2
