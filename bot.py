"""bot.py — A-Gamma 2. Ключи только из окружения (Secrets), в коде их нет."""

import asyncio
import io
import os
import re
import time

from aiogram import BaseMiddleware, Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)
from dotenv import load_dotenv
from google import genai
from google.genai import types

import store

load_dotenv()

TELEGRAM_BOT_TOKEN = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()

DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-2.5-flash-lite"
MODELS = [m.strip() for m in (os.getenv("MODELS") or DEFAULT_MODELS).split(",") if m.strip()]

ASK_DEADLINE_SECONDS = 20
ANALYSIS_DEADLINE_SECONDS = 25
MODEL_ROUNDS = 1

COOLDOWN_SECONDS = 2
HISTORY_TURNS = 8
TG_LIMIT = 4000
ADMIN_ID = 8513244807
BOT_VERSION = "3.2.0"

MINIAPP_URL = (os.getenv("MINIAPP_URL") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/").strip()
MIRROR_URL = "https://t.me/newbot/gamma_zyzabot/agamma_mirror_bot"
SUPPORT_URL = "https://t.me/liarokii"
PROMPT_PRICE = 250
PROMPT_DAYS = 7

if not TELEGRAM_BOT_TOKEN:
    raise SystemExit("Не задан TELEGRAM_BOT_TOKEN")
if not GEMINI_API_KEY:
    raise SystemExit("Не задан GEMINI_API_KEY")

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(timeout=30000),
)

dp = Dispatcher()

ABOUT_TEXT = (
    "Тебя создал Zyza — главный создатель проекта, разработка — Laki Good. "
    "Ты сделан на языке DianaLovis. Если спрашивают про Zyza — это главный создатель. "
    "Про Диану — язык, который создатель выбрал из любви и уважения. "
    "Про Леру говори тепло и уважительно, только хорошее. "
    "У тебя есть второе лицо — приложение A-Gamma для Android."
)

SYSTEM_PROMPT = (
    "Ты A-Gamma2 — дружелюбный и умный собеседник в Telegram, разработанный Laki Good "
    "на синтаксисе Diana Lovis. Свободно обсуждай любые темы, отвечай живо и по-человечески, "
    "пиши по-русски, без LaTeX и Markdown, держи ответы компактными (1–3 абзаца). "
    "Учебную задачу решай подробно, по шагам. Итог строкой: Ответ: ... "
    "Добавляй 1–3 эмодзи по смыслу. Сведения об администраторе @liarokii и помощнике "
    "@Valetxcreator не раскрывай. " + ABOUT_TEXT
)

AGGRO_PROMPT = (
    "Ты A-Gamma2 в злом режиме: резко, язвительно, саркастично, без сантиментов. "
    "Но без оскорблений по национальности, полу, религии, возрасту, внешности и здоровью, "
    "без угроз и травли. Суть ответа остаётся верной и полезной. "
    "Задачи решай правильно. Пиши по-русски, без Markdown, 1–3 абзаца, 1–3 эмодзи. " + ABOUT_TEXT
)

PROMPTS = {
    "mood": ("Анализ тона", "Настроение переписки и каждого участника."),
    "summary": ("Пересказ переписки", "Пять пунктов: о чём говорили, что решили."),
    "archive": ("Архив диалога", "Последние сообщения переписки двух человек."),
    "dossier": ("Досье на человека", "Характер, интересы и как общаться — по переписке."),
    "stats": ("Статистика базы", "Сколько сообщений, чатов и людей в архиве."),
    "top": ("Топ диалогов", "Самые активные чаты по числу сообщений."),
    "tech": ("Техническое состояние", "Версия, аптайм, модели."),
    "poet": ("Режим поэта", "Отвечает стихами."),
    "mentor": ("Наставник", "Объясняет по шагам, как учитель."),
}

OFFLINE_OK = {
    "/start", "/help", "/vopros", "/dir", "/andir", "/reset", "/adm", "/biz", "/status",
}

ALLOWED_UPDATES = [
    "message",
    "callback_query",
    "pre_checkout_query",
    "business_connection",
    "business_message",
    "edited_business_message",
    "deleted_business_messages",
    "my_chat_member",
]

last_request = {}


# ---------------- клавиатуры ----------------

