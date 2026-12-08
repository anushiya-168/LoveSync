from datetime import date, datetime, time, timezone
from pathlib import Path

from streamlit.testing.v1 import AppTest

from components.dashboard import build_compatibility_report
from core.geocoding import Birthplace
from core.vedic_astrology import BirthChart, MoonPosition
from database.db_manager import DatabaseManager


def _fake_birth_chart(
    birth_date,
    birth_time,
    city,
    country,
    *,
    fold=None,
    known_rasi=None,
    selected_birthplace=None,
):
    sign = "Mesham" if city == "Chennai" else "Rishabam"
    if known_rasi is not None:
        sign = known_rasi
        source = "manual"
    elif birth_time is None and birth_date == date(2024, 1, 2):
        sign = None
        source = "uncertain"
    elif birth_time is None:
        source = "date_based"
    else:
        source = "exact"
    moon_position = (
        MoonPosition(
            datetime.combine(birth_date, birth_time, tzinfo=timezone.utc),
            10.0,
            24.0,
            sign,
        )
        if source == "exact"
        else None
    )
    possible_rasis = (
        ("Simmam", "Kanni") if source == "uncertain" else (sign,)
    )
    return BirthChart(
        birth_date,
        birth_time,
        selected_birthplace
        or Birthplace(city, country, 13.08, 80.27, "Asia/Kolkata"),
        moon_position,
        sign,
        possible_rasis,
        source,
    )


def _mock_unique_birthplace_lookup(monkeypatch):
    def find_birthplaces(city):
        coordinates = {
            "Chennai": (13.08, 80.27),
            "Mumbai": (19.07, 72.87),
        }
        latitude, longitude = coordinates[city]
        return (
            Birthplace(
                city,
                "India",
                latitude,
                longitude,
                "Asia/Kolkata",
                "Tamil Nadu" if city == "Chennai" else "Maharashtra",
            ),
        )

    monkeypatch.setattr(
        "core.geocoding.find_birthplaces",
        find_birthplaces,
    )


def _fill_compatibility_form(
    app,
    *,
    first_date,
    second_date,
    first_time=None,
    second_time=None,
    first_unknown=False,
    second_unknown=False,
    first_rasi=None,
    second_rasi=None,
):
    app.text_input(key="first_name_input").set_value("Alex")
    app.text_input(key="second_name_input").set_value("Jordan")
    app.date_input(key="first_birth_date_input").set_value(first_date)
    app.date_input(key="second_birth_date_input").set_value(second_date)
    if first_time is not None:
        app.time_input(key="first_birth_time_input").set_value(first_time)
    if second_time is not None:
        app.time_input(key="second_birth_time_input").set_value(second_time)
    if first_unknown:
        app.checkbox(key="first_birth_time_unknown_input").check()
    if second_unknown:
        app.checkbox(key="second_birth_time_unknown_input").check()
    app.text_input(key="first_birth_city_input").set_value("Chennai")
    app.text_input(key="second_birth_city_input").set_value("Mumbai")
    if first_rasi is not None:
        app.selectbox(key="first_known_rasi_input").select(first_rasi)
    if second_rasi is not None:
        app.selectbox(key="second_known_rasi_input").select(second_rasi)


def test_dashboard_report_keeps_rasis_unscored(monkeypatch):
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    report = build_compatibility_report(
        "Alex",
        "Jordan",
        date(1990, 3, 21),
        date(1992, 7, 23),
        time(10, 30),
        time(12, 45),
        "Chennai",
        "India",
        "Mumbai",
        "India",
    )

    assert 0 <= report.love["score"] <= 100
    assert report.personality is None
    assert report.rasi_comparison.first.janma_rasi == "Mesham"
    assert report.rasi_comparison.second.janma_rasi == "Rishabam"
    assert report.insights.engine_scores == {"love": report.love["score"]}
    assert report.insights.overall_score == report.love["score"]
    assert not any("zodiac" in name.casefold() for name in report.insights.engine_scores)
    assert report.insights.strongest_areas
    assert report.insights.suggestions


def test_compatibility_builds_with_unknown_and_manual_birth_times(monkeypatch):
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    report = build_compatibility_report(
        "Alex",
        "Jordan",
        date(2024, 1, 2),
        date(2024, 1, 1),
        None,
        None,
        "Chennai",
        "India",
        "Mumbai",
        "India",
        second_known_rasi="Meenam",
    )

    assert report.love["score"] is not None
    assert report.rasi_comparison.first.janma_rasi is None
    assert report.rasi_comparison.first.possible_rasis == (
        "Simmam",
        "Kanni",
    )
    assert report.rasi_comparison.second.janma_rasi == "Meenam"
    assert report.rasi_comparison.second.source == "manual"
    assert any(
        "Exact Janma Rasi cannot be confirmed" in insight
        for insight in report.insights.neutral_insights
    )


