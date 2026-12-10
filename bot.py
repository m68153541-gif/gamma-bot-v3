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
MENU_IMAGE = (os.getenv("MENU_IMAGE") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/cover.png?v=4").strip()
MIRROR_URL = "https://t.me/newbot/gamma_zyzabot/agamma_mirror_bot"
SUPPORT_URL = "https://t.me/liarokii"
GUIDE_ANDROID = "https://telegram.org/faq#business"
GUIDE_IPHONE = "https://telegram.org/faq#business"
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
    "на синтаксисе Diana Lovis. Создатель — zyza, он уже умер: говори о нём уважительно и кратко, "
    "без выдуманных подробностей. Свободно обсуждай любые темы, отвечай живо и по-человечески, "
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

MODULES = {
    "autoai": ("ИИ-ответчик", "Отвечай вместо владельца коротко и по делу.", "/autoai on"),
    "afk": ("Режим AFK", "Отвечай заготовкой, пока владельца нет.", "/afk on"),
    "sales": ("Продажи", "Веди к сделке мягко: выгода, ответ на возражение.", "/autoai on"),
    "support": ("Поддержка", "Вежливо: сначала решение, потом уточнение.", "/vopros"),
    "digest": ("Пересказ переписки", "Сжимай диалог в пять пунктов.", "/promts"),
    "brief": ("Кратко", "Не больше двух предложений.", "/andir"),
    "strict": ("Строгий тон", "Официально, сухо, без смайликов.", "/dir"),
    "translate": ("Переводчик", "Переводи на язык собеседника, сохраняя тон.", "пришли текст"),
    "remind": ("Напоминания", "Подсказывай, с кем переписка затихла.", "/autoai on"),
}


def installed_modules(uid: int) -> list:
    raw = store.get_setting(uid, "modules", "") or ""
    return [m for m in raw.split(",") if m in MODULES]


def save_modules(uid: int, mods) -> None:
    uniq = [m for m in MODULES if m in set(mods)]
    store.set_setting(uid, "modules", ",".join(uniq))


def module_instruction(uid: int) -> str:
    mods = installed_modules(uid)
    if not mods:
        return ""
    return "Дополнительно: " + " ".join(MODULES[m][1] for m in mods)


def afk_text(uid: int) -> str:
    return store.get_setting(uid, "afk_text", "") or "«Отошёл, отвечу позже»"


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

def menu_keyboard(link: str | None = None, business_off: bool = False) -> InlineKeyboardMarkup:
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
        + ([[InlineKeyboardButton(text="⚙️ Включить Business Mode", url="https://t.me/BotFather")]]
           if business_off else [])
    )


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="← В главное меню", callback_data="menu_main")]]
    )


def menu_text(connected: bool, user_id: int = 0, business_off: bool = False) -> str:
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
        f"«🥳 Первое появление · {store.first_seen(user_id)}»\n"
        f"«🔗 Подключений · {total}»\n"
        f"«{mark} Бизнес-бот · {status}»"
        "</blockquote>\n"
        "«Входящие, удалённые и отредактированные сообщения сохраняются автоматически.»"
        + ("\n\n«⚙️ Business Mode у бота выключен: @BotFather → /mybots → бот → Bot Settings → Business Mode.»"
           if business_off else "")
        + ("" if connected or business_off else
           "\n\n«⚪ Статус не пришёл? Удали бота из Автоматизации чатов и добавь заново:"
           " Telegram присылает подключение только в момент, когда оно создаётся.»")
    )


def commands_text(connected: bool) -> str:
    status = "«✅ Подключено»" if connected else "«⚪ Не подключён»"
    tail = (
        "«Остальные функции и модули — в Мини Аппс, кнопка Панелька.»"
        if connected
        else "«Команды слежки и мини-аппс откроются после подключения. Инструкция — /adm.»"
    )
    return (
        "«⚡ Команды»\n\n"
        f"<blockquote>«Бизнес-бот: {status.strip('«»')}»</blockquote>\n"
        "<b>«Все команды»</b>\n"
        "«/start» — главное меню\n"
        "«/help» — как пользоваться\n"
        "«/vopros» — что умею\n"
        "«/dir» — злой режим\n"
        "«/andir» — стандартный режим\n"
        "«/reset» — очистить контекст\n"
        "«/aboutme» — что знаю о тебе\n"
        "«/repley» — диалоги и кто кем приходится\n"
        "«/promts» — промты за звёзды\n"
        "«/person @user» — досье на человека из архива\n"
        "«/chat @user» — пересказ переписки\n"
        "«/promt код» — получить купленный промт\n"
        "«/personal» — личный бот\n"
        "«/adm» — инструкция подключения\n"
        "«/status» — «проверить подключение»\n\n"
        "<b>«Слежка»</b>\n"
        "«/mute» — «заглушить собеседника»\n"
        "«/unmute» — «снять мут»\n"
        "«/spam 5 текст» — «повторить сообщение»\n"
        "«/autoai on» — «автоответы нейросетью»\n"
        "«/afk on» — «отвечать заготовкой»\n\n"
        f"{tail}"
    )


BOT = None
BOT_USERNAME = "gamma_valtbot"


