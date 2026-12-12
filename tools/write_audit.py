import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {c: (int((i or {}).get("user_id") or 0), (i or {}).get("username") or "") for c, i in conns.items()}

    print("A) per connection: does author==owner hold for role='me'?", flush=True)
    for r in store._rows(
        "SELECT connection_id, COUNT(*) AS total,"
        " COALESCE(SUM(CASE WHEN role='me' THEN 1 ELSE 0 END),0) AS me,"
        " COALESCE(SUM(CASE WHEN role='me' AND author_id IS NOT NULL THEN 1 ELSE 0 END),0) AS me_auth,"
        " COALESCE(SUM(CASE WHEN role='peer' THEN 1 ELSE 0 END),0) AS peer"
        " FROM messages WHERE connection_id IS NOT NULL GROUP BY connection_id"
    ):
        cid = r["connection_id"]
        uid, uname = owners.get(cid, (0, "?"))
        bad_me = store._one(
            "SELECT COUNT(*) AS c FROM messages WHERE connection_id = %s AND role='me'"
            " AND author_id IS NOT NULL AND author_id <> %s",
            (cid, uid),
        ) or {}
        bad_peer = store._one(
            "SELECT COUNT(*) AS c FROM messages WHERE connection_id = %s AND role='peer'"
            " AND author_id IS NOT NULL AND author_id = %s",
            (cid, uid),
        ) or {}
        print("   ..%s %-13s total=%-4s me=%-4s bad_me=%-3s peer=%-4s bad_peer=%s" % (
            str(cid)[-6:], uname, r["total"], r["me"], int(bad_me.get("c") or 0),
            r["peer"], int(bad_peer.get("c") or 0)), flush=True)

    print("B) chats where this connection's chat_id is another KNOWN owner (a foreign account):", flush=True)
    by_uid = {}
    for cid, (uid, name) in owners.items():
        if uid:
            by_uid.setdefault(uid, []).append(cid)
    for cid, (uid, name) in owners.items():
        if not uid:
            continue
        rows = store._rows("SELECT DISTINCT chat_id FROM peers WHERE connection_id = %s", (cid,))
        foreign = [int(x["chat_id"]) for x in rows if int(x["chat_id"]) in by_uid and int(x["chat_id"]) != uid]
        if foreign:
            print("   ..%s %-13s sees chats of other bot owners: %s" % (
                str(cid)[-6:], name, foreign), flush=True)


if __name__ == "__main__":
    main()