"""Streamlit entry point for the LoveSync compatibility dashboard."""

from __future__ import annotations

import os
from datetime import date, time
from typing import Optional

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
    render_janma_rasi_details,
)
from core.geocoding import (
    Birthplace,
    BirthplaceLookupError,
    find_birthplaces,
)
from core.vedic_astrology import RASI_NAMES, validate_birth_date
from database.db_manager import DatabaseManager, DatabaseManagerError


_MIN_BIRTH_DATE = date(1950, 1, 1)
_MAX_BIRTH_DATE = min(date(2026, 12, 31), date.today())
_DEFAULT_FIRST_BIRTH_DATE = date(2001, 1, 15)
_DEFAULT_SECOND_BIRTH_DATE = date(2001, 6, 12)


def _initialize_session_state() -> None:
    """Initialize workflow, participant, and database state once."""
    defaults = {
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
        "first_birthplace_candidates": (),
        "second_birthplace_candidates": (),
        "first_birthplace_query": None,
        "second_birthplace_query": None,
        "first_birthplace": None,
        "second_birthplace": None,
        "first_birthplace_error": None,
        "second_birthplace_error": None,
        "birthplace_selection_needed": False,
        "first_birth_time": None,
        "second_birth_time": None,
        "first_birth_city": "",
        "second_birth_city": "",
        "first_known_rasi": None,
        "second_known_rasi": None,
        "first_dst_fold": None,
        "second_dst_fold": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)

    for participant, default_date in (
        ("first", _DEFAULT_FIRST_BIRTH_DATE),
        ("second", _DEFAULT_SECOND_BIRTH_DATE),
    ):
        birth_date_key = f"{participant}_birth_date"
        birth_date = st.session_state[birth_date_key]
        if (
            not isinstance(birth_date, date)
            or birth_date < _MIN_BIRTH_DATE
            or birth_date > _MAX_BIRTH_DATE
        ):
            st.session_state[birth_date_key] = default_date

        input_key = f"{participant}_birth_date_input"
        input_date = st.session_state.get(input_key)
        if input_key in st.session_state and (
            not isinstance(input_date, date)
            or input_date < _MIN_BIRTH_DATE
            or input_date > _MAX_BIRTH_DATE
        ):
            del st.session_state[input_key]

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
    """Validate participant details and generate their compatibility report."""
    _clear_report_state()
    first_name = st.session_state.get("first_name_input", "")
    second_name = st.session_state.get("second_name_input", "")
    first_birth_date = st.session_state.get("first_birth_date_input")
    second_birth_date = st.session_state.get("second_birth_date_input")
    first_birth_time = st.session_state.get("first_birth_time_input")
    second_birth_time = st.session_state.get("second_birth_time_input")
    first_time_unknown = st.session_state.get(
        "first_birth_time_unknown_input", False
    )
    second_time_unknown = st.session_state.get(
        "second_birth_time_unknown_input", False
    )
    first_known_rasi = st.session_state.get("first_known_rasi_input")
    second_known_rasi = st.session_state.get("second_known_rasi_input")
    first_birth_city = st.session_state.get("first_birth_city_input", "")
    second_birth_city = st.session_state.get("second_birth_city_input", "")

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
    first_birth_time = (
        None
        if first_time_unknown or not isinstance(first_birth_time, time)
        else first_birth_time
    )
    second_birth_time = (
        None
        if second_time_unknown or not isinstance(second_birth_time, time)
        else second_birth_time
    )
    if first_known_rasi is not None and first_known_rasi not in RASI_NAMES:
        st.session_state["participants_error"] = (
            "Choose a Janma Rasi for the first participant."
        )
        return
    if second_known_rasi is not None and second_known_rasi not in RASI_NAMES:
        st.session_state["participants_error"] = (
            "Choose a Janma Rasi for the second participant."
        )
        return
    if not isinstance(first_birth_city, str) or not first_birth_city.strip():
        st.session_state["participants_error"] = (
            "Enter the first participant's birth city."
        )
        return
    if not isinstance(second_birth_city, str) or not second_birth_city.strip():
        st.session_state["participants_error"] = (
            "Enter the second participant's birth city."
        )
        return
    try:
        first_birth_date = validate_birth_date(first_birth_date)
        second_birth_date = validate_birth_date(second_birth_date)
    except (TypeError, ValueError) as exc:
        st.session_state["participants_error"] = str(exc)
        return

    first_name = first_name.strip()
    second_name = second_name.strip()
    st.session_state["first_name"] = first_name
    st.session_state["second_name"] = second_name
    st.session_state["first_birth_date"] = first_birth_date
    st.session_state["second_birth_date"] = second_birth_date
    st.session_state["first_birth_time"] = first_birth_time
    st.session_state["second_birth_time"] = second_birth_time
    st.session_state["first_birth_city"] = first_birth_city.strip()
    st.session_state["second_birth_city"] = second_birth_city.strip()
    st.session_state["first_known_rasi"] = first_known_rasi
    st.session_state["second_known_rasi"] = second_known_rasi
    st.session_state["participants_error"] = None
    try:
        first_dst_fold = (
            _selected_dst_fold("first")
            if first_birth_time is not None
            else None
        )
        second_dst_fold = (
            _selected_dst_fold("second")
            if second_birth_time is not None
            else None
        )
    except ValueError as exc:
        st.session_state["participants_error"] = str(exc)
        return
    st.session_state["first_dst_fold"] = first_dst_fold
    st.session_state["second_dst_fold"] = second_dst_fold

    for participant, city in (
        ("first", first_birth_city.strip()),
        ("second", second_birth_city.strip()),
    ):
        try:
            _prepare_birthplace(participant, city)
        except BirthplaceLookupError as exc:
            st.session_state[f"{participant}_birthplace_error"] = str(exc)

    unresolved = any(
        st.session_state[f"{participant}_birthplace_candidates"]
        and st.session_state[f"{participant}_birthplace"] is None
        for participant in ("first", "second")
    )
    st.session_state["birthplace_selection_needed"] = unresolved
    if unresolved or any(
        st.session_state[f"{participant}_birthplace_error"]
        for participant in ("first", "second")
    ):
        return

    _create_report_from_saved_inputs()


