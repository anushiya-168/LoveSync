"""Reusable Streamlit dashboard sections for LoveSync."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple

import streamlit as st

from core.calculator import LoveCalculator
from core.insights import RelationshipInsights, RelationshipInsightsResult
from core.personality import PersonalityCompatibilityResult, PersonalityMatcher
from core.zodiac import ZodiacCompatibilityResult, ZodiacMatcher
from database.db_manager import DatabaseManager, DatabaseManagerError
from reports.pdf_generator import PDFGenerator


@dataclass(frozen=True)
class CompatibilityBundle:
    """All engine results needed to render one couple's report."""

    first_name: str
    second_name: str
    love: Dict[str, object]
    personality: PersonalityCompatibilityResult
    zodiac: ZodiacCompatibilityResult
    insights: RelationshipInsightsResult


def build_compatibility_report(
    first_name: str,
    second_name: str,
    first_birth_date: date,
    second_birth_date: date,
    first_answers: Mapping[str, str],
    second_answers: Mapping[str, str],
) -> CompatibilityBundle:
    """Run all four compatibility engines and return their combined report."""
    love_result = LoveCalculator.calculate(first_name, second_name)
    personality_result = PersonalityMatcher().calculate_compatibility(
        first_answers,
        second_answers,
        first_name,
        second_name,
    )
    zodiac_result = ZodiacMatcher.calculate_compatibility(
        first_birth_date,
        second_birth_date,
    )
    insights_result = RelationshipInsights().analyze(
        love_result,
        personality_result,
        zodiac_result,
        (first_name, second_name),
    )

    return CompatibilityBundle(
        first_name=first_name.strip(),
        second_name=second_name.strip(),
        love=love_result,
        personality=personality_result,
        zodiac=zodiac_result,
        insights=insights_result,
    )


def render_header() -> None:
    """Render the branded hero and three compatibility feature cards."""
    stylesheet = _load_stylesheet()
    st.html(
        f"""
        <style>{stylesheet}</style>
        <section class="lovesync-hero" aria-labelledby="lovesync-hero-title">
          <p class="lovesync-hero__brand">LoveSync · a thoughtful connection explorer</p>
          <h1 class="lovesync-hero__title" id="lovesync-hero-title">
            Discover Your Connection
          </h1>
          <p class="lovesync-hero__description">
            Explore the ways you connect through personality, shared
            preferences, and zodiac-inspired reflection.
          </p>
          <a class="lovesync-hero__cta" href="#analysis">Start Analysis</a>
          <div class="lovesync-feature-grid" role="list"
               aria-label="LoveSync compatibility perspectives">
            <article class="lovesync-feature" role="listitem">
              <p class="lovesync-feature__eyebrow">01 · Name</p>
              <h2 class="lovesync-feature__title">A playful first spark</h2>
              <p class="lovesync-feature__copy">
                A consistent, name-based compatibility score.
              </p>
            </article>
            <article class="lovesync-feature" role="listitem">
              <p class="lovesync-feature__eyebrow">02 · Personality</p>
              <h2 class="lovesync-feature__title">Understand your rhythms</h2>
              <p class="lovesync-feature__copy">
                Compare communication, values, and everyday preferences.
              </p>
            </article>
            <article class="lovesync-feature" role="listitem">
              <p class="lovesync-feature__eyebrow">03 · Zodiac</p>
              <h2 class="lovesync-feature__title">A little cosmic context</h2>
              <p class="lovesync-feature__copy">
                Explore signs, elements, and modalities for reflection.
              </p>
            </article>
          </div>
        </section>
        """
    )


@st.cache_data(show_spinner=False)
def _load_stylesheet() -> str:
    """Read the small, local stylesheet once per Streamlit cache lifetime."""
    stylesheet = Path(__file__).resolve().parents[1] / "assets" / "style.css"
    return stylesheet.read_text(encoding="utf-8")


