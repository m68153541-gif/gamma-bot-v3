import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402


def main() -> None:
    store.init()
    print(
        "lang/reset:",
        store._rows(
            "SELECT user_id, key, left(value, 160) AS v FROM settings"
            " WHERE key IN ('lang', 'lang_installed', 'lang_reset_v2', 'heartbeat')"
            " ORDER BY key, user_id"
        ),
        flush=True,
    )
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

    conns = store.connections() or {}
    print("connections:", flush=True)
    for cid, info in conns.items():
        print(
            "  ...%s owner=%s user=%s enabled=%s"
            % (str(cid)[-6:], info.get("username"), info.get("user_id"), info.get("enabled")),
            flush=True,
        )

    events = store.last_events(400) or []
    print("events:", flush=True)
    for e in reversed(events):
        print(
            "  %s %s ...%s"
            % (e.get("ts"), e.get("kind"), str(e.get("cid") or "")[-6:]),
            flush=True,
        )


if __name__ == "__main__":
    main()
