import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402

uid = int(sys.argv[1]) if len(sys.argv) > 1 else 8513244807


def main() -> None:
    store.init()
    cids = store.panel_cids(uid)
    print("user:", uid, "cids:", len(cids), flush=True)
    for d in store.panel_archive(cids, 50, 40) or []:
        authors = {}
        for m in d.get("m") or []:
            key = (m.get("a") or "", m.get("r") or "")
            authors[key] = authors.get(key, 0) + 1
        print(
            "dialog %s @%s %r" % (d.get("i"), d.get("u"), d.get("n")),
            flush=True,
        )
        for (author, role), count in sorted(authors.items()):
            print("    %-24s %-3s %s" % (author or "-", role, count), flush=True)


if __name__ == "__main__":
    main()
