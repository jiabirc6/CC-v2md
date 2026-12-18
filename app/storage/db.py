from datetime import datetime
from pathlib import Path
import sqlite3
from typing import Any
import uuid

ALLOWED_UPDATE_FIELDS = frozenset({
    "url",
    "platform",
    "style",
    "title",
    "author",
    "duration",
    "status",
    "stage_message",
    "error_message",
    "transcript",
    "markdown",
    "video_path",
    "video_quality",
    "video_size",
})


class TaskStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    raw_input TEXT NOT NULL,
                    url TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    style TEXT DEFAULT 'standard',
                    title TEXT DEFAULT '',
                    author TEXT DEFAULT '',
                    duration INTEGER,
                    status TEXT NOT NULL,
                    stage_message TEXT DEFAULT '',
                    error_message TEXT DEFAULT '',
                    transcript TEXT DEFAULT '',
                    markdown TEXT DEFAULT '',
                    video_path TEXT DEFAULT '',
                    video_quality TEXT DEFAULT '',
                    video_size INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(tasks)").fetchall()
            }
            if "style" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN style TEXT DEFAULT 'standard'")
            if "video_path" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN video_path TEXT DEFAULT ''")
            if "video_quality" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN video_quality TEXT DEFAULT ''")
            if "video_size" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN video_size INTEGER")

    def create_task(
        self,
        raw_input: str,
        url: str,
        platform: str,
        style: str = "standard",
        status: str = "pending",
        stage_message: str = "等待处理",
    ) -> str:
        task_id = uuid.uuid4().hex[:12]
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tasks (id, raw_input, url, platform, style, status, stage_message, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (task_id, raw_input, url, platform, style, status, stage_message, now, now),
            )
        return task_id

    def update_task(self, task_id: str, **fields: Any) -> None:
        if not fields:
            return
        invalid = set(fields) - ALLOWED_UPDATE_FIELDS
        if invalid:
            raise ValueError(f"Unsupported update fields: {sorted(invalid)}")
        fields["updated_at"] = datetime.now().isoformat(timespec="seconds")
        cols = ", ".join(f"{k} = ?" for k in fields)
        vals = list(fields.values()) + [task_id]
        with self._connect() as conn:
            conn.execute(f"UPDATE tasks SET {cols} WHERE id = ?", vals)

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row) if row else None

    def list_tasks(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, url, platform, style, title, author, duration, status, stage_message,
                       video_path, video_quality, video_size, created_at, updated_at
                FROM tasks
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_task(self, task_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cur.rowcount > 0
