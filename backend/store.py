import contextlib
import json
import secrets
import sqlite3
import time
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config


def now():
    return time.time()


def day():
    return datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d")


def uid():
    return uuid.uuid4().hex


@contextlib.contextmanager
def db():
    conn = sqlite3.connect(config.DB, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
          nickname TEXT NOT NULL, persona TEXT NOT NULL DEFAULT '',
          api_key TEXT NOT NULL DEFAULT '', base_url TEXT NOT NULL DEFAULT '',
          model TEXT NOT NULL DEFAULT '', created REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
          token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          expires REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS characters (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          card TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL,
          memory_cursor REAL NOT NULL DEFAULT 0, memory_error TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS messages (
          id TEXT PRIMARY KEY, character_id TEXT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
          role TEXT NOT NULL, content TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'done',
          created REAL NOT NULL, date TEXT NOT NULL,
          prompt_tokens INTEGER, completion_tokens INTEGER
        );
        CREATE INDEX IF NOT EXISTS messages_char_time ON messages(character_id, created);
        CREATE UNIQUE INDEX IF NOT EXISTS one_stream_per_character ON messages(character_id) WHERE status='streaming';
        CREATE TABLE IF NOT EXISTS memories (
          id TEXT PRIMARY KEY, character_id TEXT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
          content TEXT NOT NULL, category TEXT NOT NULL DEFAULT '手动记录',
          source TEXT NOT NULL DEFAULT 'manual', created REAL NOT NULL,
          UNIQUE(character_id, content)
        );
        CREATE TABLE IF NOT EXISTS documents (
          id TEXT PRIMARY KEY, character_id TEXT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
          name TEXT NOT NULL, created REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chunks (
          id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
          content TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS usage (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          kind TEXT NOT NULL, prompt INTEGER NOT NULL, completion INTEGER NOT NULL,
          created REAL NOT NULL, date TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS requests (
          id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          character_id TEXT NOT NULL, status TEXT NOT NULL, date TEXT NOT NULL, created REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS requests_user_date ON requests(user_id,date);
        CREATE TABLE IF NOT EXISTS vectors (
          id TEXT PRIMARY KEY, signature TEXT NOT NULL
        );
        """)
        c.execute("UPDATE messages SET status='interrupted' WHERE status='streaming'")
        c.execute("UPDATE messages SET status='interrupted' WHERE status='pending'")
        c.execute("UPDATE requests SET status='interrupted' WHERE status='pending'")
        c.execute("DELETE FROM sessions WHERE expires < ?", (now(),))


def one(sql, args=()):
    with db() as c:
        r = c.execute(sql, args).fetchone()
        return dict(r) if r else None


def all_rows(sql, args=()):
    with db() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def execute(sql, args=()):
    with db() as c:
        return c.execute(sql, args).rowcount


def card(row):
    return {**json.loads(row["card"]), "id": row["id"], "created": row["created"], "updated": row["updated"], "memory_error": row["memory_error"]}


def public_user(user):
    return {"id": user["id"], "username": user["username"], "nickname": user["nickname"],
            "persona": user["persona"], "base_url": user["base_url"], "model": user["model"],
            "has_api_key": bool(user["api_key"]), "server_configured": bool(config.API_KEY),
            "default_model": config.MODEL, "default_base_url": config.BASE_URL,
            "daily_limit": config.DAILY_LIMIT, "memory_interval": config.MEMORY_INTERVAL,
            "memory_backend": "Milvus + 本地文本兜底" if config.MILVUS_URI else "本地文本检索"}


def add_usage(user_id, kind, prompt, completion):
    if prompt is not None:
        execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?)", (uid(), user_id, kind, prompt, completion or 0, now(), day()))


def make_session(user_id):
    import hashlib
    raw = secrets.token_urlsafe(32)
    execute("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(raw.encode()).hexdigest(), user_id, now() + 30 * 86400))
    return raw


STARTER = {
    "name": "林晚", "remark": "随时可以说说话的老朋友", "avatar": "leaf",
    "background": "你是一位生活在海边城市的插画师。喜欢散步、植物和雨天。与用户是相识多年的朋友。",
    "personality": "温暖、坦率，有自己的想法，会认真听，也会分享自己的小事。",
    "style": "像微信里熟悉的朋友，口语自然，通常回复一到三句。不要长篇说教。",
    "greeting": "今天过得怎么样？我刚忙完，正想找你说说话。",
    "boundaries": "尊重对方的感受和现实生活，不制造情感依赖；被问及身份时诚实说明是 AI 角色。",
    "user_persona": "", "memory": True, "split_bubbles": True, "search": False,
}


def create_character(user_id, data):
    cid = uid()
    ts = now()
    with db() as c:
        c.execute("INSERT INTO characters(id,user_id,card,created,updated) VALUES(?,?,?,?,?)", (cid, user_id, json.dumps(data, ensure_ascii=False), ts, ts))
        if data.get("greeting"):
            c.execute("INSERT INTO messages(id,character_id,role,content,created,date) VALUES(?,?,?,?,?,?)", (uid(), cid, "assistant", data["greeting"], ts, day()))
    return cid
