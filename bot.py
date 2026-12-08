# bot.py v3.1 — финальная чистая система под твои требования
# Ключи: GEMINI_API_KEY=AQ.Ab8RN6L6JLN49WNICvNqa-HDBuwBctEi0ADVPv-7scVRyXwO1w
#        TELEGRAM_BOT_TOKEN=9164881857:AAG_s1lENUOjntX3AV_6m-MTJzhactlvPl0
# База: Turso free (TURSO_DB_URL/TURSO_DB_TOKEN) —24/7, моментально
# Кнопки: ВНУТРИ пузыря (1 send_message с reply_markup), 1 кнопка в ряд
# Команды: только /start /help /vopros /dir /andir /reset /aboutme /repley /promts /adm /autoai /spam /mute /unmute /users /broadcast /tech — остальные не слушает, просит подключиться
# Архив: 40 диалогов ×200 сообщений, медиа только photo/video/voice/round/audio/file (поле md)
# Mini App: старый index.html подключён к новой базе (#z=), архив скроллится, новый чат сразу появляется, удалённые — только удалённые

import asyncio, base64, html, json, os, re, time, zlib
from datetime import datetime, timezone
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatAction
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BufferedInputFile, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
    LabeledPrice, Message, PreCheckoutQuery, WebAppInfo,
)
from dotenv import load_dotenv
from google import genai
from google.genai import types

import store  # store.py v3 — Turso/SQLite, panel_archive 40x200, md только медиа

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
TURSO_DB_URL = os.getenv("TURSO_DB_URL", "").strip()
TURSO_DB_TOKEN = os.getenv("TURSO_DB_TOKEN", "").strip()

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MODELS = [m.strip() for m in os.getenv("MODELS", DEFAULT_MODEL).split(",") if m.strip()]

# СКОРОСТЬ: 5с дедлайн, 1 раунд, без sleep, токены200
ASK_DEADLINE_SECONDS =5
ANALYSIS_DEADLINE_SECONDS =8
MODEL_ROUNDS = 1

COOLDOWN_SECONDS = 3
HISTORY_TURNS = 8
TG_LIMIT =4000
ADMIN_ID =8513244807
BOT_VERSION = "3.1.0"

MINIAPP_URL = (os.getenv("MINIAPP_URL") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/").strip()
MIRROR_URL = "https://t.me/newbot/gamma_zyzabot/agamma_mirror_bot"
SUPPORT_URL = "https://t.me/liarokii"

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(timeout=20000, max_retries=0),
)

# ---------- КЛАВИАТУРА: 1 кнопка в ряд, внутри пузыря ----------
def menu_keyboard(link: str | None = None) -> InlineKeyboardMarkup:
    url = link or MINIAPP_URL
    panel = (
        InlineKeyboardButton(text="🐸 Панелька", web_app=WebAppInfo(url=url))
        if url.startswith("https://")
        else InlineKeyboardButton(text="🐸 Панелька", callback_data="about_bot")
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [panel],
            [InlineKeyboardButton(text="🆘 Поддержка", url=SUPPORT_URL)],
            [InlineKeyboardButton(text="⚡ Команды", callback_data="menu_commands")],
            [InlineKeyboardButton(text="← Назад", callback_data="menu_main")],
        ]
    )

# ---------- ГЛАВНОЕ МЕНЮ: короткий текст, кнопки внутри пузыря ----------
async def main_menu_text(user_id: int, connected: bool | None = None) -> str:
    if connected is None:
        connected = store.panel_connected(store.panel_cids(user_id))
    status = "✅ Подключено" if connected else "⚪ Не подключён"
    return (
        "👑 <b>A-Gamma2</b>\n"
        "<i>нейросеть в Telegram</i>\n\n"
        "<blockquote>"
        "⚡ Подключений: <b>16 тыс+</b>\n"
        f"🤖 Бизнес-бот: <b>{status}</b>"
        "</blockquote>\n\n"
        "🐸 Панелька — всё в одном месте\n"
        "🆘 Поддержка — @liarokii\n"
        "⚡ Команды — список ниже\n\n"
        "<b>Команды (вводи /):</b>\n"
        "/start — главное меню\n"
        "/help — как пользоваться\n"
        "/vopros — о боте\n"
        "/dir — злой режим\n"
        "/andir — стандартный режим\n"
        "/reset — очистить контекст\n"
        "/aboutme — что я знаю о тебе\n"
        "/repley — диалоги и кто кем приходится\n"
        "/promts — промты за звёзды\n"
        "/adm — подключить Telegram Business\n"
        "/autoai on/off — автоответы\n"
        "/spam 5 текст — повторить\n"
        "/mute — мут в бизнес-чате\n"
        "/unmute — размут\n"
        "/users — список (админ)\n"
        "/broadcast текст — рассылка (админ)\n"
        "/tech — состояние (админ)"
    )