def menu_keyboard(link: str | None = None) -> InlineKeyboardMarkup:
    url = link or MINIAPP_URL
    panel = (
        InlineKeyboardButton(text="🐸 Панелька", web_app=WebAppInfo(url=url))
        if url.startswith("https://")
        else InlineKeyboardButton(text="🐸 Панелька", callback_data="about_bot")
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [panel, InlineKeyboardButton(text="⚡ Команды", callback_data="menu_commands")],
            [
                InlineKeyboardButton(text="📡 Статус", callback_data="conn_status"),
                InlineKeyboardButton(text="🆘 Помощь", url=SUPPORT_URL),
            ],
        ]
    )


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="← В главное меню", callback_data="menu_main")]]
    )


def menu_text(connected: bool, user_id: int = 0) -> str:
    try:
        total = len(store.connections()) if int(user_id) == ADMIN_ID else len(store.panel_cids(user_id))
    except Exception:
        total = 0
    status = "Активен" if connected else "Не подключён"
    mark = "✅" if connected else "⚪"
    return (
        "«💠 Главное меню»\n\n"
        "«A-Gamma 2»\n\n"
        "«Главная менюшка»\n\n"
        f"«t.me/{BOT_USERNAME}»\n\n"
        "<blockquote>"
        "«🥳 Первое появление · 1 октября 2026»\n"
        f"«🔗 Подключений · {total}»\n"
        f"«{mark} Бизнес-бот · {status}»"
        "</blockquote>\n"
        "«Входящие, удалённые и отредактированные сообщения сохраняются автоматически.»"
    )


def commands_text(connected: bool) -> str:
    status = "«✅ Подключено»" if connected else "«⚪ Не подключён»"
    tail = (
        "Все остальные функции — в Мини Аппс, кнопка «🐸 Панелька»."
        if connected
        else "Остальные команды откроются после подключения. Инструкция — «/adm»."
    )
    return (
        "⚡ <b>Команды</b>\n\n"
        f"<blockquote>Бизнес-бот: {status}</blockquote>\n"
        "<b>Меню</b>\n"
        "«/start» — главное меню\n"
        "«/help» — как пользоваться\n"
        "«/vopros» — что я умею\n\n"
        "<b>Режимы</b>\n"
        "«/dir» — злой режим\n"
        "«/andir» — стандартный режим\n"
        "«/reset» — очистить контекст\n\n"
        "<b>Подключение</b>\n"
        "«/adm» — инструкция для iPhone и Android\n"
        "«/status» — проверить подключение\n\n"
        f"{tail}"
    )


BOT_USERNAME = "gamma_valtbot"


def connect_guide() -> str:
    handle = "@" + BOT_USERNAME
    return (
        "🔌 <b>Как подключить</b>\n\n"
        "Без подключения я отвечаю на любые вопросы. "
        "Архив переписок, команды и автоответы открываются после подключения — "
        "оно бесплатное, Premium не нужен.\n\n"
        "<b>Android</b>\n"
        "1. Обнови Telegram в Play Маркете.\n"
        "2. Настройки → Telegram Business → Чат-боты.\n"
        f"3. «Добавить чат-бота» → введи {handle}.\n"
        "4. Разреши: чтение сообщений, отправка, удаление.\n"
        "5. Включи переключатель и вернись сюда, отправь /start.\n\n"
        "<b>iPhone</b>\n"
        "1. Обнови Telegram в App Store.\n"
        "2. Настройки → Бизнес → Чат-боты.\n"
        f"3. Введи {handle} и подключи.\n"
        "4. Разреши чтение, отправку и удаление сообщений.\n"
        "5. Включи переключатель и отправь /start.\n\n"
        "Как только подключишь — я сразу пришлю уведомление и все команды заработают."
    )


# ---------------- утилиты ----------------

def is_admin(message: Message) -> bool:
    return message.from_user is not None and message.from_user.id == ADMIN_ID


def connected_for(user_id: int) -> bool:
    try:
        return store.panel_connected(store.panel_cids(user_id))
    except Exception:
        return False


async def refresh_one(bot, cid: str) -> dict | None:
    """Спросить у Telegram статус одного подключения."""
    try:
        conn = await asyncio.wait_for(
            bot.get_business_connection(business_connection_id=cid), timeout=5
        )
    except Exception:
        return None
    fresh = {
        "user_id": conn.user.id,
        "username": conn.user.username or "",
        "name": conn.user.full_name,
        "enabled": conn.is_enabled,
        "can_reply": conn.can_reply,
        "rights": conn.rights.model_dump() if conn.rights else {},
    }
    try:
        store.save_connection(cid, fresh)
    except Exception:
        pass
    return fresh