def _city_key(city: str) -> str:
    """Normalize city edits for deciding when a stored choice is stale."""
    return " ".join(city.casefold().split())


def _clear_participant_birthplace(participant: str) -> None:
    """Clear one participant's location state after that city changes."""
    st.session_state[f"{participant}_birthplace_candidates"] = ()
    st.session_state[f"{participant}_birthplace"] = None
    st.session_state[f"{participant}_birthplace_error"] = None
    selection_key = f"{participant}_birthplace_selection_input"
    if selection_key in st.session_state:
        st.session_state[selection_key] = None


def _prepare_birthplace(participant: str, city: str) -> None:
    """Resolve a city once, retaining its candidates and confirmed choice."""
    query_key = f"{participant}_birthplace_query"
    normalized_city = _city_key(city)
    if st.session_state.get(query_key) != normalized_city:
        _clear_participant_birthplace(participant)
        st.session_state[query_key] = normalized_city

    st.session_state[f"{participant}_birthplace_error"] = None
    if st.session_state[f"{participant}_birthplace"] is not None:
        return
    if st.session_state[f"{participant}_birthplace_candidates"]:
        return

    with st.spinner(f"Resolving {participant}'s birth city..."):
        candidates = find_birthplaces(city)
    if len(candidates) == 1:
        st.session_state[f"{participant}_birthplace"] = candidates[0]
        return
    st.session_state[f"{participant}_birthplace_candidates"] = candidates


