"""Streamlit UI: BiteMind preference form → recommend() → ranked results.

Visual language mirrors stitch_bitemind_restaurant_recommendation_ui_1
(Nocturne Gourmand / BiteMind dark theme).
"""

from __future__ import annotations

import logging

import streamlit as st

from src.config import get_settings
from src.ingestion.load_dataset import load_restaurants
from src.ingestion.preprocess import IngestionError
from src.models.preferences import DEFAULT_MIN_RATING, PreferenceValidationError
from src.models.recommendations import Recommendation, RecommendationResult
from src.services.recommend import recommend
from src.ui.catalog import (
    cuisine_options,
    location_options,
)
from src.ui.formatting import (
    BUDGET_LABELS,
    BUDGET_OPTIONS,
    build_preference_payload,
    clamp_explanation,
    cuisine_chips,
    cuisine_label,
    empty_state_tips,
    escape_text,
    format_cost,
    format_cuisine,
    format_rating,
    location_label,
    result_location_line,
)

logger = logging.getLogger(__name__)

PAGE_TITLE = "BiteMind"
PAGE_TAGLINE = "Find your next meal with AI"
FORM_TITLE = "Taste Directives"
FORM_SUBTITLE = "Configure your culinary craving parameters"
CTA_LABEL = "Get recommendations ✨"
PRESET_PROMPTS = (
    ("Weekend Date Night", "intimate dinner, craft cocktails, great desserts, quiet ambience"),
    ("Quick Solo Ramen", "quick service, casual, ramen or noodles, solo dining"),
    ("Client Dinner", "upscale, quiet enough for conversation, impressive for clients"),
    ("Late-Night Bites", "open late, casual late-night food, lively but not chaotic"),
)


@st.cache_data(show_spinner=False)
def _cached_catalog() -> tuple[tuple[str, ...], tuple[str, ...]]:
    frame = load_restaurants()
    return location_options(frame), cuisine_options(frame)


def _inject_styles() -> None:
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {
  --bg: #101319;
  --bg-soft: #0f172a;
  --surface: #191c22;
  --surface-high: #272a30;
  --surface-highest: #32353b;
  --surface-lowest: #0c0e12;
  --ink: #f8fafc;
  --muted: #94a3b8;
  --outline: #64748b;
  --border: #334155;
  --primary: #f97316;
  --primary-hover: #ff8419;
  --secondary: #ffb783;
  --on-primary: #552100;
  --success: #10b981;
  --error: #ef4444;
  --warn: #f0c14b;
  --info: #6db6ff;
  --glow: rgba(249, 115, 22, 0.35);
}

html, body, [class*="css"] {
  font-family: "Plus Jakarta Sans", sans-serif;
  color: var(--ink);
}

.stApp {
  background:
    radial-gradient(480px 320px at 20% -5%, rgba(249,115,22,0.08), transparent 55%),
    radial-gradient(380px 380px at 95% 35%, rgba(217,119,34,0.06), transparent 60%),
    linear-gradient(180deg, var(--bg) 0%, var(--bg-soft) 55%, #0b0e14 100%);
  color: var(--ink);
}

.block-container {
  padding-top: 1.4rem;
  padding-bottom: 3rem;
  max-width: 1280px;
}

[data-testid="stHeader"] {
  background: rgba(16, 19, 25, 0.85);
  backdrop-filter: blur(14px);
}

.hero {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 0.75rem 1.25rem;
  margin-bottom: 1.25rem;
  padding-bottom: 1rem;
  border-bottom: 1px solid rgba(51, 65, 85, 0.55);
}

.brand-mark {
  font-family: "Playfair Display", serif;
  font-size: clamp(2rem, 4vw, 2.6rem);
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--primary);
  line-height: 1;
  margin: 0 0 0.35rem 0;
}

.brand-tag {
  margin: 0;
  color: var(--muted);
  font-size: 0.78rem;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.live-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.4rem 0.75rem;
  border-radius: 999px;
  background: rgba(16, 19, 25, 0.9);
  border: 1px solid rgba(51, 65, 85, 0.8);
  color: var(--success);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.live-dot {
  width: 0.45rem;
  height: 0.45rem;
  border-radius: 999px;
  background: var(--success);
  box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.18);
}

.section-label {
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--outline);
  margin: 0 0 0.65rem 0;
}

.form-intro {
  margin: 0 0 0.85rem 0;
}

