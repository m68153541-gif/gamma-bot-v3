"""Проверка владельцев business-подключений.

Сверяет то, что записано в базе, с ответом Telegram getBusinessConnection.
Печатает только ID и юзернеймы, без текстов сообщений.

    python -u tools/check_owners.py          # только проверка
    python -u tools/check_owners.py --fix    # и починить владельцев в базе
"""

import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def tg(method: str, **params) -> dict:
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{method}", data)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def main() -> None:
    if not TOKEN:
        raise SystemExit("нет TELEGRAM_BOT_TOKEN")
    fix = "--fix" in sys.argv
    store.init()
    conns = store.connections()
    print(f"подключений в базе: {len(conns)}", flush=True)

    bad = []
    unknown = []
    ok = 0
    for cid, info in conns.items():
        try:
            res = tg("getBusinessConnection", business_connection_id=cid)
        except Exception as exc:
            unknown.append((cid, type(exc).__name__))
            continue
        if not res.get("ok"):
            unknown.append((cid, str(res.get("description"))[:60]))
            continue
        c = res.get("result") or {}
        user = c.get("user") or {}
        real = int(user.get("id") or 0)
        stored = int(info.get("user_id") or 0)
        if real == stored:
            ok += 1
            continue
        peers = store._one(
            "SELECT COUNT(*) AS c FROM peers WHERE connection_id = %s", (cid,)
        ) or {}
        bad.append({
            "cid": cid,
            "stored": stored,
            "stored_name": info.get("username") or "",
            "real": real,
            "real_name": user.get("username") or "",
            "peers": int(peers.get("c") or 0),
            "enabled": bool(c.get("is_enabled")),
        })

    print(f"совпало: {ok}", flush=True)
    print(f"владелец в базе не тот: {len(bad)}", flush=True)
    for b in bad:
        print(
            f"  cid={b['cid'][:16]}… база={b['stored']} @{b['stored_name']} "
            f"telegram={b['real']} @{b['real_name']} чатов={b['peers']} "
            f"включено={b['enabled']}",
            flush=True,
        )
    print(f"telegram не знает: {len(unknown)}", flush=True)
    for cid, err in unknown[:15]:
        print(f"  cid={cid[:16]}… {err}", flush=True)

    if fix and bad:
        for b in bad:
            res = tg("getBusinessConnection", business_connection_id=b["cid"])
            c = res.get("result") or {}
            user = c.get("user") or {}
            fresh = {
                "user_id": int(user.get("id") or 0),
                "username": user.get("username") or "",
                "name": " ".join(
                    x for x in (user.get("first_name") or "", user.get("last_name") or "") if x
                ),
                "enabled": bool(c.get("is_enabled")),
                "can_reply": bool(c.get("can_reply")),
                "rights": {},
            }
            store.save_connection(b["cid"], fresh)
            print(f"  исправлен cid={b['cid'][:16]}… -> {fresh['user_id']} @{fresh['username']}", flush=True)
        print("готово: владельцы обновлены", flush=True)


if __name__ == "__main__":
    main()
