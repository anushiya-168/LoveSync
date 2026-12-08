"""Reusable Streamlit dashboard sections for LoveSync."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple

import streamlit as st

from core.calculator import LoveCalculator
from core.insights import RelationshipInsights, RelationshipInsightsResult
from core.personality import PersonalityCompatibilityResult
from core.geocoding import Birthplace
from core.vedic_astrology import (
    BirthChart,
    JanmaRasiComparison,
    calculate_birth_chart,
)
from database.db_manager import DatabaseManager, DatabaseManagerError
from reports.pdf_generator import PDFGenerator


@dataclass(frozen=True)
class CompatibilityBundle:
    """All engine results needed to render one couple's report."""

    first_name: str
    second_name: str
    love: Dict[str, object]
    personality: Optional[PersonalityCompatibilityResult]
    rasi_comparison: JanmaRasiComparison
    insights: RelationshipInsightsResult

    def to_dict(self) -> Dict[str, object]:
        """Return report data with nested results in their public formats."""
        return {
            "first_name": self.first_name,
            "second_name": self.second_name,
            "love": self.love,
            "personality": (
                self.personality.to_dict()
                if self.personality is not None
                else None
            ),
            "rasi_comparison": self.rasi_comparison.to_dict(),
            "insights": self.insights.to_dict(),
        }


def build_compatibility_report(
    first_name: str,
    second_name: str,
    first_birth_date: date,
    second_birth_date: date,
    first_birth_time: Optional[time],
    second_birth_time: Optional[time],
    first_birth_city: str,
    first_birth_country: Optional[str],
    second_birth_city: str,
    second_birth_country: Optional[str],
    *,
    first_dst_fold: Optional[int] = None,
    second_dst_fold: Optional[int] = None,
    first_known_rasi: Optional[str] = None,
    second_known_rasi: Optional[str] = None,
    first_birthplace: Optional[Birthplace] = None,
    second_birthplace: Optional[Birthplace] = None,
) -> CompatibilityBundle:
    """Calculate name connection and both participants' Janma Rasis."""
    love_result = LoveCalculator.calculate(first_name, second_name)
    first_chart = calculate_birth_chart(
        first_birth_date,
        first_birth_time,
        first_birth_city,
        first_birth_country,
        fold=first_dst_fold,
        known_rasi=first_known_rasi,
        selected_birthplace=first_birthplace,
    )
    second_chart = calculate_birth_chart(
        second_birth_date,
        second_birth_time,
        second_birth_city,
        second_birth_country,
        fold=second_dst_fold,
        known_rasi=second_known_rasi,
        selected_birthplace=second_birthplace,
    )
    rasi_comparison = JanmaRasiComparison(
        first=first_chart,
        second=second_chart,
    )
    insights_result = RelationshipInsights().analyze(
        love_result,
        None,
        rasi_comparison,
        (first_name, second_name),
    )

    return CompatibilityBundle(
        first_name=first_name.strip(),
        second_name=second_name.strip(),
        love=love_result,
        personality=None,
        rasi_comparison=rasi_comparison,
        insights=insights_result,
    )