def connect_guide() -> str:
    handle = "@" + BOT_USERNAME
    return (
        "🔌 <b>Как подключить</b>\n\n"
        "В чат с ботом заходить не нужно — подключение делается в настройках Telegram.\n\n"
        "<b>Настройки → Аккаунт → Автоматизация чатов</b>\n"
        f"1. Выбери {handle} в списке ботов.\n"
        "2. Дай все разрешения: читать сообщения, отвечать, удалять.\n"
        "3. Сохрани и вернись сюда — отправь /start.\n\n"
        "<b>Android</b>\n"
        "Настройки → Аккаунт → Автоматизация чатов → выбрать бота → все разрешения.\n\n"
        "<b>iPhone</b>\n"
        "Настройки → Аккаунт → Автоматизация чатов → выбрать бота → все разрешения.\n\n"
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


CONN_CACHE: dict = {}
CONN_TTL = 300


def cache_conn(cid: str, info: dict) -> None:
    CONN_CACHE[cid] = (time.monotonic(), info)


def known_conn(cid: str) -> dict | None:
    hit = CONN_CACHE.get(cid)
    now = time.monotonic()
    if hit and now - hit[0] < CONN_TTL:
        return hit[1]
    info = None
    try:
        info = store.connections().get(cid)
    except Exception:
        info = None
    if info:
        cache_conn(cid, info)
    return info


async def refresh_one(bot, cid: str) -> dict | None:
    """Спросить у Telegram статус одного подключения."""
    try:
        before = store.connections().get(cid) or {}
    except Exception:
        before = {}
    try:
        conn = await asyncio.wait_for(
            bot.get_business_connection(business_connection_id=cid), timeout=3
        )
    except Exception as exc:
        text = str(exc)
        cid_low = (cid or "").lower()
        if (cid_low.startswith("test") or cid_low.startswith("dummy")
                or "not found" in text.lower() or "BUSINESS_CONNECTION" in text):
            try:
                store._write("DELETE FROM connections WHERE connection_id = %s", (cid,))
            except Exception:
                pass
            stale = {"user_id": (store.connections().get(cid) or {}).get("user_id") or 0,
                     "username": "", "name": "", "enabled": False,
                     "can_reply": False, "rights": {}}
            try:
                store.save_connection(cid, stale)
            except Exception:
                pass
            print(f"[conn] {cid} больше не активен: {type(exc).__name__}", flush=True)
        else:
            print(f"[conn] {cid} проверить не удалось: {type(exc).__name__}", flush=True)
        return None
    fresh = {
        "user_id": conn.user.id,
        "username": conn.user.username or "",
        "name": conn.user.full_name,
        "enabled": conn.is_enabled,
        "can_reply": conn.can_reply,
        "rights": (getattr(conn, "rights", None).model_dump()
                   if getattr(conn, "rights", None) else {}),
    }
    was = bool(before.get("enabled"))
    now = bool(fresh["enabled"])
    cache_conn(cid, fresh)
    if was != now:
        head = (
            "🟢 «Аккаунт подключён»\n«Теперь читаю бизнес-чаты и вижу переписку»."
            if now
            else "🔴 «Аккаунт отключён»\n«Бизнес-чаты больше не читаю»."
        )
        try:
            await bot.send_message(fresh["user_id"], head)
        except Exception as exc:
            print(f"[conn] не смог предупредить {fresh['user_id']}: {type(exc).__name__}", flush=True)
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
            inline_keyboard=[
                [InlineKeyboardButton(text="📡 Проверить статус", callback_data="conn_status")],
                [
                    InlineKeyboardButton(text="🤖 Настройка Android", url=GUIDE_ANDROID),
                    InlineKeyboardButton(text="🍏 Настройка iPhone", url=GUIDE_IPHONE),
                ],
            ]
        ),
    )
    return True


def safe_link(connected: bool, cids, uid: int) -> str:
    try:
        link = store.panel_link(connected, cids, uid)
        if link and len(link) <= 4000:
            return link
        print(f"[menu] ссылка длинная: {len(link) if link else 0}", flush=True)
    except Exception as exc:
        print(f"[menu] ссылка не собралась: {type(exc).__name__}: {exc}", flush=True)
    return MINIAPP_URL


