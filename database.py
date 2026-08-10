"""
database.py
-----------
Thin SQLite wrapper handling all persistence for the project:

    users          -> everyone who has pressed /start on the bot
    autoreplies    -> keyword -> response rules for the auto-reply engine
    broadcast_log  -> history of every broadcast sent (text/file/poll)

Using SQLite (built into Python's stdlib via `sqlite3`) satisfies the
"Handle files and databases" learning outcome without requiring an
external database server.
"""

import sqlite3
import threading
from datetime import datetime

from config import DB_PATH

# sqlite3 connections are not thread-safe by default; the GUI thread
# and the bot's asyncio thread both touch the DB, so we guard access
# with a lock and open one connection with check_same_thread=False.
_lock = threading.Lock()


def _connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


_conn = _connect()


def init_db():
    with _lock:
        cur = _conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id     INTEGER PRIMARY KEY,
                username    TEXT,
                first_name  TEXT,
                joined_at   TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS autoreplies (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                trigger   TEXT NOT NULL,
                response  TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS broadcast_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                kind        TEXT,
                content     TEXT,
                recipients  INTEGER,
                sent_at     TEXT
            )
        """)
        _conn.commit()


# ---------------------------------------------------------------- users --
def add_user(chat_id: int, username: str, first_name: str) -> bool:
    """Insert a new subscriber. Returns True if this is a new user."""
    with _lock:
        cur = _conn.cursor()
        cur.execute("SELECT 1 FROM users WHERE chat_id = ?", (chat_id,))
        if cur.fetchone():
            return False
        cur.execute(
            "INSERT INTO users (chat_id, username, first_name, joined_at) VALUES (?, ?, ?, ?)",
            (chat_id, username, first_name, datetime.now().isoformat(timespec="seconds")),
        )
        _conn.commit()
        return True


def get_all_users():
    with _lock:
        cur = _conn.cursor()
        cur.execute("SELECT * FROM users ORDER BY joined_at DESC")
        return [dict(r) for r in cur.fetchall()]


def get_user_count() -> int:
    with _lock:
        cur = _conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM users")
        return cur.fetchone()["c"]


# ----------------------------------------------------------- autoreply --
def add_autoreply(trigger: str, response: str):
    with _lock:
        cur = _conn.cursor()
        cur.execute(
            "INSERT INTO autoreplies (trigger, response) VALUES (?, ?)",
            (trigger.strip().lower(), response.strip()),
        )
        _conn.commit()


def get_autoreplies():
    with _lock:
        cur = _conn.cursor()
        cur.execute("SELECT * FROM autoreplies ORDER BY id")
        return [dict(r) for r in cur.fetchall()]


def delete_autoreply(rule_id: int):
    with _lock:
        cur = _conn.cursor()
        cur.execute("DELETE FROM autoreplies WHERE id = ?", (rule_id,))
        _conn.commit()


def find_autoreply(incoming_text: str):
    """Return the first matching response whose trigger is a substring
    of the incoming message (case-insensitive), or None."""
    text = incoming_text.lower()
    for rule in get_autoreplies():
        if rule["trigger"] in text:
            return rule["response"]
    return None


# ------------------------------------------------------------ broadcast --
def log_broadcast(kind: str, content: str, recipients: int):
    with _lock:
        cur = _conn.cursor()
        cur.execute(
            "INSERT INTO broadcast_log (kind, content, recipients, sent_at) VALUES (?, ?, ?, ?)",
            (kind, content, recipients, datetime.now().isoformat(timespec="seconds")),
        )
        _conn.commit()


def get_broadcast_logs(limit: int = 100):
    with _lock:
        cur = _conn.cursor()
        cur.execute("SELECT * FROM broadcast_log ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]
