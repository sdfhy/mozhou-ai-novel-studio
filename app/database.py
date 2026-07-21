from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS novels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    genre TEXT NOT NULL DEFAULT '',
    premise TEXT NOT NULL DEFAULT '',
    story_outline TEXT NOT NULL DEFAULT '',
    volume_outline TEXT NOT NULL DEFAULT '',
    planned_ending TEXT NOT NULL DEFAULT '',
    style_guide TEXT NOT NULL DEFAULT '',
    writing_rules TEXT NOT NULL DEFAULT '',
    forbidden_patterns TEXT NOT NULL DEFAULT '',
    outline_mode TEXT NOT NULL DEFAULT 'hybrid',
    adult_mode INTEGER NOT NULL DEFAULT 0,
    adult_prompt TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '构思中',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    novel_id INTEGER NOT NULL REFERENCES novels(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT '',
    profile TEXT NOT NULL DEFAULT '',
    voice TEXT NOT NULL DEFAULT '',
    behavior_rules TEXT NOT NULL DEFAULT '',
    arc TEXT NOT NULL DEFAULT '',
    source_type TEXT NOT NULL DEFAULT 'author',
    source_chapter_id INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS world_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    novel_id INTEGER NOT NULL REFERENCES novels(id) ON DELETE CASCADE,
    category TEXT NOT NULL DEFAULT '世界规则',
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    is_locked INTEGER NOT NULL DEFAULT 1,
    visibility TEXT NOT NULL DEFAULT 'all',
    reveal_from_chapter INTEGER NOT NULL DEFAULT 1,
    source_type TEXT NOT NULL DEFAULT 'author',
    source_chapter_id INTEGER REFERENCES chapters(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    novel_id INTEGER NOT NULL REFERENCES novels(id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    goal TEXT NOT NULL DEFAULT '',
    outline TEXT NOT NULL DEFAULT '',
    internal_plan TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '草稿',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(novel_id, number)
);

CREATE TABLE IF NOT EXISTS outline_segments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    novel_id INTEGER NOT NULL REFERENCES novels(id) ON DELETE CASCADE,
    start_chapter INTEGER NOT NULL CHECK(start_chapter >= 1),
    end_chapter INTEGER NOT NULL CHECK(end_chapter >= start_chapter),
    title TEXT NOT NULL DEFAULT '',
    entry_state TEXT NOT NULL DEFAULT '',
    exit_state TEXT NOT NULL DEFAULT '',
    alignment_notes TEXT NOT NULL DEFAULT '',
    outline TEXT NOT NULL DEFAULT '',
    reveal_plan TEXT NOT NULL DEFAULT '',
    forbidden_reveals TEXT NOT NULL DEFAULT '',
    priority INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS memory_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    novel_id INTEGER NOT NULL REFERENCES novels(id) ON DELETE CASCADE,
    source_chapter_id INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
    source_chapter_number INTEGER,
    resolved_by_chapter_id INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
    kind TEXT NOT NULL DEFAULT '事件',
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    entities TEXT NOT NULL DEFAULT '[]',
    importance INTEGER NOT NULL DEFAULT 3 CHECK(importance BETWEEN 1 AND 5),
    status TEXT NOT NULL DEFAULT '有效',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS review_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_id INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
    model TEXT NOT NULL DEFAULT '',
    overall_score INTEGER NOT NULL DEFAULT 0,
    passed INTEGER NOT NULL DEFAULT 0,
    verdict TEXT NOT NULL DEFAULT '',
    strengths TEXT NOT NULL DEFAULT '[]',
    issues TEXT NOT NULL DEFAULT '[]',
    rewrite_brief TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chapter_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_id INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
    label TEXT NOT NULL DEFAULT '自动备份',
    title TEXT NOT NULL DEFAULT '',
    goal TEXT NOT NULL DEFAULT '',
    outline TEXT NOT NULL DEFAULT '',
    internal_plan TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '草稿',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_characters_novel ON characters(novel_id);
CREATE INDEX IF NOT EXISTS idx_world_entries_novel ON world_entries(novel_id);
CREATE INDEX IF NOT EXISTS idx_chapters_novel_number ON chapters(novel_id, number);
CREATE INDEX IF NOT EXISTS idx_outline_segments_novel_range
ON outline_segments(novel_id, start_chapter, end_chapter, priority DESC);
CREATE INDEX IF NOT EXISTS idx_memory_novel_status ON memory_items(novel_id, status);
CREATE INDEX IF NOT EXISTS idx_memory_source_chapter ON memory_items(source_chapter_id);
CREATE INDEX IF NOT EXISTS idx_reviews_chapter ON review_reports(chapter_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_versions_chapter ON chapter_versions(chapter_id, id DESC);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            self._ensure_columns(
                connection,
                "novels",
                {
                    "story_outline": "TEXT NOT NULL DEFAULT ''",
                    "volume_outline": "TEXT NOT NULL DEFAULT ''",
                    "planned_ending": "TEXT NOT NULL DEFAULT ''",
                    "writing_rules": "TEXT NOT NULL DEFAULT ''",
                    "forbidden_patterns": "TEXT NOT NULL DEFAULT ''",
                    "outline_mode": "TEXT NOT NULL DEFAULT 'hybrid'",
                    "adult_mode": "INTEGER NOT NULL DEFAULT 0",
                    "adult_prompt": "TEXT NOT NULL DEFAULT ''",
                },
            )
            self._ensure_columns(
                connection,
                "review_reports",
                {"passed": "INTEGER NOT NULL DEFAULT 0"},
            )
            self._ensure_columns(
                connection,
                "characters",
                {
                    "source_type": "TEXT NOT NULL DEFAULT 'author'",
                    "source_chapter_id": (
                        "INTEGER REFERENCES chapters(id) ON DELETE SET NULL"
                    ),
                },
            )
            self._ensure_columns(
                connection,
                "chapters",
                {"internal_plan": "TEXT NOT NULL DEFAULT ''"},
            )
            self._ensure_columns(
                connection,
                "memory_items",
                {
                    "resolved_by_chapter_id": (
                        "INTEGER REFERENCES chapters(id) ON DELETE SET NULL"
                    ),
                },
            )
            self._ensure_columns(
                connection,
                "outline_segments",
                {
                    "exit_state": "TEXT NOT NULL DEFAULT ''",
                    "alignment_notes": "TEXT NOT NULL DEFAULT ''",
                },
            )
            added_world_columns = self._ensure_columns(
                connection,
                "world_entries",
                {
                    "visibility": "TEXT NOT NULL DEFAULT 'all'",
                    "reveal_from_chapter": "INTEGER NOT NULL DEFAULT 1",
                    "source_type": "TEXT NOT NULL DEFAULT 'legacy'",
                    "source_chapter_id": (
                        "INTEGER REFERENCES chapters(id) ON DELETE CASCADE"
                    ),
                },
            )
            if "source_type" in added_world_columns:
                # Older unlocked rows were primarily AI suggestions. Keep them
                # visible to the author, but stop sending them to any model
                # until the author explicitly approves them.
                connection.execute(
                    """UPDATE world_entries
                    SET source_type='legacy_ai', visibility='author'
                    WHERE is_locked=0"""
                )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS idx_world_entries_source_chapter
                ON world_entries(source_chapter_id)"""
            )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS idx_characters_source_chapter
                ON characters(source_chapter_id)"""
            )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS idx_memory_resolved_by_chapter
                ON memory_items(resolved_by_chapter_id)"""
            )
            self._ensure_columns(
                connection,
                "chapter_versions",
                {"internal_plan": "TEXT NOT NULL DEFAULT ''"},
            )

    @staticmethod
    def _ensure_columns(
        connection: sqlite3.Connection, table: str, columns: dict[str, str]
    ) -> set[str]:
        existing = {
            row[1] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
        }
        added: set[str] = set()
        for name, definition in columns.items():
            if name not in existing:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
                added.add(name)
        return added

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