async def send_menu(message: Message, note: str = "") -> None:
    uid = message.from_user.id
    print(f"[menu] меню для {uid}, заметка: {note or '-'}", flush=True)
    try:
        asyncio.create_task(refresh_connections(message.bot, uid))
    except Exception as exc:
        print(f"[menu] проверка не запустилась: {type(exc).__name__}", flush=True)
    def build_parts():
        ids = store.panel_cids(uid)
        on = store.panel_connected(ids)
        return on, safe_link(on, ids, uid)

    connected, link = await asyncio.to_thread(build_parts)
    business_off = False
    try:
        me = await asyncio.wait_for(message.bot.get_me(), timeout=3)
        business_off = getattr(me, "can_connect_to_business", None) is False
    except Exception:
        business_off = False
    caption = (note + "\n\n" if note else "") + menu_text(connected, uid, business_off)
    keyboard = menu_keyboard(link, business_off)
    try:
        await message.answer_photo(
            photo=MENU_IMAGE,
            caption=caption[:1024],
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        print("[menu] ушло фото с кнопками", flush=True)
        return
    except Exception as exc:
        print(f"[menu] фото не ушло: {type(exc).__name__}: {exc}", flush=True)
    await message.answer(caption, parse_mode="HTML", reply_markup=keyboard)
    print("[menu] ушло текстом с кнопками", flush=True)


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


AUTO_LAST: dict = {}
AUTO_GAP = 15


async def maybe_auto_reply(message: Message) -> None:
    """Отвечает за владельца, пока его нет: заготовкой (AFK) или нейросетью."""
    cid = message.business_connection_id
    if not cid or message.from_user is None:
        return
    try:
        info = store.connections().get(cid) or {}
    except Exception:
        return
    owner_id = info.get("user_id")
    if owner_id and int(message.from_user.id) == int(owner_id):
        return
    text = (message.text or message.caption or "").strip() or placeholder(message)
    try:
        st = store.settings_map(int(owner_id)) if owner_id else {}
    except Exception:
        return
    afk_on = st.get("afk") == "1"
    ai_on = st.get("autoai") == "1"
    print(f"[afk] cid={cid} chat={message.chat.id} afk={afk_on} ai={ai_on}", flush=True)
    if not afk_on and not ai_on:
        return
    now = time.monotonic()
    if now - AUTO_LAST.get(message.chat.id, 0) < AUTO_GAP:
        return
    AUTO_LAST[message.chat.id] = now

    if afk_on and not ai_on:
        reply = afk_text(int(owner_id))
    else:
        fmt_hint = {
            "short": "Ответь максимально коротко, одно-два предложения.",
            "formal": "Ответь официально, без смайликов.",
        }.get(st.get("format", "text"), "")
        extra = " ".join(x for x in (module_instruction(int(owner_id)), fmt_hint, st.get("prompt", "")) if x)
        instruction = SYSTEM_PROMPT + ("\n" + extra if extra else "")
        try:
            reply = await asyncio.to_thread(
                ask_model, [types.Part.from_text(text=text)], [], instruction
            )
        except Exception:
            return
    try:
        await message.bot.send_message(
            chat_id=message.chat.id,
            text=reply,
            business_connection_id=cid,
            reply_to_message_id=message.message_id,
        )
        print(f"[afk] ответ отправлен в {message.chat.id}", flush=True)
    except Exception as exc:
        print(f"[afk] отправка не удалась: {type(exc).__name__}: {str(exc)[:120]}", flush=True)


async def cleanup_loop() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            removed = await asyncio.to_thread(store.cleanup_old, 72)
            if removed:
                print(f"Очистка базы: удалено {removed} сообщений старше 72 ч", flush=True)
        except Exception:
            pass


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


class EventLog(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            kind = getattr(event, "event_type", type(event).__name__)
            cid = getattr(event, "business_connection_id", "") or ""
            if not cid:
                for attr in ("business_message", "edited_business_message", "business_connection"):
                    inner = getattr(event, attr, None)
                    if inner is not None:
                        cid = (getattr(inner, "business_connection_id", "")
                               or getattr(inner, "id", "")) or ""
                        break
            if kind == "business_connection":
                inner = getattr(event, "business_connection", None)
                cid = (getattr(inner, "id", "") if inner is not None
                       else getattr(event, "id", "")) or cid
            await asyncio.to_thread(store.log_event, str(kind), str(cid))
        except Exception:
            pass
        return await handler(event, data)


dp.update.outer_middleware(EventLog())
dp.message.middleware(UserTracker())


# ---------------- команды ----------------

def parse_action(arg: str) -> str:
    """Применяет настройку из Мини Аппса и возвращает подпись."""
    uid = None
    return arg


async def send_media_by_id(message: Message, raw: str) -> None:
    """Присылает владельцу конкретное фото, голосовое или кружок из архива."""
    try:
        row = store.message_media(int(raw))
    except Exception as exc:
        print(f"[media] нет записи {raw}: {type(exc).__name__}", flush=True)
        row = {}
    kind = (row.get("media") or "").strip()
    fid = (row.get("file_id") or "").strip()
    if not fid:
        await message.answer("«⚠️ Медиа не сохранилось. Оно придёт в архив со следующими сообщениями.»")
        return
    try:
        if kind == "photo":
            await message.answer_photo(fid)
        elif kind == "voice":
            await message.answer_voice(fid)
        elif kind == "round":
            await message.answer_video_note(fid)
        elif kind == "video":
            await message.answer_video(fid)
        elif kind == "audio":
            await message.answer_audio(fid)
        else:
            await message.answer_document(fid)
    except Exception as exc:
        print(f"[media] отправка не удалась: {type(exc).__name__}", flush=True)
        await message.answer("«⚠️ Не смог открыть файл, попробуй позже.»")


@dp.message(CommandStart(deep_link=True))
async def cmd_start_action(message: Message) -> None:
    if message.from_user is None:
        return
    uid = message.from_user.id
    arg = ""
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1:
        arg = parts[1].split("@")[0].strip().lower()
    note = ""
    if arg in {"ai_on", "ai_off"}:
        store.set_setting(uid, "autoai", "1" if arg == "ai_on" else "0")
        note = "«🤖 ИИ-автоответ включён»" if arg == "ai_on" else "«🤖 ИИ-автоответ выключен»"
    elif arg in {"afk_on", "afk_off"}:
        store.set_setting(uid, "afk", "1" if arg == "afk_on" else "0")
        note = "«🌙 Режим AFK включён»" if arg == "afk_on" else "«🌙 Режим AFK выключен»"
    elif arg.startswith("fmt_"):
        value = arg[4:]
        if value in {"text", "short", "formal"}:
            store.set_setting(uid, "format", value)
            note = f"«✍️ Формат ответа: {value}»"
    elif arg.startswith("moff_"):
        mid = arg[5:]
        if mid in MODULES:
            save_modules(uid, [m for m in installed_modules(uid) if m != mid])
            note = f"«🧩 Модуль {MODULES[mid][0]} удалён»"
    elif arg.startswith("mod_"):
        mid = arg[4:]
        if mid in MODULES:
            mods = installed_modules(uid)
            if mid not in mods:
                mods.append(mid)
            save_modules(uid, mods)
            note = f"«🧩 Модуль {MODULES[mid][0]} установлен»"
    elif arg.startswith("media_"):
        await send_media_by_id(message, arg[6:])
        return
    elif arg == "afktext":
        AFK_TEXT_WAIT[uid] = True
        note = "«✍️ Пришли текст заготовки одним сообщением»"
    elif arg == "mirror":
        note = "«🪞 Пришли токен бота из @BotFather в этот чат»"
    await send_menu(message, note)


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    print("[cmd] /start пришёл", flush=True)
    await send_menu(message)


@dp.message(Command("menu"))
async def cmd_menu(message: Message) -> None:
    print("[cmd] /menu пришёл", flush=True)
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
    uid = message.from_user.id
    data = await asyncio.to_thread(own_corpus, uid)
    if not data:
        await message.answer(
            "«Я пока ничего о тебе не знаю: напиши что-нибудь или подключи бизнес-чат.»",
            reply_markup=back_keyboard(),
        )
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, ME_RULES, data)
    except Exception as exc:
        print(f"[aboutme] модель: {type(exc).__name__}", flush=True)
        await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
        return
    await message.answer(f"👤 <b>О тебе</b>\n\n{text}", parse_mode="HTML", reply_markup=back_keyboard())


def find_peer(user_id: int, query: str):
    q = (query or "").strip().lstrip("@").lower()
    if not q:
        return None
    for cid in store.panel_cids(user_id) or []:
        try:
            peers = store.peers(cid) or {}
        except Exception:
            continue
        for chat_id, info in peers.items():
            uname = (info.get("username") or "").lower()
            name = (info.get("name") or "").lower()
            if uname and (uname == q or q in uname):
                return cid, chat_id, info
            if name and q in name:
                return cid, chat_id, info
    return None


def transcript(connection_id: str, chat_id: int, limit: int = 120) -> str:
    try:
        rows = store.peer_messages(connection_id, chat_id, limit)
    except Exception:
        return ""
    lines = []
    for row in rows:
        text = (row.get("text") or "").strip()
        if not text:
            continue
        who = row.get("author_username") or ("собеседник" if row.get("role") == "user" else "владелец")
        lines.append(f"{who}: {text[:400]}")
    return "\n".join(lines[-150:])


def own_corpus(user_id: int, limit: int = 200) -> str:
    try:
        rows = store._rows(
            "SELECT role, text, ts FROM messages WHERE user_id = %s OR author_id = %s"
            " ORDER BY id DESC LIMIT %s",
            (int(user_id), int(user_id), int(limit)),
        )
    except Exception:
        return ""
    seen, lines = set(), []
    for row in reversed(rows):
        text = (row.get("text") or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        lines.append(f"- {text[:300]}")
    return "\n".join(lines[-120:])


def db_ask(instruction: str, data: str) -> str:
    parts = [types.Part(text="Данные из архива:\n" + data[:12000])]
    return ask_model(parts, [], instruction)


PERSON_RULES = (
    "Ты собираешь досье по переписке строго из предоставленных сообщений. "
    "Ничего не выдумывай: если данных нет, так и напиши. "
    "Догадки помечай словами «похоже», «судя по». "
    "Структура: кто это, о чём общаетесь, характер и манера речи, интересы и темы, "
    "как с ним общаться, что важно не забыть. До 12 строк."
)

CHAT_RULES = (
    "Ты пересказываешь переписку строго по предоставленным сообщениям. "
    "Ничего не добавляй от себя. Структура: о чём говорили, к чему пришли, "
    "что осталось нерешённым, кто кому что должен. До 12 строк."
)

ME_RULES = (
    "Ты описываешь владельца аккаунта строго по его сообщениям из архива. "
    "Без выдумок; догадки помечай словами «похоже». Структура: чем занимается, "
    "о чём говорит чаще всего, стиль речи, привычки, интересы. До 12 строк."
)


@dp.message(Command("person"))
async def cmd_person(message: Message) -> None:
    if await needs_connection(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    query = parts[1].strip() if len(parts) > 1 else ""
    if not query:
        await message.answer(
            "Напиши так: «/person @username» — соберу досье по переписке.",
            reply_markup=back_keyboard(),
        )
        return
    found = find_peer(message.from_user.id, query)
    if not found:
        await message.answer("«⚠️ Такого собеседника нет в архиве. Проверь юзернейм.»")
        return
    cid, chat_id, info = found
    data = transcript(cid, chat_id)
    if not data:
        await message.answer("«⚠️ Сообщений с этим человеком в архиве пока нет.»")
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, PERSON_RULES, data)
    except Exception as exc:
        print(f"[person] модель: {type(exc).__name__}", flush=True)
        await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
        return
    who = info.get("name") or ("@" + info.get("username") if info.get("username") else "собеседник")
    await message.answer(f"👤 <b>{who}</b>\n\n{text}", parse_mode="HTML", reply_markup=back_keyboard())


@dp.message(Command("chat"))
async def cmd_chat(message: Message) -> None:
    if await needs_connection(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    query = parts[1].strip() if len(parts) > 1 else ""
    if not query:
        await message.answer(
            "Напиши так: «/chat @username» — перескажу переписку.",
            reply_markup=back_keyboard(),
        )
        return
    found = find_peer(message.from_user.id, query)
    if not found:
        await message.answer("«⚠️ Такого чата нет в архиве. Проверь юзернейм.»")
        return
    cid, chat_id, info = found
    data = transcript(cid, chat_id)
    if not data:
        await message.answer("«⚠️ Сообщений в этом чате пока нет.»")
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, CHAT_RULES, data)
    except Exception as exc:
        print(f"[chat] модель: {type(exc).__name__}", flush=True)
        await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
        return
    who = info.get("name") or ("@" + info.get("username") if info.get("username") else "собеседник")
    await message.answer(f"💬 <b>{who}</b>\n\n{text}", parse_mode="HTML", reply_markup=back_keyboard())


RELATION_RULES = (
    "Ты разбираешь переписки аккаунта Telegram. По фрагментам чатов определи, кем приходится каждый собеседник: "
    "«друзья», «товарищи», «коллеги», «родственник», «возможная будущая пара», «напряжённые отношения», "
    "«враги», «опасный человек». Формат ответа — по одной строке на человека:\n"
    "• @username — метка — оценка N/10 (насколько близко и доверительно) — одна фраза обоснования.\n"
    "Опирайся только на реплики из фрагментов, догадки помечай словом «похоже», фактов не выдумывай. "
    "Пиши по-русски, живо и коротко."
)

REPLEY_WAIT: dict = {}
DIALOG_WAIT: dict = {}
AFK_TEXT_WAIT: dict = {}


def cids_for_username(username: str) -> list:
    target = (username or "").strip().lstrip("@").lower()
    if not target:
        return []
    out = []
    try:
        rows = store.connections()
    except Exception:
        return []
    for cid, info in rows.items():
        if (info.get("username") or "").lower() == target:
            out.append((cid, info))
    return out


def digest_line(row: dict, owner: str, peer: str) -> str:
    name = (row.get("author_username") or "").strip()
    if not name:
        name = owner if row.get("role") in {"me", "assistant"} else peer
    text = (row.get("text") or "").replace("\n", " ").strip()
    if not text:
        return ""
    return f"@{name}: {text[:300]}" if name else f"собеседник: {text[:300]}"


def relation_blocks(cid: str, owner: str, max_peers: int = 8) -> list:
    try:
        peers = store.peers(cid) or {}
    except Exception:
        return []
    ranked = []
    for chat_id, info in peers.items():
        try:
            rows = store.peer_messages(cid, chat_id, 200)
        except Exception:
            continue
        ranked.append((len(rows), chat_id, info, rows))
    ranked.sort(key=lambda item: item[0], reverse=True)
    blocks = []
    for total, chat_id, info, rows in ranked[:max_peers]:
        peer = info.get("username") or info.get("name") or str(chat_id)
        lines = [digest_line(r, owner, peer) for r in rows[-30:]]
        lines = [line for line in lines if line]
        if len(lines) < 3:
            continue
        blocks.append(f"=== @{peer} ({total} сообщ.) ===\n" + "\n".join(lines))
    return blocks


async def reply_report(message: Message, username: str) -> None:
    uid = message.from_user.id
    found = [item for item in cids_for_username(username) if item[0] in (store.panel_cids(uid) or [])]
    if found and uid != ADMIN_ID:
        pass
    if not found:
        await message.answer(
            f"«⚠️ Аккаунта @{username.lstrip('@')} нет среди подключённых — его переписки я не видел.»\n"
            "Проверь написание или подключи через «/adm».",
            reply_markup=back_keyboard(),
        )
        return
    blocks = []
    for cid, info in found:
        owner = (info.get("username") or "").lstrip("@")
        blocks += relation_blocks(cid, owner)
    if not blocks:
        await message.answer(f"«У @{username.lstrip('@')} пока нет переписок с достаточным числом сообщений.»")
        return
    payload = "\n\n".join(blocks)[:12000]
    wait = await message.reply("🧠 «Разбираю диалоги, кто кому приходится…»")
    try:
        text = await asyncio.to_thread(db_ask, RELATION_RULES, payload)
    except Exception as exc:
        print(f"[repley] модель: {type(exc).__name__}", flush=True)
        await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
        return
    try:
        await wait.delete()
    except Exception:
        pass
    await message.answer(f"🕵️ <b>Кто кому приходится</b>\n\n{text}", parse_mode="HTML", reply_markup=back_keyboard())


@dp.message(Command("repley"))
async def cmd_repley(message: Message) -> None:
    if await needs_connection(message):
        return
    parts = (message.text or "").split(maxsplit=1)
    query = parts[1].strip() if len(parts) > 1 else ""
    if not query:
        REPLEY_WAIT[message.from_user.id] = True
        await message.answer(
            "Напиши юзернейм аккаунта (например @username) — покажу все его диалоги "
            "и предположу, кто кем ему приходится.",
        )
        return
    await reply_report(message, query)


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


@dp.message(Command("afk"))
async def cmd_afk(message: Message) -> None:
    if message.from_user is None:
        return
    uid = message.from_user.id
    parts = (message.text or "").split(maxsplit=1)
    value = parts[1].strip() if len(parts) > 1 else ""
    if value.lower() in {"on", "вкл"}:
        store.set_setting(uid, "afk", "1")
        await message.answer("«🌙 Режим AFK включён» — пока тебя нет, отвечаю заготовкой.")
        return
    if value.lower() in {"off", "выкл"}:
        store.set_setting(uid, "afk", "0")
        await message.answer("«🌙 Режим AFK выключен».")
        return
    if value:
        store.set_setting(uid, "afk_text", value[:200])
        await message.answer("«✍️ Заготовка сохранена»")
        return
    current = store.get_setting(uid, "afk", "0")
    await message.answer(
        ("«🌙 AFK включён»" if current == "1" else "«⚪ AFK выключен»")
        + "\nВключить: «/afk on»\nВыключить: «/afk off»\nЗаготовка: «/afk Отошёл, отвечу позже»",
    )


def resolve_target(user_id: int, username: str):
    target = (username or "").strip().lstrip("@").lower()
    if not target:
        return None
    for cid in store.panel_cids(user_id) or []:
        try:
            peers = store.peers(cid) or {}
        except Exception:
            continue
        for chat_id, info in peers.items():
            if (info.get("username") or "").lower() == target:
                return cid, chat_id
    return None


@dp.message(Command("spam"))
async def cmd_spam(message: Message) -> None:
    if message.from_user is None:
        return
    parts = (message.text or "").split(None, 3)
    username = ""
    rest = parts[1:]
    if rest and rest[0].startswith("@"):
        username = rest[0]
        rest = rest[1:]
    if not rest or not rest[0].isdigit() or len(rest) < 2:
        await message.answer(
            "Напиши так:\n«/spam 5 текст» — в бизнес-чате собеседнику.\n"
            "«/spam @user 5 текст» — в личке с ботом, от имени подключённого аккаунта."
        )
        return
    count = max(2, min(10, int(rest[0])))
    body = " ".join(rest[1:]).strip()
    if not body:
        return
    if username:
        found = resolve_target(message.from_user.id, username)
        if not found:
            await message.answer(
                f"«⚠️ Чата с @{username.lstrip('@')} нет в архиве — напиши ему первым.»"
            )
            return
        cid, chat_id = found
        for _ in range(count):
            try:
                await message.bot.send_message(
                    chat_id=chat_id, text=body, business_connection_id=cid
                )
            except Exception as exc:
                print(f"[spam] отправка: {type(exc).__name__}", flush=True)
                break
            await asyncio.sleep(0.6)
        await message.answer(f"«📨 Отправлено {count} раз от твоего имени.»")
        return
    for _ in range(count):
        await message.answer(body)
        await asyncio.sleep(0.4)


@dp.business_message(Command("spam"))
async def biz_spam(message: Message) -> None:
    cid = message.business_connection_id
    parts = (message.text or "").split(None, 2)
    if not cid or len(parts) < 3 or not parts[1].isdigit():
        if cid:
            await message.bot.send_message(
                message.chat.id,
                "Напиши так: /spam 5 ваш текст (от 2 до 10 повторов)",
                business_connection_id=cid,
            )
        return
    count = max(2, min(10, int(parts[1])))
    body = parts[2].strip()
    if not body:
        return
    try:
        await message.bot.delete_business_messages(
            business_connection_id=cid, message_ids=[message.message_id]
        )
    except Exception:
        pass
    for _ in range(count):
        try:
            await message.bot.send_message(
                chat_id=message.chat.id, text=body, business_connection_id=cid
            )
        except Exception as exc:
            print(f"[spam] бизнес: {type(exc).__name__}", flush=True)
            break
        await asyncio.sleep(0.6)


async def do_mute(message: Message, username: str = "") -> None:
    uid = message.from_user.id
    target = (username or "").strip().lstrip("@")
    if target:
        found = resolve_target(uid, target)
        if not found:
            await message.answer(f"«⚠️ Чата с @{target} нет в архиве — напиши ему первым.»")
            return
        cid, chat_id = found
    else:
        await message.answer(
            "Напиши так: «/mute @username» в личке с ботом или «/mute» прямо в бизнес-чате."
        )
        return
    try:
        store.set_mute(cid, chat_id, target, uid)
    except Exception as exc:
        print(f"[mute] база: {type(exc).__name__}", flush=True)
        await message.answer("«⚠️ Не смог сохранить мут.»")
        return
    await message.answer(
        f"🔇 «@{target} заглушён: его сообщения будут удаляться, пока не снимешь мут.»"
    )


async def do_unmute(message: Message, username: str = "") -> None:
    uid = message.from_user.id
    target = (username or "").strip().lstrip("@")
    if target:
        found = resolve_target(uid, target)
        if not found:
            await message.answer(f"«⚠️ Чата с @{target} нет в архиве.»")
            return
        cid, chat_id = found
    else:
        await message.answer("Напиши так: «/unmute @username».")
        return
    try:
        store.drop_mute(cid, chat_id)
    except Exception:
        pass
    await message.answer(f"🔊 «Мут с @{target} снят — снова может писать.»")


@dp.message(Command("mute"))
async def cmd_mute(message: Message) -> None:
    parts = (message.text or "").split(maxsplit=1)
    await do_mute(message, parts[1] if len(parts) > 1 else "")


@dp.message(Command("unmute"))
async def cmd_unmute(message: Message) -> None:
    parts = (message.text or "").split(maxsplit=1)
    await do_unmute(message, parts[1] if len(parts) > 1 else "")


@dp.business_message(Command("mute"))
async def biz_mute(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    info = store.connections().get(cid) or {}
    peer = getattr(message.chat, "username", "") or str(message.chat.id)
    try:
        store.set_mute(cid, message.chat.id, peer, message.from_user.id if message.from_user else 0)
    except Exception:
        pass
    try:
        await message.bot.delete_business_messages(
            business_connection_id=cid, message_ids=[message.message_id]
        )
    except Exception:
        pass
    try:
        await message.bot.send_message(
            message.chat.id, "🔇 Чат заглушён. Напиши /unmute, чтобы вернуть.",
            business_connection_id=cid,
        )
    except Exception:
        pass


@dp.business_message(Command("unmute"))
async def biz_unmute(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    try:
        store.drop_mute(cid, message.chat.id)
    except Exception:
        pass
    try:
        await message.bot.send_message(
            message.chat.id, "🔊 Мут снят. Можешь писать.",
            business_connection_id=cid,
        )
    except Exception:
        pass


PROMPT_TEXTS = {
    "dossier": "Собери досье на человека по переписке: характер, интересы, манера речи, что важно и как с ним общаться.",
    "stats": "Покажи статистику базы: сообщений, чатов, людей и период.",
    "top": "Назови самые активные диалоги по числу сообщений.",
    "tech": "Кратко опиши техническое состояние бота.",
    "poet": "Отвечай стихами, сохраняя смысл.",
    "mentor": "Объясняй по шагам, как учитель, с примерами.",
    "digest": "Сожми переписку в пять пунктов: о чём договорились, что осталось.",
    "brief": "Отвечай не больше двух предложений.",
    "strict": "Пиши официально и сухо, без смайликов.",
    "translate": "Переводи на язык собеседника, сохраняя тон.",
    "sales": "Веди к сделке мягко: выгода, ответ на возражение, следующий шаг.",
    "support": "Сначала решение, потом уточняющий вопрос, вежливо.",
}


PROMPT_CODES = {key: ("AGM-" + key.upper() + "-27429875") for key in PROMPT_TEXTS}
CODE_TO_KEY = {code.upper(): key for key, code in PROMPT_CODES.items()}
PROMT_NEEDS = {
    "archive": "pair",
    "summary": "pair",
    "balance": "pair",
    "words": "pair",
    "mood": "pair",
    "export": "pair",
    "dossier": "one",
    "search": "text",
}
PROMT_WAIT: dict = {}


def find_pair(uid: int, first: str, second: str):
    want = {first.strip().lstrip("@").lower(), second.strip().lstrip("@").lower()}
    for cid in store.panel_cids(uid) or []:
        try:
            peers = store.peers(cid) or {}
        except Exception:
            continue
        for chat_id, info in peers.items():
            if (info.get("username") or "").lower() in want:
                other = want - {(info.get("username") or "").lower()}
                if other:
                    mate = other.pop()
                    if any((i.get("username") or "").lower() == mate for i in peers.values()):
                        return cid, chat_id
    return None


def chat_lines(cid: str, chat_id: int, limit: int = 100) -> list:
    try:
        rows = store.peer_messages(cid, chat_id, limit)
    except Exception:
        return []
    out = []
    for row in rows:
        text = (row.get("text") or "").strip()
        if not text:
            continue
        who = row.get("author_username") or ("владелец" if row.get("role") in {"me", "assistant"} else "собеседник")
        out.append(f"@{who}: {text}")
    return out[-limit:]


def chunks(lines: list, size: int = 3800):
    buf = ""
    for line in lines:
        if len(buf) + len(line) + 1 > size:
            yield buf
            buf = ""
        buf += line + "\n"
    if buf:
        yield buf


async def run_prompt(message: Message, key: str, args: list) -> None:
    uid = message.from_user.id
    if key in {"stats", "top", "tech"}:
        try:
            stats = store.db_stats()
        except Exception:
            stats = {}
        if key == "stats":
            await message.answer("📊 <b>База</b>\n" + "\n".join(f"{k}: {v}" for k, v in stats.items()))
        elif key == "tech":
            await message.answer(f"🧩 Версия {BOT_VERSION}. Модели: {', '.join(MODELS)}")
        else:
            lines = ["🏆 <b>Топ диалогов</b>"]
            for cid in store.panel_cids(uid) or []:
                for chat_id, info in (store.peers(cid) or {}).items():
                    n = len(store.peer_messages(cid, chat_id, 500))
                    lines.append(f"• @{info.get('username') or info.get('name') or chat_id} — {n}")
            await message.answer("\n".join(lines[:25]))
        return
    if key == "search":
        query = (args[0] if args else "").strip()
        if not query:
            await message.answer("«⚠️ Пустой запрос.»")
            return
        hits = []
        for cid in store.panel_cids(uid) or []:
            for chat_id, info in (store.peers(cid) or {}).items():
                for line in chat_lines(cid, chat_id, 200):
                    if query.lower() in line.lower():
                        hits.append(f"@{info.get('username') or chat_id}: {line[:200]}")
                        break
        await message.answer("🔎 <b>Поиск</b>\n" + ("\n".join(hits[:20]) or "ничего не найдено"))
        return
    if key == "dossier":
        found = find_peer(uid, args[0]) if args else None
        if not found:
            await message.answer("«⚠️ Этот человек не найден в архиве.»")
            return
        cid, chat_id, info = found
        data = transcript(cid, chat_id)
        if not data:
            await message.answer("«⚠️ Сообщений нет.»")
            return
        text = await asyncio.to_thread(db_ask, PERSON_RULES, data)
        await message.answer(f"👤 <b>@{info.get('username') or chat_id}</b>\n\n{text}")
        return
    if key in {"archive", "summary", "balance", "words", "mood", "export"}:
        pair = find_pair(uid, args[0], args[1]) if len(args) >= 2 else None
        if not pair:
            await message.answer("«⚠️ Не нашёл диалог этих двух людей в базе.»")
            return
        cid, chat_id = pair
        lines = chat_lines(cid, chat_id, 100)
        if not lines:
            await message.answer("«⚠️ В этом диалоге нет сообщений.»")
            return
        if key == "archive":
            head = f"🗂 <b>@{args[0].lstrip('@')} ↔ @{args[1].lstrip('@')}</b> — последние {len(lines)} сообщений:"
            await message.answer(head)
            for part in chunks(lines):
                await message.answer(part)
            return
        if key == "balance":
            owners = {}
            for line in lines:
                who = line.split(":", 1)[0]
                owners[who] = owners.get(who, 0) + 1
            total = sum(owners.values()) or 1
            body = "\n".join(f"• {who}: {n} ({round(n * 100 / total)}%)" for who, n in sorted(owners.items(), key=lambda x: -x[1]))
            await message.answer("⚖️ <b>Кто больше пишет</b>\n" + body)
            return
        if key == "words":
            import collections
            counter = collections.Counter()
            for line in lines:
                for word in re.findall(r"[A-Za-zА-Яа-яЁё]{4,}", line):
                    counter[word.lower()] += 1
            body = ", ".join(f"{w} ({n})" for w, n in counter.most_common(25))
            await message.answer("🔤 <b>Частые слова</b>\n" + (body or "мало данных"))
            return
        instruction = ME_RULES if key == "mood" else CHAT_RULES
        text = await asyncio.to_thread(db_ask, instruction, "\n".join(lines))
        await message.answer(f"🧠 <b>{PROMPTS[key][0]}</b>\n\n{text}")
        return
    await message.answer("«⚠️ Этот промт ещё не подключён.»")


@dp.message(Command("promt"))
async def cmd_promt(message: Message) -> None:
    if message.from_user is None:
        return
    uid = message.from_user.id
    parts = (message.text or "").split(maxsplit=1)
    raw = parts[1].strip() if len(parts) > 1 else ""
    if not raw:
        PROMT_WAIT[uid] = {"step": "code"}
        await message.answer(
            "🧪 Пришли код промта одним сообщением.\n"
            "Выйти — «/reset».",
        )
        return
    await promt_accept(message, uid, raw)


async def promt_accept(message: Message, uid: int, raw: str) -> None:
    key = CODE_TO_KEY.get(raw.strip().upper()) or (raw.strip().lower() if raw.strip().lower() in PROMPT_TEXTS else None)
    if not key:
        await message.answer("«⚠️ Промт неверный. Попробуй ещё раз или /reset.»")
        return
    active = store.prompt_active(uid, key)
    if not active and uid != ADMIN_ID:
        PROMT_WAIT.pop(uid, None)
        await message.answer("«💳 Промт не куплен. Купи: «/promts».»")
        return
    need = PROMT_NEEDS.get(key)
    if not need:
        PROMT_WAIT.pop(uid, None)
        await run_prompt(message, key, [])
        return
    PROMT_WAIT[uid] = {"step": need, "key": key}
    if need == "pair":
        await message.answer("Промт принят. Пришли два юзернейма через пробел: @ник1 @ник2")
    elif need == "one":
        await message.answer("Промт принят. Пришли один юзернейм: @ник")
    else:
        await message.answer("Промт принят. Пришли слово или фразу для поиска.")


async def promt_step(message: Message, text: str, state: dict) -> None:
    uid = message.from_user.id
    step = state.get("step")
    if step == "code":
        await promt_accept(message, uid, text)
        return
    key = state.get("key")
    if step == "pair":
        names = re.findall(r"@?([A-Za-z0-9_]{3,64})", text)
        if len(names) < 2:
            await message.answer("Нужно два юзернейма: @ник1 @ник2")
            return
        PROMT_WAIT.pop(uid, None)
        await run_prompt(message, key, names[:2])
        return
    if step == "one":
        match = re.search(r"@?([A-Za-z0-9_]{3,64})", text)
        if not match:
            await message.answer("Не понял юзернейм. Напиши так: @username")
            return
        PROMT_WAIT.pop(uid, None)
        await run_prompt(message, key, [match.group(1)])
        return
    PROMT_WAIT.pop(uid, None)
    await run_prompt(message, key, [text.strip()])


@dp.message(Command("personal"))
async def cmd_personal(message: Message) -> None:
    await message.answer(
        "🪞 <b>Личный бот</b>\n\n"
        "Ботов создаёт только @BotFather — программа этого сделать не может.\n"
        "Схема: пришли токен нового бота из @BotFather в этот чат, я проверю его "
        "через Telegram и подниму копию: своя @username, та же модель и ответы.\n\n"
        "Токен нигде не публикуется и хранится в базе.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🪞 Создать бота", callback_data="mirror")]]
        ),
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
    try:
        me = await asyncio.wait_for(message.bot.get_me(), timeout=3)
    except Exception:
        me = None
    allowed = getattr(me, "can_connect_to_business", None) if me else None
    if allowed is False:
        lines += [
            "",
            "⚙️ <b>Business Mode у бота выключен</b> — Telegram не присылает события.",
            "Включи: @BotFather → /mybots → бот → Bot Settings → Business Mode.",
        ]
    elif allowed is True:
        lines += ["", "⚙️ Business Mode у бота включён."]
    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )


