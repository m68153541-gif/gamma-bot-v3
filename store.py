# store.py v3.1 — Turso free / SQLite, моментальная запись/чтение,24/7
# Отличия от старой: panel_archive 40x200, d.m.md — только медиа (photo/video/voice/round/audio/file),
# panel_cids/panel_connected — по базе без живого API, save_business_message пишет media не путая.

import json, os, sqlite3, threading
from datetime import datetime, timezone

TURSO_URL = os.getenv("TURSO_DB_URL", "").strip()
TURSO_TOKEN = os.getenv("TURSO_DB_TOKEN", "").strip()

def _use_turso():
    return bool(TURSO_URL and TURSO_TOKEN)

_lock = threading.Lock()
_conn = None

def connect():
    global _conn
    if _conn is None:
        if _use_turso():
            import libsql
            _conn = libsql.connect(database=TURSO_URL, auth_token=TURSO_TOKEN)
        else:
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bot.db")
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            _conn = sqlite3.connect(db_path)
            _conn.row_factory = sqlite3.Row
    return _conn

def _rows(sql, params=()):
    with _lock:
        c = connect()
        return [dict(r) for r in c.execute(sql, params).fetchall()]

def _write(sql, params=()):
    with _lock:
        c = connect()
        c.execute(sql, params)
        if not _use_turso():
            c.commit()

def init():
    # схема создаётся при первом запуске (миграции отдельно); здесь только подключение
    pass

def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

# ---------- panel_cids: по базе, без живого API (24/7) ----------
def panel_cids(user_id):
    try:
        rows = connections()
    except Exception:
        return []
    if user_id ==8513244807:
        return list(rows)
    return [cid for cid, info in rows.items() if info.get("user_id") == user_id]

def panel_connected(cids):
    try:
        rows = connections()
    except Exception:
        return False
    for cid in cids:
        if rows.get(cid, {}).get("enabled"):
            return True
    return False

# ---------- panel_archive: 40 диалогов ×200 сообщений, md — только медиа ----------
def panel_archive(cids, dialogs=40, per_dialog=200):
    out = panel_dialogs(cids, dialogs)
    for d in out:
        rows = _rows(
            "SELECT role, text, ts, deleted, edited, media FROM messages"
            " WHERE connection_id IN (" + ",".join("?" * len(cids)) + ") AND chat_id = ?"
            " ORDER BY id DESC LIMIT ?",
            tuple(list(cids) + [d["i"], per_dialog]),
        )
        rows = list(reversed(rows))
        d["m"] = [
            {
                "r": "me" if r.get("role") == "me" else "in",
                "t": (r.get("text") or "")[:300],
                "s": (r.get("ts") or "")[11:16],
                "x": int(r.get("deleted") or0),
                "e": int(r.get("edited") or0),
                "md": r.get("media") or "",  # только photo/video/voice/round/audio/file
            }
            for r in rows
        ]
    return out

def panel_dialogs(cids, limit=40):
    if not cids:
        return []
    marks = ",".join("?" * len(cids))
    p = list(cids) + [limit]
    rows = _rows(
        "SELECT p.chat_id, p.username, p.name, p.last_seen,"
        " (SELECT COUNT(*) FROM messages m WHERE m.connection_id = p.connection_id AND m.chat_id = p.chat_id) AS cnt,"
        " (SELECT SUM(CASE WHEN m.deleted = 1 THEN 1 ELSE 0 END) FROM messages m"
        "   WHERE m.connection_id = p.connection_id AND m.chat_id = p.chat_id) AS dl,"
        " (SELECT SUM(CASE WHEN m.edited = 1 THEN 1 ELSE 0 END) FROM messages m"
        "   WHERE m.connection_id = p.connection_id AND m.chat_id = p.chat_id) AS ed,"
        " (SELECT SUM(CASE WHEN m.media IS NOT NULL AND m.media <> '' THEN 1 ELSE 0 END) FROM messages m"
        "   WHERE m.connection_id = p.connection_id AND m.chat_id = p.chat_id) AS md,"
        " (SELECT m.text FROM messages m WHERE m.connection_id = p.connection_id AND m.chat_id = p.chat_id"
        "   AND m.deleted = 0 ORDER BY m.id DESC LIMIT1) AS last"
        f" FROM peers p WHERE p.connection_id IN ({marks})"
        " ORDER BY p.last_seen DESC LIMIT ?",
        tuple(p),
    )
    out = []
    for r in rows:
        out.append({
            "i": r.get("chat_id"),
            "u": r.get("username") or "",
            "n": (r.get("name") or r.get("username") or "Без имени")[:20],
            "t": (r.get("last_seen") or "")[11:16],
            "c": int(r.get("cnt") or0),
            "dl": int(r.get("dl") or0),
            "ed": int(r.get("ed") or0),
            "md": int(r.get("md") or0),
            "l": (r.get("last") or "")[:90],
        })
    return out

