import sqlite3
from datetime import datetime, timedelta

class DB:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        cur = self.conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            mode TEXT NOT NULL DEFAULT 'normal'
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            created_at TEXT NOT NULL,
            due_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active', -- active|done
            snoozed_until TEXT, -- ISO
            nag_level INTEGER NOT NULL DEFAULT 0
        )
        """)
        self.conn.commit()

    def ensure_user(self, user_id: int):
        self.conn.execute("INSERT OR IGNORE INTO users(user_id) VALUES (?)", (user_id,))
        self.conn.commit()

    def get_mode(self, user_id: int) -> str:
        row = self.conn.execute("SELECT mode FROM users WHERE user_id=?", (user_id,)).fetchone()
        return row["mode"] if row else "normal"

    def set_mode(self, user_id: int, mode: str):
        self.ensure_user(user_id)
        self.conn.execute("UPDATE users SET mode=? WHERE user_id=?", (mode, user_id))
        self.conn.commit()

    def add_task(self, user_id: int, minutes: int, text: str):
        self.ensure_user(user_id)
        now = datetime.utcnow()
        due = now + timedelta(minutes=minutes)
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO tasks(user_id, text, created_at, due_at)
            VALUES (?, ?, ?, ?)
        """, (user_id, text, now.isoformat(), due.isoformat()))
        self.conn.commit()
        return cur.lastrowid, due

    def list_active(self, user_id: int):
        return self.conn.execute("""
            SELECT * FROM tasks
            WHERE user_id=? AND status='active'
            ORDER BY id DESC
        """, (user_id,)).fetchall()

    def mark_done(self, user_id: int, task_id: int) -> bool:
        cur = self.conn.cursor()
        cur.execute("""
            UPDATE tasks
            SET status='done'
            WHERE user_id=? AND id=? AND status='active'
        """, (user_id, task_id))
        self.conn.commit()
        return cur.rowcount > 0

    def snooze(self, user_id: int, task_id: int, minutes: int) -> bool:
        until = (datetime.utcnow() + timedelta(minutes=minutes)).isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            UPDATE tasks
            SET snoozed_until=?, nag_level=0
            WHERE user_id=? AND id=? AND status='active'
        """, (until, user_id, task_id))
        self.conn.commit()
        return cur.rowcount > 0

    def due_tasks(self):
        now = datetime.utcnow().isoformat()
        return self.conn.execute("""
            SELECT * FROM tasks
            WHERE status='active'
              AND due_at <= ?
              AND (snoozed_until IS NULL OR snoozed_until <= ?)
        """, (now, now)).fetchall()

    def bump_nag(self, task_id: int):
        self.conn.execute("UPDATE tasks SET nag_level = nag_level + 1 WHERE id=?", (task_id,))
        self.conn.commit()

    def stats(self, user_id: int):
        done_c = self.conn.execute(
            "SELECT COUNT(*) c FROM tasks WHERE user_id=? AND status='done'", (user_id,)
        ).fetchone()["c"]
        active_c = self.conn.execute(
            "SELECT COUNT(*) c FROM tasks WHERE user_id=? AND status='active'", (user_id,)
        ).fetchone()["c"]
        max_nag = self.conn.execute(
            "SELECT COALESCE(MAX(nag_level), 0) m FROM tasks WHERE user_id=?", (user_id,)
        ).fetchone()["m"]
        return done_c, active_c, max_nag