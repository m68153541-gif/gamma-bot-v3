"""Полная очистка архива: сообщения, чаты, собеседники, подключения."""
import store

TABLES = ("messages", "peers", "chats", "mutes", "events")


def main() -> None:
    store.init()
    for table in TABLES:
        try:
            store._write(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE")
            print("очищено:", table)
        except Exception as exc:
            print("пропущено:", table, type(exc).__name__)
    print("готово:", store.db_stats())


if __name__ == "__main__":
    main()
