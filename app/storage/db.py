from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from typing import Any
import uuid

ALLOWED_UPDATE_FIELDS = frozenset({
    "user_id",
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
    "used_server_quota",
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
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    is_active INTEGER NOT NULL DEFAULT 1,
                    free_quota_used INTEGER NOT NULL DEFAULT 0,
                    disclaimer_accepted_at TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    last_login_at TEXT DEFAULT ''
                )
                """
            )
            user_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "free_quota_used" not in user_cols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN free_quota_used INTEGER NOT NULL DEFAULT 0"
                )
            if "disclaimer_accepted_at" not in user_cols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN disclaimer_accepted_at TEXT DEFAULT ''"
                )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_settings (
                    user_id TEXT PRIMARY KEY,
                    asr_provider TEXT NOT NULL DEFAULT 'gemini',
                    llm_base_url TEXT DEFAULT '',
                    llm_api_key_enc TEXT DEFAULT '',
                    llm_model TEXT DEFAULT '',
                    asr_base_url TEXT DEFAULT '',
                    asr_api_key_enc TEXT DEFAULT '',
                    asr_model TEXT DEFAULT '',
                    use_server_default INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS invite_codes (
                    code TEXT PRIMARY KEY,
                    created_by TEXT DEFAULT '',
                    used_by TEXT DEFAULT '',
                    used_at TEXT DEFAULT '',
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    user_id TEXT DEFAULT '',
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
                    used_server_quota INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(tasks)").fetchall()
            }
            if "user_id" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN user_id TEXT DEFAULT ''")
            if "style" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN style TEXT DEFAULT 'standard'")
            if "video_path" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN video_path TEXT DEFAULT ''")
            if "video_quality" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN video_quality TEXT DEFAULT ''")
            if "video_size" not in cols:
                conn.execute("ALTER TABLE tasks ADD COLUMN video_size INTEGER")
            if "used_server_quota" not in cols:
                conn.execute(
                    "ALTER TABLE tasks ADD COLUMN used_server_quota INTEGER NOT NULL DEFAULT 0"
                )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasks_user_created ON tasks(user_id, created_at DESC)"
            )

    # --- Users ---

    def count_users(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
        return int(row["cnt"]) if row else 0

    def create_user(
        self, username: str, password_hash: str, role: str = "user"
    ) -> dict[str, Any]:
        user_id = uuid.uuid4().hex[:12]
        now = datetime.now().isoformat(timespec="seconds")
        clean_name = username.strip()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (id, username, password_hash, role, is_active, created_at, last_login_at)
                VALUES (?, ?, ?, ?, 1, ?, '')
                """,
                (user_id, clean_name, password_hash, role, now),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO user_settings (user_id, asr_provider, use_server_default, updated_at)
                VALUES (?, 'gemini', ?, ?)
                """,
                (user_id, 1 if role == "admin" else 0, now),
            )
        return self.get_user_by_id(user_id)  # type: ignore[return-value]

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ? COLLATE NOCASE",
                (username.strip(),),
            ).fetchone()
        return dict(row) if row else None

    def touch_user_login(self, user_id: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET last_login_at = ? WHERE id = ?", (now, user_id)
            )

    def accept_user_disclaimer(self, user_id: str) -> str:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE users
                SET disclaimer_accepted_at = COALESCE(NULLIF(disclaimer_accepted_at, ''), ?)
                WHERE id = ?
                """,
                (now, user_id),
            )
            row = conn.execute(
                "SELECT disclaimer_accepted_at FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        return str(row["disclaimer_accepted_at"]) if row else now

    def update_user(
        self,
        user_id: str,
        *,
        is_active: bool | None = None,
        password_hash: str | None = None,
    ) -> dict[str, Any] | None:
        updates: list[str] = []
        vals: list[Any] = []
        if is_active is not None:
            updates.append("is_active = ?")
            vals.append(1 if is_active else 0)
        if password_hash is not None:
            updates.append("password_hash = ?")
            vals.append(password_hash)
        if updates:
            vals.append(user_id)
            with self._connect() as conn:
                conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", vals)
        return self.get_user_by_id(user_id)

    def list_users_with_stats(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT u.id, u.username, u.role, u.is_active, u.free_quota_used, u.created_at, u.last_login_at,
                       COUNT(t.id) AS task_count
                FROM users u
                LEFT JOIN tasks t ON t.user_id = u.id
                GROUP BY u.id
                ORDER BY u.created_at ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def consume_free_quota(self, user_id: str, limit: int) -> bool:
        if limit <= 0:
            return False
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE users
                SET free_quota_used = free_quota_used + 1
                WHERE id = ? AND free_quota_used < ?
                """,
                (user_id, limit),
            )
        return cur.rowcount == 1

    def refund_free_quota(self, user_id: str) -> None:
        if not user_id:
            return
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE users
                SET free_quota_used = MAX(0, free_quota_used - 1)
                WHERE id = ?
                """,
                (user_id,),
            )

    def assign_orphan_tasks_to_user(self, user_id: str) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE tasks SET user_id = ? WHERE user_id IS NULL OR user_id = ''",
                (user_id,),
            )
        return cur.rowcount

    # --- Sessions ---

    def create_session(self, token_hash: str, user_id: str, ttl_days: int = 30) -> None:
        now_dt = datetime.now()
        expires_at = (now_dt + timedelta(days=max(ttl_days, 1))).isoformat(
            timespec="seconds"
        )
        now = now_dt.isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE expires_at < ?", (now,)
            )
            conn.execute(
                """
                INSERT INTO sessions (token_hash, user_id, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (token_hash, user_id, expires_at, now),
            )

    def get_session_user(self, token_hash: str) -> dict[str, Any] | None:
        if not token_hash:
            return None
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.*
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at >= ?
                """,
                (token_hash, now),
            ).fetchone()
        if not row:
            return None
        user = dict(row)
        if not user.get("is_active"):
            return None
        return user

    def delete_session(self, token_hash: str) -> None:
        if not token_hash:
            return
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))

    def delete_user_sessions(self, user_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    # --- User Settings ---

    def get_user_settings(self, user_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_settings WHERE user_id = ?", (user_id,)
            ).fetchone()
        return dict(row) if row else None

    def upsert_user_settings(self, user_id: str, **fields: Any) -> dict[str, Any]:
        now = datetime.now().isoformat(timespec="seconds")
        existing = self.get_user_settings(user_id)
        if existing is None:
            data = {
                "asr_provider": "gemini",
                "llm_base_url": "",
                "llm_api_key_enc": "",
                "llm_model": "",
                "asr_base_url": "",
                "asr_api_key_enc": "",
                "asr_model": "",
                "use_server_default": 0,
            }
            data.update(fields)
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO user_settings (
                        user_id, asr_provider, llm_base_url, llm_api_key_enc, llm_model,
                        asr_base_url, asr_api_key_enc, asr_model, use_server_default, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        data["asr_provider"],
                        data["llm_base_url"],
                        data["llm_api_key_enc"],
                        data["llm_model"],
                        data["asr_base_url"],
                        data["asr_api_key_enc"],
                        data["asr_model"],
                        1 if data["use_server_default"] else 0,
                        now,
                    ),
                )
        else:
            allowed = {
                "asr_provider",
                "llm_base_url",
                "llm_api_key_enc",
                "llm_model",
                "asr_base_url",
                "asr_api_key_enc",
                "asr_model",
                "use_server_default",
            }
            updates = {k: v for k, v in fields.items() if k in allowed}
            if "use_server_default" in updates:
                updates["use_server_default"] = 1 if updates["use_server_default"] else 0
            if updates:
                updates["updated_at"] = now
                cols = ", ".join(f"{k} = ?" for k in updates)
                vals = list(updates.values()) + [user_id]
                with self._connect() as conn:
                    conn.execute(
                        f"UPDATE user_settings SET {cols} WHERE user_id = ?", vals
                    )
        return self.get_user_settings(user_id)  # type: ignore[return-value]

    # --- App Settings & Invite Codes ---

    def get_app_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
        return str(row["value"]) if row else default

    def set_app_setting(self, key: str, value: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, now),
            )

    def create_invite_code(self, code: str, created_by: str = "") -> dict[str, Any]:
        clean = code.strip().upper()
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO invite_codes (code, created_by, used_by, used_at, is_active, created_at)
                VALUES (?, ?, '', '', 1, ?)
                """,
                (clean, created_by, now),
            )
            row = conn.execute(
                "SELECT * FROM invite_codes WHERE code = ?", (clean,)
            ).fetchone()
        return dict(row)

    def list_invite_codes(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT code, created_by, used_by, used_at, is_active, created_at
                FROM invite_codes
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def has_available_invite_code(self) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM invite_codes WHERE is_active = 1 AND (used_by IS NULL OR used_by = '') LIMIT 1"
            ).fetchone()
        return row is not None

    def consume_invite_code(self, code: str, username: str) -> bool:
        clean = (code or "").strip().upper()
        if not clean:
            return False
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE invite_codes
                SET used_by = ?, used_at = ?, is_active = 0
                WHERE code = ? AND is_active = 1 AND (used_by IS NULL OR used_by = '')
                """,
                (username, now, clean),
            )
        return cur.rowcount == 1

    def delete_invite_code(self, code: str) -> bool:
        clean = (code or "").strip().upper()
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM invite_codes WHERE code = ?", (clean,))
        return cur.rowcount > 0

    # --- Tasks ---

    def create_task(
        self,
        raw_input: str,
        url: str,
        platform: str,
        style: str = "standard",
        status: str = "pending",
        stage_message: str = "等待处理",
        user_id: str = "",
        used_server_quota: int = 0,
    ) -> str:
        task_id = uuid.uuid4().hex[:12]
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tasks (id, user_id, raw_input, url, platform, style, status, stage_message, used_server_quota, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    user_id,
                    raw_input,
                    url,
                    platform,
                    style,
                    status,
                    stage_message,
                    1 if used_server_quota else 0,
                    now,
                    now,
                ),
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

    def list_tasks(
        self, limit: int = 50, user_id: str | None = None
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if user_id is None:
                rows = conn.execute(
                    """
                    SELECT id, user_id, url, platform, style, title, author, duration, status, stage_message,
                           video_path, video_quality, video_size, created_at, updated_at
                    FROM tasks
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, user_id, url, platform, style, title, author, duration, status, stage_message,
                           video_path, video_quality, video_size, created_at, updated_at
                    FROM tasks
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                ).fetchall()
        return [dict(r) for r in rows]

    def delete_task(self, task_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cur.rowcount > 0
