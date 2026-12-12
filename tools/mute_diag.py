import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402


def main() -> None:
    store.init()
    cols = store._rows(
        "SELECT column_name FROM information_schema.columns"
        " WHERE table_name = 'mutes' ORDER BY ordinal_position"
    )
    print("mutes columns:", [c["column_name"] for c in cols], flush=True)

    rows = store._rows(
        "SELECT connection_id, chat_id, muted_username, by_user_id, created_at, token"
        " FROM mutes ORDER BY created_at DESC LIMIT 20"
    )
    print("mutes rows:", len(rows), flush=True)
    for r in rows:
        cid = str(r.get("connection_id") or "")
        print(
            "  cid=...%s chat=%s by=%s token=%s at=%s"
            % (cid[-6:], r.get("chat_id"), r.get("by_user_id"), bool(r.get("token")), r.get("created_at")),
            flush=True,
        )

    want = ("h_mute", "say_ok", "say_fail", "mute_fail", "mute_del", "conn_owner", "biz_fb_mute", "biz_error")
    events = store.last_events(300) or []
    print("events tail:", flush=True)
    for e in reversed(events):
        kind = str(e.get("kind") or "")
        if any(w in kind for w in want):
            print("  %s %s ...%s" % (e.get("ts"), kind, str(e.get("cid") or "")[-6:]), flush=True)


if __name__ == "__main__":
    main()
