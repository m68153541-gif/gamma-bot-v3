import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {cid: (int((info or {}).get("user_id") or 0), (info or {}).get("username") or "", bool((info or {}).get("enabled"))) for cid, info in conns.items()}

    print("connections with chat 5286691845 (Den4ik77790):", flush=True)
    rows = store._rows(
        "SELECT connection_id, COUNT(*) AS c,"
        " COALESCE(SUM(CASE WHEN author_id = 5286691845 THEN 1 ELSE 0 END),0) AS den4ik,"
        " COALESCE(SUM(CASE WHEN NOT (author_id = 5286691845) AND author_id IS NOT NULL THEN 1 ELSE 0 END),0) AS other_auth"
        " FROM messages WHERE chat_id = 5286691845 GROUP BY connection_id"
    )
    for r in rows:
        cid = r["connection_id"]
        uid, uname, en = owners.get(cid, (0, "?", False))
        print(
            "   %s.. owner=%s/%s enabled=%s msgs=%s den4ik=%s other_author=%s"
            % (str(cid)[-6:], uname, uid, en, r["c"], r["den4ik"], r["other_auth"]),
            flush=True,
        )

    print("O4ny38 message roles/authors:", flush=True)
    rows = store._rows(
        "SELECT id, role, author_id, author_username, chat_id, ts FROM messages"
        " WHERE connection_id = 'O4ny38' ORDER BY id DESC LIMIT 30"
    )
    for r in rows:
        print(
            "   id=%s role=%s auth=%s/%s chat=%s ts=%s"
            % (r["id"], r["role"], r["author_id"], r["author_username"], r["chat_id"], r["ts"]),
            flush=True,
        )

    print("Which connection owns chat 5286691845 per chats table:", flush=True)
    rows = store._rows("SELECT connection_id, chat_id, owner_username, peer_username FROM chats WHERE chat_id = 5286691845")
    for r in rows:
        cid = r["connection_id"]
        uid, uname, en = owners.get(cid, (0, "?", False))
        print(
            "   %s.. owner=%s/%s peer=%s owner_username=%s"
            % (str(cid)[-6:], uname, uid, r["peer_username"], r["owner_username"]),
            flush=True,
        )


if __name__ == "__main__":
    main()