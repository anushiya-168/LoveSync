import sqlite3

import pytest

from database.db_manager import DatabaseManager, DatabaseManagerError


@pytest.fixture
def database(tmp_path):
    return DatabaseManager(tmp_path / "lovesync-test.db")


def test_initializes_matches_table(tmp_path):
    db_path = tmp_path / "nested" / "history.db"
    manager = DatabaseManager(db_path)

    assert db_path.exists()
    assert manager.get_history() == []


def test_save_and_get_match(database):
    match_id = database.save_match(
        82,
        love_score=90,
        personality_score=75,
        zodiac_score=81,
    )

    saved = database.get_match_by_id(match_id)

    assert saved is not None
    assert saved["id"] == match_id
    assert saved["overall_score"] == 82
    assert saved["love_score"] == 90
    assert saved["personality_score"] == 75
    assert saved["zodiac_score"] == 81
    assert saved["created_at"].endswith("+00:00")


def test_save_allows_partial_component_scores(database):
    match_id = database.save_match(64, personality_score=64)

    saved = database.get_match_by_id(match_id)

    assert saved is not None
    assert saved["overall_score"] == 64
    assert saved["love_score"] is None
    assert saved["personality_score"] == 64
    assert saved["zodiac_score"] is None


def test_history_is_newest_first_and_supports_pagination(database):
    ids = [
        database.save_match(score)
        for score in (40, 60, 80, 90)
    ]

    history = database.get_history()
    page = database.get_history(limit=2, offset=1)
    offset_only = database.get_history(offset=2)

    assert [row["id"] for row in history] == list(reversed(ids))
    assert [row["id"] for row in page] == [ids[2], ids[1]]
    assert [row["id"] for row in offset_only] == [ids[1], ids[0]]


def test_get_match_by_id_returns_none_for_unknown_id(database):
    assert database.get_match_by_id(42) is None


def test_delete_match_reports_result(database):
    match_id = database.save_match(72)

    assert database.delete_match(match_id) is True
    assert database.delete_match(match_id) is False
    assert database.get_match_by_id(match_id) is None


def test_clear_history_returns_deleted_count(database):
    database.save_match(25)
    database.save_match(50)

    assert database.clear_history() == 2
    assert database.clear_history() == 0
    assert database.get_history() == []


@pytest.mark.parametrize(
    ("score", "error"),
    [
        (True, TypeError),
        ("80", TypeError),
        (-1, ValueError),
        (101, ValueError),
    ],
)
def test_save_rejects_invalid_overall_score(database, score, error):
    with pytest.raises(error):
        database.save_match(score)


@pytest.mark.parametrize(
    ("field", "score", "error"),
    [
        ("love_score", False, TypeError),
        ("personality_score", 100.1, TypeError),
        ("zodiac_score", -1, ValueError),
        ("love_score", 101, ValueError),
    ],
)
def test_save_rejects_invalid_component_score(database, field, score, error):
    with pytest.raises(error):
        database.save_match(80, **{field: score})


@pytest.mark.parametrize(
    ("limit", "offset", "error"),
    [
        (0, 0, ValueError),
        (-1, 0, ValueError),
        ("2", 0, TypeError),
        (1, -1, ValueError),
        (1, True, TypeError),
    ],
)
def test_history_rejects_invalid_pagination(
    database, limit, offset, error
):
    with pytest.raises(error):
        database.get_history(limit=limit, offset=offset)


@pytest.mark.parametrize("match_id", [0, -1])
def test_id_methods_reject_nonpositive_ids(database, match_id):
    with pytest.raises(ValueError):
        database.get_match_by_id(match_id)
    with pytest.raises(ValueError):
        database.delete_match(match_id)


@pytest.mark.parametrize("match_id", [True, "1", 1.5])
def test_id_methods_reject_invalid_id_types(database, match_id):
    with pytest.raises(TypeError):
        database.get_match_by_id(match_id)
    with pytest.raises(TypeError):
        database.delete_match(match_id)


def test_sql_is_parameterized_and_does_not_store_names(database):
    unusual_input = "0); DROP TABLE matches; --"
    with pytest.raises(TypeError):
        database.save_match(unusual_input)

    database.save_match(77)
    with sqlite3.connect(database.db_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(matches)")
        }
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert "matches" in tables
    assert "overall_score" in columns
    assert "name" not in columns
    assert "birth_date" not in columns


def test_database_errors_are_wrapped_clearly(tmp_path):
    db_path = tmp_path / "not-a-database"
    db_path.mkdir()

    manager = DatabaseManager.__new__(DatabaseManager)
    manager.db_path = db_path
    manager.timeout = 0.01

    with pytest.raises(DatabaseManagerError, match="SQLite database"):
        manager.get_history()


@pytest.mark.parametrize(
    ("path", "timeout", "error"),
    [
        ("", 5, ValueError),
        (":memory:", 5, ValueError),
        ("valid.db", 0, ValueError),
        ("valid.db", True, TypeError),
    ],
)
def test_constructor_rejects_invalid_settings(
    tmp_path, path, timeout, error
):
    if path == "valid.db":
        path = tmp_path / path
    with pytest.raises(error):
        DatabaseManager(path, timeout=timeout)
