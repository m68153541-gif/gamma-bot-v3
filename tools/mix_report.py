import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {cid: (int((info or {}).get("user_id") or 0), (info or {}).get("username") or "") for cid, info in conns.items()}

    print("1) chats where peer=owner:", flush=True)
    rows = store._rows(
        "SELECT connection_id, chat_id, owner_username, peer_username FROM chats"
        " WHERE peer_username <> '' AND lower(peer_username) = lower(owner_username)"
    )
    for r in rows[:50]:
        print("   ...%s chat=%s owner=%s" % (str(r["connection_id"])[-6:], r["chat_id"], r["owner_username"]), flush=True)
    print("   total:", len(rows), flush=True)

    print("2) dialogs with more than one author marked 'me':", flush=True)
    rows = store._rows(
        "SELECT connection_id, chat_id, author_username, COUNT(*) AS c FROM messages"
        " WHERE role = 'me' AND coalesce(author_username, '') <> ''"
        " GROUP BY connection_id, chat_id, author_username"
    )
    per_chat = {}
    for r in rows:
        key = (r["connection_id"], r["chat_id"])
        per_chat.setdefault(key, set()).add(r["author_username"])
    bad = {k: v for k, v in per_chat.items() if len(v) > 1}
    for (cid, chat), names in list(bad.items())[:30]:
        print("   ...%s chat=%s me=%s" % (str(cid)[-6:], chat, sorted(names)), flush=True)
    print("   total:", len(bad), flush=True)

    print("3) role='me' but author is not the connection owner:", flush=True)
    n = 0
    for cid, (uid, name) in owners.items():
        if not uid or not name:
            continue
        row = store._one(
            "SELECT COUNT(*) AS c FROM messages WHERE connection_id = %s AND role = 'me'"
            " AND coalesce(author_username, '') <> '' AND lower(author_username) <> lower(%s)",
            (cid, name),
        ) or {}
        cnt = int(row.get("c") or 0)
        if cnt:
            n += cnt
            print("   ...%s owner=%s count=%s" % (str(cid)[-6:], name, cnt), flush=True)
    print("   total:", n, flush=True)

    print("4) role<>'me' but author is the connection owner:", flush=True)
    n = 0
    for cid, (uid, name) in owners.items():
        if not uid or not name:
            continue
        row = store._one(
            "SELECT COUNT(*) AS c FROM messages WHERE connection_id = %s AND role <> 'me'"
            " AND coalesce(author_username, '') <> '' AND lower(author_username) = lower(%s)",
            (cid, name),
        ) or {}
        cnt = int(row.get("c") or 0)
        if cnt:
            n += cnt
            print("   ...%s owner=%s count=%s" % (str(cid)[-6:], name, cnt), flush=True)
    print("   total:", n, flush=True)


if __name__ == "__main__":
    main()