def _confirm_birthplaces() -> None:
    """Validate picker values and generate the report from saved objects."""
    st.session_state["participants_error"] = None
    for participant in ("first", "second"):
        candidates = st.session_state[
            f"{participant}_birthplace_candidates"
        ]
        if not candidates:
            if not isinstance(
                st.session_state[f"{participant}_birthplace"],
                Birthplace,
            ):
                st.session_state["participants_error"] = (
                    f"Could not resolve the {participant} participant's "
                    "birthplace. Submit the participant details again."
                )
                return
            continue

        selection = st.session_state.get(
            f"{participant}_birthplace_selection_input"
        )
        if not isinstance(selection, Birthplace) or selection not in candidates:
            st.session_state["participants_error"] = (
                f"Choose a valid birthplace for the "
                f"{participant} participant from the dropdown."
            )
            return
        st.session_state[f"{participant}_birthplace"] = selection

    st.session_state["birthplace_selection_needed"] = False
    st.session_state["first_birthplace_error"] = None
    st.session_state["second_birthplace_error"] = None
    _create_report_from_saved_inputs()


def _create_report_from_saved_inputs() -> None:
    """Build the report using submitted details and selected place objects."""
    _create_report(
        st.session_state["first_name"],
        st.session_state["second_name"],
        st.session_state["first_birth_date"],
        st.session_state["second_birth_date"],
        st.session_state["first_birth_time"],
        st.session_state["second_birth_time"],
        st.session_state["first_birth_city"],
        st.session_state["second_birth_city"],
        first_dst_fold=st.session_state["first_dst_fold"],
        second_dst_fold=st.session_state["second_dst_fold"],
        first_known_rasi=st.session_state["first_known_rasi"],
        second_known_rasi=st.session_state["second_known_rasi"],
        first_birthplace=st.session_state["first_birthplace"],
        second_birthplace=st.session_state["second_birthplace"],
    )


def _render_birthplace_confirmation() -> None:
    """Show independent location selectors and confirmation outside the form."""
    for participant, label in (
        ("first", "First participant"),
        ("second", "Second participant"),
    ):
        error = st.session_state.get(f"{participant}_birthplace_error")
        if error:
            st.error(f"{label}: {error}", icon=":material/error:")

    if not st.session_state.get("birthplace_selection_needed"):
        return

    with st.container(border=True, key="birthplace_confirmation"):
        st.subheader(
            "Confirm birthplaces",
            icon=":material/location_on:",
        )
        st.caption(
            "Choose a result for each participant with multiple matches. "
            "If you change a city, submit Explore compatibility again first."
        )
        for participant, label in (
            ("first", "First participant"),
            ("second", "Second participant"),
        ):
            candidates = st.session_state[
                f"{participant}_birthplace_candidates"
            ]
            if (
                not candidates
                or st.session_state[f"{participant}_birthplace"] is not None
            ):
                continue
            st.selectbox(
                f"{label} birth location",
                options=candidates,
                index=None,
                format_func=lambda candidate: candidate.selection_label,
                placeholder="Select city, state/province, and country",
                key=f"{participant}_birthplace_selection_input",
            )
        st.button(
            "Confirm Birthplaces",
            type="primary",
            icon=":material/check_circle:",
            on_click=_confirm_birthplaces,
            key="confirm_birthplaces_button",
            width="stretch",
        )


def _selected_dst_fold(participant: str) -> Optional[int]:
    """Return the chosen occurrence for a repeated local DST time."""
    selection = st.session_state.get(
        f"{participant}_dst_occurrence_input",
        "Not repeated",
    )
    folds = {
        "Not repeated": None,
        "First occurrence": 0,
        "Second occurrence": 1,
    }
    if selection not in folds:
        raise ValueError("Choose a valid daylight-saving-time occurrence.")
    return folds[selection]


def _clear_report_state() -> None:
    """Invalidate results when report inputs have changed."""
    st.session_state["compatibility_bundle"] = None
    st.session_state["pdf_report_bytes"] = None
    st.session_state["match_id"] = None


