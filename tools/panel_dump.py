import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402


def dump(uid: int, names: dict) -> None:
    cids = store.panel_cids(uid)
    if not cids:
        return
    me_name = names.get(uid, "")
    print("\n=== user %s @%s cids=%s" % (uid, me_name, len(cids)), flush=True)
    for d in store.panel_archive(cids, 50, 0) or []:
        rows = store._rows(
            "SELECT author_id, author_username, role, COUNT(*) AS c FROM messages"
            " WHERE chat_id = %s AND connection_id IN (%s)"
            " GROUP BY author_id, author_username, role"
            % ("%s", ",".join(["%s"] * len(cids))),
            tuple([d.get("i")] + list(cids)),
        )
        me_authors = set()
        in_authors = set()
        for r in rows:
            name = (r.get("author_username") or str(r.get("author_id") or ""))
            if (r.get("role") or "") == "me":
                me_authors.add(name)
            else:
                in_authors.add(name)
        flag = "MIX" if len(me_authors) > 1 or (me_authors and me_name and me_name not in me_authors) else "ok"
        print(
            "  %s dialog=%s @%s me=%s in=%s"
            % (flag, d.get("i"), d.get("u"), sorted(me_authors), sorted(in_authors)),
            flush=True,
        )


def main() -> None:
    store.init()
    conns = store.connections() or {}
    names = {}
    cids_by_user = {}
    for cid, info in conns.items():
        uid = int((info or {}).get("user_id") or 0)
        if not uid:
            continue
        names[uid] = (info or {}).get("username") or names.get(uid, "")
        cids_by_user.setdefault(uid, []).append(cid)
    print("owners:", {u: (names.get(u), len(c)) for u, c in sorted(cids_by_user.items())}, flush=True)
    for uid in sorted(cids_by_user):
        dump(uid, names)


if __name__ == "__main__":
    main()