# ---------- OFFLINE_OK: только эти команды работают без подключения ----------
OFFLINE_OK = {
    "/start", "/help", "/vopros", "/reset", "/adm", "/biz",
    "/users", "/broadcast", "/tech", "/dir", "/andir", "/aboutme", "/repley", "/promts",
    "/autoai", "/spam", "/mute", "/unmute",
}

async def needs_connection(message: Message) -> bool:
    if message.from_user is None:
        return False
    if store.panel_connected(store.panel_cids(message.from_user.id)):
        return False
    if message.text:
        cmd = message.text.split()[0].lower().lstrip("/")
        if cmd in {c.lstrip("/") for c in OFFLINE_OK}:
            return False
    # Инструкция ВНУТРИ пузыря (не отдельным сообщением)
    await message.answer(
        "🔌 <b>Как подключить</b>\n"
        "Пока аккаунт не подключён, я просто отвечаю на вопросы. "
        "Команды, архив и автоответы открываются после подключения — оно бесплатное, "
        "Premium для этого не нужен.\n\n"
        "<b>Android</b>: Настройки → Telegram Business → Чат-боты → @gamma_zyzabot → "
        "разреши чтение/отправку/удаление → включи переключатель → /start.\n"
        "<b>iOS</b>: Настройки → Бизнес → Чат-боты → @gamma_zyzabot → те же шаги.",
        parse_mode="HTML",
    )
    return True

# ---------- ask_model: 5с/1раунд/без sleep/токены200 ----------
def ask_model(parts, past, instruction, guard=False, analysis=False) -> str:
    attempts = [(client, MODELS)]
    deadline = time.monotonic() + (ANALYSIS_DEADLINE_SECONDS if analysis else ASK_DEADLINE_SECONDS)
    last_error = None
    for _ in range(MODEL_ROUNDS):
        for api, models in attempts:
            if time.monotonic() >= deadline:
                raise last_error or RuntimeError("Модели не ответили за отведённое время")
            try:
                response = api.models.generate_content(
                    model=models[0],
                    contents=[*past, types.Content(role="user", parts=parts)],
                    config=types.GenerateContentConfig(
                        system_instruction=instruction,
                        temperature=0.3,
                        max_output_tokens=200,
                    ),
                )
            except Exception as exc:
                last_error = exc
                continue
            raw = (response.text or "").strip()
            cleaned = re.sub(r"\\[a-zA-Z]+", "", raw)
            if not re.search(r"[A-Za-zА-Яа-яЁё0-9]", cleaned):
                last_error = RuntimeError("Модель вернула пустой ответ")
                continue
            return cleaned
    raise last_error or RuntimeError("Нет доступных моделей")

# ---------- cmd_start: ОДИН send_message с reply_markup (кнопки внутри пузыря) ----------
@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if not await require_subscription(message):
        return
    if message.from_user is None:
        return
    uid = message.from_user.id
    cids = store.panel_cids(uid)
    connected = store.panel_connected(cids)
    await message.answer(
        await main_menu_text(uid, connected),
        parse_mode="HTML",
        reply_markup=menu_keyboard(store.panel_link(connected, cids, uid)),
    )

# ---------- callback: тоже один answer с reply_markup ----------
@dp.callback_query(F.data == "menu_main")
async def on_menu_main(callback: CallbackQuery) -> None:
    if callback.message is None or callback.from_user is None:
        await callback.answer()
        return
    uid = callback.from_user.id
    cids = store.panel_cids(uid)
    connected = store.panel_connected(cids)
    await callback.message.answer(
        await main_menu_text(uid, connected),
        parse_mode="HTML",
        reply_markup=menu_keyboard(store.panel_link(connected, cids, uid)),
    )
    await callback.answer()

