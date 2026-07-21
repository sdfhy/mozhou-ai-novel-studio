from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from .database import Database
from .services.outline_context import compile_outline_context, public_outline_context


TABLE_FIELDS = {
    "novels": (
        "title", "genre", "premise", "story_outline", "volume_outline",
        "planned_ending", "style_guide", "writing_rules", "forbidden_patterns",
        "outline_mode", "adult_mode", "adult_prompt", "status",
    ),
    "characters": (
        "name", "role", "profile", "voice", "behavior_rules", "arc",
        "source_type", "source_chapter_id",
    ),
    "world_entries": (
        "category", "title", "content", "is_locked", "visibility",
        "reveal_from_chapter", "source_type", "source_chapter_id",
    ),
    "outline_segments": (
        "start_chapter", "end_chapter", "title", "entry_state", "exit_state",
        "alignment_notes", "outline", "reveal_plan", "forbidden_reveals",
        "priority",
    ),
    "chapters": (
        "number", "title", "goal", "outline", "internal_plan",
        "content", "summary", "status",
    ),
}

FIELD_DEFAULTS: dict[str, Any] = {
    "adult_mode": 0,
    "outline_mode": "hybrid",
    "is_locked": 1,
    "visibility": "all",
    "reveal_from_chapter": 1,
    "source_type": "author",
    "source_chapter_id": None,
    "start_chapter": 1,
    "end_chapter": 1,
    "priority": 0,
}


class NotFoundError(LookupError):
    pass


class ChapterRollbackError(RuntimeError):
    pass


