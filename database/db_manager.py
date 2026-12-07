"""SQLite persistence for LoveSync compatibility match scores."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Union


DatabasePath = Union[str, os.PathLike]


class DatabaseManagerError(RuntimeError):
    """Raised when a LoveSync database operation cannot be completed."""


class DatabaseManager:
    """Manage a local SQLite history of aggregate match scores.

    Only scores and a UTC creation timestamp are persisted. Participant names,
    dates of birth, personality answers, and free-text insights are
    intentionally excluded.
    """

    _SCHEMA = """
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            overall_score INTEGER NOT NULL
                CHECK (overall_score BETWEEN 0 AND 100),
            love_score INTEGER
                CHECK (love_score IS NULL OR love_score BETWEEN 0 AND 100),
            personality_score INTEGER
                CHECK (
                    personality_score IS NULL
                    OR personality_score BETWEEN 0 AND 100
                ),
            zodiac_score INTEGER
                CHECK (zodiac_score IS NULL OR zodiac_score BETWEEN 0 AND 100)
        )
    """

    def __init__(
        self,
        db_path: DatabasePath = "lovesync.db",
        timeout: float = 5.0,
    ) -> None:
        """Create the database file and initialize its schema.

        Args:
            db_path: Filesystem path for the SQLite database.
            timeout: Seconds to wait for a locked database before failing.

        Raises:
            TypeError: If the path or timeout has an invalid type.
            ValueError: If the path or timeout is invalid.
            DatabaseManagerError: If SQLite cannot initialize the database.
        """
        if not isinstance(db_path, (str, os.PathLike)):
            raise TypeError("Database path must be a string or path-like value.")
        path_text = os.fspath(db_path)
        if not isinstance(path_text, str):
            raise TypeError("Database path must resolve to a string.")
        if not path_text.strip():
            raise ValueError("Database path cannot be empty.")
        if path_text == ":memory:":
            raise ValueError(
                "Use a file path; per-operation connections do not preserve "
                "an in-memory database."
            )
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise TypeError("Database timeout must be a number.")
        if timeout <= 0:
            raise ValueError("Database timeout must be greater than zero.")

        self.db_path = Path(path_text).expanduser()
        self.timeout = float(timeout)
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with self._connection() as connection:
                connection.execute(self._SCHEMA)
        except OSError as exc:
            raise DatabaseManagerError(
                "Unable to create the database directory."
            ) from exc

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Open, transact, and close one database connection."""
        connection: Optional[sqlite3.Connection] = None
        try:
            connection = sqlite3.connect(
                str(self.db_path),
                timeout=self.timeout,
            )
            connection.row_factory = sqlite3.Row
            with connection:
                yield connection
        except sqlite3.Error as exc:
            raise DatabaseManagerError(
                "SQLite database operation failed."
            ) from exc
        finally:
            if connection is not None:
                connection.close()

    @staticmethod
    def _validate_score(score: Optional[int], field: str) -> None:
        """Validate a required or optional compatibility score."""
        if score is None:
            return
        if isinstance(score, bool) or not isinstance(score, int):
            raise TypeError(f"{field} must be an integer score.")
        if not 0 <= score <= 100:
            raise ValueError(f"{field} must be between 0 and 100.")

    @staticmethod
    def _validate_id(match_id: int) -> None:
        """Validate a persisted match identifier."""
        if isinstance(match_id, bool) or not isinstance(match_id, int):
            raise TypeError("Match ID must be an integer.")
        if match_id <= 0:
            raise ValueError("Match ID must be a positive integer.")

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, object]:
        """Convert a result row to a plain dictionary."""
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "overall_score": row["overall_score"],
            "love_score": row["love_score"],
            "personality_score": row["personality_score"],
            "zodiac_score": row["zodiac_score"],
        }

    def save_match(
        self,
        overall_score: int,
        *,
        love_score: Optional[int] = None,
        personality_score: Optional[int] = None,
        zodiac_score: Optional[int] = None,
    ) -> int:
        """Save a compatibility score summary and return its row ID.

        Component scores are optional, allowing callers to persist partial
        results. No names, birth dates, answers, or narrative text are stored.
        """
        scores = {
            "overall_score": overall_score,
            "love_score": love_score,
            "personality_score": personality_score,
            "zodiac_score": zodiac_score,
        }
        for field, score in scores.items():
            if field == "overall_score" and score is None:
                raise TypeError("overall_score is required.")
            self._validate_score(score, field)

        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            with self._connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO matches (
                        created_at,
                        overall_score,
                        love_score,
                        personality_score,
                        zodiac_score
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        created_at,
                        overall_score,
                        love_score,
                        personality_score,
                        zodiac_score,
                    ),
                )
                return int(cursor.lastrowid)
        except DatabaseManagerError:
            raise

    def get_history(
        self,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[Dict[str, object]]:
        """Return match history, newest first, with optional pagination."""
        if limit is not None:
            if isinstance(limit, bool) or not isinstance(limit, int):
                raise TypeError("History limit must be an integer.")
            if limit <= 0:
                raise ValueError("History limit must be greater than zero.")
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise TypeError("History offset must be an integer.")
        if offset < 0:
            raise ValueError("History offset cannot be negative.")

        query = """
            SELECT id, created_at, overall_score, love_score,
                   personality_score, zodiac_score
            FROM matches
            ORDER BY created_at DESC, id DESC
        """
        parameters = ()
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            parameters = (limit, offset)
        elif offset:
            query += " LIMIT -1 OFFSET ?"
            parameters = (offset,)

        with self._connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def get_match_by_id(self, match_id: int) -> Optional[Dict[str, object]]:
        """Return one match by ID, or ``None`` if it does not exist."""
        self._validate_id(match_id)
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id, created_at, overall_score, love_score,
                       personality_score, zodiac_score
                FROM matches
                WHERE id = ?
                """,
                (match_id,),
            ).fetchone()
        return self._row_to_dict(row) if row is not None else None

    def delete_match(self, match_id: int) -> bool:
        """Delete a match by ID and report whether a row was removed."""
        self._validate_id(match_id)
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM matches WHERE id = ?",
                (match_id,),
            )
        return cursor.rowcount > 0

    def clear_history(self) -> int:
        """Delete all saved matches and return the number of rows removed."""
        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM matches")
        return cursor.rowcount