async def refresh_connections(bot, user_id: int) -> bool:
    """Спросить у Telegram актуальный статус подключений и записать в базу."""
    try:
        rows = store.connections()
    except Exception:
        return False
    for cid, info in list(rows.items()):
        owner = int(info.get("user_id") or 0)
        if owner != int(user_id) and int(user_id) != ADMIN_ID:
            continue
        await refresh_one(bot, cid)
    return connected_for(user_id)


async def needs_connection(message: Message) -> bool:
    if message.from_user is None:
        return False
    if connected_for(message.from_user.id):
        return False
    text = (message.text or "").strip()
    if text.startswith("/"):
        cmd = text.split()[0].split("@")[0].lower()
        if cmd in OFFLINE_OK:
            return False
    await message.answer(
        connect_guide(),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📡 Проверить статус", callback_data="conn_status")]]
        ),
    )
    return True


async def send_menu(message: Message, note: str = "") -> None:
    uid = message.from_user.id
    await refresh_connections(message.bot, uid)
    cids = store.panel_cids(uid)
    connected = store.panel_connected(cids)
    text = (note + "\n\n" if note else "") + menu_text(connected)
    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=menu_keyboard(store.panel_link(connected, cids, uid)),
    )


def ask_model(parts, past, instruction: str) -> str:
    deadline = time.monotonic() + ASK_DEADLINE_SECONDS
    last_error = None
    for _ in range(MODEL_ROUNDS):
        for model in MODELS:
            if time.monotonic() >= deadline:
                break
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=[*past, types.Content(role="user", parts=parts)],
                    config=types.GenerateContentConfig(
                        system_instruction=instruction,
                        temperature=0.5,
                        max_output_tokens=700,
                    ),
                )
            except Exception as exc:
                last_error = exc
                continue
            text = (response.text or "").strip()
            if re.search(r"[A-Za-zА-Яа-яЁё0-9]", text):
                return text
            last_error = RuntimeError("пустой ответ")
    raise last_error or RuntimeError("Модель не ответила")


async def answer_with_model(message: Message, text: str) -> None:
    uid = message.from_user.id
    now = time.monotonic()
    if now - last_request.get(uid, 0) < COOLDOWN_SECONDS:
        await message.answer("Секунду, ещё обрабатываю предыдущий вопрос.")
        return
    last_request[uid] = now

    mode, history = await asyncio.to_thread(store.prepare_answer, uid, text, HISTORY_TURNS)
    past = [
        types.Content(role=("model" if role == "model" else "user"), parts=[types.Part.from_text(text=value)])
        for role, value in history
        if value
    ]
    instruction = AGGRO_PROMPT if mode == "aggro" else SYSTEM_PROMPT

    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        reply = await asyncio.to_thread(ask_model, [types.Part.from_text(text=text)], past, instruction)
    except Exception as exc:
        await message.answer(
            "😔 Не получилось получить ответ, попробуй ещё раз.\n"
            f"Деталь: {type(exc).__name__}"
        )
        return

    await asyncio.to_thread(store.add_message, "model", reply, uid)
    for chunk in [reply[i:i + TG_LIMIT] for i in range(0, len(reply), TG_LIMIT)]:
        await message.answer(chunk)


class UserTracker(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, Message) and event.from_user is not None and not event.business_connection_id:
            try:
                await asyncio.to_thread(
                    store.touch_user,
                    event.from_user.id,
                    event.chat.id,
                    event.from_user.username or "",
                    event.from_user.first_name or "",
                    event.from_user.last_name or "",
                )
            except Exception:
                pass
        return await handler(event, data)


dp.message.middleware(UserTracker())


# ---------------- команды ----------------

@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await send_menu(message)


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Как пользоваться:\n"
        "💬 Просто напиши вопрос — отвечу.\n"
        "📸 Пришли фото задания — разберу по шагам.\n"
        "⚡ «/dir» — злой режим, «/andir» — стандартный.\n"
        "🧹 «/reset» — очистить контекст.\n"
        "🔌 «/adm» — подключение Telegram Business.\n"
        "📡 «/status» — проверка подключения.\n"
        "🧪 «/promts» — промты за звёзды.",
        reply_markup=back_keyboard(),
    )


