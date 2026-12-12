import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import store  # noqa: E402


def main() -> None:
    store.init()
    conns = store.connections() or {}
    all_owners = {c: int((i or {}).get("user_id") or 0) for c, i in conns.items()}

    for uid in (8513244807, 6169326311, 5858221699, 5286691845):
        cids = store.panel_cids(uid)
        info = store.user_info(uid) or {}
        print("=" * 72, flush=True)
        print("user=%s @%s  cids=%s" % (uid, info.get("username"), len(cids)), flush=True)
        for d in store.panel_dialogs(cids, 200):
            chat = int(d["i"])
            rows = store._rows(
                "SELECT connection_id, author_id, role FROM messages WHERE chat_id = %s", (chat,)
            )
            mine = sum(1 for r in rows if r["connection_id"] in cids)
            foreign = len(rows) - mine
            owners_here = sorted({all_owners.get(r["connection_id"]) for r in rows if r["connection_id"] in all_owners})
            print("   chat=%-12s %-28s msgs=%-4s мои=%-4s чужие_строки=%-4s владельцы=%s" % (
                chat, (d["n"] or "")[:26], d["c"], mine, foreign, owners_here), flush=True)


if __name__ == "__main__":
    main()