.form-intro h2 {
  font-family: "Playfair Display", serif;
  font-size: 1.35rem;
  font-weight: 600;
  margin: 0 0 0.2rem 0;
  color: var(--ink);
}

.form-intro p {
  margin: 0;
  color: var(--muted);
  font-size: 0.9rem;
}

.summary-band {
  position: relative;
  overflow: hidden;
  background: linear-gradient(135deg, rgba(39,42,48,0.95), rgba(25,28,34,0.98));
  border: 1px solid rgba(51, 65, 85, 0.75);
  border-radius: 12px;
  padding: 1rem 1.05rem 1rem 1.15rem;
  margin: 0 0 1rem 0;
  box-shadow: 0 10px 28px rgba(0,0,0,0.28);
}

.summary-band::before {
  content: "";
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 4px;
  background: var(--primary);
}

.summary-kicker {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  color: var(--primary);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  margin-bottom: 0.45rem;
}

.summary-band p {
  margin: 0;
  color: #e2e8f0;
  line-height: 1.55;
  font-size: 0.95rem;
}

.banner {
  border: 1px solid rgba(240,193,75,0.28);
  border-left: 3px solid var(--warn);
  background: rgba(240,193,75,0.08);
  color: #ffe7a3;
  border-radius: 10px;
  padding: 0.85rem 1rem;
  margin: 0 0 0.85rem 0;
}

.banner.ok {
  border-color: rgba(16,185,129,0.28);
  border-left-color: var(--success);
  background: rgba(16,185,129,0.08);
  color: #b8ffe4;
}

.banner.info {
  border-color: rgba(109,182,255,0.28);
  border-left-color: var(--info);
  background: rgba(109,182,255,0.08);
  color: #cfe6ff;
}

.banner.error {
  border-color: rgba(239,68,68,0.35);
  border-left-color: var(--error);
  background: rgba(239,68,68,0.1);
  color: #fecaca;
}

.result-block {
  position: relative;
  overflow: hidden;
  background: var(--surface);
  border: 1px solid rgba(51, 65, 85, 0.75);
  border-radius: 12px;
  padding: 1.05rem 1.1rem 1.1rem;
  margin: 0 0 0.85rem 0;
  box-shadow: 0 12px 32px rgba(0,0,0,0.28);
  transition: border-color 160ms ease, transform 160ms ease;
}

.result-block:hover {
  border-color: rgba(249,115,22,0.45);
  transform: translateY(-1px);
}

.result-rank {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--primary);
  background: rgba(249,115,22,0.12);
  border: 1px solid rgba(249,115,22,0.22);
  border-radius: 999px;
  padding: 0.28rem 0.7rem;
  margin-bottom: 0.55rem;
}

.result-name {
  font-family: "Playfair Display", serif;
  font-size: 1.35rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.2;
  margin: 0 0 0.3rem 0;
  color: var(--ink);
}

.result-meta {
  color: var(--muted);
  font-size: 0.88rem;
  margin: 0 0 0.7rem 0;
}

.result-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin: 0 0 0.85rem 0;
}

.fact-chip, .cuisine-chip {
  background: var(--surface-high);
  border: 1px solid rgba(51, 65, 85, 0.85);
  border-radius: 999px;
  padding: 0.3rem 0.7rem;
  font-size: 0.8rem;
  color: var(--ink);
}

.fact-chip strong {
  color: var(--muted);
  font-weight: 600;
  margin-right: 0.3rem;
}

.cuisine-chip {
  color: var(--secondary);
  background: rgba(255,183,131,0.08);
  border-color: rgba(255,183,131,0.2);
}

.explain-box {
  position: relative;
  background: rgba(12, 14, 18, 0.72);
  border: 1px solid rgba(51, 65, 85, 0.65);
  border-radius: 10px;
  padding: 0.8rem 0.85rem 0.85rem 0.95rem;
}

.explain-box::before {
  content: "";
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  background: var(--primary);
  border-radius: 10px 0 0 10px;
}

.explain-kicker {
  color: var(--primary);
  font-size: 0.66rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  margin: 0 0 0.35rem 0;
}

.result-explain {
  color: #d7dee8;
  line-height: 1.6;
  margin: 0;
  font-size: 0.92rem;
}

.empty-panel, .idle-panel {
  background: var(--surface);
  border: 1px solid rgba(51, 65, 85, 0.75);
  border-radius: 12px;
  padding: 1.35rem 1.2rem;
}

.empty-panel h3, .idle-panel h3 {
  font-family: "Playfair Display", serif;
  margin: 0 0 0.4rem 0;
  font-size: 1.25rem;
}