def render_result_summary(bundle: CompatibilityBundle) -> None:
    """Render overall and per-engine scores."""
    insights = bundle.insights
    st.subheader("Your connection at a glance")
    engine_labels = {
        "love": "Name connection",
        "personality": "Personality",
        "zodiac": "Zodiac",
    }
    overview, components = st.columns([1, 2], gap="large")
    with overview:
        with st.container(border=True):
            st.metric(
                "Overall compatibility",
                (
                    f"{insights.overall_score}%"
                    if insights.overall_score is not None
                    else "Not available"
                ),
                border=False,
            )
            st.caption("A summary of the available perspectives.")
    with components:
        st.write(insights.summary)
        score_columns = st.columns(len(engine_labels), gap="small")
        for column, (engine_name, label) in zip(
            score_columns, engine_labels.items()
        ):
            score = insights.engine_scores.get(engine_name)
            with column:
                with st.container(border=True):
                    st.metric(
                        label,
                        f"{score}%" if score is not None else "Not available",
                        border=False,
                    )


def render_insight_sections(bundle: CompatibilityBundle) -> None:
    """Render strengths, differences, suggestions, and insight categories."""
    result = bundle.insights
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Shared strengths", icon=":material/favorite:")
            _render_bullets(
                result.strongest_areas, "No standout areas available."
            )
            st.subheader("Positive insights")
            _render_bullets(
                result.positive_insights, "Keep celebrating small wins."
            )
            st.subheader("Neutral reflections")
            _render_bullets(
                result.neutral_insights,
                "More results will add context to this reflection.",
            )
    with right:
        with st.container(border=True):
            st.subheader("Different preferences")
            _render_bullets(
                result.preference_differences,
                "No notable differences were reported by these assessments.",
            )
            st.subheader("Suggestions", icon=":material/lightbulb:")
            _render_bullets(
                result.suggestions, "Keep checking in with each other."
            )
            st.subheader("Areas to nurture")
            _render_bullets(
                result.improvement_insights,
                "Continue communicating openly.",
            )

    st.caption(result.disclaimer)


def _render_bullets(items: Tuple[str, ...], empty_message: str) -> None:
    """Render a sequence of text items safely with Streamlit."""
    if not items:
        st.write(empty_message)
        return
    for item in items:
        st.text(f"• {item}")


def render_zodiac_details(bundle: CompatibilityBundle) -> None:
    """Render zodiac scores, sign details, strengths, and challenges."""
    result = bundle.zodiac
    with st.container(border=True):
        st.subheader("Zodiac compatibility", icon=":material/auto_awesome:")
        sign_columns = st.columns(3)
        with sign_columns[0]:
            st.metric("First sign", result.sign1, border=False)
            st.caption(f"{result.element1} · {result.modality1}")
        with sign_columns[1]:
            st.metric("Zodiac score", f"{result.score}%", border=False)
        with sign_columns[2]:
            st.metric("Second sign", result.sign2, border=False)
            st.caption(f"{result.element2} · {result.modality2}")
        st.write(result.elemental_similarity)
        st.caption(result.explanation)
        strengths, challenges = st.columns(2, gap="large")
        with strengths:
            st.markdown("**Potential strengths**")
            _render_bullets(result.strengths, "No strengths available.")
        with challenges:
            st.markdown("**Potential challenges**")
            _render_bullets(result.challenges, "No challenges available.")
        st.caption(
            "Zodiac interpretations are for entertainment and reflection only."
        )


def render_pdf_download(bundle: CompatibilityBundle) -> None:
    """Render a no-rerun download action for the current compatibility report."""
    pdf_bytes = st.session_state.get("pdf_report_bytes")
    if not isinstance(pdf_bytes, bytes):
        try:
            pdf_bytes = PDFGenerator().generate_report(
                bundle.first_name,
                bundle.second_name,
                bundle,
            )
        except (TypeError, ValueError) as exc:
            st.error(
                f"Could not create the PDF report: {exc}",
                title="PDF report unavailable",
            )
            return
        st.session_state["pdf_report_bytes"] = pdf_bytes

    st.download_button(
        "Download PDF report",
        data=pdf_bytes,
        file_name="lovesync-compatibility-report.pdf",
        mime="application/pdf",
        help="Download a copy of this compatibility report.",
        icon=":material/download:",
        type="primary",
        width="stretch",
        on_click="ignore",
        key="download_compatibility_pdf",
    )