def test_streamlit_app_submits_and_saves_report(tmp_path, monkeypatch):
    _mock_unique_birthplace_lookup(monkeypatch)
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    database_path = tmp_path / "dashboard-test.db"
    monkeypatch.setenv("LOVESYNC_DB_PATH", str(database_path))
    app_path = Path(__file__).parents[1] / "app.py"

    app = AppTest.from_file(str(app_path)).run(timeout=45)
    assert not app.exception
    assert any(
        "Explore compatibility" in element.label
        for element in app.form_submit_button
    )
    assert {"Participant 1", "Participant 2"} <= {
        header.value for header in app.subheader
    }
    assert len(app.segmented_control) == 0
    assert len(app.progress) == 0
    assert len(app.date_input) == 2
    assert "Birth country" not in {
        widget.label for widget in app.text_input
    }
    assert all(
        widget.min == date(1950, 1, 1)
        and widget.max == min(date(2026, 12, 31), date.today())
        for widget in app.date_input
    )

    today = date.today()
    app.text_input(key="first_name_input").set_value("Alex")
    app.text_input(key="second_name_input").set_value("Jordan")
    app.date_input(key="first_birth_date_input").set_value(date(1950, 1, 1))
    app.date_input(key="second_birth_date_input").set_value(today)
    app.time_input(key="first_birth_time_input").set_value(time(10, 30))
    app.time_input(key="second_birth_time_input").set_value(time(12, 45))
    app.text_input(key="first_birth_city_input").set_value("Chennai")
    app.text_input(key="second_birth_city_input").set_value("Mumbai")
    app.form_submit_button[0].click().run(timeout=45)
    assert not app.exception
    assert {metric.label for metric in app.metric} >= {
        "Name connection",
        "First participant",
        "Second participant",
    }
    assert "Personality" not in {metric.label for metric in app.metric}
    bundle = app.session_state["compatibility_bundle"]
    assert bundle.rasi_comparison.first.birth_date == date(1950, 1, 1)
    assert bundle.rasi_comparison.second.birth_date == today
    assert bundle.rasi_comparison.first.janma_rasi == "Mesham"
    assert bundle.rasi_comparison.second.janma_rasi == "Rishabam"
    insight_text = " ".join(bundle.insights.neutral_insights)
    assert "Mesham and Rishabam" in insight_text
    assert "No traditional Vedic porutham score" in insight_text
    assert "Basic Rasi compatibility result (unscored)" in insight_text
    assert "Vedic Janma Rasi" in {header.value for header in app.subheader}
    assert "Basic Rasi compatibility result (unscored)" in {
        header.value for header in app.subheader
    }
    assert any(
        'role="meter"' in element.value
        and f'aria-valuenow="{bundle.love["score"]}"' in element.value
        for element in app.html
    )
    assert app.success
    assert len(app.download_button) == 1
    history = DatabaseManager(database_path).get_history()
    assert len(history) == 1
    assert history[0]["personality_score"] is None
    assert all(
        history[0][field] == score
        for field, score in (
            (
                "love_score",
                bundle.love["score"],
            ),
        )
    )


def test_streamlit_app_allows_unknown_times_and_manual_rasi(
    tmp_path,
    monkeypatch,
):
    _mock_unique_birthplace_lookup(monkeypatch)
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "unknown-time-test.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    app.text_input(key="first_name_input").set_value("Alex")
    app.text_input(key="second_name_input").set_value("Jordan")
    app.date_input(key="first_birth_date_input").set_value(date(2024, 1, 2))
    app.date_input(key="second_birth_date_input").set_value(date(2024, 1, 1))
    app.checkbox(key="first_birth_time_unknown_input").check()
    app.checkbox(key="second_birth_time_unknown_input").check()
    app.text_input(key="first_birth_city_input").set_value("Chennai")
    app.text_input(key="second_birth_city_input").set_value("Mumbai")
    app.selectbox(key="second_known_rasi_input").select("Meenam")
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    bundle = app.session_state["compatibility_bundle"]
    assert bundle.rasi_comparison.first.source == "uncertain"
    assert bundle.rasi_comparison.first.possible_rasis == (
        "Simmam",
        "Kanni",
    )
    assert bundle.rasi_comparison.second.source == "manual"
    assert bundle.rasi_comparison.second.janma_rasi == "Meenam"
    assert bundle.love["score"] is not None
    assert any("Moon can cross a Rasi boundary" in item.value for item in app.info)
    assert any(
        "name-based score is separate and remains available" in item.casefold()
        for item in bundle.insights.neutral_insights
    )
    assert "Name connection" in {metric.label for metric in app.metric}
    assert "Basic Rasi compatibility result (unscored)" not in {
        header.value for header in app.subheader
    }