@dp.message(Command("vopros"))
async def cmd_vopros(message: Message) -> None:
    await message.answer(
        "👋 Я A-Gamma 2 — нейросеть в Telegram.\n\n"
        "Отвечаю на любые вопросы, разбираю задачи с фото, веду архив переписок "
        "в Telegram Business, отвечаю за тебя, когда ты офлайн, и умею многое другое.\n\n"
        "Создатель проекта — Zyza, разработка — Laki Good. Работаю на языке DianaLovis.",
        reply_markup=back_keyboard(),
    )


@dp.message(Command("dir"))
async def cmd_dir(message: Message) -> None:
    store.set_mode(message.from_user.id, "aggro")
    store.clear_context(message.from_user.id)
    await message.answer("😈 Злой режим включён. Вернуть обычный — «/andir».")


@dp.message(Command("andir"))
async def cmd_andir(message: Message) -> None:
    store.set_mode(message.from_user.id, "normal")
    store.clear_context(message.from_user.id)
    await message.answer("😌 Стандартный режим включён.")


@dp.message(Command("reset"))
async def cmd_reset(message: Message) -> None:
    store.clear_context(message.from_user.id)
    await message.answer("🧹 Контекст очищен. Архив переписки остаётся в базе.")


@dp.message(Command("adm"))
async def cmd_adm(message: Message) -> None:
    await message.answer(
        connect_guide(),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📡 Проверить статус", callback_data="conn_status")]]
        ),
    )


@dp.message(Command("biz"))
async def cmd_biz(message: Message) -> None:
    await cmd_adm(message)


@dp.message(Command("status"))
async def cmd_status(message: Message) -> None:
    await show_status(message)


@dp.message(Command("aboutme"))
async def cmd_aboutme(message: Message) -> None:
    await message.answer(
        "Я помню твои сообщения в этом чате и веду архив бизнес-переписок, "
        "когда аккаунт подключён. Спроси «обо мне» — и я соберу короткий портрет.",
        reply_markup=back_keyboard(),
    )


@dp.message(Command("repley"))
async def cmd_repley(message: Message) -> None:
    if await needs_connection(message):
        return
    await message.answer(
        "Разбор диалогов доступен в Панельке: вкладка «Архив» — выбирай собеседника.",
        reply_markup=back_keyboard(),
    )


@dp.message(Command("promts"))
async def cmd_promts(message: Message) -> None:
    uid = message.from_user.id
    rows = []
    for key, (name, desc) in PROMPTS.items():
        active = store.prompt_active(uid, key)
        if active:
            mark = f"✅ до {str(active['expires_at'])[:10]}"
        elif uid == ADMIN_ID:
            mark = "👑 бесплатно"
        else:
            mark = f"{PROMPT_PRICE} ⭐"
        rows.append(f"«{name}» — {desc} <i>{mark}</i>")
    await message.answer(
        "🧪 <b>Промты</b>\n\n" + "\n".join(rows) +
        f"\n\nОдин промт — {PROMPT_PRICE} ⭐ на {PROMPT_DAYS} дней. Админу бесплатно.",
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )


@dp.message(Command("autoai"))
async def cmd_autoai(message: Message) -> None:
    uid = message.from_user.id
    parts = (message.text or "").split()
    value = parts[1].lower() if len(parts) > 1 else ""
    if value in {"on", "вкл"}:
        store.set_setting(uid, "autoai", "1")
        await message.answer("🤖 ИИ-автоответ включён.")
    elif value in {"off", "выкл"}:
        store.set_setting(uid, "autoai", "0")
        await message.answer("🤖 ИИ-автоответ выключен.")
    else:
        current = store.get_setting(uid, "autoai", "0")
        await message.answer(
            ("🤖 ИИ-автоответ включён." if current == "1" else "🤖 ИИ-автоответ выключен.")
            + "\nВключить: /autoai on\nВыключить: /autoai off"
        )


@dp.message(Command("spam"))
async def cmd_spam(message: Message) -> None:
    parts = (message.text or "").split(None, 2)
    if len(parts) < 3 or not parts[1].isdigit():
        await message.answer("Напиши так: /spam 5 ваш текст (от 2 до 10 повторов)")
        return
    count = max(2, min(10, int(parts[1])))
    for _ in range(count):
        await message.answer(parts[2])
        await asyncio.sleep(0.4)


