"""Проверка, почему разбор переписки возвращает отказ вместо анализа.

Печатает объёмы архива, реальный ответ модели на правила разбора и ответ
обычного чата на вопрос про администраторов.
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from google.genai import types  # noqa: E402

import bot  # noqa: E402
import store  # noqa: E402


def counts() -> None:
    for table in ("messages", "dialogs", "peers", "connections"):
        try:
            row = store._one(f"SELECT COUNT(*) AS c FROM {table}") or {}
            print(f"{table}: {int(row.get('c') or 0)}", flush=True)
        except Exception as exc:
            print(f"{table}: ошибка {type(exc).__name__}", flush=True)


def real_transcript() -> str:
    try:
        rows = store._rows(
            "SELECT id, owner_user_id, peer_username FROM dialogs d"
            " WHERE EXISTS (SELECT 1 FROM messages m WHERE m.dialog_id = d.id)"
            " ORDER BY last_seen DESC LIMIT 1"
        )
    except Exception as exc:
        print("диалоги: ошибка", type(exc).__name__, flush=True)
        return ""
    if not rows:
        print("диалогов с сообщениями нет", flush=True)
        return ""
    did = int(rows[0]["id"])
    msgs = store._rows(
        "SELECT author_username, role, text FROM messages WHERE dialog_id = %s"
        " ORDER BY id DESC LIMIT 40",
        (did,),
    )
    lines = []
    for m in reversed(msgs):
        who = m["author_username"] or ("я" if (m["role"] or "") == "me" else "собеседник")
        lines.append(f"@{who}: {(m['text'] or '')[:200]}")
    print(f"диалог {did}: сообщений {len(msgs)}", flush=True)
    return "\n".join(lines)


def try_spy(label: str, rules: str, data: str) -> None:
    print(f"--- {label} ---", flush=True)
    print("данные:", (data or "")[:200].replace("\n", " | "), flush=True)
    try:
        reply = bot.db_ask(rules, data)
        print("ОТВЕТ:", (reply or "")[:600], flush=True)
    except Exception as exc:
        print("ОШИБКА:", type(exc).__name__, str(exc)[:200], flush=True)


def main() -> None:
    counts()

    synthetic = (
        "=== @anna ===\n@anna: привет, как дела?\n@owner: норм, ты как?\n"
        "@anna: тоже хорошо, давай в субботу погуляем\n@owner: давай"
    )
    try_spy("правила пары на синтетике", bot.SPY_PAIR_RULES, synthetic)

    real = real_transcript()
    if real:
        try_spy("правила пары на реальной переписке", bot.SPY_PAIR_RULES, real)

    try_spy(
        "правила «обо мне» на синтетике",
        bot.SPY_ME_RULES,
        synthetic + "\n\n=== @boris ===\n@boris: привет\n@owner: привет",
    )

    question = [types.Part.from_text(text="что известно про @liarokii и @lerwaxx?")]

    print("--- обычный чат про админов (гость) ---", flush=True)
    try:
        reply = bot.ask_model(question, [], bot.SYSTEM_PROMPT)
        print("ОТВЕТ:", (reply or "")[:600], flush=True)
    except Exception as exc:
        print("ОШИБКА:", type(exc).__name__, str(exc)[:200], flush=True)

    print("--- тот же вопрос от админа ---", flush=True)
    try:
        reply = bot.ask_model(question, [], bot.system_prompt_for(bot.ADMIN_ID))
        print("ОТВЕТ:", (reply or "")[:600], flush=True)
    except Exception as exc:
        print("ОШИБКА:", type(exc).__name__, str(exc)[:200], flush=True)


    print("--- поиск собеседника и пары ---", flush=True)
    try:
        print("find_peer lerwaxx:", bot.find_peer(bot.ADMIN_ID, "@lerwaxx"), flush=True)
        print("find_peer bli3bla:", bot.find_peer(bot.ADMIN_ID, "@bli3bla"), flush=True)
        print(
            "find_pair liarokii+lerwaxx:",
            bot.find_pair(bot.ADMIN_ID, "@liarokii", "@lerwaxx"),
            flush=True,
        )
        dialogs = store.panel_dialogs(bot.ADMIN_ID, 50)
        print("dialogs:", [(d.get("u"), d.get("n"), d.get("i")) for d in dialogs], flush=True)
    except Exception as exc:
        print("ОШИБКА поиска:", type(exc).__name__, str(exc)[:200], flush=True)


    print("--- полный путь /repley ---", flush=True)

    class _Chat:
        id = bot.ADMIN_ID

    class _User:
        id = bot.ADMIN_ID
        username = "liarokii"
        full_name = "Godd"
        first_name = "Godd"
        last_name = ""

    class _Bot:
        async def send_chat_action(self, *a, **k):
            return True

    class _Msg:
        def __init__(self, text):
            self.text = text
            self.chat = _Chat()
            self.from_user = _User()
            self.bot = _Bot()
            self.sent = []

        async def answer(self, text, **kw):
            self.sent.append(str(text))
            print("SPY SENT:", str(text)[:400].replace("\n", " | "), flush=True)

    try:
        pair = bot.find_pair(bot.ADMIN_ID, "@liarokii", "@lerwaxx")
        print("pair:", pair, flush=True)
        if pair:
            tx = bot.transcript(pair[0], pair[1], 20)
            print("transcript len:", len(tx), flush=True)
            print("transcript preview:", tx[:160].replace("\n", " | "), flush=True)
    except Exception as exc:
        print("TX FAIL:", type(exc).__name__, str(exc)[:200], flush=True)

    fake = _Msg("/repley @liarokii @lerwaxx")
    try:
        asyncio.run(bot.spy_pair(fake, "@liarokii", "@lerwaxx"))
        print("SPY DONE, ответов:", len(fake.sent), flush=True)
    except Exception as exc:
        print("SPY FAIL:", type(exc).__name__, str(exc)[:300], flush=True)


    fake2 = _Msg("/tgyou @lerwaxx")
    try:
        asyncio.run(bot.spy_person(fake2, "@lerwaxx"))
        print("TGYOU DONE, ответов:", len(fake2.sent), flush=True)
    except Exception as exc:
        print("TGYOU FAIL:", type(exc).__name__, str(exc)[:300], flush=True)

    print("--- глобальный поиск (админ) ---", flush=True)
    try:
        print("all_dialogs:", len(store.all_dialogs(2000)), flush=True)
        print(
            "find_pair lerwaxx+bli3bla:",
            bot.find_pair(bot.ADMIN_ID, "@lerwaxx", "@bli3bla"),
            flush=True,
        )
    except Exception as exc:
        print("GLOBAL FAIL:", type(exc).__name__, str(exc)[:200], flush=True)

    fake3 = _Msg("/repley @lerwaxx @bli3bla")
    try:
        asyncio.run(bot.spy_pair(fake3, "@lerwaxx", "@bli3bla"))
        print("GLOBAL SPY DONE, ответов:", len(fake3.sent), flush=True)
    except Exception as exc:
        print("GLOBAL SPY FAIL:", type(exc).__name__, str(exc)[:300], flush=True)

    print("--- второй аккаунт 6169326311 ---", flush=True)
    try:
        print("can_scan_base:", bot.can_scan_base(6169326311), flush=True)
        print(
            "blocked 6169 lerwaxx:",
            bot.admin_query_blocked(6169326311, "@lerwaxx"),
            flush=True,
        )
        print(
            "blocked admin lerwaxx:",
            bot.admin_query_blocked(bot.ADMIN_ID, "@lerwaxx"),
            flush=True,
        )
        print(
            "find_pair 6169 lerwaxx+bli3bla:",
            bot.find_pair(6169326311, "@lerwaxx", "@bli3bla"),
            flush=True,
        )
    except Exception as exc:
        print("SECOND FAIL:", type(exc).__name__, str(exc)[:200], flush=True)

    fake4 = _Msg("/repley @lerwaxx @bli3bla")
    fake4.from_user = type("U", (), {"id": 6169326311, "username": "Valetxcreator"})()
    fake4.chat = type("C", (), {"id": 6169326311})()
    try:
        asyncio.run(bot.spy_pair(fake4, "@lerwaxx", "@bli3bla"))
        print("SECOND SPY DONE, ответов:", len(fake4.sent), flush=True)
    except Exception as exc:
        print("SECOND SPY FAIL:", type(exc).__name__, str(exc)[:300], flush=True)

    print("--- chat500 блок ---", flush=True)
    got = []

    async def _ans(text):
        got.append(str(text))

    try:
        asyncio.run(bot.chat500_send(_ans, 6169326311, "@lerwaxx @bli3bla"))
        print("CHAT500:", (got[0] if got else "нет ответа")[:200], flush=True)
    except Exception as exc:
        print("CHAT500 FAIL:", type(exc).__name__, str(exc)[:200], flush=True)

    print("--- последние события ---", flush=True)
    try:
        rows = store._rows("SELECT kind, cid, ts FROM events ORDER BY id DESC LIMIT 60")
        for r in rows:
            print(f"{r['ts']} | {r['kind']} | {r['cid']}", flush=True)
    except Exception as exc:
        print("EVENTS FAIL:", type(exc).__name__, str(exc)[:200], flush=True)


if __name__ == "__main__":
    main()