def _render_participant_form() -> None:
    """Render a batched, two-card form for participant details."""
    st.subheader(
        "Tell us about both of you",
        anchor="analysis",
        icon=":material/favorite:",
    )
    st.caption(
        "Birth details are used for this analysis only. Names and birth "
        "details are not saved to match history, and using the same "
        "birthplace for both participants is completely fine."
    )
    st.caption(
        "Enter a city name only. Examples: Palani, Coimbatore, Chennai, "
        "Salem, Madurai, Tiruppur, Mumbai, or London. City names are sent "
        "to Photon to resolve coordinates and timezone; successful lookups "
        "are cached while the app is running."
    )
    if st.session_state.get("birthplace_selection_needed"):
        st.info(
            "More than one location matched. Choose the correct location "
            "for each participant below, then confirm your choices."
        )
    if st.session_state.get("participants_error"):
        st.error(
            st.session_state["participants_error"],
            title="Check participant details",
        )

    with st.form("participant_form", enter_to_submit=False):
        first_column, second_column = st.columns(2, gap="large")
        with first_column:
            with st.container(border=True, key="participant_one_card"):
                st.subheader(
                    "Participant 1",
                    icon=":material/person:",
                )
                st.text_input(
                    "Name",
                    value=st.session_state["first_name"],
                    max_chars=100,
                    placeholder="e.g. Alex",
                    required=True,
                    key="first_name_input",
                )
                birth_date_column, birth_time_column = st.columns(
                    2,
                    gap="small",
                )
                with birth_date_column:
                    st.date_input(
                        "Date of birth",
                        value=st.session_state["first_birth_date"],
                        min_value=_MIN_BIRTH_DATE,
                        max_value=_MAX_BIRTH_DATE,
                        format="YYYY-MM-DD",
                        required=True,
                        key="first_birth_date_input",
                    )
                with birth_time_column:
                    st.time_input(
                        "Exact birth time (optional)",
                        value=None,
                        step=1,
                        format="24h",
                        key="first_birth_time_input",
                    )
                    st.checkbox(
                        "I don't know my birth time",
                        key="first_birth_time_unknown_input",
                    )
                st.selectbox(
                    "Known Rasi (optional)",
                    RASI_NAMES,
                    index=None,
                    placeholder="Select if already known",
                    key="first_known_rasi_input",
                    help=(
                        "A selected Rasi is used as a manual confirmation "
                        "instead of calculating it from birth time."
                    ),
                )
                st.text_input(
                    "Birth city",
                    max_chars=120,
                    placeholder="e.g. Chennai",
                    required=True,
                    key="first_birth_city_input",
                )
                st.selectbox(
                    "If this time occurred twice when clocks changed",
                    ("Not repeated", "First occurrence", "Second occurrence"),
                    key="first_dst_occurrence_input",
                    help=(
                        "Only choose an occurrence if the local birth time "
                        "was repeated when daylight saving time ended."
                    ),
                )
        with second_column:
            with st.container(border=True, key="participant_two_card"):
                st.subheader(
                    "Participant 2",
                    icon=":material/person:",
                )
                st.text_input(
                    "Name",
                    value=st.session_state["second_name"],
                    max_chars=100,
                    placeholder="e.g. Jordan",
                    required=True,
                    key="second_name_input",
                )
                birth_date_column, birth_time_column = st.columns(
                    2,
                    gap="small",
                )
                with birth_date_column:
                    st.date_input(
                        "Date of birth",
                        value=st.session_state["second_birth_date"],
                        min_value=_MIN_BIRTH_DATE,
                        max_value=_MAX_BIRTH_DATE,
                        format="YYYY-MM-DD",
                        required=True,
                        key="second_birth_date_input",
                    )
                with birth_time_column:
                    st.time_input(
                        "Exact birth time (optional)",
                        value=None,
                        step=1,
                        format="24h",
                        key="second_birth_time_input",
                    )
                    st.checkbox(
                        "I don't know my birth time",
                        key="second_birth_time_unknown_input",
                    )
                st.selectbox(
                    "Known Rasi (optional)",
                    RASI_NAMES,
                    index=None,
                    placeholder="Select if already known",
                    key="second_known_rasi_input",
                    help=(
                        "A selected Rasi is used as a manual confirmation "
                        "instead of calculating it from birth time."
                    ),
                )
                st.text_input(
                    "Birth city",
                    max_chars=120,
                    placeholder="e.g. Chennai",
                    required=True,
                    key="second_birth_city_input",
                )
                st.selectbox(
                    "If this time occurred twice when clocks changed",
                    ("Not repeated", "First occurrence", "Second occurrence"),
                    key="second_dst_occurrence_input",
                    help=(
                        "Only choose an occurrence if the local birth time "
                        "was repeated when daylight saving time ended."
                    ),
                )
        st.form_submit_button(
            "Explore compatibility",
            type="primary",
            width="stretch",
            icon=":material/auto_awesome:",
            on_click=_save_participants,
        )
    _render_birthplace_confirmation()


