"""Leon's memory: conversation history and long-term facts, stored in SQLite."""
import sqlite3
import time
from contextlib import contextmanager
from .config import DB_PATH


@contextmanager
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init():
    with db() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages(
              id INTEGER PRIMARY KEY, conv TEXT, role TEXT, content TEXT, ts REAL);
            CREATE TABLE IF NOT EXISTS facts(
              id INTEGER PRIMARY KEY, text TEXT UNIQUE, ts REAL);
            """
        )


def add_message(conv, role, content):
    with db() as con:
        con.execute("INSERT INTO messages(conv,role,content,ts) VALUES(?,?,?,?)",
                    (conv, role, content, time.time()))


def history(conv, limit=40):
    with db() as con:
        rows = con.execute(
            "SELECT role, content FROM messages WHERE conv=? ORDER BY id DESC LIMIT ?",
            (conv, limit)).fetchall()
    rows = list(reversed(rows))
    # The API needs the first message to be from the user.
    while rows and rows[0]["role"] != "user":
        rows.pop(0)
    return [{"role": r["role"], "content": r["content"]} for r in rows]


def remember(text):
    with db() as con:
        con.execute("INSERT OR IGNORE INTO facts(text, ts) VALUES(?,?)", (text.strip(), time.time()))


def forget(fragment):
    with db() as con:
        cur = con.execute("DELETE FROM facts WHERE text LIKE ?", (f"%{fragment}%",))
        return cur.rowcount


def all_facts(limit=80):
    with db() as con:
        rows = con.execute("SELECT text FROM facts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [r["text"] for r in reversed(rows)]


def search_facts(query):
    words = [w for w in query.lower().split() if len(w) > 2]
    facts = all_facts(500)
    scored = sorted(((sum(w in f.lower() for w in words), f) for f in facts), reverse=True)
    return [f for s, f in scored if s > 0][:15]