.empty-panel p, .idle-panel p {
  margin: 0 0 0.75rem 0;
  color: var(--muted);
  line-height: 1.5;
}

.empty-panel ul {
  margin: 0;
  padding-left: 1.1rem;
  color: #e2e8f0;
}

.registry-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem;
  margin: 0.15rem 0 0.85rem 0;
}

.registry-head h3 {
  font-family: "Playfair Display", serif;
  font-size: 1.2rem;
  margin: 0;
  color: var(--ink);
}

.registry-head span {
  color: var(--muted);
  font-size: 0.82rem;
}

.footer-note {
  color: var(--muted);
  font-size: 0.82rem;
  margin-top: 0.45rem;
}

.site-footer {
  margin-top: 1.75rem;
  padding-top: 1.1rem;
  border-top: 1px solid rgba(51, 65, 85, 0.55);
  color: var(--muted);
  font-size: 0.8rem;
  line-height: 1.5;
}

.site-footer strong {
  color: var(--primary);
  font-family: "Playfair Display", serif;
  font-size: 1rem;
  font-weight: 600;
}

div[data-testid="stForm"] {
  background: linear-gradient(180deg, rgba(25,28,34,0.98), rgba(16,19,25,0.98));
  border: 1px solid rgba(51, 65, 85, 0.8);
  border-radius: 12px;
  padding: 1.1rem 1.05rem 0.55rem;
  box-shadow: 0 18px 42px rgba(0,0,0,0.32), inset 0 1px 0 rgba(255,255,255,0.03);
  margin-bottom: 0.75rem;
  position: relative;
  overflow: hidden;
}

div[data-testid="stForm"]::before {
  content: "";
  position: absolute;
  inset: 0 0 auto 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, var(--primary), transparent);
  opacity: 0.65;
}

label, .stSelectbox label, .stSlider label, .stTextInput label, .stTextArea label {
  color: var(--ink) !important;
  font-weight: 600 !important;
}

.stCaption, [data-testid="stCaptionContainer"] {
  color: var(--muted) !important;
}

.stButton > button[kind="primary"],
.stFormSubmitButton > button {
  background: linear-gradient(90deg, #f97316, #d97722, #ea580c) !important;
  border: 1px solid rgba(255,255,255,0.08) !important;
  color: #1c0a00 !important;
  font-weight: 700 !important;
  border-radius: 10px !important;
  min-height: 2.9rem;
  box-shadow: 0 8px 24px var(--glow);
}

.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button:hover {
  filter: brightness(1.05);
}

.stButton > button[kind="secondary"] {
  background: transparent !important;
  border: 1px solid rgba(51, 65, 85, 0.9) !important;
  color: var(--muted) !important;
  border-radius: 999px !important;
}

div[data-baseweb="select"] > div,
.stTextInput input, .stTextArea textarea {
  background-color: var(--surface-lowest) !important;
  color: var(--ink) !important;
  border-radius: 8px !important;
}

[data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"] {
  background-color: var(--primary) !important;
}
</style>
        """,
        unsafe_allow_html=True,
    )


def _render_header() -> None:
    st.markdown(
        f"""
<div class="hero">
  <div>
    <p class="brand-mark">{escape_text(PAGE_TITLE)}</p>
    <p class="brand-tag">{escape_text(PAGE_TAGLINE)}</p>
  </div>
  <div class="live-pill"><span class="live-dot"></span>BiteMind Neural Active</div>
</div>
        """,
        unsafe_allow_html=True,
    )


def _render_footer() -> None:
    st.markdown(
        """
<div class="site-footer">
  <strong>BiteMind</strong> · AI Concierge<br/>
  Synthesizing computational intelligence with culinary terroir to calibrate your personal gastronomy radar.
</div>
        """,
        unsafe_allow_html=True,
    )


def _render_recommendation(item: Recommendation) -> None:
    location = result_location_line(item)
    explanation, truncated = clamp_explanation(item.explanation)
    chips = cuisine_chips(item.cuisine)
    chip_html = "".join(
        f'<span class="cuisine-chip">{escape_text(chip)}</span>' for chip in chips
    )
    if not chip_html:
        chip_html = (
            f'<span class="cuisine-chip">{escape_text(format_cuisine(item.cuisine))}</span>'
        )
    facts = [
        chip_html,
        (
            '<span class="fact-chip"><strong>★</strong>'
            f"{escape_text(format_rating(item.rating))}</span>"
        ),
        (
            '<span class="fact-chip"><strong>Cost</strong>'
            f"{escape_text(format_cost(item.estimated_cost))}</span>"
        ),
    ]
    rank_label = f"#{int(item.rank)} Top Match" if int(item.rank) == 1 else f"#{int(item.rank)} Match"
    meta = escape_text(location) if location else ""
    st.markdown(
        f"""
<div class="result-block">
  <div class="result-rank">{escape_text(rank_label)}</div>
  <h3 class="result-name">{escape_text(item.name)}</h3>
  {'<p class="result-meta">' + meta + "</p>" if meta else ""}
  <div class="result-facts">{"".join(facts)}</div>
  <div class="explain-box">
    <p class="explain-kicker">Why BiteMind Recommends This</p>
    <p class="result-explain">{escape_text(explanation)}</p>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )
    if truncated:
        with st.expander("Full explanation"):
            st.write(item.explanation)