def _create_report(
    first_name: str,
    second_name: str,
    first_birth_date: date,
    second_birth_date: date,
    first_birth_time: Optional[time],
    second_birth_time: Optional[time],
    first_birth_city: str,
    second_birth_city: str,
    *,
    first_dst_fold: Optional[int] = None,
    second_dst_fold: Optional[int] = None,
    first_known_rasi: Optional[str] = None,
    second_known_rasi: Optional[str] = None,
    first_birthplace: Optional[Birthplace] = None,
    second_birthplace: Optional[Birthplace] = None,
) -> None:
    """Calculate once on an explicit action and persist score summaries."""
    _clear_report_state()
    try:
        with st.spinner("Preparing your compatibility overview..."):
            bundle = build_compatibility_report(
                first_name,
                second_name,
                first_birth_date,
                second_birth_date,
                first_birth_time,
                second_birth_time,
                first_birth_city,
                None,
                second_birth_city,
                None,
                first_dst_fold=first_dst_fold,
                second_dst_fold=second_dst_fold,
                first_known_rasi=first_known_rasi,
                second_known_rasi=second_known_rasi,
                first_birthplace=first_birthplace,
                second_birthplace=second_birthplace,
            )
    except (TypeError, ValueError) as exc:
        st.session_state["participants_error"] = (
            f"Could not calculate compatibility: {exc}"
        )
        return

    try:
        match_id = st.session_state["database"].save_match(
            bundle.insights.overall_score,
            love_score=bundle.love["score"],
            personality_score=(
                bundle.personality.score
                if bundle.personality is not None
                else None
            ),
        )
    except (DatabaseManagerError, TypeError, ValueError) as exc:
        st.session_state["participants_error"] = (
            f"The report was calculated but could not be saved: {exc}"
        )
        st.session_state["compatibility_bundle"] = bundle
        return

    st.session_state["participants_error"] = None
    st.session_state["compatibility_bundle"] = bundle
    st.session_state["match_id"] = match_id


def _render_report(bundle: CompatibilityBundle) -> None:
    """Render the name score, insights, Janma Rasis, and PDF export."""
    st.space("large")
    render_result_summary(bundle)
    render_compatibility_charts(
        bundle.insights.engine_scores,
        (
            bundle.personality.trait_scores
            if bundle.personality is not None
            else None
        ),
    )
    render_insight_sections(bundle)
    render_janma_rasi_details(bundle)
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
        page_title="LoveSync | Cosmic Connection",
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
            "Local history stores the name score and timestamp only. "
            "Names and birth details are not saved."
        )
        st.caption(
            "Birth city names are sent to Photon to resolve coordinates and "
            "timezone. Resolved details are used only for the current report."
        )

    _render_participant_form()

    bundle = st.session_state.get("compatibility_bundle")
    if isinstance(bundle, CompatibilityBundle):
        _render_report(bundle)

    st.space("large")
    render_match_history(st.session_state["database"])


main()