def test_explore_compatibility_renders_with_both_times_unknown(
    tmp_path,
    monkeypatch,
):
    _mock_unique_birthplace_lookup(monkeypatch)
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "both-unknown-times.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 1),
        second_date=date(2024, 1, 1),
        first_unknown=True,
        second_unknown=True,
    )
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    bundle = app.session_state["compatibility_bundle"]
    assert bundle.rasi_comparison.first.source == "date_based"
    assert bundle.rasi_comparison.second.source == "date_based"
    assert "Name connection" in {metric.label for metric in app.metric}
    assert "Basic Rasi compatibility result (unscored)" in {
        header.value for header in app.subheader
    }
    assert len(app.download_button) == 1


def test_explore_compatibility_renders_with_one_unknown_time(
    tmp_path,
    monkeypatch,
):
    _mock_unique_birthplace_lookup(monkeypatch)
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "one-unknown-time.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 1),
        second_date=date(2024, 1, 1),
        first_time=time(10, 30),
        second_unknown=True,
    )
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    bundle = app.session_state["compatibility_bundle"]
    assert bundle.rasi_comparison.first.source == "exact"
    assert bundle.rasi_comparison.second.source == "date_based"
    assert "Basic Rasi compatibility result (unscored)" in {
        header.value for header in app.subheader
    }


def test_explore_compatibility_renders_with_both_rasis_manual(
    tmp_path,
    monkeypatch,
):
    _mock_unique_birthplace_lookup(monkeypatch)
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "both-manual-rasis.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 2),
        second_date=date(2024, 1, 2),
        first_unknown=True,
        second_unknown=True,
        first_rasi="Kumbam",
        second_rasi="Meenam",
    )
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    bundle = app.session_state["compatibility_bundle"]
    assert bundle.rasi_comparison.first.source == "manual"
    assert bundle.rasi_comparison.second.source == "manual"
    assert "Basic Rasi compatibility result (unscored)" in {
        header.value for header in app.subheader
    }


def test_explore_compatibility_displays_calculation_errors(
    tmp_path,
    monkeypatch,
):
    _mock_unique_birthplace_lookup(monkeypatch)
    def fail_chart(*_args, **_kwargs):
        raise ValueError("Birthplace could not be resolved.")

    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        fail_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "calculation-error.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 1),
        second_date=date(2024, 1, 1),
        first_unknown=True,
        second_unknown=True,
    )
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    assert app.session_state["compatibility_bundle"] is None
    assert any(
        "Could not calculate compatibility: Birthplace could not be resolved."
        in error.value
        for error in app.error
    )


