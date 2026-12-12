import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402

FIX = "--fix" in sys.argv


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {cid: int((info or {}).get("user_id") or 0) for cid, info in conns.items()}

    total_wrong_me = 0
    total_wrong_peer = 0
    print("connection | owner | wrong_me | wrong_peer | messages", flush=True)
    for cid, owner in owners.items():
        if not owner:
            continue
        row = store._one(
            "SELECT COUNT(*) AS cnt,"
            " COALESCE(SUM(CASE WHEN role = 'me' AND author_id IS NOT NULL AND author_id <> %s THEN 1 ELSE 0 END), 0) AS wrong_me,"
            " COALESCE(SUM(CASE WHEN role <> 'me' AND author_id = %s THEN 1 ELSE 0 END), 0) AS wrong_peer"
            " FROM messages WHERE connection_id = %s",
            (owner, owner, cid),
        ) or {}
        wrong_me = int(row.get("wrong_me") or 0)
        wrong_peer = int(row.get("wrong_peer") or 0)
        total_wrong_me += wrong_me
        total_wrong_peer += wrong_peer
        if wrong_me or wrong_peer:
            print(
                "...%s | %s | %s | %s | %s"
                % (str(cid)[-6:], owner, wrong_me, wrong_peer, row.get("cnt")),
                flush=True,
            )
            if FIX:
                store._write(
                    "UPDATE messages SET role = 'me'"
                    " WHERE connection_id = %s AND author_id = %s AND role <> 'me'",
                    (cid, owner),
                )
                store._write(
                    "UPDATE messages SET role = 'peer'"
                    " WHERE connection_id = %s AND author_id IS NOT NULL AND author_id <> %s AND role <> 'peer'",
                    (cid, owner),
                )
    print("wrong_me:", total_wrong_me, "wrong_peer:", total_wrong_peer, "fix:", FIX, flush=True)


if __name__ == "__main__":
    main()
