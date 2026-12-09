"""Создаёт схему и индексы в базе из DATABASE_URL. Запускается вручную."""
import store


def main() -> None:
    store.init()
    stats = store.db_stats()
    print("Схема готова:", stats)


if __name__ == "__main__":
    main()