def _render_empty(result: RecommendationResult) -> None:
    message = result.message or "No restaurants matched these specific directives."
    tips = empty_state_tips(result)
    tip_html = "".join(f"<li>{escape_text(tip)}</li>" for tip in tips)
    st.markdown(
        f"""
<div class="empty-panel">
  <p class="section-label">0 Direct Matches</p>
  <h3>No restaurants matched these specific directives</h3>
  <p>{escape_text(message)}</p>
  <p class="section-label">Synthesized Relaxations</p>
  <ul>{tip_html}</ul>
</div>
        """,
        unsafe_allow_html=True,
    )


def _render_idle() -> None:
    st.markdown(
        """
<div class="idle-panel">
  <p class="section-label">State 01 · Idle Mode</p>
  <h3>Awaiting palate vector</h3>
  <p>Set location, budget, cuisine, and a sensory prompt on the left, then get AI-ranked restaurants with explanations.</p>
</div>
        """,
        unsafe_allow_html=True,
    )


def _render_results(result: RecommendationResult) -> None:
    if result.used_fallback:
        reason = result.fallback_reason or "llm_unavailable"
        st.markdown(
            f'<div class="banner">Neural Engine Alert — AI ranking was unavailable '
            f"({escape_text(reason)}). Showing rating-and-votes picks instead "
            f"(Fallback Mode: Pure Critic Rating).</div>",
            unsafe_allow_html=True,
        )

    if result.relaxations:
        details = "; ".join(
            item.get("detail") or item.get("code", "") for item in result.relaxations
        )
        st.markdown(
            f'<div class="banner info">Some filters were relaxed: '
            f"{escape_text(details)}</div>",
            unsafe_allow_html=True,
        )
    elif result.message and result.recommendations:
        st.markdown(
            f'<div class="banner ok">{escape_text(result.message)}</div>',
            unsafe_allow_html=True,
        )

    if result.summary and result.recommendations:
        st.markdown(
            f"""
<div class="summary-band">
  <div class="summary-kicker">BiteMind Synthesis</div>
  <p>{escape_text(result.summary)}</p>
</div>
            """,
            unsafe_allow_html=True,
        )

    if not result.recommendations:
        _render_empty(result)
        return

    shown = len(result.recommendations)
    matched = result.matched_count if result.matched_count is not None else shown
    st.markdown(
        f"""
<div class="registry-head">
  <h3>Curation Registry</h3>
  <span>Showing {shown} of {matched} verified restaurants · AI Ranked</span>
</div>
        """,
        unsafe_allow_html=True,
    )
    for item in result.recommendations:
        _render_recommendation(item)

    timings = result.timings_ms or {}
    if timings.get("total_ms") is not None:
        st.markdown(
            f'<p class="footer-note">Matched {result.matched_count} · '
            f"sent {result.candidates_sent} to ranker · "
            f"{timings.get('total_ms')} ms total</p>",
            unsafe_allow_html=True,
        )


def _apply_preset(prompt: str) -> None:
    st.session_state["additional_prefs"] = prompt


