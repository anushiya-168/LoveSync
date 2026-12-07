from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from components.dashboard import build_compatibility_report
from core.personality import PersonalityMatcher
from database.db_manager import DatabaseManager


def _matching_answers():
    return {
        question.question_id: "medium"
        for question in PersonalityMatcher().get_questions()
    }


def test_dashboard_report_integrates_all_compatibility_engines():
    answers = _matching_answers()

    report = build_compatibility_report(
        "Alex",
        "Jordan",
        date(1990, 3, 21),
        date(1992, 7, 23),
        answers,
        dict(answers),
    )

    assert 0 <= report.love["score"] <= 100
    assert 0 <= report.personality.score <= 100
    assert 0 <= report.zodiac.score <= 100
    assert report.insights.engine_scores == {
        "love": report.love["score"],
        "personality": report.personality.score,
        "zodiac": report.zodiac.score,
    }
    assert report.insights.overall_score is not None
    assert report.insights.strongest_areas
    assert report.insights.suggestions


def test_dashboard_report_propagates_invalid_personality_answers():
    answers = _matching_answers()
    del answers["q1"]

    with pytest.raises(ValueError, match="Missing personality answers"):
        build_compatibility_report(
            "Alex",
            "Jordan",
            date(1990, 3, 21),
            date(1992, 7, 23),
            answers,
            _matching_answers(),
        )


def test_streamlit_app_submits_and_saves_report(tmp_path, monkeypatch):
    database_path = tmp_path / "dashboard-test.db"
    monkeypatch.setenv("LOVESYNC_DB_PATH", str(database_path))
    app_path = Path(__file__).parents[1] / "app.py"

    app = AppTest.from_file(str(app_path)).run(timeout=45)
    assert not app.exception
    assert any(
        "Continue to the questionnaire" in element.label
        for element in app.form_submit_button
    )

    app.text_input[0].set_value("Alex")
    app.text_input[1].set_value("Jordan")
    app.form_submit_button[0].click().run(timeout=45)
    assert not app.exception
    assert len(app.segmented_control) == 24

    app.segmented_control[0].set_value("medium").run(timeout=45)
    assert any("23 more answers" in item.value for item in app.info)
    for answer in app.segmented_control:
        answer.set_value("medium")
    app.run(timeout=45)
    app.button(key="analyze_compatibility").click().run(timeout=45)

    assert not app.exception
    assert {metric.label for metric in app.metric} >= {
        "Overall compatibility",
        "Name connection",
        "Personality",
        "Zodiac",
    }
    assert app.success
    assert len(app.download_button) == 1
    history = DatabaseManager(database_path).get_history()
    assert len(history) == 1
    assert all(
        history[0][field] == score
        for field, score in (
            (
                "love_score",
                app.session_state["compatibility_bundle"].love["score"],
            ),
            (
                "personality_score",
                app.session_state["compatibility_bundle"].personality.score,
            ),
            (
                "zodiac_score",
                app.session_state["compatibility_bundle"].zodiac.score,
            ),
        )
    )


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