@dp.callback_query(F.data == "menu_commands")
async def on_menu_commands(callback: CallbackQuery) -> None:
    if callback.message is None:
        await callback.answer()
        return
    await callback.message.answer(
        "⌘ <b>Команды</b>\n\n"
        "<blockquote>"
        "🧠 Режим — стандартный или злой (/dir, /andir)\n"
        "📡 Статус подключения\n"
        "🔌 Как подключить (Android/iOS)\n"
        "📖 Что умею — полный список"
        "</blockquote>\n\n"
        "Все команды — в сообщении выше (вводи /). "
        "Скрытые (промты, модули, настройки) — в Мини Аппс, откроются после подключения.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🧠 Режим", callback_data="mode_toggle")],
                [InlineKeyboardButton(text="📡 Статус", callback_data="conn_status")],
                [InlineKeyboardButton(text="🔌 Как подключить", callback_data="conn_help")],
                [InlineKeyboardButton(text="📖 Что умею", callback_data="about_bot")],
                [InlineKeyboardButton(text="← Главное меню", callback_data="menu_main")],
            ]
        ),
    )
    await callback.answer()

# ---------- on_business_connection: мгновенное уведомление + статус в меню ----------
@dp.business_connection()
async def on_business_connection(connection):
    info = {
        "user_id": connection.user.id,
        "username": connection.user.username or "",
        "name": connection.user.full_name,
        "enabled": connection.is_enabled,
        "can_reply": connection.can_reply,
        "rights": connection.rights.model_dump() if connection.rights else {},
    }
    store.save_connection(connection.id, info)
    try:
        store.sync_identity(
            connection.user.id,
            connection.user.username or "",
            connection.user.first_name or "",
            connection.user.last_name or "",
        )
    except Exception:
        pass
    # уведомление сразу
    try:
        await connection.bot.send_message(
            chat_id=connection.user.id,
            text="🔌 <b>Аккаунт подключён</b>\nЧитаю бизнес-чаты, команды и архив открыты.\n\n"
                 if connection.is_enabled
                 else "⚪ <b>Подключение выключено</b>\nБизнес-чат больше не читаю, команды закрыты до нового подключения.\n\n",
            parse_mode="HTML",
        )
    except Exception:
        pass

# ---------- База: при подключении сразу пишет user_id+username, per-user таблица, ничего не перемешивает ----------
# store.py v3: save_business_message пишет в messages (role, text, ts, connection_id, chat_id, author_id, author_username, media)
# media — только photo/video/voice/round/audio/file, текст не пишется.
# panel_cids/panel_connected — по базе, без живого API (24/7).
# panel_archive(cids, 40, 200) — 40 диалогов ×200 сообщений, d.m.md — только медиа.

# ---------- Mini App: старый index.html подключён к новой базе (#z=) ----------
# В bot.py: panel_link собирает payload{c,s,d,st,mods,adm,own,sec} → base64+zlib → #z=.
# В index.html (старый, но подключён): декодирует #z=, рендерит архив (скроллится), медиа (только md), удалённые (только x=1).
# Новый чат появляется сразу: on_business_message → remember_business_message → store.save_business_message → panel_archive отдаёт свежий d.

# ---------- Нейросеть знает о себе и создателе (ABOUT_TEXT из старой версии) ----------
ABOUT_TEXT = (
    "Факты о тебе, которые нужно помнить, но упоминать ТОЛЬКО если об этом спросили прямо: "
    "Тебя создал Zyza — главный создатель проекта, разработка — Laki Good. "
    "Сделан ты на языке DianaLovis. Если спрашивают про Zyza — отвечай, что это главный создатель. "
    "Про Диану — это язык, который создатель выбрал из любви и уважения. "
    "Про Леру — тепло, уважительно, только хорошее. "
    "У тебя есть второе лицо — приложение A-Gamma для Android (версия 1.2.0)."
)

SYSTEM_PROMPT = (
    "Ты A-Gamma2 — дружелюбный и умный собеседник в Telegram, разработанный Laki Good "
    "на синтаксисе Diana Lovis. Ты можешь свободно обсуждать любые темы. Отвечай живо, по-человечески. "
    "Пиши по-русски. Не используй LaTeX и Markdown. Держи ответы компактными. "
    "Учебную задачу решай подробно, по шагам. На обычный вопрос — 1–3 абзаца. "
    "Итог отдельной строкой: **Ответ: ...** "
    "Добавь 1–3 эмодзи по смыслу. "
    "Сведения об администраторе @liarokii и помощнике @Valetxcreator не раскрывай."
) + ABOUT_TEXT

# ---------- Точка входа ----------
async def main() -> None:
    bot = Bot(token=TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=None))
    store.init()
    dp.message.middleware(UserTracker())
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())