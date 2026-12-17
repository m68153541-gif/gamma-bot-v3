"""store.py — слой базы (Neon Postgres). Без ключей в коде: только DATABASE_URL из окружения."""

import base64
import json
import os
import threading
import time
import zlib
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row

DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip()

_lock = threading.Lock()
_conn = None


def _use_db() -> bool:
    return bool(DATABASE_URL)


def connect():
    global _conn
    if _conn is None or getattr(_conn, "closed", False):
        _conn = psycopg.connect(
            DATABASE_URL,
            row_factory=dict_row,
            autocommit=True,
            connect_timeout=10,
            keepalives=1,
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=5,
            options="-c statement_timeout=20000",
            application_name="gamma-bot",
        )
    return _conn


def _reset_conn():
    global _conn
    try:
        if _conn is not None:
            _conn.close()
    except Exception:
        pass
    _conn = None


def _rows(sql, params=()):
    with _lock:
        conn = connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchall() or []
        except Exception:
            _reset_conn()
            raise


def _one(sql, params=()):
    rows = _rows(sql, params)
    return rows[0] if rows else None


def _write(sql, params=()):
    with _lock:
        conn = connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
        except Exception:
            _reset_conn()
            raise
    return True


SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
    id BIGSERIAL PRIMARY KEY,
    kind TEXT DEFAULT '',
    cid TEXT DEFAULT '',
    ts TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS users(
    user_id BIGINT PRIMARY KEY,
    username TEXT DEFAULT '',
    first_name TEXT DEFAULT '',
    last_name TEXT DEFAULT '',
    chat_id BIGINT,
    mode TEXT DEFAULT 'normal',
    context_cleared_at TEXT DEFAULT '',
    last_seen TEXT DEFAULT '',
    messages INTEGER DEFAULT 0,
    first_seen TEXT DEFAULT ''
);
ALTER TABLE users ADD COLUMN IF NOT EXISTS first_seen TEXT DEFAULT '';
CREATE TABLE IF NOT EXISTS connections(
    connection_id TEXT PRIMARY KEY,
    info TEXT DEFAULT '{}',
    updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS peers(
    connection_id TEXT,
    chat_id BIGINT,
    username TEXT DEFAULT '',
    name TEXT DEFAULT '',
    last_seen TEXT DEFAULT '',
    PRIMARY KEY(connection_id, chat_id)
);
CREATE TABLE IF NOT EXISTS chats(
    connection_id TEXT,
    chat_id BIGINT,
    owner_username TEXT DEFAULT '',
    peer_username TEXT DEFAULT '',
    peer_name TEXT DEFAULT '',
    messages INTEGER DEFAULT 0,
    last_seen TEXT DEFAULT '',
    PRIMARY KEY(connection_id, chat_id)
);
CREATE TABLE IF NOT EXISTS dialogs(
    id BIGSERIAL PRIMARY KEY,
    owner_user_id BIGINT NOT NULL,
    peer_user_id BIGINT NOT NULL,
    peer_username TEXT DEFAULT '',
    peer_name TEXT DEFAULT '',
    messages INTEGER DEFAULT 0,
    last_seen TEXT DEFAULT '',
    created_at TEXT DEFAULT '',
    UNIQUE(owner_user_id, peer_user_id)
);
CREATE TABLE IF NOT EXISTS messages(
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT,
    role TEXT,
    text TEXT DEFAULT '',
    ts TEXT DEFAULT '',
    connection_id TEXT,
    chat_id BIGINT,
    author_id BIGINT,
    author_username TEXT DEFAULT '',
    message_id BIGINT,
    media TEXT DEFAULT '',
    file_id TEXT DEFAULT '',
    deleted INTEGER DEFAULT 0,
    edited INTEGER DEFAULT 0
);
ALTER TABLE messages ADD COLUMN IF NOT EXISTS file_id TEXT DEFAULT '';
ALTER TABLE messages ADD COLUMN IF NOT EXISTS burn INTEGER DEFAULT 0;
ALTER TABLE messages ADD COLUMN IF NOT EXISTS dialog_id BIGINT;
CREATE TABLE IF NOT EXISTS mutes(
    connection_id TEXT,
    chat_id BIGINT,
    muted_username TEXT DEFAULT '',
    by_user_id BIGINT,
    created_at TEXT DEFAULT '',
    PRIMARY KEY(connection_id, chat_id)
);
ALTER TABLE mutes ADD COLUMN IF NOT EXISTS token TEXT DEFAULT '';
CREATE TABLE IF NOT EXISTS settings(
    user_id BIGINT,
    key TEXT,
    value TEXT DEFAULT '',
    PRIMARY KEY(user_id, key)
);
CREATE TABLE IF NOT EXISTS prompt_orders(
    user_id BIGINT,
    key TEXT,
    purchased_at TEXT DEFAULT '',
    expires_at TEXT DEFAULT '',
    issued INTEGER DEFAULT 0,
    PRIMARY KEY(user_id, key)
);
CREATE TABLE IF NOT EXISTS viewers(
    user_id BIGINT PRIMARY KEY,
    added_at TEXT DEFAULT ''
);
"""

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(connection_id, chat_id, id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_messages_user ON messages(user_id, id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_peers_conn ON peers(connection_id)",
    "CREATE INDEX IF NOT EXISTS idx_messages_media ON messages(connection_id, chat_id) WHERE media <> ''",
    "CREATE INDEX IF NOT EXISTS idx_peers_seen ON peers(connection_id, last_seen DESC)",
    "CREATE INDEX IF NOT EXISTS idx_messages_ts ON messages(ts DESC)",
    "CREATE INDEX IF NOT EXISTS idx_messages_author ON messages(author_id)",
    "CREATE INDEX IF NOT EXISTS idx_dialogs_owner ON dialogs(owner_user_id, last_seen DESC)",
    "CREATE INDEX IF NOT EXISTS idx_messages_dialog ON messages(dialog_id, id DESC)",
]


def init() -> None:
    if not _use_db():
        raise RuntimeError("DATABASE_URL не задан")
    for statement in [s.strip() for s in SCHEMA.split(";") if s.strip()]:
        _write(statement)
    for statement in INDEXES:
        try:
            _write(statement)
        except Exception:
            pass


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


YEK_TZ = timezone(timedelta(hours=5))


def local_hhmm(ts: str) -> str:
    """Время по Екатеринбургу (UTC+5) для показа в Панельке."""
    try:
        d = datetime.fromisoformat((ts or "").replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(YEK_TZ).strftime("%H:%M")
    except Exception:
        return (ts or "")[11:16]


# ---------------- РїРѕР»СЊР·РѕРІР°С‚РµР»Рё ----------------

def touch_user(user_id, chat_id=None, username="", first_name="", last_name=""):
    _write(
        "INSERT INTO users(user_id, username, first_name, last_name, chat_id, last_seen, messages, first_seen)"
        " VALUES (%s, %s, %s, %s, %s, %s, 0, %s)"
        " ON CONFLICT(user_id) DO UPDATE SET"
        " username = CASE WHEN EXCLUDED.username <> '' THEN EXCLUDED.username ELSE users.username END,"
        " first_name = CASE WHEN EXCLUDED.first_name <> '' THEN EXCLUDED.first_name ELSE users.first_name END,"
        " last_name = CASE WHEN EXCLUDED.last_name <> '' THEN EXCLUDED.last_name ELSE users.last_name END,"
        " chat_id = COALESCE(EXCLUDED.chat_id, users.chat_id),"
        " last_seen = EXCLUDED.last_seen,"
        " first_seen = CASE WHEN users.first_seen IS NULL OR users.first_seen = '' THEN EXCLUDED.first_seen ELSE users.first_seen END",
        (int(user_id), username or "", first_name or "", last_name or "", chat_id, now_iso(), now_iso()),
    )


def sync_identity(user_id, username="", first_name="", last_name=""):
    touch_user(user_id, None, username, first_name, last_name)


def users(limit: int = 200):
    return _rows("SELECT * FROM users ORDER BY last_seen DESC LIMIT %s", (limit,))


def user_info(user_id: int) -> dict:
    row = _one(
        "SELECT username, first_name, last_name, first_seen FROM users WHERE user_id = %s",
        (int(user_id),),
    )
    return row or {}


def user_count_message(user_id: int) -> int:
    row = _one(
        "SELECT COUNT(*) AS c FROM messages WHERE user_id = %s AND connection_id IS NULL",
        (int(user_id),),
    )
    return int(row["c"]) if row else 0


def get_mode(user_id: int) -> str:
    row = _one("SELECT mode FROM users WHERE user_id = %s", (int(user_id),))
    return (row["mode"] if row else None) or "normal"


def set_mode(user_id: int, mode: str) -> None:
    _write("UPDATE users SET mode = %s WHERE user_id = %s", (mode, int(user_id)))


def clear_context(user_id: int) -> None:
    _write(
        "UPDATE users SET context_cleared_at = %s WHERE user_id = %s",
        (now_iso(), int(user_id)),
    )


# ---------------- РїРѕРґРєР»СЋС‡РµРЅРёСЏ ----------------

def save_connection(connection_id: str, info: dict) -> None:
    _write(
        "INSERT INTO connections(connection_id, info, updated_at) VALUES (%s, %s, %s)"
        " ON CONFLICT(connection_id) DO UPDATE SET info = EXCLUDED.info, updated_at = EXCLUDED.updated_at",
        (connection_id, json.dumps(info, ensure_ascii=False), now_iso()),
    )


def connections() -> dict:
    out = {}
    for row in _rows("SELECT connection_id, info FROM connections"):
        try:
            out[row["connection_id"]] = json.loads(row["info"])
        except Exception:
            out[row["connection_id"]] = {}
    return out


def panel_cids(user_id: int):
    """Только подключения этого владельца. Чужие не отдаём даже главному админу."""
    rows = connections()
    return [cid for cid, info in rows.items() if int(info.get("user_id") or 0) == int(user_id)]


def panel_connected(cids) -> bool:
    rows = connections()
    for cid in cids:
        if (rows.get(cid) or {}).get("enabled"):
            return True
    return False


# ---------------- СЃРѕРѕР±С‰РµРЅРёСЏ ----------------

def _conn_owner(connection_id: str) -> int:
    """Владелец подключения из таблицы connections."""
    try:
        row = _one(
            "SELECT (info::json->>'user_id')::bigint AS uid FROM connections"
            " WHERE connection_id = %s",
            (connection_id,),
        )
    except Exception:
        row = None
    try:
        return int((row or {}).get("uid") or 0)
    except Exception:
        return 0


def _ensure_dialog(owner_user_id, peer_user_id, peer_username="", peer_name="", stamp=""):
    """Диалог — это пара «владелец + собеседник».

    Один и тот же человек у двух владельцев даёт два независимых диалога,
    поэтому сообщения физически не могут попасть в чужой архив.
    """
    try:
        owner = int(owner_user_id or 0)
        peer = int(peer_user_id or 0)
    except Exception:
        return 0
    if not owner or not peer or owner == peer:
        return 0
    stamp = stamp or now_iso()
    row = _one(
        "INSERT INTO dialogs(owner_user_id, peer_user_id, peer_username, peer_name,"
        " messages, last_seen, created_at)"
        " VALUES (%s, %s, %s, %s, 0, %s, %s)"
        " ON CONFLICT(owner_user_id, peer_user_id) DO UPDATE SET"
        " peer_username = CASE WHEN EXCLUDED.peer_username <> '' THEN EXCLUDED.peer_username"
        "   ELSE dialogs.peer_username END,"
        " peer_name = CASE WHEN EXCLUDED.peer_name <> '' THEN EXCLUDED.peer_name"
        "   ELSE dialogs.peer_name END,"
        " last_seen = GREATEST(COALESCE(dialogs.last_seen, ''), EXCLUDED.last_seen)"
        " RETURNING id",
        (owner, peer, peer_username or "", peer_name or "", stamp, stamp),
    )
    return int((row or {}).get("id") or 0)


def save_business_message(
    connection_id, chat_id, owner_username, peer_username, peer_name,
    role, text, author_id=None, author_username="", message_id=None, media="",
    file_id="", owner_id=None,
):
    """Пишет сообщение в диалог владельца подключения.

    Владелец берётся из ответа Telegram (owner_id), иначе из connections.
    Если владельца установить нельзя, сообщение не сохраняется: лучше потерять
    строку, чем показать её чужому человеку.
    """
    stamp = now_iso()
    try:
        peer = int(chat_id)
    except Exception:
        return 0
    try:
        owner = int(owner_id or 0)
    except Exception:
        owner = 0
    if not owner:
        owner = _conn_owner(connection_id)
    if not owner:
        try:
            log_event("drop_no_owner", connection_id)
        except Exception:
            pass
        return 0
    if peer == owner:
        return 0
    if author_id is not None:
        try:
            author = int(author_id)
        except Exception:
            author = 0
        if author and author not in (owner, peer):
            try:
                log_event("drop_foreign_author", connection_id)
            except Exception:
                pass
            return 0
        role = "me" if author == owner else "in"
    _write(
        "INSERT INTO peers(connection_id, chat_id, username, name, last_seen)"
        " VALUES (%s, %s, %s, %s, %s)"
        " ON CONFLICT(connection_id, chat_id) DO UPDATE SET"
        " username = CASE WHEN EXCLUDED.username <> '' THEN EXCLUDED.username ELSE peers.username END,"
        " name = CASE WHEN EXCLUDED.name <> '' THEN EXCLUDED.name ELSE peers.name END,"
        " last_seen = EXCLUDED.last_seen",
        (connection_id, peer, peer_username or "", peer_name or "", stamp),
    )
    _write(
        "INSERT INTO chats(connection_id, chat_id, owner_username, peer_username, peer_name, messages, last_seen)"
        " VALUES (%s, %s, %s, %s, %s, 1, %s)"
        " ON CONFLICT(connection_id, chat_id) DO UPDATE SET"
        " owner_username = CASE WHEN EXCLUDED.owner_username <> '' THEN EXCLUDED.owner_username ELSE chats.owner_username END,"
        " peer_username = CASE WHEN EXCLUDED.peer_username <> '' THEN EXCLUDED.peer_username ELSE chats.peer_username END,"
        " peer_name = CASE WHEN EXCLUDED.peer_name <> '' THEN EXCLUDED.peer_name ELSE chats.peer_name END,"
        " messages = chats.messages + 1, last_seen = EXCLUDED.last_seen",
        (connection_id, peer, owner_username or "", peer_username or "", peer_name or "", stamp),
    )
    dialog_id = _ensure_dialog(owner, peer, peer_username, peer_name, stamp)
    if not dialog_id:
        try:
            log_event("drop_no_dialog", connection_id)
        except Exception:
            pass
        return 0
    _write(
        "INSERT INTO messages(user_id, role, text, ts, connection_id, chat_id, author_id,"
        " author_username, message_id, media, file_id, dialog_id)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            None, role, (text or "")[:4000], stamp, connection_id, peer,
            author_id, (author_username or "")[:64], message_id, media or "",
            file_id or "", dialog_id,
        ),
    )
    _write(
        "UPDATE dialogs SET messages = messages + 1, last_seen = %s WHERE id = %s",
        (stamp, dialog_id),
    )
    return dialog_id


def add_message(role: str, text: str, user_id: int) -> None:
    _write(
        "INSERT INTO messages(user_id, role, text, ts, connection_id, chat_id) VALUES (%s, %s, %s, %s, NULL, NULL)",
        (int(user_id), role, (text or "")[:4000], now_iso()),
    )
    _write("UPDATE users SET messages = messages + 1 WHERE user_id = %s", (int(user_id),))


def prepare_answer(user_id: int, text: str, limit: int = 8):
    mode = get_mode(user_id)
    cleared = _one("SELECT context_cleared_at FROM users WHERE user_id = %s", (int(user_id),))
    since = (cleared or {}).get("context_cleared_at") or ""
    rows = _rows(
        "SELECT role, text FROM messages WHERE user_id = %s AND connection_id IS NULL"
        " AND ts > %s ORDER BY id DESC LIMIT %s",
        (int(user_id), since, limit * 2),
    )
    _write(
        "INSERT INTO messages(user_id, role, text, ts, connection_id, chat_id) VALUES (%s, 'user', %s, %s, NULL, NULL)",
        (int(user_id), (text or "")[:4000], now_iso()),
    )
    history = [(r["role"], r["text"]) for r in reversed(rows)]
    return mode, history


def mark_deleted(connection_id: str, chat_id: int, ids) -> None:
    if not ids:
        return
    placeholders = ",".join(["%s"] * len(ids))
    _write(
        f"UPDATE messages SET deleted = 1 WHERE connection_id = %s AND chat_id = %s"
        f" AND message_id IN ({placeholders})",
        tuple([connection_id, int(chat_id)] + [int(i) for i in ids]),
    )


def mark_burn(connection_id: str, chat_id: int, message_id: int) -> None:
    _write(
        "UPDATE messages SET burn = 1 WHERE connection_id = %s AND chat_id = %s AND message_id = %s",
        (connection_id, int(chat_id), int(message_id)),
    )


def burn_messages(connection_id: str, chat_id: int, limit: int = 50):
    return _rows(
        "SELECT id, text, ts, media, message_id FROM messages"
        " WHERE connection_id = %s AND chat_id = %s AND burn = 1 ORDER BY id DESC LIMIT %s",
        (connection_id, int(chat_id), limit),
    )


def mark_edited(connection_id: str, chat_id: int, message_id: int, text: str) -> None:
    _write(
        "UPDATE messages SET edited = 1, text = %s WHERE connection_id = %s AND chat_id = %s AND message_id = %s",
        ((text or "")[:4000], connection_id, int(chat_id), int(message_id)),
    )


def peers(connection_id: str):
    return {
        int(r["chat_id"]): {"username": r["username"] or "", "name": r["name"] or ""}
        for r in _rows("SELECT * FROM peers WHERE connection_id = %s", (connection_id,))
    }


def peer_messages(connection_id: str, chat_id: int, limit: int = 60):
    rows = _rows(
        "SELECT role, text, ts, author_id, author_username, media, deleted, edited FROM messages"
        " WHERE connection_id = %s AND chat_id = %s ORDER BY id DESC LIMIT %s",
        (connection_id, int(chat_id), limit),
    )
    return list(reversed(rows))


def peer_messages_for(user_id, connection_id, chat_id, limit: int = 60):
    cids = user_cids(user_id)
    if connection_id and connection_id not in cids:
        cids.append(connection_id)
    if not cids:
        return []
    marks = ",".join(["%s"] * len(cids))
    rows = _rows(
        "SELECT role, text, ts, author_id, author_username, media, deleted, edited FROM messages"
        f" WHERE connection_id IN ({marks}) AND chat_id = %s ORDER BY id DESC LIMIT %s",
        tuple(cids) + (int(chat_id), int(limit)),
    )
    return list(reversed(rows))


# ---------------- РїР°РЅРµР»СЊ ----------------

def own_aliases(user_id: int):
    """ID вторых аккаунтов, которые пользователь сам привязал к себе."""
    raw = get_setting(int(user_id), "aliases", "")
    out = []
    for part in (raw or "").split(","):
        part = part.strip()
        if part.isdigit():
            out.append(int(part))
    return out


def add_alias(user_id: int, alias_id: int):
    ids = set(own_aliases(user_id))
    ids.add(int(alias_id))
    set_setting(int(user_id), "aliases", ",".join(str(i) for i in sorted(ids)))


def drop_alias(user_id: int, alias_id: int) -> bool:
    ids = set(own_aliases(user_id))
    if int(alias_id) not in ids:
        return False
    ids.discard(int(alias_id))
    set_setting(int(user_id), "aliases", ",".join(str(i) for i in sorted(ids)))
    return True


def panel_dialogs(user_id, limit: int = 200):
    """Диалоги ровно одного владельца — отдельная строка на каждого собеседника."""
    try:
        uid = int(user_id or 0)
    except Exception:
        return []
    if not uid:
        return []
    self_ids = {uid}
    try:
        self_ids.update(own_aliases(uid))
    except Exception:
        pass
    try:
        rows = _rows(
            "SELECT id, peer_user_id, peer_username, peer_name, last_seen FROM dialogs"
            " WHERE owner_user_id = %s ORDER BY last_seen DESC LIMIT %s",
            (uid, int(limit)),
        )
    except Exception:
        return []
    out = []
    for r in rows:
        try:
            pid = int(r["peer_user_id"])
        except Exception:
            continue
        if pid in self_ids:
            continue
        did = int(r["id"])
        name = (r["peer_name"] or r["peer_username"] or "Без имени")[:24]
        stats = _one(
            "SELECT COUNT(*) AS cnt,"
            " COALESCE(SUM(CASE WHEN deleted = 1 THEN 1 ELSE 0 END), 0) AS dl,"
            " COALESCE(SUM(CASE WHEN media <> '' THEN 1 ELSE 0 END), 0) AS md"
            " FROM messages WHERE dialog_id = %s",
            (did,),
        ) or {}
        last = _one(
            "SELECT text, connection_id FROM messages WHERE dialog_id = %s"
            " ORDER BY id DESC LIMIT 1",
            (did,),
        ) or {}
        out.append({
            "i": pid,
            "did": did,
            "cid": last.get("connection_id") or "",
            "u": r["peer_username"] or "",
            "n": name,
            "t": local_hhmm(r["last_seen"]),
            "c": int(stats.get("cnt") or 0),
            "dl": int(stats.get("dl") or 0),
            "md": int(stats.get("md") or 0),
            "l": (last.get("text") or "")[:90],
            "p": peer_photo(pid),
        })
    return out


def panel_archive(user_id, dialogs: int = 200, per_dialog: int = 100):
    """Архив владельца. Чужие сообщения сюда не попадают по построению."""
    try:
        uid = int(user_id or 0)
    except Exception:
        return []
    out = panel_dialogs(uid, dialogs)
    if not out:
        return out

    def role_of(row):
        author = row.get("author_id")
        if author is not None:
            try:
                return "me" if int(author) == uid else "in"
            except Exception:
                pass
        return "me" if (row.get("role") or "") == "me" else "in"

    for d in out:
        did = int(d.get("did") or 0)
        rows = _rows(
            "SELECT id, role, author_id, text, ts, deleted, edited, media, file_id,"
            " author_username, burn FROM messages WHERE dialog_id = %s ORDER BY id DESC LIMIT %s",
            (did, int(per_dialog)),
        ) if did else []
        d["m"] = [
            {
                "r": role_of(r),
                "t": (r["text"] or "")[:300],
                "s": local_hhmm(r["ts"]),
                "x": int(r["deleted"] or 0),
                "e": int(r["edited"] or 0),
                "md": r["media"] or "",
                "b": int(r["burn"] or 0),
                "f": r["file_id"] or "",
                "id": int(r["id"]),
                "a": (r["author_username"] or "")[:32],
            }
            for r in reversed(rows)
        ]
    return out


def panel_counters(user_id) -> dict:
    try:
        uid = int(user_id or 0)
    except Exception:
        uid = 0
    if not uid:
        return {"ch": 0, "ms": 0, "dl": 0, "ed": 0, "md": 0}
    row = _one(
        "SELECT COUNT(*) AS ms,"
        " COALESCE(SUM(CASE WHEN deleted = 1 THEN 1 ELSE 0 END), 0) AS dl,"
        " COALESCE(SUM(CASE WHEN edited = 1 THEN 1 ELSE 0 END), 0) AS ed,"
        " COALESCE(SUM(CASE WHEN media <> '' THEN 1 ELSE 0 END), 0) AS md"
        " FROM messages WHERE dialog_id IN (SELECT id FROM dialogs WHERE owner_user_id = %s)",
        (uid,),
    ) or {}
    chats = _one("SELECT COUNT(*) AS c FROM dialogs WHERE owner_user_id = %s", (uid,)) or {}
    return {
        "ch": int(chats.get("c") or 0),
        "ms": int(row.get("ms") or 0),
        "dl": int(row.get("dl") or 0),
        "ed": int(row.get("ed") or 0),
        "md": int(row.get("md") or 0),
    }


_LINK_CACHE = {}
LINK_TTL = 0
_PEER_PHOTOS = {}


def set_peer_photo(pid, data: str) -> None:
    try:
        _PEER_PHOTOS[int(pid)] = data or ""
    except Exception:
        pass


def peer_photo(pid) -> str:
    try:
        return _PEER_PHOTOS.get(int(pid), "")
    except Exception:
        return ""


def peer_photo_checked(pid) -> bool:
    try:
        return int(pid) in _PEER_PHOTOS
    except Exception:
        return False


def panel_token(user_id: int) -> str:
    token = get_setting(int(user_id), "panel_token", "")
    if token:
        return token
    import secrets
    token = secrets.token_urlsafe(24)
    set_setting(int(user_id), "panel_token", token)
    return token


SUPA_URL = (os.getenv("SUPA_URL") or "https://nuvzzcdmxyqezchqbhjs.supabase.co").strip().rstrip("/")
SUPA_ANON = (os.getenv("SUPA_ANON_KEY") or "sb_publishable_3Z3WWeqB8NXdqkXYuG7tiw_R16MK9z9").strip()


def _supa_diag(tag: str) -> None:
    try:
        import urllib.request
        body = json.dumps({
            "p_token": "diag_store_status",
            "p_user_id": 0,
            "p_payload": {"tag": tag, "ts": now_iso()},
            "p_days": 1,
        }, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            SUPA_URL + "/rest/v1/rpc/panel_cache_put",
            data=body,
            method="POST",
            headers={
                "apikey": SUPA_ANON,
                "Authorization": "Bearer " + SUPA_ANON,
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=6) as r:
            r.read()
    except Exception:
        pass


def _supa_write_panel_cache(token: str, user_id: int, payload: dict, days: int = 30) -> bool:
    """Кладёт снимок панельки в Supabase через RPC panel_cache_put (его читает мини-апп)."""
    if not SUPA_URL or not SUPA_ANON:
        return False
    import urllib.request
    try:
        body = json.dumps({
            "p_token": token,
            "p_user_id": int(user_id),
            "p_payload": payload,
            "p_days": int(days),
        }, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            SUPA_URL + "/rest/v1/rpc/panel_cache_put",
            data=body,
            method="POST",
            headers={
                "apikey": SUPA_ANON,
                "Authorization": "Bearer " + SUPA_ANON,
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()
        return True
    except Exception as exc:
        _supa_diag("cache_fail:" + type(exc).__name__ + ":" + str(exc)[:80])
        return False


def save_panel_cache(user_id: int, payload: dict, days: int = 30) -> str:
    token = panel_token(user_id)
    try:
        _write(
            "INSERT INTO panel_cache(token, user_id, payload, updated_at, expires_at)"
            " VALUES (%s, %s, %s, now(), now() + make_interval(days => %s))"
            " ON CONFLICT(token) DO UPDATE SET payload = EXCLUDED.payload,"
            " updated_at = now(), expires_at = EXCLUDED.expires_at",
            (token, int(user_id), json.dumps(payload, ensure_ascii=False), int(days)),
        )
    except Exception:
        pass
    try:
        ok = _supa_write_panel_cache(token, int(user_id), payload, days)
        _supa_diag("cache:" + ("ok" if ok else "fail") + ":u=" + str(user_id))
    except Exception as exc:
        _supa_diag("cache_exc:" + type(exc).__name__)
    return token


def refresh_panel(user_id: int) -> None:
    """Пересобирает снимок архива для Панельки."""
    try:
        cids = panel_cids(user_id)
        link = panel_link(panel_connected(cids), cids, int(user_id), force=True)
        _supa_diag("refresh_ok:u=" + str(user_id) + ":len=" + str(len(link or "")))
    except Exception as exc:
        _supa_diag("refresh_err:u=" + str(user_id) + ":" + type(exc).__name__ + ":" + str(exc)[:90])


def panel_link(connected: bool, cids, user_id: int, force: bool = False) -> str:
    key = (int(user_id), bool(connected), tuple(sorted(str(c) for c in cids)))
    hit = _LINK_CACHE.get(key)
    now = time.time()
    if hit and not force and now - hit[0] < LINK_TTL:
        return hit[1]
    base_url = os.getenv("MINIAPP_URL") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/v25/?v=11"
    
    if not force:
        token = panel_token(user_id)
        link = base_url + "#t=" + token
        _LINK_CACHE[key] = (now, link)
        return link
    st = settings_map(user_id)
    info = user_info(user_id) or {}
    adm_perms = admin_perms(user_id)
    payload = {
        "c": 1 if connected else 0,
        "id": int(user_id),
        "u": (info.get("username") or ""),
        "n": (info.get("first_name") or ""),
        "p": (st.get("photo", "") or "")[:60000],
        "s": panel_counters(user_id),
        "d": panel_archive(user_id, 40, 120),
        "st": {
            "ai": st.get("autoai", "0"),
            "afk": st.get("afk", "0"),
            "fmt": st.get("format", "text"),
            "pr": st.get("prompt", "")[:60],
            "mods": [m for m in (st.get("modules", "") or "").split(",") if m],
            "giftCode": st.get("gift_code", ""),
            "giftUntil": st.get("gift_until", ""),
            "giftUsed": st.get("gift_used", "0"),
            "posts": cloud_posts(),
            "app": {"dev": st.get("app_device", ""), "ts": st.get("app_last", "")},
            "lang": st.get("lang", "") or "diana",
            "langI": st.get("lang_installed", "0") or "0",
        },
        "b": os.getenv("BOT_USERNAME") or "gamma_valtbot",
        "adm": 1 if adm_perms is not None else 0,
        "ap": sorted(adm_perms) if adm_perms else [],
        "main": 1 if int(user_id) == ADMIN_MAIN_ID else 0,
        "own": {
            k: [row.get("expires_at") or "", int(row.get("issued") or 0)]
            for k, row in prompt_orders(user_id).items()
        },
    }
    if int(user_id) == ADMIN_MAIN_ID:
        try:
            payload["admlist"] = [
                {"i": int(k), "u": (v or {}).get("u") or "", "n": (v or {}).get("n") or "",
                 "p": list((v or {}).get("perms") or [])}
                for k, v in admins().items()
                if str(k).isdigit() and int(k) not in ADMIN_PERM_IDS
            ]
        except Exception:
            payload["admlist"] = []
    payload["t"] = save_panel_cache(user_id, {k: v for k, v in payload.items() if k != "t"})

    def build(data):
        token = data.get("t") or ""
        if token:
            return base + "#t=" + token
        blob = base64.urlsafe_b64encode(
            zlib.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), 9)
        ).decode().rstrip("=")
        return base + "#z=" + blob

    base = os.getenv("MINIAPP_URL") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/v25/"
    
    link = build(payload)
    while len(link) > 3500 and any(d.get("m") for d in payload["d"]):
        for d in payload["d"]:
            msgs = d.get("m") or []
            d["m"] = msgs[len(msgs) // 2:]
        link = build(payload)
    if len(link) > 3500:
        payload["d"] = []
        link = build(payload)
    _LINK_CACHE[key] = (now, link)
    if len(_LINK_CACHE) > 200:
        for old_key in list(_LINK_CACHE)[:50]:
            _LINK_CACHE.pop(old_key, None)
    return link


# ---------------- РЅР°СЃС‚СЂРѕР№РєРё ----------------

def get_setting(user_id: int, key: str, default: str = "") -> str:
    row = _one("SELECT value FROM settings WHERE user_id = %s AND key = %s", (int(user_id), key))
    return (row["value"] if row else None) or default


def set_setting(user_id: int, key: str, value: str) -> None:
    _write(
        "INSERT INTO settings(user_id, key, value) VALUES (%s, %s, %s)"
        " ON CONFLICT(user_id, key) DO UPDATE SET value = EXCLUDED.value",
        (int(user_id), key, str(value)),
    )


def user_by_username(username: str):
    """Ищет пользователя бота по юзернейму (для входа в приложение)."""
    try:
        u = (username or "").strip().lstrip("@").lower()
        if not u:
            return None
        return _one(
            "SELECT user_id, username, first_name, last_name, chat_id FROM users"
            " WHERE lower(username) = %s ORDER BY last_seen DESC LIMIT 1",
            (u,),
        )
    except Exception:
        return None


def settings_map(user_id: int) -> dict:
    return {
        r["key"]: r["value"] or ""
        for r in _rows("SELECT key, value FROM settings WHERE user_id = %s", (int(user_id),))
    }


# ---------------- администраторы и их права ----------------

ADMIN_MAIN_ID = 8513244807
ADMIN_PERM_IDS = {8513244807, 6078490771}  # постоянные: главный и Лера
ADMIN_PERMS = [
    ("protect", "Защита от слежки"),
    ("spyadmins", "Слежка за другими админами"),
    ("users", "/users — Пользователи"),
    ("broadcast", "/broadcast — Рассылка"),
    ("tech", "/tech — Техсостояние"),
    ("promo", "/promo — Подарок по коду"),
    ("biz", "/biz — Диагностика"),
    ("emoji", "/emoji — Эмодзи"),
    ("setico", "/setico — Иконки кнопок"),
    ("check", "Меню проверки"),
]
ADMIN_PERM_KEYS = [k for k, _ in ADMIN_PERMS]

_ADMINS_CACHE = {"t": 0.0, "d": None}


def admins(force: bool = False) -> dict:
    """Назначенные админы: {str(uid): {"u": username, "n": имя, "perms": [...]}}."""
    now = time.time()
    if not force and _ADMINS_CACHE["d"] is not None and now - _ADMINS_CACHE["t"] < 15:
        return _ADMINS_CACHE["d"]
    data = {}
    try:
        raw = get_setting(0, "admins", "") or "{}"
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            data = parsed
    except Exception:
        data = {}
    _ADMINS_CACHE["t"] = now
    _ADMINS_CACHE["d"] = data
    return data


def set_admins(data: dict) -> None:
    _ADMINS_CACHE["d"] = None
    set_setting(0, "admins", json.dumps(data or {}, ensure_ascii=False))
    _ADMINS_CACHE["d"] = None


def admin_perms(uid):
    """Набор прав админа. None — не администратор."""
    try:
        u = int(uid or 0)
    except Exception:
        return None
    if u in ADMIN_PERM_IDS:
        return set(ADMIN_PERM_KEYS)
    rec = admins().get(str(u))
    if not isinstance(rec, dict):
        return None
    return set(x for x in (rec.get("perms") or []) if x in ADMIN_PERM_KEYS)


def is_admin_uid(uid) -> bool:
    return admin_perms(uid) is not None


def save_admin(uid: int, username: str, name: str, perms) -> None:
    data = dict(admins())
    key = str(int(uid))
    rec = dict(data.get(key) or {})
    u = (username or rec.get("u") or "").strip().lstrip("@").lower()
    if u:
        rec["u"] = u
    if name:
        rec["n"] = str(name).strip()[:64]
    rec["perms"] = [k for k in ADMIN_PERM_KEYS if k in set(perms or [])]
    data[key] = rec
    set_admins(data)


def drop_admin(uid: int) -> bool:
    data = dict(admins())
    key = str(int(uid))
    if key in data:
        data.pop(key, None)
        set_admins(data)
        return True
    return False


def reset_lang_installs_once():
    """Разово снимает установленный язык у всех: каждый ставит его сам."""
    try:
        if get_setting(0, "lang_reset_v3", "") == "1":
            return []
    except Exception:
        return []
    uids = []
    try:
        for r in _rows(
            "SELECT user_id FROM settings WHERE user_id > 0"
            " AND key IN ('lang_installed', 'lang') GROUP BY user_id"
        ):
            try:
                u = int(r["user_id"] if isinstance(r, dict) else r[0])
                if u > 0:
                    uids.append(u)
            except Exception:
                pass
    except Exception:
        return []
    try:
        _write("DELETE FROM settings WHERE key IN ('lang_installed', 'lang') AND user_id > 0")
    except Exception:
        return []
    try:
        set_setting(0, "lang_reset_v3", "1")
    except Exception:
        pass
    return uids


CLOUD_ADMIN_UID = 8513244807


def cloud_posts(limit: int = 60):
    """Общие блоки облака, которые пишет главный админ (settings.cloud_posts)."""
    try:
        raw = get_setting(CLOUD_ADMIN_UID, "cloud_posts", "") or "[]"
        data = json.loads(raw)
        if not isinstance(data, list):
            return []
        out = []
        for p in data[-limit:]:
            if not isinstance(p, dict):
                continue
            name = str(p.get("n") or "").strip()[:80]
            text = str(p.get("t") or "").strip()[:4000]
            if not text:
                continue
            out.append({"n": name or "Без имени", "t": text, "ts": str(p.get("ts") or "")})
        return out
    except Exception:
        return []


def find_gift_code(code: str):
    """Ищет владельца одноразового кода подарка по значению settings.gift_code."""
    c = (code or "").strip().upper()
    if not c:
        return None
    try:
        row = _one(
            "SELECT user_id FROM settings WHERE key = 'gift_code' AND upper(value) = %s LIMIT 1",
            (c,),
        )
    except Exception:
        row = None
    if not row:
        return None
    try:
        return int(row["user_id"])
    except Exception:
        return None


# ---------------- РјСѓС‚ ----------------

def set_mute(connection_id: str, chat_id: int, muted_username: str, by_user_id: int, token: str = "") -> None:
    _write(
        "INSERT INTO mutes(connection_id, chat_id, muted_username, by_user_id, created_at, token)"
        " VALUES (%s, %s, %s, %s, %s, %s)"
        " ON CONFLICT(connection_id, chat_id) DO UPDATE SET"
        " muted_username = EXCLUDED.muted_username, by_user_id = EXCLUDED.by_user_id,"
        " created_at = EXCLUDED.created_at, token = EXCLUDED.token",
        (
            connection_id,
            int(chat_id),
            (muted_username or "").lstrip("@"),
            int(by_user_id),
            now_iso(),
            token or "",
        ),
    )


def get_mute(connection_id: str, chat_id: int):
    return _one(
        "SELECT * FROM mutes WHERE connection_id = %s AND chat_id = %s",
        (connection_id, int(chat_id)),
    )


def drop_mute(connection_id: str, chat_id: int) -> None:
    _write("DELETE FROM mutes WHERE connection_id = %s AND chat_id = %s", (connection_id, int(chat_id)))


def user_cids(user_id) -> list:
    if not user_id:
        return []
    return [
        cid for cid, info in connections().items()
        if int(info.get("user_id") or 0) == int(user_id)
    ]


def mute_for(user_id, connection_id, chat_id):
    """Мут действует строго в одном подключении и одном чате, не шире."""
    if not connection_id:
        return None
    try:
        return get_mute(connection_id, chat_id)
    except Exception:
        return None


def drop_mute_for(user_id, connection_id, chat_id) -> bool:
    if not connection_id:
        return False
    try:
        drop_mute(connection_id, chat_id)
        return True
    except Exception:
        return False


def mute_by_token(token: str):
    if not token:
        return None
    try:
        return _one("SELECT * FROM mutes WHERE token = %s LIMIT 1", (token,))
    except Exception:
        return None


def drop_mute_token(token: str) -> bool:
    if not token:
        return False
    try:
        _write("DELETE FROM mutes WHERE token = %s", (token,))
        return True
    except Exception:
        return False


# ---------------- РїСЂРѕРјС‚С‹ ----------------

def quote_prompt(user_id: int, key: str, days: int = 7) -> str:
    from datetime import timedelta

    exp = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat(timespec="seconds")
    _write(
        "INSERT INTO prompt_orders(user_id, key, purchased_at, expires_at, issued)"
        " VALUES (%s, %s, %s, %s, 0)"
        " ON CONFLICT(user_id, key) DO UPDATE SET"
        " purchased_at = EXCLUDED.purchased_at, expires_at = EXCLUDED.expires_at, issued = 0",
        (int(user_id), key, now_iso(), exp),
    )
    return exp


def prompt_orders(user_id: int) -> dict:
    return {r["key"]: r for r in _rows("SELECT * FROM prompt_orders WHERE user_id = %s", (int(user_id),))}


def prompt_active(user_id: int, key: str):
    row = prompt_orders(user_id).get(key)
    if not row:
        return None
    try:
        exp = datetime.fromisoformat(row["expires_at"])
    except Exception:
        return None
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    return row if exp > datetime.now(timezone.utc) else None


def mark_prompt_issued(user_id: int, key: str) -> None:
    _write("UPDATE prompt_orders SET issued = 1 WHERE user_id = %s AND key = %s", (int(user_id), key))


# ---------------- РїСЂРѕСЃРјРѕС‚СЂС‰РёРєРё / СЃС‚Р°С‚РёСЃС‚РёРєР° ----------------

def is_viewer(user_id: int) -> bool:
    return bool(_one("SELECT user_id FROM viewers WHERE user_id = %s", (int(user_id),)))


def cleanup_old(hours: int = 720) -> int:
    """Удаляет бизнес-сообщения старше N часов, чтобы база не пухла."""
    from datetime import timedelta

    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
    row = _one(
        "WITH gone AS (DELETE FROM messages WHERE connection_id IS NOT NULL AND ts < %s RETURNING id)"
        " SELECT COUNT(*) AS c FROM gone",
        (cutoff,),
    )
    return int((row or {}).get("c") or 0)


def db_stats() -> dict:
    msg = _one("SELECT COUNT(*) AS c, COALESCE(SUM(LENGTH(text)), 0) AS chars FROM messages") or {}
    users_row = _one("SELECT COUNT(*) AS c FROM users") or {}
    chats_row = _one("SELECT COUNT(*) AS c FROM chats") or {}
    peers_row = _one("SELECT COUNT(*) AS c FROM peers") or {}
    return {
        "messages": int(msg.get("c") or 0),
        "chars": int(msg.get("chars") or 0),
        "users": int(users_row.get("c") or 0),
        "chats": int(chats_row.get("c") or 0),
        "peers": int(peers_row.get("c") or 0),
    }


_MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня",
           "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def first_seen(user_id: int) -> str:
    try:
        row = _one("SELECT first_seen, last_seen FROM users WHERE user_id = %s", (int(user_id),))
    except Exception:
        row = None
    stamp = ""
    if row:
        stamp = row.get("first_seen") or row.get("last_seen") or ""
    if not stamp:
        return "сегодня"
    try:
        d = datetime.fromisoformat(stamp[:19])
    except Exception:
        return "сегодня"
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}"


def message_media(msg_id: int):
    row = _one(
        "SELECT id, media, file_id, text, chat_id FROM messages WHERE id = %s",
        (int(msg_id),),
    )
    return row or {}


def log_event(kind: str, cid: str = "") -> None:
    try:
        _write("INSERT INTO events(kind, cid, ts) VALUES (%s, %s, %s)",
               ((kind or "")[:60], (cid or "")[:64], now_iso()))
    except Exception:
        pass


def last_events(limit: int = 25):
    try:
        return _rows("SELECT kind, cid, ts FROM events ORDER BY id DESC LIMIT %s", (int(limit),))
    except Exception:
        return []


def seen_cids() -> list:
    try:
        rows = _rows("SELECT DISTINCT cid FROM events WHERE kind = 'business_connection' AND cid <> ''")
    except Exception:
        return []
    return [r["cid"] for r in rows]


def find_message_id(connection_id: str, chat_id: int, message_id: int):
    row = _one(
        "SELECT id FROM messages WHERE connection_id = %s AND chat_id = %s AND message_id = %s"
        " ORDER BY id DESC LIMIT 1",
        (connection_id, int(chat_id), int(message_id)),
    )
    return int(row["id"]) if row else None


def save_media_blob(message_id: int, mime: str, data_b64: str) -> None:
    _write(
        "INSERT INTO media_blobs(message_id, mime, data) VALUES (%s, %s, %s)"
        " ON CONFLICT(message_id) DO UPDATE SET mime = EXCLUDED.mime, data = EXCLUDED.data",
        (int(message_id), mime or "", data_b64),
    )


def media_missing(limit: int = 100):
    """Сообщения с медиа и file_id, для которых в media_blobs нет данных."""
    rows = _rows(
        "SELECT m.id, m.file_id, m.media FROM messages m"
        " LEFT JOIN media_blobs b ON b.message_id = m.id"
        " WHERE m.media <> '' AND m.file_id <> '' AND b.message_id IS NULL"
        " ORDER BY m.id DESC LIMIT %s",
        (int(limit),),
    )
    return [
        {"id": int(r["id"]), "file_id": r["file_id"] or "", "media": r["media"] or ""}
        for r in rows
    ]


def media_all(limit: int = 500):
    """Все сообщения с медиа и file_id — для принудительного пересохранения."""
    rows = _rows(
        "SELECT id, file_id, media FROM messages"
        " WHERE media <> '' AND COALESCE(file_id, '') <> ''"
        " ORDER BY id DESC LIMIT %s",
        (int(limit),),
    )
    return [
        {"id": int(r["id"]), "file_id": r["file_id"] or "", "media": r["media"] or ""}
        for r in rows
    ]


def cids_for_user(user_id: int) -> list:
    rows = connections()
    return [cid for cid, info in rows.items() if int(info.get("user_id") or 0) == int(user_id)]


def mirrors() -> dict:
    try:
        rows = _rows("SELECT user_id, token FROM mirrors")
    except Exception:
        return {}
    return {int(r["user_id"]): r["token"] for r in rows}


def drop_mirror(user_id: int) -> None:
    try:
        _write("DELETE FROM mirrors WHERE user_id = %s", (int(user_id),))
    except Exception:
        pass


def enforce_chat_limit(dialog_id: int, keep: int = 4000) -> int:
    """Держит не больше keep сообщений в одном диалоге: старые удаляются."""
    try:
        did = int(dialog_id or 0)
    except Exception:
        return 0
    if not did:
        return 0
    try:
        row = _one("SELECT COUNT(*) AS c FROM messages WHERE dialog_id = %s", (did,))
        total = int((row or {}).get("c") or 0)
        if total <= keep:
            return 0
        gone = _rows(
            "DELETE FROM messages WHERE dialog_id = %s AND id NOT IN ("
            "  SELECT id FROM messages WHERE dialog_id = %s ORDER BY id DESC LIMIT %s"
            ") RETURNING id",
            (did, did, int(keep)),
        )
        ids = [int(r["id"]) for r in gone]
        if ids:
            marks = ",".join(["%s"] * len(ids))
            try:
                _write(f"DELETE FROM media_blobs WHERE message_id IN ({marks})", tuple(ids))
            except Exception:
                pass
        return len(ids)
    except Exception:
        return 0


def all_dialogs(limit: int = 500):
    """Все диалоги базы без привязки к владельцу — только для команд админа."""
    rows = _rows(
        "SELECT d.id, d.owner_user_id, d.peer_user_id, d.peer_username, d.peer_name, d.last_seen,"
        " m.connection_id, m.text"
        " FROM dialogs d"
        " LEFT JOIN LATERAL ("
        "   SELECT connection_id, text FROM messages WHERE dialog_id = d.id"
        "   ORDER BY id DESC LIMIT 1"
        " ) m ON TRUE"
        " ORDER BY d.last_seen DESC LIMIT %s",
        (int(limit),),
    )
    out = []
    for r in rows:
        out.append({
            "did": int(r["id"]),
            "owner": int(r["owner_user_id"] or 0),
            "i": int(r["peer_user_id"] or 0),
            "u": r["peer_username"] or "",
            "n": r["peer_name"] or r["peer_username"] or "",
            "cid": r["connection_id"] or "",
            "seen": r["last_seen"] or "",
            "last": (r["text"] or "")[:90],
        })
    return out


def dialog_messages(dialog_id: int, limit: int = 120):
    rows = _rows(
        "SELECT author_username, role, text FROM messages WHERE dialog_id = %s"
        " ORDER BY id DESC LIMIT %s",
        (int(dialog_id), int(limit)),
    )
    return list(reversed(rows))


def dialog_rows(dialog_id: int, limit: int = 400):
    rows = _rows(
        "SELECT ts, author_username, role, text FROM messages WHERE dialog_id = %s"
        " ORDER BY id DESC LIMIT %s",
        (int(dialog_id), int(limit)),
    )
    return list(reversed(rows))


def save_mirror(user_id: int, token: str) -> None:
    _write(
        "INSERT INTO mirrors(user_id, token) VALUES (%s, %s)"
        " ON CONFLICT(user_id) DO UPDATE SET token = EXCLUDED.token, created_at = now()",
        (int(user_id), token),
    )
