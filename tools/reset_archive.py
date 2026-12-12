"""Чистка архива перед новой схемой разделения.

Удаляет только содержимое архивов, но НЕ подключения: после запуска ничего
не нужно переподключать, архив начнёт заполняться заново по новой схеме
(отдельный диалог на пару «владелец + собеседник»).

Запуск:  python tools/reset_archive.py --confirm WIPE
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store  # noqa: E402

WIPE = ["messages", "media_blobs", "peers", "chats", "mutes", "dialogs", "panel_cache"]
KEEP = ["connections", "users", "settings", "mirrors", "viewers", "prompt_orders", "events"]


def count(table: str) -> int:
    try:
        row = store._one(f"SELECT COUNT(*) AS c FROM {table}")
        return int((row or {}).get("c") or 0)
    except Exception:
        return -1


def clear(table: str) -> bool:
    try:
        store._write(f"DELETE FROM {table}")
        return True
    except Exception as exc:
        print(f"  {table}: не удалось удалить ({type(exc).__name__})", flush=True)
        return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", default="")
    args = parser.parse_args()
    if (args.confirm or "").strip() != "WIPE":
        print("Нужно подтверждение: --confirm WIPE", flush=True)
        raise SystemExit(2)
    if not os.getenv("DATABASE_URL"):
        print("DATABASE_URL не задан", flush=True)
        raise SystemExit(2)

    store.init()
    print("до чистки:", flush=True)
    for table in WIPE + KEEP:
        print(f"  {table}: {count(table)}", flush=True)

    print("удаляю:", flush=True)
    for table in WIPE:
        print(f"  {table}: {'ок' if clear(table) else 'ошибка'}", flush=True)

    print("после чистки:", flush=True)
    for table in WIPE + KEEP:
        print(f"  {table}: {count(table)}", flush=True)


if __name__ == "__main__":
    main()