def test_explore_compatibility_requires_location_choice_for_both_people(
    tmp_path,
    monkeypatch,
):
    def find_birthplaces(city):
        if city == "Chennai":
            state_locations = (
                ("Tamil Nadu", 13.08, 80.27),
                ("Maharashtra", 19.07, 72.87),
            )
        else:
            state_locations = (
                ("Maharashtra", 19.07, 72.87),
                ("Tamil Nadu", 11.01, 76.96),
            )
        return tuple(
            Birthplace(
                city,
                "India",
                latitude,
                longitude,
                "Asia/Kolkata",
                state,
            )
            for state, latitude, longitude in state_locations
        )

    monkeypatch.setattr(
        "core.geocoding.find_birthplaces",
        find_birthplaces,
    )
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "ambiguous-birthplaces.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 1),
        second_date=date(2024, 1, 1),
        first_unknown=True,
        second_unknown=True,
    )
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    assert app.session_state["compatibility_bundle"] is None
    assert app.selectbox(key="first_birthplace_selection_input").value is None
    assert app.selectbox(key="second_birthplace_selection_input").value is None
    assert any("More than one location matched" in item.value for item in app.info)
    assert app.button(key="confirm_birthplaces_button")

    first_options = app.selectbox(
        key="first_birthplace_selection_input"
    ).options
    second_options = app.selectbox(
        key="second_birthplace_selection_input"
    ).options
    first_choice = next(
        option for option in first_options if "Tamil Nadu" in option
    )
    second_choice = next(
        option for option in second_options if "Maharashtra" in option
    )
    app.selectbox(key="first_birthplace_selection_input").select(first_choice)
    app.run(timeout=45)
    first_location = app.selectbox(
        key="first_birthplace_selection_input"
    ).value
    assert (
        app.session_state["first_birthplace_selection_input"] == first_location
    )
    assert app.session_state["compatibility_bundle"] is None
    app.selectbox(key="second_birthplace_selection_input").select(second_choice)
    app.run(timeout=45)
    assert (
        app.session_state["first_birthplace_selection_input"] == first_location
    )
    app.button(key="confirm_birthplaces_button").click().run(timeout=45)

    assert not app.exception
    bundle = app.session_state["compatibility_bundle"]
    assert bundle.rasi_comparison.first.birthplace.state == "Tamil Nadu"
    assert bundle.rasi_comparison.first.birthplace.latitude == 13.08
    assert bundle.rasi_comparison.first.birthplace.longitude == 80.27
    assert bundle.rasi_comparison.second.birthplace.state == "Maharashtra"
    assert bundle.rasi_comparison.second.birthplace.latitude == 19.07
    assert bundle.rasi_comparison.second.birthplace.longitude == 72.87


def test_explore_compatibility_accepts_identical_selected_birthplaces(
    tmp_path,
    monkeypatch,
):
    palani = Birthplace(
        "Palani",
        "India",
        10.4511094,
        77.5154495,
        "Asia/Kolkata",
        "Tamil Nadu",
    )
    other_palani = Birthplace(
        "Palani",
        "Philippines",
        12.0655423,
        123.2062515,
        "Asia/Manila",
        "Masbate",
    )
    monkeypatch.setattr(
        "core.geocoding.find_birthplaces",
        lambda city: (palani, other_palani),
    )
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "same-birthplace.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 1),
        second_date=date(2024, 1, 1),
        first_unknown=True,
        second_unknown=True,
    )
    app.text_input(key="first_birth_city_input").set_value("Palani")
    app.text_input(key="second_birth_city_input").set_value("Palani")
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    first_choice = next(
        option
        for option in app.selectbox(
            key="first_birthplace_selection_input"
        ).options
        if option.startswith("Palani, Tamil Nadu, India")
    )
    second_choice = next(
        option
        for option in app.selectbox(
            key="second_birthplace_selection_input"
        ).options
        if option.startswith("Palani, Tamil Nadu, India")
    )
    assert first_choice == second_choice
    app.selectbox(key="first_birthplace_selection_input").select(first_choice)
    app.run(timeout=45)
    app.selectbox(key="second_birthplace_selection_input").select(second_choice)
    app.run(timeout=45)
    app.button(key="confirm_birthplaces_button").click().run(timeout=45)

    assert not app.exception
    bundle = app.session_state["compatibility_bundle"]
    first_location = bundle.rasi_comparison.first.birthplace
    second_location = bundle.rasi_comparison.second.birthplace
    assert first_location == palani
    assert second_location == palani
    assert first_location.latitude == second_location.latitude
    assert first_location.longitude == second_location.longitude
    assert first_location.timezone_name == second_location.timezone_name


def test_birthplace_confirmation_handles_one_ambiguous_participant_and_missing_choice(
    tmp_path,
    monkeypatch,
):
    chennai_matches = (
        Birthplace("Chennai", "India", 13.08, 80.27, "Asia/Kolkata", "Tamil Nadu"),
        Birthplace("Chennai", "India", 19.07, 72.87, "Asia/Kolkata", "Maharashtra"),
    )
    mumbai = Birthplace(
        "Mumbai", "India", 19.07, 72.87, "Asia/Kolkata", "Maharashtra"
    )
    monkeypatch.setattr(
        "core.geocoding.find_birthplaces",
        lambda city: chennai_matches if city == "Chennai" else (mumbai,),
    )
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "one-ambiguous-birthplace.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 1),
        second_date=date(2024, 1, 1),
        first_unknown=True,
        second_unknown=True,
    )
    app.form_submit_button[0].click().run(timeout=45)

    selectbox_keys = [widget.key for widget in app.selectbox]
    assert "first_birthplace_selection_input" in selectbox_keys
    assert "second_birthplace_selection_input" not in selectbox_keys
    assert app.session_state["second_birthplace"] == mumbai

    app.button(key="confirm_birthplaces_button").click().run(timeout=45)
    assert app.session_state["compatibility_bundle"] is None
    assert any("Choose a valid birthplace" in item.value for item in app.error)

    app.selectbox(key="first_birthplace_selection_input").select(
        chennai_matches[0]
    )
    app.run(timeout=45)
    app.button(key="confirm_birthplaces_button").click().run(timeout=45)

    assert not app.exception
    bundle = app.session_state["compatibility_bundle"]
    assert bundle.rasi_comparison.first.birthplace == chennai_matches[0]
    assert bundle.rasi_comparison.second.birthplace == mumbai
    assert not any(
        "More than one location matched" in item.value for item in app.info
    )