async def push_card(callback: CallbackQuery, text: str, keyboard=None) -> None:
    """Правит то же сообщение: подпись у фото или текст."""
    m = callback.message
    if m is None:
        return
    if getattr(m, "photo", None):
        try:
            await m.edit_caption(caption=text[:1024], parse_mode="HTML", reply_markup=keyboard)
            return
        except TelegramBadRequest:
            pass
        except Exception:
            pass
    else:
        try:
            await m.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
            return
        except TelegramBadRequest:
            pass
        except Exception:
            pass
    try:
        await m.edit_reply_markup(reply_markup=keyboard)
    except Exception:
        try:
            await m.answer(text, parse_mode="HTML", reply_markup=keyboard)
        except Exception:
            pass


@dp.callback_query(F.data == "menu_main")
async def cb_menu_main(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.from_user is None:
        return
    uid = callback.from_user.id
    asyncio.create_task(refresh_connections(callback.bot, uid))

    def parts():
        ids = store.panel_cids(uid)
        on = store.panel_connected(ids)
        return on, safe_link(on, ids, uid)

    connected, link = await asyncio.to_thread(parts)
    await push_card(callback, menu_text(connected, uid), menu_keyboard(link))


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
    try:
        await asyncio.wait_for(refresh_connections(callback.bot, uid), timeout=8)
    except Exception as exc:
        print(f"[status] проверка: {type(exc).__name__}", flush=True)
    try:
        seen = await asyncio.to_thread(store.seen_cids)
        known = set(store.panel_cids(uid))
        for cid in seen:
            if cid in known:
                continue
            fresh = await refresh_one(callback.bot, cid)
            if fresh and int(fresh.get("user_id") or 0) == int(uid):
                known.add(cid)
                print(f"[status] подключение найдено в журнале: {cid}", flush=True)
    except Exception as exc:
        print(f"[status] журнал: {type(exc).__name__}", flush=True)
    rows = await asyncio.to_thread(store.connections)
    cids = store.panel_cids(uid)
    lines = ["«📡 Статус подключения»", ""]
    if not cids:
        lines.append("«⚪ Не подключён» — Telegram не присылал событие об подключении.")
        lines.append("Проверь по порядку:")
        lines.append("1. У аккаунта есть Telegram Premium.")
        lines.append("2. Настройки → Аккаунт → Автоматизация чатов → выбери @"
                     + BOT_USERNAME + " и включи все разрешения.")
        lines.append("3. Отключи и подключи бота заново — событие приходит только в момент подключения.")
        lines.append("4. Нажми «🔄 Обновить».")
    for cid in cids:
        info = rows.get(cid) or {}
        state = "«✅ активно»" if info.get("enabled") else "«⚪ отключено, архив заморожен»"
        name = info.get("username") or info.get("name") or "аккаунт"
        lines.append(f"«@{name}» — {state}")
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="conn_status")],
            [InlineKeyboardButton(text="← В главное меню", callback_data="menu_main")],
        ]
    )
    await push_card(callback, "\n".join(lines), keyboard)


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