class Repository:
    def __init__(self, database: Database):
        self.database = database

    @staticmethod
    def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
        return dict(row) if row else None

    def list_novels(self) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """SELECT n.*,
                (SELECT COUNT(*) FROM characters c WHERE c.novel_id=n.id) character_count,
                (SELECT COUNT(*) FROM chapters ch WHERE ch.novel_id=n.id) chapter_count
                FROM novels n ORDER BY n.updated_at DESC, n.id DESC"""
            ).fetchall()
        return [dict(row) for row in rows]

    def get_novel(self, novel_id: int) -> dict[str, Any]:
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM novels WHERE id=?", (novel_id,)).fetchone()
        if not row:
            raise NotFoundError("小说不存在")
        return dict(row)

    def create(self, table: str, data: dict[str, Any], novel_id: int | None = None) -> dict[str, Any]:
        fields = TABLE_FIELDS[table]
        values = [data.get(field, FIELD_DEFAULTS.get(field, "")) for field in fields]
        columns = list(fields)
        if novel_id is not None:
            columns.insert(0, "novel_id")
            values.insert(0, novel_id)
        placeholders = ", ".join("?" for _ in columns)
        with self.database.connect() as connection:
            cursor = connection.execute(
                f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", values
            )
            item_id = cursor.lastrowid
            row = connection.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
        return dict(row)

    def update(self, table: str, item_id: int, data: dict[str, Any]) -> dict[str, Any]:
        fields = TABLE_FIELDS[table]
        values = [data.get(field, FIELD_DEFAULTS.get(field, "")) for field in fields]
        assignments = ", ".join(f"{field}=?" for field in fields)
        with self.database.connect() as connection:
            cursor = connection.execute(
                f"UPDATE {table} SET {assignments}, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (*values, item_id),
            )
            if not cursor.rowcount:
                raise NotFoundError("记录不存在")
            row = connection.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
        return dict(row)

    def patch(self, table: str, item_id: int, **changes: Any) -> dict[str, Any]:
        allowed = set(TABLE_FIELDS[table])
        invalid = set(changes) - allowed
        if invalid:
            raise ValueError(f"不允许修改字段: {', '.join(invalid)}")
        assignments = ", ".join(f"{field}=?" for field in changes)
        with self.database.connect() as connection:
            cursor = connection.execute(
                f"UPDATE {table} SET {assignments}, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (*changes.values(), item_id),
            )
            if not cursor.rowcount:
                raise NotFoundError("记录不存在")
            row = connection.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
        return dict(row)

    def delete(self, table: str, item_id: int) -> None:
        with self.database.connect() as connection:
            cursor = connection.execute(f"DELETE FROM {table} WHERE id=?", (item_id,))
            if not cursor.rowcount:
                raise NotFoundError("记录不存在")

    def list_for_novel(self, table: str, novel_id: int) -> list[dict[str, Any]]:
        if table == "chapters":
            order = "number ASC"
        elif table == "outline_segments":
            order = "start_chapter ASC, end_chapter ASC, priority DESC, id ASC"
        else:
            order = "id ASC"
        with self.database.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM {table} WHERE novel_id=? ORDER BY {order}", (novel_id,)
            ).fetchall()
        return [dict(row) for row in rows]

    def get(self, table: str, item_id: int) -> dict[str, Any]:
        with self.database.connect() as connection:
            row = connection.execute(f"SELECT * FROM {table} WHERE id=?", (item_id,)).fetchone()
        if not row:
            raise NotFoundError("记录不存在")
        return dict(row)

    def context_for_chapter(self, chapter_id: int) -> dict[str, Any]:
        chapter = self.get("chapters", chapter_id)
        novel_id = chapter["novel_id"]
        chapters = self.list_for_novel("chapters", novel_id)
        previous = [item for item in chapters if item["number"] < chapter["number"]]
        characters = [
            item
            for item in self.list_for_novel("characters", novel_id)
            if not (
                item.get("source_type") == "chapter_ai"
                and item.get("source_chapter_id") == chapter_id
            )
        ]
        query = " ".join(
            str(chapter.get(field, "")) for field in ("title", "goal", "outline")
        )
        novel = self.get_novel(novel_id)
        outline_context = compile_outline_context(
            novel,
            self.list_for_novel("outline_segments", novel_id),
            chapter["number"],
        )
        return {
            "novel": novel,
            "characters": characters,
            "world_entries": self.world_entries_for_chapter(
                novel_id, chapter["number"], audience="writer"
            ),
            "planner_world_entries": self.world_entries_for_chapter(
                novel_id, chapter["number"], audience="planner"
            ),
            "outline_context": outline_context,
            "chapter": chapter,
            "previous_chapters": previous[-8:],
            "relevant_memories": self.search_memories(
                novel_id, query, limit=18, before_chapter_number=chapter["number"]
            ),
            "hard_continuity_memories": self.hard_continuity_memories(
                novel_id, before_chapter_number=chapter["number"]
            ),
            "stable_character_traits": self.stable_character_traits(
                novel_id, before_chapter_number=chapter["number"]
            ),
            "pending_character_observations": self.pending_character_observations(
                novel_id, before_chapter_number=chapter["number"]
            ),
        }

    def context_for_novel(self, novel_id: int) -> dict[str, Any]:
        return {
            "novel": self.get_novel(novel_id),
            "characters": self.list_for_novel("characters", novel_id),
            "world_entries": self.list_for_novel("world_entries", novel_id),
            "stable_character_traits": self.stable_character_traits(novel_id),
        }

    def context_for_detail_outline(self, novel_id: int) -> dict[str, Any]:
        """Privileged author-side context used only to compile a range plan."""

        return {
            "novel": self.get_novel(novel_id),
            "characters": self.list_for_novel("characters", novel_id),
            "world_entries": self.list_for_novel("world_entries", novel_id),
            "outline_segments": self.list_for_novel(
                "outline_segments", novel_id
            ),
            "chapters": self.list_for_novel("chapters", novel_id),
        }

    def context_for_next_chapter(
        self, novel_id: int, chapter_number: int, goal: str
    ) -> dict[str, Any]:
        novel = self.get_novel(novel_id)
        chapters = self.list_for_novel("chapters", novel_id)
        return {
            "novel": novel,
            "characters": self.list_for_novel("characters", novel_id),
            "world_entries": self.world_entries_for_chapter(
                novel_id, chapter_number, audience="writer"
            ),
            "planner_world_entries": self.world_entries_for_chapter(
                novel_id, chapter_number, audience="planner"
            ),
            "outline_context": compile_outline_context(
                novel,
                self.list_for_novel("outline_segments", novel_id),
                chapter_number,
            ),
            "chapter": {"number": chapter_number, "goal": goal, "outline": ""},
            "previous_chapters": chapters[-8:],
            "relevant_memories": self.search_memories(
                novel_id, goal, limit=18, before_chapter_number=chapter_number
            ),
            "hard_continuity_memories": self.hard_continuity_memories(
                novel_id, before_chapter_number=chapter_number
            ),
            "stable_character_traits": self.stable_character_traits(
                novel_id, before_chapter_number=chapter_number
            ),
            "pending_character_observations": self.pending_character_observations(
                novel_id, before_chapter_number=chapter_number
            ),
        }

    def outline_context_preview(
        self, novel_id: int, chapter_number: int
    ) -> dict[str, Any]:
        novel = self.get_novel(novel_id)
        compiled = compile_outline_context(
            novel,
            self.list_for_novel("outline_segments", novel_id),
            chapter_number,
        )
        preview = public_outline_context(compiled)
        preview["planner_world_entries"] = [
            {"id": item["id"], "title": item["title"]}
            for item in self.world_entries_for_chapter(
                novel_id, chapter_number, audience="planner"
            )
        ]
        preview["writer_world_entries"] = [
            {"id": item["id"], "title": item["title"]}
            for item in self.world_entries_for_chapter(
                novel_id, chapter_number, audience="writer"
            )
        ]
        return preview

    def world_entries_for_chapter(
        self, novel_id: int, chapter_number: int, *, audience: str
    ) -> list[dict[str, Any]]:
        rows = self.list_for_novel("world_entries", novel_id)
        visible: list[dict[str, Any]] = []
        for item in rows:
            scope = str(item.get("visibility") or "all")
            reveal_from = max(1, int(item.get("reveal_from_chapter") or 1))
            if reveal_from > chapter_number or scope == "author":
                continue
            if audience == "planner":
                if scope in {"all", "planner"}:
                    visible.append(item)
            elif scope == "all":
                visible.append(item)
        return visible

    def ensure_character(
        self,
        novel_id: int,
        data: dict[str, Any],
        *,
        source_type: str = "outline_ai",
        source_chapter_id: int | None = None,
    ) -> dict[str, Any] | None:
        name = str(data.get("name", "")).strip()
        if not name:
            return None
        with self.database.connect() as connection:
            existing = connection.execute(
                "SELECT * FROM characters WHERE novel_id=? AND name=? ORDER BY id LIMIT 1",
                (novel_id, name),
            ).fetchone()
        if existing:
            return dict(existing)
        normalized = {
            "name": name,
            "role": str(data.get("role", "")).strip(),
            "profile": str(data.get("profile", "")).strip(),
            "voice": str(data.get("voice", "")).strip(),
            "behavior_rules": str(data.get("behavior_rules", "")).strip(),
            "arc": str(data.get("arc", "")).strip(),
            "source_type": source_type,
            "source_chapter_id": source_chapter_id,
        }
        return self.create("characters", normalized, novel_id)

    def ensure_world_rule(
        self,
        novel_id: int,
        data: dict[str, Any],
        *,
        visibility: str = "author",
        reveal_from_chapter: int = 1,
        source_type: str = "outline_ai",
        source_chapter_id: int | None = None,
    ) -> dict[str, Any] | None:
        title = str(data.get("title", "")).strip()
        content = str(data.get("content", "")).strip()
        if not title or not content:
            return None
        with self.database.connect() as connection:
            existing = connection.execute(
                "SELECT * FROM world_entries WHERE novel_id=? AND title=? ORDER BY id LIMIT 1",
                (novel_id, title),
            ).fetchone()
        if existing:
            existing_item = dict(existing)
            if (
                source_type == "chapter_ai"
                and not bool(existing_item.get("is_locked"))
                and existing_item.get("source_type")
                in {"outline_ai", "legacy_ai"}
            ):
                return self.patch(
                    "world_entries",
                    existing_item["id"],
                    category=(
                        str(data.get("category", "世界规则")).strip()
                        or "世界规则"
                    ),
                    title=title,
                    content=content,
                    is_locked=0,
                    visibility="all",
                    reveal_from_chapter=max(1, int(reveal_from_chapter)),
                    source_type="chapter_ai",
                    source_chapter_id=source_chapter_id,
                )
            return existing_item
        normalized = {
            "category": str(data.get("category", "世界规则")).strip() or "世界规则",
            "title": title,
            "content": content,
            "is_locked": False,
            "visibility": visibility,
            "reveal_from_chapter": max(1, int(reveal_from_chapter)),
            "source_type": source_type,
            "source_chapter_id": source_chapter_id,
        }
        return self.create("world_entries", normalized, novel_id)

    def delete_derived_world_entries(self, source_chapter_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """DELETE FROM world_entries
                WHERE source_chapter_id=? AND source_type='chapter_ai'""",
                (source_chapter_id,),
            )

    def delete_derived_characters(self, source_chapter_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """DELETE FROM characters
                WHERE source_chapter_id=? AND source_type='chapter_ai'""",
                (source_chapter_id,),
            )

    @staticmethod
    def _memory_terms(text: str) -> set[str]:
        text = text.lower()
        terms = set(re.findall(r"[a-z0-9_]{2,}|[\u4e00-\u9fff]{2,}", text))
        for block in re.findall(r"[\u4e00-\u9fff]{2,}", text):
            terms.update(block[index : index + 2] for index in range(len(block) - 1))
        return terms

    def list_memories(self, novel_id: int, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM memory_items WHERE novel_id=?"
        params: list[Any] = [novel_id]
        if status:
            sql += " AND status=?"
            params.append(status)
        sql += " ORDER BY importance DESC, COALESCE(source_chapter_number, 0) DESC, id DESC"
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [self._decode_memory(dict(row)) for row in rows]

    def list_character_observations(
        self, novel_id: int, before_chapter_number: int | None = None
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM memory_items WHERE novel_id=? AND kind='人物习惯'"
        params: list[Any] = [novel_id]
        if before_chapter_number is not None:
            sql += " AND (source_chapter_number IS NULL OR source_chapter_number < ?)"
            params.append(before_chapter_number)
        sql += " ORDER BY COALESCE(source_chapter_number, 0), id"
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [self._decode_memory(dict(row)) for row in rows]

    @staticmethod
    def _stable_observation_titles(rows: list[dict[str, Any]]) -> set[str]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for item in rows:
            title = str(item.get("title", "")).strip()
            if title:
                grouped.setdefault(title, []).append(item)
        stable: set[str] = set()
        for title, items in grouped.items():
            explicit = any(str(item.get("status", "")) == "有效" for item in items)
            source_chapters = {
                item.get("source_chapter_id")
                for item in items
                if item.get("source_chapter_id") is not None
            }
            if explicit or len(source_chapters) >= 2:
                stable.add(title)
        return stable

    def stable_character_traits(
        self, novel_id: int, before_chapter_number: int | None = None
    ) -> list[dict[str, Any]]:
        rows = self.list_character_observations(novel_id, before_chapter_number)
        stable_titles = self._stable_observation_titles(rows)
        result: list[dict[str, Any]] = []
        for title in sorted(stable_titles):
            evidence = [item for item in rows if item.get("title") == title]
            chosen = next(
                (item for item in reversed(evidence) if item.get("status") == "有效"),
                evidence[-1],
            )
            parts = title.split("｜", 2)
            character = parts[0] if parts else (chosen.get("entities") or [""])[0]
            result.append({
                "character": character,
                "trait_type": parts[1] if len(parts) > 1 else "人物习惯",
                "trait_key": parts[2] if len(parts) > 2 else title,
                "content": chosen.get("content", ""),
                "evidence_count": len({
                    item.get("source_chapter_id") for item in evidence
                    if item.get("source_chapter_id") is not None
                }),
                "memory_ids": [item.get("id") for item in evidence],
            })
        return result

    def pending_character_observations(
        self, novel_id: int, before_chapter_number: int | None = None
    ) -> list[dict[str, Any]]:
        rows = self.list_character_observations(novel_id, before_chapter_number)
        stable_titles = self._stable_observation_titles(rows)
        return [
            item for item in rows
            if item.get("status") == "候选" and item.get("title") not in stable_titles
        ]

    @staticmethod
    def _decode_memory(item: dict[str, Any]) -> dict[str, Any]:
        try:
            item["entities"] = json.loads(item.get("entities") or "[]")
        except (json.JSONDecodeError, TypeError):
            item["entities"] = []
        return item

    def create_memory(
        self,
        novel_id: int,
        data: dict[str, Any],
        *,
        source_chapter_id: int | None = None,
        source_chapter_number: int | None = None,
    ) -> dict[str, Any]:
        values = (
            novel_id,
            source_chapter_id,
            source_chapter_number,
            data.get("kind", "事件"),
            data.get("title", ""),
            data.get("content", ""),
            json.dumps(data.get("entities", []), ensure_ascii=False),
            int(data.get("importance", 3)),
            data.get("status", "有效"),
        )
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO memory_items
                (novel_id, source_chapter_id, source_chapter_number, kind, title, content, entities, importance, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                values,
            )
            row = connection.execute(
                "SELECT * FROM memory_items WHERE id=?", (cursor.lastrowid,)
            ).fetchone()
        return self._decode_memory(dict(row))

    def update_memory(self, item_id: int, data: dict[str, Any]) -> dict[str, Any]:
        values = (
            data.get("kind", "事件"),
            data.get("title", ""),
            data.get("content", ""),
            json.dumps(data.get("entities", []), ensure_ascii=False),
            int(data.get("importance", 3)),
            data.get("status", "有效"),
            item_id,
        )
        with self.database.connect() as connection:
            cursor = connection.execute(
                """UPDATE memory_items SET kind=?, title=?, content=?, entities=?, importance=?, status=?,
                resolved_by_chapter_id=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                values,
            )
            if not cursor.rowcount:
                raise NotFoundError("记忆不存在")
            row = connection.execute("SELECT * FROM memory_items WHERE id=?", (item_id,)).fetchone()
        return self._decode_memory(dict(row))

    def replace_chapter_memories(self, chapter_id: int, memories: list[dict[str, Any]]) -> list[dict[str, Any]]:
        chapter = self.get("chapters", chapter_id)
        novel_id = chapter["novel_id"]
        with self.database.connect() as connection:
            connection.execute("DELETE FROM memory_items WHERE source_chapter_id=?", (chapter_id,))
            for item in memories:
                connection.execute(
                    """INSERT INTO memory_items
                    (novel_id, source_chapter_id, source_chapter_number, kind, title, content, entities, importance, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        novel_id,
                        chapter_id,
                        chapter["number"],
                        item.get("kind", "事件"),
                        item.get("title", "未命名记忆"),
                        item.get("content", ""),
                        json.dumps(item.get("entities", []), ensure_ascii=False),
                        max(1, min(5, int(item.get("importance", 3)))),
                        item.get("status", "有效"),
                    ),
                )
        return [item for item in self.list_memories(novel_id) if item["source_chapter_id"] == chapter_id]

    def resolve_memories(
        self,
        novel_id: int,
        memory_ids: list[int],
        *,
        resolved_by_chapter_id: int | None = None,
    ) -> None:
        parsed_ids: set[int] = set()
        for item_id in memory_ids:
            try:
                parsed = int(item_id)
            except (TypeError, ValueError):
                continue
            if parsed > 0:
                parsed_ids.add(parsed)
        valid_ids = sorted(parsed_ids)
        if not valid_ids:
            return
        placeholders = ", ".join("?" for _ in valid_ids)
        with self.database.connect() as connection:
            connection.execute(
                f"""UPDATE memory_items
                SET status='已解决', resolved_by_chapter_id=?,
                    updated_at=CURRENT_TIMESTAMP
                WHERE novel_id=? AND status='有效'
                  AND id IN ({placeholders})""",
                (resolved_by_chapter_id, novel_id, *valid_ids),
            )

    @staticmethod
    def _clear_chapter_effects(
        connection: sqlite3.Connection, chapter_id: int
    ) -> dict[str, int]:
        """Remove only state derived from one chapter and reopen facts it resolved."""

        counts = {
            "memories": connection.execute(
                "SELECT COUNT(*) FROM memory_items WHERE source_chapter_id=?",
                (chapter_id,),
            ).fetchone()[0],
            "world_entries": connection.execute(
                """SELECT COUNT(*) FROM world_entries
                WHERE source_chapter_id=? AND source_type='chapter_ai'""",
                (chapter_id,),
            ).fetchone()[0],
            "characters": connection.execute(
                """SELECT COUNT(*) FROM characters
                WHERE source_chapter_id=? AND source_type='chapter_ai'""",
                (chapter_id,),
            ).fetchone()[0],
            "reopened_memories": connection.execute(
                """SELECT COUNT(*) FROM memory_items
                WHERE resolved_by_chapter_id=?""",
                (chapter_id,),
            ).fetchone()[0],
        }
        connection.execute(
            """UPDATE memory_items
            SET status='有效', resolved_by_chapter_id=NULL,
                updated_at=CURRENT_TIMESTAMP
            WHERE resolved_by_chapter_id=?""",
            (chapter_id,),
        )
        connection.execute(
            "DELETE FROM memory_items WHERE source_chapter_id=?",
            (chapter_id,),
        )
        connection.execute(
            """DELETE FROM world_entries
            WHERE source_chapter_id=? AND source_type='chapter_ai'""",
            (chapter_id,),
        )
        connection.execute(
            """DELETE FROM characters
            WHERE source_chapter_id=? AND source_type='chapter_ai'""",
            (chapter_id,),
        )
        return counts

    def clear_chapter_effects(self, chapter_id: int) -> dict[str, int]:
        self.get("chapters", chapter_id)
        with self.database.connect() as connection:
            return self._clear_chapter_effects(connection, chapter_id)

    def chapter_rollback_preview(self, chapter_id: int) -> dict[str, Any]:
        chapter = self.get("chapters", chapter_id)
        with self.database.connect() as connection:
            later = connection.execute(
                """SELECT id, number, title FROM chapters
                WHERE novel_id=? AND number>? ORDER BY number""",
                (chapter["novel_id"], chapter["number"]),
            ).fetchall()
            memories = connection.execute(
                """SELECT id, title FROM memory_items
                WHERE source_chapter_id=? ORDER BY id""",
                (chapter_id,),
            ).fetchall()
            world_entries = connection.execute(
                """SELECT id, title FROM world_entries
                WHERE source_chapter_id=? AND source_type='chapter_ai'
                ORDER BY id""",
                (chapter_id,),
            ).fetchall()
            characters = connection.execute(
                """SELECT id, name FROM characters
                WHERE source_chapter_id=? AND source_type='chapter_ai'
                ORDER BY id""",
                (chapter_id,),
            ).fetchall()
            reopened = connection.execute(
                """SELECT id, title FROM memory_items
                WHERE resolved_by_chapter_id=? ORDER BY id""",
                (chapter_id,),
            ).fetchall()
            review_count = connection.execute(
                "SELECT COUNT(*) FROM review_reports WHERE chapter_id=?",
                (chapter_id,),
            ).fetchone()[0]
            version_count = connection.execute(
                "SELECT COUNT(*) FROM chapter_versions WHERE chapter_id=?",
                (chapter_id,),
            ).fetchone()[0]
        return {
            "chapter_id": chapter_id,
            "chapter_number": chapter["number"],
            "chapter_title": chapter["title"],
            "can_rollback": not later,
            "later_chapters": [dict(item) for item in later],
            "effects": {
                "memories": [dict(item) for item in memories],
                "world_entries": [dict(item) for item in world_entries],
                "characters": [dict(item) for item in characters],
                "reopened_memories": [dict(item) for item in reopened],
                "review_count": review_count,
                "version_count": version_count,
            },
        }

    def delete_chapter_stage(self, chapter_id: int) -> dict[str, Any]:
        """Atomically remove the latest chapter and every state change it owns."""

        chapter = self.get("chapters", chapter_id)
        with self.database.connect() as connection:
            later = connection.execute(
                """SELECT number FROM chapters
                WHERE novel_id=? AND number>? ORDER BY number LIMIT 1""",
                (chapter["novel_id"], chapter["number"]),
            ).fetchone()
            if later:
                raise ChapterRollbackError(
                    f"只能从最新章节向前回退；请先删除第{later['number']}章及其后的阶段"
                )
            effects = self._clear_chapter_effects(connection, chapter_id)
            cursor = connection.execute(
                "DELETE FROM chapters WHERE id=?",
                (chapter_id,),
            )
            if not cursor.rowcount:
                raise NotFoundError("章节不存在")
        return {
            "deleted_chapter_id": chapter_id,
            "deleted_chapter_number": chapter["number"],
            "effects": effects,
        }

    def search_memories(
        self,
        novel_id: int,
        query: str,
        limit: int = 18,
        before_chapter_number: int | None = None,
    ) -> list[dict[str, Any]]:
        memories = self.list_memories(novel_id, status="有效")
        if before_chapter_number is not None:
            memories = [
                item
                for item in memories
                if item.get("source_chapter_number") is None
                or item["source_chapter_number"] < before_chapter_number
            ]
        query_terms = self._memory_terms(query)
        for item in memories:
            haystack = " ".join(
                [item["title"], item["content"], " ".join(item.get("entities", []))]
            ).lower()
            item_terms = self._memory_terms(haystack)
            overlap = query_terms & item_terms
            overlap_score = sum(max(1.0, len(term) / 2) for term in overlap)
            exact_score = sum(4.0 for term in query_terms if len(term) >= 3 and term in haystack)
            unresolved_bonus = 3.0 if item["kind"] in {"伏笔", "秘密", "承诺", "任务"} else 0.0
            item["relevance_score"] = round(
                overlap_score + exact_score + item["importance"] * 0.8 + unresolved_bonus, 2
            )
        memories.sort(
            key=lambda item: (
                item["relevance_score"],
                item["importance"],
                item.get("source_chapter_number") or 0,
            ),
            reverse=True,
        )
        return memories[:limit]

    def hard_continuity_memories(
        self, novel_id: int, before_chapter_number: int | None = None, limit: int = 30
    ) -> list[dict[str, Any]]:
        hard_kinds = {"时间", "期限", "行程", "地点", "数量", "状态", "伤势", "持有物", "承诺"}
        memories = [
            item for item in self.list_memories(novel_id, status="有效")
            if item.get("kind") in hard_kinds
        ]
        if before_chapter_number is not None:
            memories = [
                item for item in memories
                if item.get("source_chapter_number") is None
                or item["source_chapter_number"] < before_chapter_number
            ]
        return memories[:limit]

    def save_version(self, chapter_id: int, label: str) -> dict[str, Any]:
        chapter = self.get("chapters", chapter_id)
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO chapter_versions
                (chapter_id, label, title, goal, outline, internal_plan, content, summary, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    chapter_id,
                    label,
                    chapter["title"],
                    chapter["goal"],
                    chapter["outline"],
                    chapter.get("internal_plan", ""),
                    chapter["content"],
                    chapter["summary"],
                    chapter["status"],
                ),
            )
            row = connection.execute(
                "SELECT * FROM chapter_versions WHERE id=?", (cursor.lastrowid,)
            ).fetchone()
        return dict(row)

    def list_versions(self, chapter_id: int) -> list[dict[str, Any]]:
        self.get("chapters", chapter_id)
        with self.database.connect() as connection:
            rows = connection.execute(
                """SELECT id, chapter_id, label, status, length(content) content_length, created_at
                FROM chapter_versions WHERE chapter_id=? ORDER BY id DESC""",
                (chapter_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def restore_version(self, chapter_id: int, version_id: int) -> dict[str, Any]:
        current = self.get("chapters", chapter_id)
        with self.database.connect() as connection:
            version = connection.execute(
                "SELECT * FROM chapter_versions WHERE id=? AND chapter_id=?", (version_id, chapter_id)
            ).fetchone()
            if not version:
                raise NotFoundError("章节版本不存在")
        if current["content"] or current["outline"]:
            self.save_version(chapter_id, "恢复前自动备份")
        return self.patch(
            "chapters",
            chapter_id,
            title=version["title"],
            goal=version["goal"],
            outline=version["outline"],
            internal_plan=version["internal_plan"],
            content=version["content"],
            summary=version["summary"],
            status=version["status"],
        )

    def save_review(self, chapter_id: int, model: str, report: dict[str, Any]) -> dict[str, Any]:
        self.get("chapters", chapter_id)
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO review_reports
                (chapter_id, model, overall_score, passed, verdict, strengths, issues, rewrite_brief)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    chapter_id,
                    model,
                    max(0, min(100, int(report.get("overall_score", 0)))),
                    int(bool(report.get("passed", not report.get("issues")))),
                    report.get("verdict", ""),
                    json.dumps(report.get("strengths", []), ensure_ascii=False),
                    json.dumps(report.get("issues", []), ensure_ascii=False),
                    report.get("rewrite_brief", ""),
                ),
            )
            row = connection.execute(
                "SELECT * FROM review_reports WHERE id=?", (cursor.lastrowid,)
            ).fetchone()
        return self._decode_review(dict(row))

    @staticmethod
    def _decode_review(report: dict[str, Any]) -> dict[str, Any]:
        for field in ("strengths", "issues"):
            try:
                report[field] = json.loads(report.get(field) or "[]")
            except (json.JSONDecodeError, TypeError):
                report[field] = []
        report["passed"] = bool(report.get("passed"))
        return report

    def latest_review(self, chapter_id: int) -> dict[str, Any] | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM review_reports WHERE chapter_id=? ORDER BY id DESC LIMIT 1",
                (chapter_id,),
            ).fetchone()
        return self._decode_review(dict(row)) if row else None

    def clear_reviews(self, chapter_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute("DELETE FROM review_reports WHERE chapter_id=?", (chapter_id,))
