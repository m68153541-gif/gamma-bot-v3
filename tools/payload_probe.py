import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402


def main() -> None:
    store.init()
    for uid in (8513244807, 6169326311, 5858221699):
        info = store.user_info(uid) or {}
        token = store.panel_token(uid)
        row = store._one(
            "SELECT payload::text AS p, updated_at FROM panel_cache WHERE token = %s", (token,)
        ) or {}
        print("=" * 72, flush=True)
        print("user=%s @%s token=..%s updated=%s" % (uid, info.get("username"), token[-6:], row.get("updated_at")), flush=True)
        raw = row.get("p") or "{}"
        try:
            data = json.loads(raw)
        except Exception as exc:
            print("  payload не разобрался:", type(exc).__name__, flush=True)
            continue
        d = data.get("d") or []
        print("  dialogs in payload:", len(d), flush=True)
        for x in d:
            msgs = x.get("m") or []
            authors = sorted({(m.get("a") or "") for m in msgs})
            print("    chat=%-12s %-26s c=%-4s msgs=%-3s authors=%s" % (
                x.get("i"), (x.get("n") or "")[:24], x.get("c"), len(msgs), authors), flush=True)


if __name__ == "__main__":
    main()