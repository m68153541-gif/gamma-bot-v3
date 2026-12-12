import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402


def main() -> None:
    store.init()
    conns = store.connections() or {}
    owners = {c: (int((i or {}).get("user_id") or 0), (i or {}).get("username") or "") for c, i in conns.items()}

    print("A) peers rows for the three accounts:", flush=True)
    for cid, (uid, uname) in sorted(owners.items(), key=lambda kv: kv[1][0]):
        if uid not in (8513244807, 6169326311, 5858221699):
            continue
        rows = store._rows(
            "SELECT chat_id, username, name FROM peers WHERE connection_id = %s ORDER BY chat_id", (cid,)
        )
        print("  conn ..%s owner=%s/%s peers=%s" % (str(cid)[-6:], uname, uid, len(rows)), flush=True)
        for r in rows:
            print("      chat=%s u=%r n=%r" % (r["chat_id"], r["username"], r["name"]), flush=True)

    print("B) same chat_id with different peer usernames across connections:", flush=True)
    rows = store._rows("SELECT chat_id, username, connection_id FROM peers")
    agg = {}
    for r in rows:
        agg.setdefault(int(r["chat_id"]), {}).setdefault((r["username"] or "").lower(), set()).add(r["connection_id"])
    bad = {k: v for k, v in agg.items() if len(v) > 1}
    for chat, per in bad.items():
        print("   chat=%s names=%s" % (chat, {k or "(empty)": len(v) for k, v in per.items()}), flush=True)
    print("   total:", len(bad), flush=True)

    print("C) peers row where peer username == owner username (self as peer):", flush=True)
    n = 0
    for r in store._rows("SELECT connection_id, chat_id, username FROM peers"):
        cid = r["connection_id"]
        uid, uname = owners.get(cid, (0, ""))
        if uname and (r["username"] or "").lower() == uname.lower():
            n += 1
            print("   conn ..%s owner=%s chat=%s peer=@%s" % (str(cid)[-6:], uname, r["chat_id"], r["username"]), flush=True)
    print("   total:", n, flush=True)

    print("D) pair matrix: messages stored per (connection owner -> chat_id):", flush=True)
    rows = store._rows(
        "SELECT connection_id, chat_id, COUNT(*) AS c,"
        " COALESCE(SUM(CASE WHEN role='me' THEN 1 ELSE 0 END),0) AS me"
        " FROM messages WHERE connection_id IS NOT NULL GROUP BY connection_id, chat_id"
    )
    for r in sorted(rows, key=lambda x: (owners.get(x["connection_id"], (0, ""))[0], int(x["chat_id"]))):
        cid = r["connection_id"]
        uid, uname = owners.get(cid, (0, ""))
        if uid not in (8513244807, 6169326311, 5858221699):
            continue
        print("   %s (..%s) chat=%s msgs=%s me=%s" % (uname, str(cid)[-6:], r["chat_id"], r["c"], r["me"]), flush=True)


if __name__ == "__main__":
    main()