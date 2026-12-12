import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {
        cid: (int((info or {}).get("user_id") or 0), (info or {}).get("username") or "")
        for cid, info in conns.items()
    }
    by_uid = {}
    for cid, (uid, name) in owners.items():
        by_uid.setdefault(uid, []).append(cid)

    print("owners:")
    for cid, (uid, name) in owners.items():
        print("   %s.. owner=%s user=%s" % (str(cid)[-6:], name, uid), flush=True)

    print("1) chats where peer=owner:", flush=True)
    rows = store._rows(
        "SELECT connection_id, chat_id, owner_username, peer_username FROM chats"
        " WHERE peer_username <> '' AND lower(peer_username) = lower(owner_username)"
    )
    print("   total:", len(rows), flush=True)

    print("2) dialogs with more than one author marked 'me':", flush=True)
    rows = store._rows(
        "SELECT connection_id, chat_id, author_username FROM messages"
        " WHERE role = 'me' AND coalesce(author_username, '') <> ''"
    )
    per_chat = {}
    for r in rows:
        per_chat.setdefault((r["connection_id"], r["chat_id"]), set()).add(r["author_username"])
    print("   total:", sum(1 for v in per_chat.values() if len(v) > 1), flush=True)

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
        n += int(row.get("c") or 0)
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
        n += int(row.get("c") or 0)
    print("   total:", n, flush=True)

    print("5) CROSS-OWNER: message stored under connection of owner A, authored by owner B:", flush=True)
    n = 0
    samples = []
    for cid, (uid, name) in owners.items():
        if not uid:
            continue
        rows = store._rows(
            "SELECT id, chat_id, author_id, author_username, role FROM messages"
            " WHERE connection_id = %s AND author_id IS NOT NULL",
            (cid,),
        )
        for r in rows:
            a = int(r["author_id"])
            if a == uid:
                continue
            other = owners.get(None)
            for c2, (u2, n2) in owners.items():
                if c2 != cid and int(u2) == a:
                    n += 1
                    if len(samples) < 40:
                        samples.append(
                            "conn ..%s (owner %s, %s) msg=%s chat=%s author=%s"
                            % (str(cid)[-6:], name, uid, r["id"], r["chat_id"], n2)
                        )
                    break
        _ = other
    for s in samples:
        print("   " + s, flush=True)
    print("   total:", n, flush=True)

    print("6) CROSS-OWNER by username only (author_id null):", flush=True)
    n = 0
    for cid, (uid, name) in owners.items():
        if not uid:
            continue
        rows = store._rows(
            "SELECT id, chat_id, author_username FROM messages"
            " WHERE connection_id = %s AND author_id IS NULL AND coalesce(author_username,'') <> ''",
            (cid,),
        )
        for r in rows:
            au = (r["author_username"] or "").lower()
            for c2, (u2, n2) in owners.items():
                if c2 != cid and (n2 or "").lower() == au:
                    n += 1
                    if n <= 40:
                        print(
                            "   conn ..%s (owner %s) msg=%s chat=%s author=@%s"
                            % (str(cid)[-6:], name, r["id"], r["chat_id"], au),
                            flush=True,
                        )
                    break
    print("   total:", n, flush=True)

    print("7) chat_id that belongs to another owner but appears in this owner's connections:", flush=True)
    n = 0
    other_ids = {int(u) for u in by_uid if u}
    for cid, (uid, name) in owners.items():
        if not uid:
            continue
        rows = store._rows(
            "SELECT DISTINCT chat_id FROM messages WHERE connection_id = %s", (cid,)
        )
        for r in rows:
            ch = int(r["chat_id"])
            if ch in other_ids and ch != uid:
                n += 1
                if n <= 40:
                    print("   conn ..%s (owner %s/%s) has chat=%s" % (str(cid)[-6:], name, uid, ch), flush=True)
    print("   total:", n, flush=True)

    print("8) for every owner: dialogs containing messages from 2+ distinct connection owners:", flush=True)
    rows = store._rows(
        "SELECT m.connection_id, m.chat_id, k.info FROM messages m"
        " JOIN connections k ON k.connection_id = m.connection_id"
    )
    agg = {}
    for r in rows:
        try:
            uid = int((r.get("info") or "{}").split('"user_id":')[1].split(",")[0])
        except Exception:
            continue
        key = (int(r["chat_id"]),)
        agg.setdefault(key, {}).setdefault(uid, set()).add(r["connection_id"])
    n = 0
    for chat, per in agg.items():
        if len(per) > 1:
            n += 1
            if n <= 40:
                print("   chat=%s owners=%s" % (chat[0], {k: len(v) for k, v in per.items()}), flush=True)
    print("   total:", n, flush=True)


if __name__ == "__main__":
    main()
