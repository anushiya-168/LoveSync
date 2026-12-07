"""Streamlit entry point for the LoveSync compatibility dashboard."""

from __future__ import annotations

import os
from datetime import date
from typing import Dict, Mapping

import streamlit as st

from components.charts import render_compatibility_charts
from components.dashboard import (
    CompatibilityBundle,
    build_compatibility_report,
    render_header,
    render_insight_sections,
    render_match_history,
    render_pdf_download,
    render_result_summary,
    render_zodiac_details,
)
from core.personality import PersonalityMatcher
from database.db_manager import DatabaseManager, DatabaseManagerError


_DEFAULT_FIRST_BIRTH_DATE = date(1990, 1, 15)
_DEFAULT_SECOND_BIRTH_DATE = date(1992, 6, 12)


def _initialize_session_state() -> None:
    """Initialize workflow, participant, and database state once."""
    defaults = {
        "analysis_stage": "participants",
        "compatibility_bundle": None,
        "pdf_report_bytes": None,
        "first_name": "",
        "second_name": "",
        "first_birth_date": _DEFAULT_FIRST_BIRTH_DATE,
        "second_birth_date": _DEFAULT_SECOND_BIRTH_DATE,
        "match_id": None,
        "history_page": 0,
        "history_search_query": "",
        "participants_error": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)

    if "database" not in st.session_state:
        db_path = os.environ.get("LOVESYNC_DB_PATH", "lovesync.db")
        try:
            st.session_state["database"] = DatabaseManager(db_path)
        except DatabaseManagerError as exc:
            st.error(
                f"LoveSync could not initialize its local database: {exc}",
                title="Database unavailable",
            )
            st.stop()


def _save_participants() -> None:
    """Validate form values and advance to the questionnaire stage."""
    first_name = st.session_state.get("first_name_input", "")
    second_name = st.session_state.get("second_name_input", "")
    first_birth_date = st.session_state.get("first_birth_date_input")
    second_birth_date = st.session_state.get("second_birth_date_input")

    if not isinstance(first_name, str) or not first_name.strip():
        st.session_state["participants_error"] = (
            "Enter a name for the first participant."
        )
        return
    if not isinstance(second_name, str) or not second_name.strip():
        st.session_state["participants_error"] = (
            "Enter a name for the second participant."
        )
        return
    if not isinstance(first_birth_date, date) or not isinstance(
        second_birth_date, date
    ):
        st.session_state["participants_error"] = (
            "Choose a valid date of birth for both participants."
        )
        return

    first_name = first_name.strip()
    second_name = second_name.strip()
    previous_participants = (
        st.session_state["first_name"],
        st.session_state["second_name"],
        st.session_state["first_birth_date"],
        st.session_state["second_birth_date"],
    )
    current_participants = (
        first_name,
        second_name,
        first_birth_date,
        second_birth_date,
    )
    if previous_participants != current_participants:
        _clear_questionnaire_answers()

    st.session_state["first_name"] = first_name
    st.session_state["second_name"] = second_name
    st.session_state["first_birth_date"] = first_birth_date
    st.session_state["second_birth_date"] = second_birth_date
    st.session_state["analysis_stage"] = "questionnaire"
    st.session_state["participants_error"] = None
    _clear_report_state()


def _clear_questionnaire_answers() -> None:
    """Remove answers when participant details change."""
    for key in tuple(st.session_state.keys()):
        if key.startswith(("person1_", "person2_")):
            del st.session_state[key]


def _clear_report_state() -> None:
    """Invalidate results when report inputs have changed."""
    st.session_state["compatibility_bundle"] = None
    st.session_state["pdf_report_bytes"] = None
    st.session_state["match_id"] = None


def _edit_participants() -> None:
    """Return to participant details and clear the stale report."""
    st.session_state["analysis_stage"] = "participants"
    _clear_report_state()


def _render_participant_form() -> None:
    """Render a batched, two-card form for participant details."""
    st.subheader("Start with the two of you", anchor="analysis")
    st.caption(
        "Your names and birth dates are used for this analysis only; "
        "match history stores scores and timestamps, not personal details."
    )
    if st.session_state.get("participants_error"):
        st.error(
            st.session_state["participants_error"],
            title="Check participant details",
        )

    with st.form("participant_form", enter_to_submit=False):
        first_column, second_column = st.columns(2, gap="large")
        with first_column:
            with st.container(border=True):
                st.subheader("First participant")
                st.text_input(
                    "Name",
                    value=st.session_state["first_name"],
                    max_chars=100,
                    placeholder="e.g. Alex",
                    required=True,
                    key="first_name_input",
                )
                st.date_input(
                    "Date of birth",
                    value=st.session_state["first_birth_date"],
                    min_value=date(1900, 1, 1),
                    max_value=date.today(),
                    format="YYYY-MM-DD",
                    required=True,
                    key="first_birth_date_input",
                )
        with second_column:
            with st.container(border=True):
                st.subheader("Second participant")
                st.text_input(
                    "Name",
                    value=st.session_state["second_name"],
                    max_chars=100,
                    placeholder="e.g. Jordan",
                    required=True,
                    key="second_name_input",
                )
                st.date_input(
                    "Date of birth",
                    value=st.session_state["second_birth_date"],
                    min_value=date(1900, 1, 1),
                    max_value=date.today(),
                    format="YYYY-MM-DD",
                    required=True,
                    key="second_birth_date_input",
                )
        st.form_submit_button(
            "Continue to the questionnaire",
            type="primary",
            width="stretch",
            on_click=_save_participants,
        )