def render_header() -> None:
    """Render the LoveSync brand, hero, and compatibility feature cards."""
    stylesheet = _load_stylesheet()
    theme_variant = (
        " lovesync-hero--dark"
        if getattr(st.context.theme, "type", "light") == "dark"
        else ""
    )
    st.html(
        f"""
        <style>{stylesheet}</style>
        <section class="lovesync-hero{theme_variant}"
                 aria-labelledby="lovesync-hero-title">
          <div class="lovesync-hero__brandbar">
            <span class="lovesync-hero__mark" aria-hidden="true">
              <span class="lovesync-hero__mark-glyph">♡</span>
            </span>
            <span class="lovesync-hero__wordmark">LoveSync</span>
            <span class="lovesync-hero__brand-note">
              A thoughtful connection explorer
            </span>
          </div>
          <div class="lovesync-hero__body">
            <div class="lovesync-hero__copy">
              <p class="lovesync-hero__eyebrow">
                Vedic astrology · name-based insights
              </p>
              <h1 class="lovesync-hero__title" id="lovesync-hero-title">
                Discover Your<br>
                <span>Cosmic Connection</span>
              </h1>
              <p class="lovesync-hero__description">
                Explore a playful name connection and your Vedic Moon signs,
                with thoughtful insights that keep the focus on understanding
                each other.
              </p>
              <a class="lovesync-hero__cta" href="#analysis">
                Explore Compatibility
                <span aria-hidden="true">→</span>
              </a>
              <p class="lovesync-hero__note">
                Birth time is optional · No traditional porutham score is
                claimed
              </p>
            </div>
            <div class="lovesync-hero__art" aria-hidden="true">
              <span class="lovesync-hero__art-orbit lovesync-hero__art-orbit--outer"></span>
              <span class="lovesync-hero__art-orbit lovesync-hero__art-orbit--inner"></span>
              <span class="lovesync-hero__art-spark lovesync-hero__art-spark--one">✦</span>
              <span class="lovesync-hero__art-spark lovesync-hero__art-spark--two">✧</span>
              <span class="lovesync-hero__art-heart">♡</span>
              <span class="lovesync-hero__art-chip lovesync-hero__art-chip--one">
                Name connection
              </span>
              <span class="lovesync-hero__art-chip lovesync-hero__art-chip--two">
                Janma Rasi
              </span>
            </div>
          </div>
          <div class="lovesync-feature-grid" role="list"
               aria-label="LoveSync compatibility perspectives">
            <article class="lovesync-feature" role="listitem">
              <p class="lovesync-feature__eyebrow">01 · Connection</p>
              <h2 class="lovesync-feature__title">A playful first spark</h2>
              <p class="lovesync-feature__copy">
                A separate, lighthearted score based on your names.
              </p>
            </article>
            <article class="lovesync-feature" role="listitem">
              <p class="lovesync-feature__eyebrow">02 · Vedic astrology</p>
              <h2 class="lovesync-feature__title">Find your Janma Rasi</h2>
              <p class="lovesync-feature__copy">
                Explore sidereal Moon signs using Lahiri ayanamsa.
              </p>
            </article>
            <article class="lovesync-feature" role="listitem">
              <p class="lovesync-feature__eyebrow">03 · Reflection</p>
              <h2 class="lovesync-feature__title">A thoughtful perspective</h2>
              <p class="lovesync-feature__copy">
                Review strengths and areas to nurture—without invented
                astrology scores.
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
    """Render the separate name-based score and its contextual summary."""
    insights = bundle.insights
    st.subheader(
        "Your connection at a glance",
        icon=":material/auto_awesome:",
    )
    overview, context = st.columns([1, 2], gap="large")
    with overview:
        with st.container(
            border=True,
            key="name_connection_card",
        ):
            st.metric(
                "Name connection",
                (
                    f"{insights.overall_score}%"
                    if insights.overall_score is not None
                    else "Not available"
                ),
                border=False,
            )
            score = insights.overall_score
            if (
                isinstance(score, int)
                and not isinstance(score, bool)
                and 0 <= score <= 100
            ):
                theme_variant = (
                    " lovesync-score-meter--dark"
                    if getattr(st.context.theme, "type", "light") == "dark"
                    else ""
                )
                st.html(
                    f"""
                    <div class="lovesync-score-meter{theme_variant}"
                         role="meter"
                         aria-label="Name connection score"
                         aria-valuemin="0"
                         aria-valuemax="100"
                         aria-valuenow="{score}"
                         aria-valuetext="{score} percent">
                      <span class="lovesync-score-meter__fill"
                            style="--score-width: {score}%"></span>
                    </div>
                    """
                )
            st.caption("A playful name-based score, separate from astrology.")
    with context:
        with st.container(
            border=True,
            key="connection_summary_card",
        ):
            st.caption("A thoughtful overview")
            st.write(insights.summary)


def render_insight_sections(bundle: CompatibilityBundle) -> None:
    """Render strengths, differences, suggestions, and insight categories."""
    result = bundle.insights
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(
            border=True,
            key="insights_strengths_card",
        ):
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
        with st.container(
            border=True,
            key="insights_reflections_card",
        ):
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


def render_janma_rasi_details(bundle: CompatibilityBundle) -> None:
    """Render confirmed or possible Vedic Moon signs without porutham scores."""
    comparison = bundle.rasi_comparison
    with st.container(border=True, key="vedic_rasi_panel"):
        st.subheader("Vedic Janma Rasi", icon=":material/auto_awesome:")
        st.caption(
            "Each sign is calculated independently using the participant's "
            "birth details and Lahiri sidereal positions."
        )
        sign_columns = st.columns(2)
        for column, label, chart, card_key in (
            (
                sign_columns[0],
                "First participant",
                comparison.first,
                "participant_one_rasi_card",
            ),
            (
                sign_columns[1],
                "Second participant",
                comparison.second,
                "participant_two_rasi_card",
            ),
        ):
            with column:
                with st.container(
                    border=True,
                    key=card_key,
                ):
                    st.caption(
                        bundle.first_name
                        if label == "First participant"
                        else bundle.second_name
                    )
                    display_rasi = (
                        chart.janma_rasi
                        if chart.janma_rasi is not None
                        else "Uncertain"
                    )
                    st.metric(label, display_rasi, border=False)
                    st.caption(_rasi_source_label(chart.source))
                    if chart.janma_rasi is None:
                        st.write(
                            "Possible Rasis: "
                            + ", ".join(chart.possible_rasis)
                        )
                    st.caption(_birth_chart_caption(chart))
        if comparison.first.is_confirmed and comparison.second.is_confirmed:
            st.subheader(
                "Basic Rasi compatibility result (unscored)",
                icon=":material/check_circle:",
            )
            st.write(
                f"Both Janma Rasis are confirmed: "
                f"{comparison.first.janma_rasi} and "
                f"{comparison.second.janma_rasi}. This result is not a "
                "porutham score or full Kundali match."
            )
        else:
            st.info(
                "Without an exact birth time, the Moon can cross a Rasi "
                "boundary during the local birth date. Possible Rasis are "
                "shown above; selecting a known Rasi can confirm it. The "
                "name-based score remains available separately."
            )
        st.caption(
            "Moon signs use Lahiri (Chitrapaksha) sidereal positions. LoveSync "
            "does not calculate traditional Vedic porutham scores."
        )
        st.caption(
            "Birth city is looked up with Photon using OpenStreetMap data; "
            "coordinates identify the local timezone. © OpenStreetMap "
            "contributors (ODbL)."
        )


def _birth_chart_caption(chart: BirthChart) -> str:
    """Format non-sensitive birth details for the results and PDF."""
    birth_time = (
        chart.birth_time.strftime("%H:%M:%S")
        if chart.birth_time is not None
        else "birth time unknown"
    )
    return (
        f"{chart.birth_date:%B %d, %Y} · {birth_time} "
        f"({chart.birthplace.timezone_name}) · "
        f"{chart.birthplace.city}, {chart.birthplace.country}"
    )


def _rasi_source_label(source: str) -> str:
    labels = {
        "exact": "Calculated from exact birth time",
        "date_based": "Calculated from the full local birth date",
        "manual": "Manually selected by participant",
        "uncertain": "Uncertain without exact birth time",
    }
    return labels.get(source, "Rasi source unavailable")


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

    st.subheader(
        "Match history",
        icon=":material/history:",
    )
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
                icon=":material/search:",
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
            with st.container(
                border=True,
                key=f"history_record_card_{record['id']}",
            ):
                summary, action = st.columns(
                    [4, 1], vertical_alignment="center"
                )
                with summary:
                    score_label = (
                        "Legacy compatibility score"
                        if record.get("zodiac_score") is not None
                        else "Name connection"
                    )
                    st.metric(
                        score_label,
                        f"{record['overall_score']}%",
                        border=False,
                    )
                    st.caption(
                        f"Saved {record['created_at']} · "
                        f"Record #{record['id']}"
                    )
                    component_columns = st.columns(2)
                    for column, (label, field) in zip(
                        component_columns,
                        (
                            ("Name", "love_score"),
                            ("Personality", "personality_score"),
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