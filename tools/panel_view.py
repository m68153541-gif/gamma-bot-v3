import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402


def dump(uid: int) -> None:
    cids = store.panel_cids(uid)
    print("=" * 70, flush=True)
    print("user=%s cids=%s" % (uid, len(cids)), flush=True)
    for cid in cids:
        info = (store.connections().get(cid) or {})
        print("   cid=..%s owner=%s/%s enabled=%s" % (
            str(cid)[-6:], info.get("username"), info.get("user_id"), info.get("enabled")), flush=True)
    data = store.panel_archive(cids, 200, 15)
    print("dialogs=%s" % len(data), flush=True)
    print("   self_ids=%s" % sorted({int((store.connections().get(c) or {}).get("user_id") or 0) for c in cids}), flush=True)
    for d in data:
        msgs = d.get("m") or []
        authors = sorted({(m.get("a") or "") for m in msgs if m.get("a")})
        print("  DLG chat=%s name=%r user=%r c=%s msgs=%s authors=%s" % (
            d.get("i"), d.get("n"), d.get("u"), d.get("c"), len(msgs), authors), flush=True)
        for m in msgs[-6:]:
            print("        [%s] %s: %s" % (m.get("r"), m.get("a") or "-", (m.get("t") or "")[:50]), flush=True)


def main() -> None:
    store.init()
    raw = os.getenv("USER_IDS") or "8513244807,6169326311"
    for part in raw.split(","):
        part = part.strip()
        if part:
            dump(int(part))


if __name__ == "__main__":
    main()