def render_match_history(
    database: DatabaseManager,
    page_size: int = 5,
) -> None:
    """Render searchable, paginated local score history with deletion."""
    if (
        isinstance(page_size, bool)
        or not isinstance(page_size, int)
        or page_size < 1
    ):
        raise ValueError("History page size must be a positive integer.")

    st.subheader("Match history")
    with st.form("history_search_form", enter_to_submit=False):
        search_column, search_action = st.columns([4, 1])
        with search_column:
            search_query = st.text_input(
                "Search saved matches",
                key="history_search_query",
                placeholder="Search by record ID, saved date, or score",
                help="Participant names are not stored in local match history.",
            )
        with search_action:
            search_submitted = st.form_submit_button(
                "Search",
                key="history_search_submit",
                width="stretch",
            )
    if search_submitted:
        st.session_state["history_page"] = 0
    clear_column, _ = st.columns([1, 4])
    with clear_column:
        st.button(
            "Clear search",
            key="clear_history_search",
            disabled=not search_query,
            on_click=_clear_history_search,
            width="stretch",
        )
    page_value = st.session_state.get("history_page", 0)
    page = (
        page_value
        if isinstance(page_value, int)
        and not isinstance(page_value, bool)
        and page_value >= 0
        else 0
    )
    st.session_state["history_page"] = page
    try:
        records = database.get_history()
    except DatabaseManagerError as exc:
        st.error(
            f"Could not load match history: {exc}",
            title="History unavailable",
        )
        return

    query = search_query.strip().casefold()
    filtered_records = [
        record
        for record in records
        if not query or _history_record_text(record).find(query) >= 0
    ]
    page_count = max(
        1, (len(filtered_records) + page_size - 1) // page_size
    )
    page = min(page, page_count - 1)
    st.session_state["history_page"] = page
    start = page * page_size
    visible_records = filtered_records[start : start + page_size]
    has_previous_page = page > 0
    has_next_page = page + 1 < page_count

    if not records:
        st.info(
            "Your saved compatibility scores will appear here.",
            icon=":material/history:",
        )
    elif not filtered_records:
        st.info("No saved matches fit that search.")
    else:
        st.caption(
            f"{len(filtered_records)} saved "
            f"{'match' if len(filtered_records) == 1 else 'matches'}"
        )
        for record in visible_records:
            with st.container(border=True):
                summary, action = st.columns(
                    [4, 1], vertical_alignment="center"
                )
                with summary:
                    st.metric(
                        "Overall compatibility",
                        f"{record['overall_score']}%",
                        border=False,
                    )
                    st.caption(
                        f"Saved {record['created_at']} · "
                        f"Record #{record['id']}"
                    )
                    component_columns = st.columns(3)
                    for column, (label, field) in zip(
                        component_columns,
                        (
                            ("Name", "love_score"),
                            ("Personality", "personality_score"),
                            ("Zodiac", "zodiac_score"),
                        ),
                    ):
                        with column:
                            st.caption(label)
                            st.write(_display_score(record[field]))
                with action:
                    if st.button(
                        "Delete",
                        key=f"delete_match_{record['id']}",
                        help="Delete this saved score",
                        icon=":material/delete:",
                        type="tertiary",
                        width="stretch",
                    ):
                        try:
                            deleted = database.delete_match(record["id"])
                        except DatabaseManagerError as exc:
                            st.error(
                                f"Could not delete match: {exc}",
                                title="Delete failed",
                            )
                        else:
                            if deleted:
                                st.rerun()
                            else:
                                st.warning(
                                    "This match was already removed.",
                                    title="Match not found",
                                )

    previous, page_label, next_page = st.columns([1, 2, 1])
    with previous:
        st.button(
            "Previous",
            disabled=not has_previous_page,
            key="history_previous",
            icon=":material/chevron_left:",
            on_click=_set_history_page,
            args=(page - 1,),
        )
    with page_label:
        st.caption(f"Page {page + 1} of {page_count}")
    with next_page:
        st.button(
            "Next",
            disabled=not has_next_page,
            key="history_next",
            icon=":material/chevron_right:",
            on_click=_set_history_page,
            args=(page + 1,),
        )


def _display_score(score: Optional[object]) -> str:
    """Format an optional score for history rows."""
    return f"{score}%" if score is not None else "—"


def _history_record_text(record: Mapping[str, object]) -> str:
    """Return searchable text from fields actually retained in history."""
    return " ".join(
        str(record[field])
        for field in (
            "id",
            "created_at",
            "overall_score",
            "love_score",
            "personality_score",
            "zodiac_score",
        )
        if record.get(field) is not None
    ).casefold()


def _clear_history_search() -> None:
    st.session_state["history_search_query"] = ""
    st.session_state["history_page"] = 0


def _set_history_page(page: int) -> None:
    st.session_state["history_page"] = max(0, page)