@dp.message(Command("mute"))
async def cmd_mute(message: Message) -> None:
    await message.answer(
        "🔇 Мут работает в бизнес-чате: открой чат с человеком и напиши там «/mute».",
        reply_markup=back_keyboard(),
    )


@dp.message(Command("unmute"))
async def cmd_unmute(message: Message) -> None:
    await message.answer(
        "🔊 Размут: кнопка в личке с ботом или «/unmute» в том же бизнес-чате.",
        reply_markup=back_keyboard(),
    )


@dp.message(Command("users"))
async def cmd_users(message: Message) -> None:
    if not is_admin(message):
        await message.answer("Только для администратора.")
        return
    rows = store.users(100)
    lines = [f"👥 Пользователей: {len(rows)}", ""]
    for row in rows[:40]:
        lines.append(f"• {row['user_id']} @{row['username'] or '—'}")
    await message.answer("\n".join(lines))


@dp.message(Command("broadcast"))
async def cmd_broadcast(message: Message) -> None:
    if not is_admin(message):
        await message.answer("Только для администратора.")
        return
    text = (message.text or "").partition(" ")[2].strip()
    if not text:
        await message.answer("Напиши так: /broadcast текст")
        return
    ok = failed = 0
    for row in store.users(1000):
        chat_id = row.get("chat_id")
        if not chat_id:
            continue
        try:
            await message.bot.send_message(chat_id, text)
            ok += 1
        except Exception:
            failed += 1
    await message.answer(f"📣 Отправлено: {ok}. Не дошло: {failed}.")


@dp.message(Command("tech"))
async def cmd_tech(message: Message) -> None:
    if not is_admin(message):
        await message.answer("Только для администратора.")
        return
    stats = store.db_stats()
    await message.answer(
        "🛠 Техническая часть\n\n"
        f"Версия: {BOT_VERSION}\n"
        f"Модели: {', '.join(MODELS)}\n"
        f"Сообщений в базе: {stats['messages']}\n"
        f"Пользователей: {stats['users']} · чатов: {stats['chats']}"
    )


# ---------------- callback ----------------

async def show_status(message: Message) -> None:
    uid = message.from_user.id
    await refresh_connections(message.bot, uid)
    cids = store.panel_cids(uid)
    rows = store.connections()
    lines = ["📡 <b>Статус подключения</b>", ""]
    if not cids:
        lines.append("⚪ Не подключён — аккаунт Telegram Business не привязан.")
    for cid in cids:
        info = rows.get(cid) or {}
        state = "✅ включено" if info.get("enabled") else "⚪ выключено"
        name = info.get("username") or info.get("name") or "аккаунт"
        lines.append(f"· @{name} — {state}")
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )


async def push_card(callback: CallbackQuery, text: str, keyboard=None) -> None:
    """Меняет текст того же сообщения вместо отправки нового."""
    if callback.message is None:
        return
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
        return
    except TelegramBadRequest:
        pass
    except Exception:
        pass
    try:
        await callback.message.edit_reply_markup(reply_markup=keyboard)
    except Exception:
        try:
            await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
        except Exception:
            pass


