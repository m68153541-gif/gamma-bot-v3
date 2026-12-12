"""Отчёт по архиву: где сообщения могут попадать не в тот кабинет.

Печатает только числа и ID, тексты сообщений не выводит.

    python -u tools/archive_report.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store


def main() -> None:
    refresh = "--refresh" in sys.argv
    store.init()
    conns = store.connections()
    print(f"подключений: {len(conns)}", flush=True)

    orphan_peers = store._one(
        "SELECT COUNT(*) AS c FROM peers WHERE connection_id NOT IN"
        " (SELECT connection_id FROM connections)"
    ) or {}
    orphan_msgs = store._one(
        "SELECT COUNT(*) AS c FROM messages WHERE connection_id IS NOT NULL"
        " AND connection_id NOT IN (SELECT connection_id FROM connections)"
    ) or {}
    print(f"сиротских диалогов: {int(orphan_peers.get('c') or 0)}", flush=True)
    print(f"сиротских сообщений: {int(orphan_msgs.get('c') or 0)}", flush=True)

    rows = store._rows(
        "SELECT connection_id,"
        " COUNT(*) AS chats,"
        " COUNT(DISTINCT chat_id) AS uniq,"
        " COUNT(DISTINCT coalesce(nullif(owner_username, ''), '?')) AS owners,"
        " max(owner_username) AS last_owner"
        " FROM chats GROUP BY connection_id ORDER BY chats DESC"
    )
    print("подключение | чатов | уникальных chat_id | разных owner_username | владелец в базе", flush=True)
    for r in rows:
        cid = str(r["connection_id"] or "")
        info = conns.get(cid) or {}
        mark = ""
        if int(r["owners"] or 0) > 1:
            mark = "  <-- в одном подключении несколько owner_username"
        print(
            f"{cid[:16]:16s} | {int(r['chats']):5d} | {int(r['uniq']):5d} | "
            f"{int(r['owners']):3d} | {(info.get('username') or '-')}{mark}",
            flush=True,
        )

    print("", flush=True)
    print("один chat_id под разными подключениями (совпадение диалогов):", flush=True)
    dup = store._rows(
        "SELECT chat_id, COUNT(DISTINCT connection_id) AS n FROM peers"
        " GROUP BY chat_id HAVING COUNT(DISTINCT connection_id) > 1"
        " ORDER BY n DESC LIMIT 15"
    )
    for r in dup:
        print(f"  chat_id={r['chat_id']} подключений={int(r['n'])}", flush=True)
    total_dup = store._one(
        "SELECT COUNT(*) AS c FROM (SELECT chat_id FROM peers"
        " GROUP BY chat_id HAVING COUNT(DISTINCT connection_id) > 1) z"
    ) or {}
    print(f"всего таких chat_id: {int(total_dup.get('c') or 0)}", flush=True)

    print("", flush=True)
    print("что увидит пользователь в архиве:", flush=True)
    owners = {}
    for cid, info in conns.items():
        owners.setdefault(int(info.get("user_id") or 0), []).append(cid)
    for uid, cids in sorted(owners.items(), key=lambda kv: -len(kv[1])):
        mine = store.panel_cids(uid)
        foreign = [c for c in mine if int((conns.get(c) or {}).get("user_id") or 0) != uid]
        dialogs = store.panel_dialogs(mine, 500)
        print(
            f"  user={uid} подключений={len(cids)} в_панели={len(mine)} "
            f"диалогов={len(dialogs)} чужих_подключений={len(foreign)}",
            flush=True,
        )
        if refresh:
            store.refresh_panel(uid)
    if refresh:
        print(f"кэш панели пересобран для {len(owners)} владельцев", flush=True)


if __name__ == "__main__":
    main()