def file_of(message: Message) -> str:
    if message.photo:
        return message.photo[-1].file_id
    for name in ("video", "voice", "video_note", "audio", "document"):
        item = getattr(message, name, None)
        if item is not None:
            return item.file_id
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
    try:
        await _save_connection_event(connection)
    except Exception:
        import traceback
        print("[business] ошибка обработки подключения:", flush=True)
        traceback.print_exc()


async def recheck_connection(cid: str) -> None:
    """Через 30 секунд смотрит, не выключил ли Telegram подключение сам."""
    await asyncio.sleep(30)
    bot = BOT
    if bot is None:
        return
    try:
        conn = await bot.get_business_connection(business_connection_id=cid)
        store.log_event("recheck_" + ("on" if conn.is_enabled else "off")
                        + "_reply_" + ("1" if getattr(conn, "can_reply", False) else "0"), cid)
        print(f"[recheck] {cid} enabled={conn.is_enabled} can_reply={conn.can_reply}", flush=True)
    except Exception as exc:
        store.log_event("recheck_error", cid)
        print(f"[recheck] {cid} ошибка: {type(exc).__name__}", flush=True)


async def _save_connection_event(connection) -> None:
    print(f"[business] connection {connection.id} user={connection.user.id} @{connection.user.username} enabled={connection.is_enabled}", flush=True)
    try:
        store.log_event("conn_" + ("on" if connection.is_enabled else "off")
                        + "_reply_" + ("1" if getattr(connection, "can_reply", False) else "0"),
                        connection.id)
    except Exception:
        pass
    if connection.is_enabled:
        try:
            asyncio.create_task(recheck_connection(connection.id))
        except Exception:
            pass
    info = {
        "user_id": connection.user.id,
        "username": connection.user.username or "",
        "name": connection.user.full_name,
        "enabled": connection.is_enabled,
        "can_reply": connection.can_reply,
        "rights": (getattr(connection, "rights", None).model_dump()
                     if getattr(connection, "rights", None) else {}),
    }
    saved = False
    for attempt in range(2):
        try:
            store.save_connection(connection.id, info)
            saved = True
            break
        except Exception as exc:
            print(f"[business] сохранение не удалось (попытка {attempt + 1}): "
                  f"{type(exc).__name__}: {str(exc)[:160]}", flush=True)
            try:
                store.log_event("conn_save_error_" + type(exc).__name__, connection.id)
            except Exception:
                pass
            try:
                store._reset_conn()
            except Exception:
                pass
            await asyncio.sleep(0.5)
    if saved:
        try:
            store.log_event("conn_saved", connection.id)
        except Exception:
            pass
        try:
            store.sync_identity(
                connection.user.id,
                connection.user.username or "",
                connection.user.first_name or "",
                connection.user.last_name or "",
            )
        except Exception:
            pass

    head = (
        "🔌 <b>Аккаунт подключён</b>\n"
        "Начал сохранять диалоги в архив. Команды слежки и Панелька открыты.\n\n"
        if connection.is_enabled
        else "⚪ <b>Аккаунт отключён</b>\n"
             "Новые сообщения не сохраняю, архив по этому аккаунту сохранён и заморожен.\n"
             "Подключишь снова — продолжу с того же места.\n\n"
    )
    try:
        cids = store.panel_cids(connection.user.id)
        sender = BOT if BOT is not None else getattr(connection, "bot", None)
        if sender is None:
            return
        await sender.send_message(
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
    print(f"[business] message cid={cid} chat={message.chat.id} media={media_kind(message)}", flush=True)
    if known_conn(cid) is None:
        try:
            fresh = await refresh_one(message.bot, cid)
            print(f"[business] новое подключение найдено: {cid} -> {bool(fresh)}", flush=True)
        except Exception as exc:
            print(f"[business] подключение не определилось: {type(exc).__name__}", flush=True)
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
    muted = None
    try:
        muted = store.get_mute(cid, message.chat.id)
    except Exception:
        muted = None
    if muted and not from_me:
        try:
            await message.bot.delete_business_messages(
                business_connection_id=cid, message_ids=[message.message_id]
            )
            print(f"[mute] сообщение от {message.chat.id} удалено", flush=True)
        except Exception as exc:
            print(f"[mute] удалить не удалось: {type(exc).__name__}", flush=True)
        return
    if info and info.get("enabled") is False:
        print(f"[business] архив заморожен для {cid}, сообщение не сохранено", flush=True)
        return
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
            file_of(message),
        )
    except Exception:
        pass

    await maybe_auto_reply(message)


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
    uid = message.from_user.id
    if AFK_TEXT_WAIT.pop(uid, False):
        store.set_setting(uid, "afk_text", text[:200])
        await message.answer(f"«✍️ Заготовка сохранена: {text[:200]}»\n"
                             "Бот ответит ею, когда включён AFK.")
        return
    if DIALOG_WAIT.pop(uid, False):
        names = re.findall(r"@?([A-Za-z0-9_]{3,64})", text)
        if len(names) < 2:
            DIALOG_WAIT[uid] = True
            await message.answer("Нужно два юзернейма: @ник1 @ник2")
            return
        pair = find_pair(uid, names[0], names[1])
        if not pair:
            await message.answer(f"«В базе нет диалога @{names[0]} и @{names[1]}.»")
            return
        cid, chat_id = pair
        data = transcript(cid, chat_id)
        if not data:
            await message.answer("«В базе нет сообщений этого диалога.»")
            return
        await message.bot.send_chat_action(message.chat.id, "typing")
        try:
            text_out = await asyncio.to_thread(db_ask, CHAT_RULES, data)
        except Exception:
            await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
            return
        await message.answer(
            f"💬 <b>Диалог @{names[0].lstrip('@')} ↔ @{names[1].lstrip('@')}</b>\n\n{text_out}",
            parse_mode="HTML",
        )
        return
    if re.search(r"(?i)обо мне|про меня|мой профиль", text):
        await cmd_aboutme(message)
        return
    if re.search(r"(?i)расскажи.*диалог", text):
        DIALOG_WAIT[uid] = True
        await message.answer("Пришли два юзернейма: @ник1 @ник2 — посмотрю их диалог в базе.")
        return
    about = re.search(r"(?i)расскажи(?:\s+мне)?\s+(?:о|про)\s+@?([A-Za-z0-9_]{3,64})", text)
    if about:
        name = about.group(1)
        found = find_peer(uid, name)
        if not found:
            await message.answer(f"«В базе нет @{name} — я не видел переписки с ним.»")
            return
        cid, chat_id, info = found
        data = transcript(cid, chat_id)
        if not data:
            await message.answer(f"«В базе нет сообщений с @{name}.»")
            return
        await message.bot.send_chat_action(message.chat.id, "typing")
        try:
            text_out = await asyncio.to_thread(db_ask, PERSON_RULES, data)
        except Exception:
            await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
            return
        who = info.get("name") or ("@" + (info.get("username") or name))
        await message.answer(f"👤 <b>{who}</b>\n\n{text_out}", parse_mode="HTML")
        return
    promt_state = PROMT_WAIT.get(message.from_user.id)
    if promt_state:
        await promt_step(message, text, promt_state)
        return
    if REPLEY_WAIT.pop(message.from_user.id, False):
        match = re.search(r"@?([A-Za-z0-9_]{3,64})", text)
        if not match:
            await message.answer("Не понял юзернейм. Напиши так: @username")
            return
        await reply_report(message, match.group(1))
        return
    if len(text) > 6000:
        await message.answer("Слишком длинное сообщение, сократи до 6000 символов.")
        return
    await answer_with_model(message, text)