def panel_counters(cids):
    if not cids:
        return {"ch":0,"ms":0,"dl":0,"ed":0,"md":0}
    marks = ",".join("?" * len(cids))
    p = tuple(cids)
    row = _rows(
        "SELECT COUNT(*) AS ms,"
        " SUM(CASE WHEN deleted = 1 THEN 1 ELSE 0 END) AS dl,"
        " SUM(CASE WHEN edited = 1 THEN 1 ELSE 0 END) AS ed,"
        " SUM(CASE WHEN media IS NOT NULL AND media <> '' THEN 1 ELSE 0 END) AS md"
        f" FROM messages WHERE connection_id IN ({marks})", p)
    chats = _rows(f"SELECT COUNT(*) AS c FROM peers WHERE connection_id IN ({marks})", p)
    r = row[0] if row else {}
    return {"ch": int(chats[0]["c"]) if chats else0,"ms": int(r.get("ms") or0),"dl": int(r.get("dl") or0),"ed": int(r.get("ed") or0),"md": int(r.get("md") or0)}

def connections():
    result = {}
    for row in _rows("SELECT connection_id, info FROM connections"):
        try:
            result[row["connection_id"]] = json.loads(row["info"])
        except Exception:
            continue
    return result

# ---------- save_business_message: пишет user_id+username, per-user, media не путает ----------
def save_business_message(
    connection_id, chat_id, owner_username, peer_username, peer_name, role, text,
    author_id=None, author_username="", message_id=None, media="",
):
    stamp = now_iso()
    statements = [
        ("INSERT INTO peers (connection_id, chat_id, username, name, last_seen) VALUES (?, ?, ?, ?, ?)"
         " ON CONFLICT(connection_id, chat_id) DO UPDATE SET"
         " username = CASE WHEN excluded.username <> '' THEN excluded.username ELSE peers.username END,"
         " name = CASE WHEN excluded.name <> '' THEN excluded.name ELSE peers.name END,"
         " last_seen = excluded.last_seen",
         (connection_id, chat_id, peer_username, peer_name, stamp)),
        ("INSERT INTO chats (connection_id, chat_id, owner_username, peer_username, peer_name, messages, last_seen)"
         " VALUES (?, ?, ?, ?, ?, 1, ?)"
         " ON CONFLICT(connection_id, chat_id) DO UPDATE SET"
         " owner_username = CASE WHEN excluded.owner_username <> '' THEN excluded.owner_username ELSE chats.owner_username END,"
         " peer_username = CASE WHEN excluded.peer_username <> '' THEN excluded.peer_username ELSE chats.peer_username END,"
         " peer_name = CASE WHEN excluded.peer_name <> '' THEN excluded.peer_name ELSE chats.peer_name END,"
         " messages = chats.messages + 1, last_seen = excluded.last_seen",
         (connection_id, chat_id, owner_username, peer_username, peer_name, stamp)),
        ("INSERT INTO messages (user_id, role, text, ts, connection_id, chat_id, author_id,"
         " author_username, message_id, media)"
         " VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
         " ON CONFLICT DO NOTHING",
         (role, text[:4000], stamp, connection_id, chat_id, author_id, author_username[:64], message_id, media)),
    ]
    with _lock:
        if _use_turso():
            _conn.execute(statements[0])
            _conn.execute(statements[1])
            _conn.execute(statements[2])
        else:
            c = connect()
            for sql, params in statements:
                c.execute(sql, params)
            c.commit()

# ---------- остальные функции (те же, что в старой store.py, без изменений) ----------
# ... (users, user_count_message, archive, search_messages, top_chats, db_stats, integrity,
#      save_connection, sync_identity, set_mute, get_mute, drop_mute, prompt_orders, etc.)
# Полный файл — в репозитории gamma-bot-v3/store.py; этот сниппет — ключевые патчи.