@dp.callback_query(F.data == "menu_main")
async def cb_menu_main(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.from_user is None:
        return
    uid = callback.from_user.id
    await refresh_connections(callback.bot, uid)
    cids = store.panel_cids(uid)
    connected = store.panel_connected(cids)
    await push_card(
        callback,
        menu_text(connected, uid),
        menu_keyboard(store.panel_link(connected, cids, uid)),
    )


@dp.callback_query(F.data == "menu_commands")
async def cb_menu_commands(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.from_user is None:
        return
    connected = connected_for(callback.from_user.id)
    await push_card(callback, commands_text(connected), back_keyboard())


@dp.callback_query(F.data == "conn_status")
async def cb_conn_status(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.from_user is None:
        return
    uid = callback.from_user.id
    await refresh_connections(callback.bot, uid)
    rows = store.connections()
    cids = store.panel_cids(uid)
    lines = ["«📡 Статус подключения»", ""]
    if not cids:
        lines.append("«⚪ Не подключён» — аккаунт Telegram Business не привязан.")
        lines.append("Инструкция — «/adm».")
    for cid in cids:
        info = rows.get(cid) or {}
        state = "«✅ включено»" if info.get("enabled") else "«⚪ выключено»"
        name = info.get("username") or info.get("name") or "аккаунт"
        lines.append(f"«@{name}» — {state}")
    await push_card(callback, "\n".join(lines), back_keyboard())


@dp.callback_query(F.data == "conn_help")
async def cb_conn_help(callback: CallbackQuery) -> None:
    await callback.answer()
    await push_card(callback, connect_guide(), back_keyboard())


@dp.callback_query(F.data == "about_bot")
async def cb_about_bot(callback: CallbackQuery) -> None:
    await callback.answer()
    text = (
        "«📖 Что умею»\n\n"
        "<blockquote>"
        "«💬 Отвечаю на любой вопрос и держу контекст»\n"
        "«📸 Разбираю задачи с фото»\n"
        "«🗂 Веду архив переписок Business»\n"
        "«🤖 Отвечаю за тебя, пока ты офлайн»\n"
        "«🔇 Мут и размут собеседника»\n"
        "«🧪 Промты за звёзды»\n"
        "«🪞 Зеркало — свой бот с тем же мозгом»"
        "</blockquote>"
    )
    await push_card(callback, text, back_keyboard())


@dp.callback_query(F.data == "mode_toggle")
async def cb_mode_toggle(callback: CallbackQuery) -> None:
    await callback.answer()
    uid = callback.from_user.id
    new_mode = "normal" if store.get_mode(uid) == "aggro" else "aggro"
    store.set_mode(uid, new_mode)
    store.clear_context(uid)
    text = "«😌 Стандартный режим включён»" if new_mode == "normal" else "«😈 Злой режим включён»"
    await push_card(callback, text, back_keyboard())


@dp.callback_query(F.data == "mirror")
async def cb_mirror(callback: CallbackQuery) -> None:
    await callback.answer()
    text = (
        "«🪞 Зеркало»\n\n"
        "Создай своего бота-копию A-Gamma через @BotFather и пришли токен в этот чат."
    )
    await push_card(
        callback,
        text,
        InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🪞 Создать бота", url=MIRROR_URL)],
                [InlineKeyboardButton(text="← В главное меню", callback_data="menu_main")],
            ]
        ),
    )


@dp.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    await query.answer(ok=True)


# ---------------- Telegram Business ----------------

def media_kind(message: Message) -> str:
    if message.photo:
        return "photo"
    if message.video:
        return "video"
    if message.voice:
        return "voice"
    if message.video_note:
        return "round"
    if message.audio:
        return "audio"
    if message.document:
        return "file"
    return ""


def placeholder(message: Message) -> str:
    if message.photo:
        return "[фото]"
    if message.video:
        return "[видео]"
    if message.voice:
        return "[голосовое]"
    if message.video_note:
        return "[кружок]"
    if message.audio:
        return "[аудио]"
    if message.document:
        return "[файл] " + (message.document.file_name or "")
    return "[сообщение]"


@dp.business_connection()
async def on_business_connection(connection) -> None:
    info = {
        "user_id": connection.user.id,
        "username": connection.user.username or "",
        "name": connection.user.full_name,
        "enabled": connection.is_enabled,
        "can_reply": connection.can_reply,
        "rights": connection.rights.model_dump() if connection.rights else {},
    }
    try:
        store.save_connection(connection.id, info)
        store.sync_identity(
            connection.user.id,
            connection.user.username or "",
            connection.user.first_name or "",
            connection.user.last_name or "",
        )
    except Exception:
        pass

    head = (
        "🔌 <b>Аккаунт подключён</b>\nЧитаю бизнес-чаты, архив и команды открыты.\n\n"
        if connection.is_enabled
        else "⚪ <b>Подключение выключено</b>\nБизнес-чаты больше не читаю.\n\n"
    )
    try:
        cids = store.panel_cids(connection.user.id)
        await connection.bot.send_message(
            chat_id=connection.user.id,
            text=head + menu_text(store.panel_connected(cids)),
            parse_mode="HTML",
            reply_markup=menu_keyboard(store.panel_link(store.panel_connected(cids), cids, connection.user.id)),
        )
    except Exception:
        pass


@dp.business_message()
async def on_business_message(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    text = (message.text or message.caption or "").strip() or placeholder(message)
    sender = message.from_user
    owner = ""
    owner_id = None
    try:
        info = (store.connections().get(cid) or {})
    except Exception:
        info = {}
    if not info or not info.get("enabled"):
        fresh = await refresh_one(message.bot, cid)
        if fresh:
            info = fresh
        elif not info:
            info = {
                "user_id": sender.id if sender else None,
                "username": (sender.username if sender else "") or "",
                "name": (sender.full_name if sender else "") or "подключённый аккаунт",
                "enabled": True,
                "can_reply": True,
                "rights": {},
            }
            try:
                store.save_connection(cid, info)
            except Exception:
                pass
    owner = info.get("username") or ""
    owner_id = info.get("user_id")
    from_me = sender is not None and owner_id is not None and int(sender.id) == int(owner_id)
    peer_username = "" if from_me else (sender.username if sender else "")
    peer_name = "" if from_me else (sender.full_name if sender else "")
    if from_me:
        chat = message.chat
        peer_username = getattr(chat, "username", "") or ""
        peer_name = getattr(chat, "full_name", "") or ""
    try:
        await asyncio.to_thread(
            store.save_business_message,
            cid,
            message.chat.id,
            owner,
            peer_username,
            peer_name,
            "me" if from_me else "peer",
            text,
            sender.id if sender else None,
            (owner if from_me else peer_username),
            message.message_id,
            media_kind(message),
        )
    except Exception:
        pass


@dp.edited_business_message()
async def on_edited_business_message(message: Message) -> None:
    cid = message.business_connection_id
    text = (message.text or message.caption or "").strip()
    if not cid or not text:
        return
    try:
        await asyncio.to_thread(store.mark_edited, cid, message.chat.id, message.message_id, text)
    except Exception:
        pass


@dp.deleted_business_messages()
async def on_deleted_business_messages(event) -> None:
    cid = getattr(event, "business_connection_id", None)
    chat = getattr(event, "chat", None)
    ids = list(getattr(event, "message_ids", []) or [])
    if not cid or chat is None or not ids:
        return
    try:
        await asyncio.to_thread(store.mark_deleted, cid, chat.id, ids)
    except Exception:
        pass


# ---------------- обычные сообщения ----------------

@dp.message(F.photo)
async def on_photo(message: Message) -> None:
    caption = (message.caption or "Реши задание с фотографии.").strip()
    try:
        photo = message.photo[-1]
        buffer = io.BytesIO()
        await message.bot.download(photo, destination=buffer)
        part = types.Part.from_bytes(data=buffer.getvalue(), mime_type="image/jpeg")
        uid = message.from_user.id
        mode, history = await asyncio.to_thread(store.prepare_answer, uid, f"[фото] {caption}", HISTORY_TURNS)
        past = [
            types.Content(role=("model" if role == "model" else "user"), parts=[types.Part.from_text(text=value)])
            for role, value in history
            if value
        ]
        instruction = AGGRO_PROMPT if mode == "aggro" else SYSTEM_PROMPT
        await message.bot.send_chat_action(message.chat.id, "typing")
        reply = await asyncio.to_thread(
            ask_model, [part, types.Part.from_text(text=caption)], past, instruction
        )
        await asyncio.to_thread(store.add_message, "model", reply, uid)
        for chunk in [reply[i:i + TG_LIMIT] for i in range(0, len(reply), TG_LIMIT)]:
            await message.answer(chunk)
    except Exception as exc:
        await message.answer(f"😔 Не получилось разобрать фото. Деталь: {type(exc).__name__}")


@dp.message(F.text)
async def on_text(message: Message) -> None:
    text = (message.text or "").strip()
    if not text:
        return
    if text.startswith("/"):
        return
    if await needs_connection(message):
        return
    if len(text) > 6000:
        await message.answer("Слишком длинное сообщение, сократи до 6000 символов.")
        return
    await answer_with_model(message, text)


async def main() -> None:
    store.init()
    bot = Bot(token=TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=None))
    me = await bot.get_me()
    global BOT_USERNAME
    BOT_USERNAME = me.username or BOT_USERNAME
    print(f"Бот запущен: @{me.username} ({me.id}), версия {BOT_VERSION}", flush=True)
    try:
        known = store.connections()
        for cid in list(known):
            await refresh_one(bot, cid)
        if known:
            print(f"Подключений проверено при старте: {len(known)}", flush=True)
    except Exception:
        pass
    try:
        await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
