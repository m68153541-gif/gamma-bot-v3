import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {c: int((i or {}).get("user_id") or 0) for c, i in conns.items()}
    mine = [c for c, u in owners.items() if u == 8513244807]

    print("chat 5169056064 rows under liarokii connections:", flush=True)
    marks = ",".join(["%s"] * len(mine))
    rows = store._rows(
        "SELECT id, connection_id, role, author_id, author_username, text, ts FROM messages"
        " WHERE chat_id = 5169056064 AND connection_id IN (" + marks + ") ORDER BY id",
        tuple(mine),
    )
    for r in rows:
        print("  id=%s ..%s role=%s auth=%s/%s | %s" % (
            r["id"], str(r["connection_id"])[-6:], r["role"], r["author_username"],
            r["author_id"], (r["text"] or "")[:60]), flush=True)
    print("total:", len(rows), flush=True)

    print("peers rows for chat 5169056064 among liarokii cids:", flush=True)
    for r in store._rows(
            "SELECT connection_id, username, name FROM peers WHERE chat_id = 5169056064", ()):
        print("  ..%s owner=%s peer=%r" % (
            str(r["connection_id"])[-6:], owners.get(r["connection_id"]), r["username"]), flush=True)


if __name__ == "__main__":
    main()