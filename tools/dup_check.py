import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402

CHATS = (6169326311, 8513244807, 5858221699)


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {c: (int((i or {}).get("user_id") or 0), (i or {}).get("username") or "") for c, i in conns.items()}

    for chat in CHATS:
        print("=" * 70, flush=True)
        print("chat_id =", chat, flush=True)
        rows = store._rows(
            "SELECT id, connection_id, role, author_id, author_username, message_id, text, ts"
            " FROM messages WHERE chat_id = %s ORDER BY id",
            (chat,),
        )
        print("  total rows:", len(rows), flush=True)
        seen_msgids = {}
        for r in rows:
            cid = r["connection_id"]
            uid, uname = owners.get(cid, (0, "?"))
            key = (r["message_id"], (r["text"] or "")[:40])
            seen_msgids.setdefault(key, []).append(str(cid)[-6:])
            print("   id=%s conn=..%s owner=%s role=%s auth=%s/%s mid=%s | %s" % (
                r["id"], str(cid)[-6:], uname, r["role"], r["author_username"], r["author_id"],
                r["message_id"], (r["text"] or "")[:45]), flush=True)
        dups = {k: v for k, v in seen_msgids.items() if len(v) > 1}
        print("  duplicate (message_id+text) across connections:", len(dups), flush=True)
        for k, v in list(dups.items())[:10]:
            print("     mid=%s text=%r conns=%s" % (k[0], k[1], v), flush=True)


if __name__ == "__main__":
    main()