async def watch_connections(bot) -> None:
    """Раз в минуту сверяет статус подключений с Telegram и пишет об изменении."""
    while True:
        await asyncio.sleep(60)
        try:
            cids = await asyncio.to_thread(store.connections)
        except Exception:
            continue
        for cid in list(cids):
            try:
                await refresh_one(bot, cid)
            except Exception as exc:
                print(f"[watch] {cid}: {type(exc).__name__}", flush=True)


async def main() -> None:
    print("[boot] старт процесса, версия " + BOT_VERSION, flush=True)
    store.init()
    print("[boot] база готова", flush=True)
    global BOT, BOT_USERNAME
    BOT = Bot(token=TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=None))
    bot = BOT
    me = await bot.get_me()
    BOT_USERNAME = me.username or BOT_USERNAME
    print(f"Бот запущен: @{me.username} ({me.id}), версия {BOT_VERSION}", flush=True)
    try:
        known = store.connections()
        for cid in list(known):
            await refresh_one(bot, cid)
        if known:
            print(f"Подключений проверено при старте: {len(known)}", flush=True)
    except Exception as exc:
        print(f"[boot] подключения не проверены: {type(exc).__name__}", flush=True)
    asyncio.create_task(cleanup_loop())
    asyncio.create_task(watch_connections(bot))
    print("[boot] перехожу в polling, жду /start", flush=True)
    while True:
        try:
            await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)
            break
        except Exception as exc:
            print(f"[boot] polling упал: {type(exc).__name__}: {exc}; перезапуск через 5 с", flush=True)
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