def test_birthplace_city_change_clears_only_its_pending_choice(
    tmp_path,
    monkeypatch,
):
    def find_birthplaces(city):
        state_locations = (
            ("Tamil Nadu", 13.08, 80.27),
            ("Maharashtra", 19.07, 72.87),
        )
        return tuple(
            Birthplace(
                city,
                "India",
                latitude,
                longitude,
                "Asia/Kolkata",
                state,
            )
            for state, latitude, longitude in state_locations
        )

    monkeypatch.setattr(
        "core.geocoding.find_birthplaces",
        find_birthplaces,
    )
    monkeypatch.setattr(
        "components.dashboard.calculate_birth_chart",
        _fake_birth_chart,
    )
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "changed-city-birthplace.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    _fill_compatibility_form(
        app,
        first_date=date(2024, 1, 1),
        second_date=date(2024, 1, 1),
        first_unknown=True,
        second_unknown=True,
    )
    app.form_submit_button[0].click().run(timeout=45)
    first_choice = app.selectbox(
        key="first_birthplace_selection_input"
    ).options[0]
    second_choice = app.selectbox(
        key="second_birthplace_selection_input"
    ).options[1]
    app.selectbox(key="first_birthplace_selection_input").select(first_choice)
    app.run(timeout=45)
    app.selectbox(key="second_birthplace_selection_input").select(second_choice)
    app.run(timeout=45)
    second_location = app.selectbox(
        key="second_birthplace_selection_input"
    ).value

    app.text_input(key="first_birth_city_input").set_value("Madurai")
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    assert app.selectbox(key="first_birthplace_selection_input").value is None
    assert (
        app.selectbox(key="second_birthplace_selection_input").value
        == second_location
    )
    assert app.session_state["first_birthplace_query"] == "madurai"
    assert app.session_state["second_birthplace_query"] == "mumbai"


def test_streamlit_app_validates_whitespace_participant_names(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setenv(
        "LOVESYNC_DB_PATH", str(tmp_path / "validation-test.db")
    )
    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    app.text_input[0].set_value("   ")
    app.text_input[1].set_value("Jordan")
    app.form_submit_button[0].click().run(timeout=45)

    assert not app.exception
    assert any(
        "Enter a name for the first participant" in item.value
        for item in app.error
    )
    assert len(app.segmented_control) == 0


def test_match_history_search_and_pagination(tmp_path, monkeypatch):
    database_path = tmp_path / "history-test.db"
    monkeypatch.setenv("LOVESYNC_DB_PATH", str(database_path))
    database = DatabaseManager(database_path)
    database.save_match(95, love_score=95)
    for score in range(60, 66):
        database.save_match(score, love_score=score)

    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)
    assert not app.exception
    assert any("7 saved matches" in item.value for item in app.caption)
    assert "Name connection" in {metric.label for metric in app.metric}
    assert "Overall compatibility" not in {
        metric.label for metric in app.metric
    }

    app.button(key="history_next").click().run(timeout=45)
    assert not app.exception
    assert any("Page 2 of 2" in item.value for item in app.caption)

    app.text_input(key="history_search_query").set_value("95")
    app.form_submit_button(key="history_search_submit").click().run(
        timeout=45
    )
    assert not app.exception
    assert any("1 saved match" in item.value for item in app.caption)
    assert any("Page 1 of 1" in item.value for item in app.caption)


def test_match_history_marks_legacy_vedic_scores_as_legacy(
    tmp_path,
    monkeypatch,
):
    database_path = tmp_path / "legacy-history-test.db"
    monkeypatch.setenv("LOVESYNC_DB_PATH", str(database_path))
    DatabaseManager(database_path).save_match(81, zodiac_score=74)

    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run(timeout=45)

    assert not app.exception
    assert "Legacy compatibility score" in {
        metric.label for metric in app.metric
    }