def _preference_form(
    locations: tuple[str, ...],
    cuisines: tuple[str, ...],
) -> tuple[dict, bool]:
    settings = get_settings()
    if "additional_prefs" not in st.session_state:
        st.session_state["additional_prefs"] = ""

    st.markdown(
        f"""
<div class="form-intro">
  <h2>{escape_text(FORM_TITLE)}</h2>
  <p>{escape_text(FORM_SUBTITLE)}</p>
</div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("preferences_form", clear_on_submit=False):
        location = st.selectbox(
            "Location Radar",
            options=list(locations),
            index=0,
            format_func=location_label,
            help="Choose a Bangalore locality, or Bangalore/Bengaluru for city-wide.",
        )
        cuisine = st.selectbox(
            "Cuisine Profile",
            options=list(cuisines),
            index=0,
            format_func=cuisine_label,
            help="Leave as Any cuisine to skip this filter.",
        )
        budget = st.selectbox(
            "Target Spend",
            options=list(BUDGET_OPTIONS),
            index=1,
            format_func=lambda key: BUDGET_LABELS[key],
        )
        min_rating = st.slider(
            "Minimum Critic Score",
            min_value=0.0,
            max_value=5.0,
            value=float(DEFAULT_MIN_RATING),
            step=0.1,
            help="Hard filter — never relaxed by the engine.",
        )
        additional = st.text_area(
            "Sensory Prompt & Atmosphere",
            key="additional_prefs",
            placeholder="e.g. warm intimate dinner, craft cocktails, low ambient noise",
            help="Soft preferences used for AI ranking only.",
            max_chars=500,
            height=92,
        )
        submitted = st.form_submit_button(
            CTA_LABEL,
            type="primary",
            use_container_width=True,
        )

    st.markdown('<p class="section-label">Preset Archetypes</p>', unsafe_allow_html=True)
    preset_cols = st.columns(2)
    for index, (label, prompt) in enumerate(PRESET_PROMPTS):
        with preset_cols[index % 2]:
            if st.button(label, key=f"preset_{index}", use_container_width=True):
                _apply_preset(prompt)
                st.rerun()

    payload = build_preference_payload(
        location=location or "",
        budget=budget or "",
        cuisine=cuisine or "",
        min_rating=min_rating,
        additional_preferences=additional,
    )
    payload["_top_n"] = settings.top_n
    payload["_top_k"] = settings.top_k
    return payload, submitted


def run() -> None:
    st.set_page_config(
        page_title=f"{PAGE_TITLE} · {PAGE_TAGLINE}",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _inject_styles()
    _render_header()

    if "result" not in st.session_state:
        st.session_state.result = None
    if "error" not in st.session_state:
        st.session_state.error = None
    if "request_id" not in st.session_state:
        st.session_state.request_id = 0

    try:
        locations, cuisines = _cached_catalog()
    except IngestionError as exc:
        st.markdown(
            f'<div class="banner error">Could not load restaurant locations: '
            f"{escape_text(exc)}</div>",
            unsafe_allow_html=True,
        )
        _render_footer()
        return
    except Exception:  # noqa: BLE001
        logger.exception("Failed loading catalog options")
        st.markdown(
            '<div class="banner error">Could not load location and cuisine lists '
            "from the dataset cache.</div>",
            unsafe_allow_html=True,
        )
        _render_footer()
        return

    left, right = st.columns([5, 7], gap="large")

    with left:
        payload, submitted = _preference_form(locations, cuisines)
        top_n = payload.pop("_top_n")
        top_k = payload.pop("_top_k")

    if submitted:
        st.session_state.request_id += 1
        request_id = st.session_state.request_id
        st.session_state.error = None
        with right:
            with st.spinner(
                "Synthesizing your culinary profile… Filtering candidates and ranking with AI…"
            ):
                try:
                    result = recommend(payload, top_n=top_n, top_k=top_k)
                except PreferenceValidationError as exc:
                    st.session_state.result = None
                    st.session_state.error = str(exc)
                except IngestionError as exc:
                    st.session_state.result = None
                    st.session_state.error = (
                        "Could not load the restaurant dataset. "
                        f"{exc}"
                    )
                except Exception:  # noqa: BLE001 — keep UI free of stack traces
                    logger.exception("UI recommend failed")
                    st.session_state.result = None
                    st.session_state.error = (
                        "Recommendation engine temporarily unavailable. "
                        "Check your Groq API key and try again."
                    )
                else:
                    if request_id == st.session_state.request_id:
                        st.session_state.result = result
                        st.session_state.error = None

    with right:
        if st.session_state.error:
            st.markdown(
                f'<div class="banner error"><strong>Neural Engine Alert</strong><br/>'
                f"{escape_text(st.session_state.error)}</div>",
                unsafe_allow_html=True,
            )
        elif st.session_state.result is not None:
            _render_results(st.session_state.result)
        else:
            _render_idle()

    _render_footer()


if __name__ == "__main__":
    run()