def _render_personality_questions(
    matcher: PersonalityMatcher,
    person_key: str,
) -> Dict[str, str]:
    """Render one participant's questionnaire and collect selected answers."""
    answers: Dict[str, str] = {}
    for question in matcher.get_questions():
        option_labels = {
            option.value: option.label for option in question.options
        }
        selected = st.segmented_control(
            question.prompt,
            options=[option.value for option in question.options],
            format_func=option_labels.__getitem__,
            key=f"{person_key}_{question.question_id}",
            help=f"Trait focus: {question.trait}",
            default=None,
            width="stretch",
            wrap=True,
            on_change=_clear_report_state,
        )
        if isinstance(selected, str):
            answers[question.question_id] = selected
    return answers


def _render_questionnaire(matcher: PersonalityMatcher) -> None:
    """Render the progress-aware questionnaire and explicit analysis action."""
    first_name = st.session_state["first_name"]
    second_name = st.session_state["second_name"]
    first_birth_date = st.session_state["first_birth_date"]
    second_birth_date = st.session_state["second_birth_date"]

    st.subheader("A closer look at your connection", anchor="analysis")
    participant_summary, edit_column = st.columns(
        [4, 1], vertical_alignment="center"
    )
    with participant_summary:
        st.caption(
            f"{first_name} · {first_birth_date:%B %d, %Y}  |  "
            f"{second_name} · {second_birth_date:%B %d, %Y}"
        )
    with edit_column:
        st.button(
            "Edit details",
            key="edit_participants",
            on_click=_edit_participants,
            width="stretch",
        )

    st.caption(
        "Answer each question for both people. Progress updates as you go; "
        "your report is calculated only when you choose to analyze."
    )
    first_tab, second_tab = st.tabs(
        (f"{first_name}'s answers", f"{second_name}'s answers")
    )
    with first_tab:
        first_answers = _render_personality_questions(
            matcher, "person1"
        )
    with second_tab:
        second_answers = _render_personality_questions(
            matcher, "person2"
        )

    questions_per_person = len(matcher.get_questions())
    first_count = len(first_answers)
    second_count = len(second_answers)
    total_questions = questions_per_person * 2
    total_answered = first_count + second_count
    with st.container(border=True):
        st.progress(
            total_answered / total_questions,
            text=f"{total_answered} of {total_questions} answers complete",
        )
        progress_columns = st.columns(2)
        with progress_columns[0]:
            st.caption(
                f"{first_name}: {first_count} of "
                f"{questions_per_person} answered"
            )
        with progress_columns[1]:
            st.caption(
                f"{second_name}: {second_count} of "
                f"{questions_per_person} answered"
            )

    bundle = st.session_state.get("compatibility_bundle")
    if bundle is None:
        if total_answered < total_questions:
            st.info(
                f"Complete {total_questions - total_answered} more "
                "answers to unlock your report."
            )
        if st.button(
            "Explore our compatibility",
            type="primary",
            width="stretch",
            disabled=total_answered != total_questions,
            key="analyze_compatibility",
        ):
            _create_report(
                first_name,
                second_name,
                first_birth_date,
                second_birth_date,
                first_answers,
                second_answers,
            )


def _create_report(
    first_name: str,
    second_name: str,
    first_birth_date: date,
    second_birth_date: date,
    first_answers: Mapping[str, str],
    second_answers: Mapping[str, str],
) -> None:
    """Calculate once on an explicit action and persist score summaries."""
    _clear_report_state()
    try:
        bundle = build_compatibility_report(
            first_name,
            second_name,
            first_birth_date,
            second_birth_date,
            first_answers,
            second_answers,
        )
    except (TypeError, ValueError) as exc:
        st.error(
            f"Please check your answers: {exc}",
            title="Could not calculate compatibility",
        )
        return

    try:
        match_id = st.session_state["database"].save_match(
            bundle.insights.overall_score,
            love_score=bundle.love["score"],
            personality_score=bundle.personality.score,
            zodiac_score=bundle.zodiac.score,
        )
    except (DatabaseManagerError, TypeError, ValueError) as exc:
        st.error(
            f"The report was calculated but could not be saved: {exc}",
            title="Could not save this result",
        )
        st.session_state["compatibility_bundle"] = bundle
        return

    st.session_state["compatibility_bundle"] = bundle
    st.session_state["match_id"] = match_id


def _render_report(bundle: CompatibilityBundle) -> None:
    """Render scores, charts, insights, zodiac details, and PDF export."""
    st.divider()
    render_result_summary(bundle)
    render_compatibility_charts(
        bundle.insights.engine_scores,
        bundle.personality.trait_scores,
    )
    render_insight_sections(bundle)
    render_zodiac_details(bundle)
    render_pdf_download(bundle)

    match_id = st.session_state.get("match_id")
    if match_id is not None:
        st.success(
            f"Your score summary was saved to match history (#{match_id}).",
            icon=":material/check_circle:",
        )
    else:
        st.info(
            "This report is available for this session but was not saved.",
            icon=":material/info:",
        )


def main() -> None:
    """Configure and run the LoveSync Streamlit application."""
    st.set_page_config(
        page_title="LoveSync | Compatibility Explorer",
        page_icon=":material/favorite:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _initialize_session_state()
    render_header()

    with st.sidebar:
        st.subheader("A thoughtful note", icon=":material/favorite:")
        st.write(
            "LoveSync is designed for entertainment and reflection—not "
            "scientific relationship predictions."
        )
        st.caption(
            "Local history stores compatibility scores and timestamps only. "
            "Names, birth dates, and questionnaire answers are not saved."
        )

    matcher = PersonalityMatcher()
    if st.session_state["analysis_stage"] == "participants":
        _render_participant_form()
    else:
        _render_questionnaire(matcher)

    bundle = st.session_state.get("compatibility_bundle")
    if isinstance(bundle, CompatibilityBundle):
        _render_report(bundle)

    st.divider()
    render_match_history(st.session_state["database"])


main()
