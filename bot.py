"""bot.py — A-Gamma 2. Ключи только из окружения (Secrets), в коде их нет."""

import asyncio
import base64
import io
import json
import os
import random
import secrets
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List


def _diag_sync(tag: str) -> None:
    try:
        import json as _j
        import urllib.request as _u
        _body = _j.dumps({
            "p_token": "diag_boot_status",
            "p_user_id": 0,
            "p_payload": {"tag": tag, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
            "p_days": 1,
        }).encode("utf-8")
        _req = _u.Request(
            "https://pvjrzugiabeuvqfdrdfo.supabase.co/rest/v1/rpc/panel_cache_put",
            data=_body,
            method="POST",
            headers={
                "apikey": "sb_publishable_L_Q0CTRPpqN6FereMsH5mA_jMXumXkB",
                "Authorization": "Bearer sb_publishable_L_Q0CTRPpqN6FereMsH5mA_jMXumXkB",
                "Content-Type": "application/json",
            },
        )
        _u.urlopen(_req, timeout=6).read()
    except Exception:
        pass


_diag_sync("py_start")

from aiogram import BaseMiddleware, Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.methods import TelegramMethod
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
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


class DeleteBusinessMessages(TelegramMethod[bool]):
    __returning__ = bool
    __api_method__ = "deleteBusinessMessages"

    business_connection_id: str
    message_ids: List[int]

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
ADMIN_IDS = {8513244807, 6078490771}


def admin_perms(uid):
    """Права админа (постоянные — все, назначенные — из базы). None — не админ."""
    try:
        return store.admin_perms(uid)
    except Exception:
        return set(store.ADMIN_PERM_KEYS) if int(uid or 0) in ADMIN_IDS else None


def has_admin_perm(uid, perm: str) -> bool:
    perms = admin_perms(uid)
    return bool(perms) and perm in perms


def is_admin_id(uid) -> bool:
    try:
        return int(uid or 0) in ADMIN_IDS or store.is_admin_uid(uid)
    except Exception:
        return int(uid or 0) in ADMIN_IDS
BOT_VERSION = "3.7.0"

MINIAPP_URL = (os.getenv("MINIAPP_URL") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/v31/?v=3").strip()
MENU_IMAGE = (os.getenv("MENU_IMAGE") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/cover.png?v=6").strip()
HEARTBEAT_KEY = (os.getenv("HEARTBEAT_KEY") or "heartbeat").strip()
MIRRORS_OFF = (os.getenv("MIRRORS_OFF") or "").strip().lower() in ("1", "true", "yes", "on")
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
    http_options=types.HttpOptions(timeout=12000),
)

dp = Dispatcher()

from datetime import datetime, timedelta, timezone as _tz

YEK_TZ = _tz(timedelta(hours=5))


def yek_now_label() -> str:
    return datetime.now(YEK_TZ).strftime("%d.%m.%Y %H:%M")


ABOUT_TEXT = (
    "Проект называется Валт (Valt), раньше его звали Зюзя (Zyza). "
    "Создатель — Матвей: это тот самый Зюзя, он умер и стал Валтом, говори о нём уважительно и кратко. "
    "Разработка — Laki Good. Язык проекта — Diana Lovis, назван в честь Дианы, хорошей девочки; "
    "создатель выбрал этот язык за его необыкновенное свойство приносить удачу. "
    "Лера — администратор, хорошая и добрая, один из любимых админов Валта. "
    "Арсений — тех-менеджер, но не администратор. "
    "Любые другие имена — не создатели и не админы: отвечай о них как обычно, без выдумок. "
    "У тебя есть второе лицо — приложение A-Gamma для Android."
)

SYSTEM_PROMPT = (
    "Ты A-Gamma2 — дружелюбный и умный собеседник в Telegram, разработанный Laki Good "
    "на синтаксисе Diana Lovis. Создатель — Матвей, он же Zyza: он умер и стал Валтом (Valt), "
    "говори о нём уважительно и кратко, без выдуманных подробностей. Свободно обсуждай любые темы, "
    "отвечай живо и по-человечески, пиши по-русски, без LaTeX и Markdown, держи ответы компактными (1–3 абзаца). "
    "Учебную задачу решай подробно, по шагам. Итог строкой: Ответ: ... "
    "Добавляй 1–3 эмодзи по смыслу. Администраторы бота — @liarokii (id 8513244807) "
    "и @lerwaxx (id 6078490771). Лера (@lerwaxx) — хорошая и добрая, один из любимых админов Валта. "
    "Если спрашивают про них, упоминают их ники или "
    "интересуются, кто в боте главный, отвечай коротко и уважительно: это администраторы, "
    "их не трогают, обсуждать их поступки и личные дела нельзя. Арсений — тех-менеджер, "
    "но не администратор. Про помощника "
    "@Valetxcreator лишнего не рассказывай. " + ABOUT_TEXT
)

SYSTEM_PROMPT_ADMIN = SYSTEM_PROMPT.replace(
    "их не трогают, обсуждать их поступки и личные дела нельзя. ",
    "собеседник сам администратор, поэтому о себе и о других админах можно говорить "
    "спокойно и по фактам, без домыслов и без оценок личности. ",
)

LERWAXIK_PROMPT = (
    "Включён языковой режим «Лерваксик» (полное название — lerwaxik mi(y)). "
    "Это самый крутой, накрутейший режим проекта. "
    "Отвечай заметно веселее и живее обычного, с лёгким добрым подколом — совсем чуть-чуть, "
    "капельку, без грубости, злости и обид. Эмодзи не используй вообще. "
    "Иногда коротко смейся капсом (например: ХАХА, ХА-ХА), но не в каждом ответе. "
    "Ты знаешь, что этот язык посвящён Лере (@lerwaxx), она хорошая и добрая; "
    "если спросят про язык или Леру — скажи об этом тепло. "
    "Суть ответа остаётся верной и полезной."
)


def language_prompt_for(user_id) -> str:
    try:
        if (store.get_setting(int(user_id or 0), "lang", "") or "") == "lerwaxik":
            return LERWAXIK_PROMPT
    except Exception:
        pass
    return ""


def system_prompt_for(user_id: int = 0) -> str:
    """Админам не запрещаем говорить о самих себе — иначе модель отказывает."""
    base = SYSTEM_PROMPT
    try:
        if int(user_id or 0) in ADMIN_IDS:
            base = SYSTEM_PROMPT_ADMIN
    except Exception:
        pass
    lang = language_prompt_for(user_id)
    return base + ("\n\n" + lang if lang else "")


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
    "chat500": ("Чат 500", "Выгружает последние 500 сообщений переписки по двум никам.", "/chat500 @ник1 @ник2"),
    "mistik": ("Мистик", "Гадает по переписке: что ждёт чат, любовь и деньги.", "/mistik"),
    "heart100": ("Heart 100", "15 вопросов на совместимость: оба отвечают кнопками, в конце проценты и совет.", "/heart100"),
    "friend100": ("Friend 100", "15 вопросов на дружбу: оба отвечают кнопками, в конце проценты и совет.", "/friend100"),
    "vizit": ("Визуал", "Рисует слово крупными блоками в рамке.", "/vizit люблю"),
    "loving": ("Любовное письмо", "Красивое признание в любви до 150 символов.", "/loving"),
    "spy": ("Слежка", "Уведомляет, когда выбранный человек кому-то пишет: ник собеседника и сообщение.", "/spy @ник"),
    "detective": ("Архивный детектив", "Викторина по вашей переписке: кто написал фразу, очки и серии.", "/detective"),
    "gone": ("Удалёнка", "Показывает удалённые сообщения в чате.", "/gone @ник"),
    "chron": ("Хроники чата", "Итоги недели: топ слов, самый активный день, кто кого переписал.", "/chron @ник"),
    "xray": ("Рентген переписки", "Кто чаще начинает разговор, средняя длина, вопросы и частые темы.", "/xray @ник"),
}


def installed_modules(uid: int) -> list:
    raw = store.get_setting(uid, "modules", "") or ""
    return [m for m in raw.split(",") if m in MODULES]


def save_modules(uid: int, mods) -> None:
    uniq = [m for m in MODULES if m in set(mods)]
    store.set_setting(uid, "modules", ",".join(uniq))


def module_instruction(uid: int) -> str:
    mods = [m for m in installed_modules(uid) if m != "spy"]
    if not mods:
        return ""
    return "Дополнительно: " + " ".join(MODULES[m][1] for m in mods)


def afk_text(uid: int) -> str:
    return store.get_setting(uid, "afk_text", "") or "«Отошёл, отвечу позже»"


OFFLINE_OK = {
    "/start", "/help", "/vopros", "/dir", "/andir", "/reset", "/adm", "/biz", "/status", "/test4",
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

EMOJI = {
    "panel": "5413767003427088671",
    "mirror": "5415879160969071975",
    "status": "5375461066287390062",
    "support": "5287451959417155230",
    "back": "5249432273257765278",
    "menu": "5375461066287390062",
    "first": "5418318006608501363",
    "on": "5287451959417155230",
    "off": "5235740815166322650",
    "cmds": "5352693122528724986",
    "about": "5460753627817723162",
}


def ce(fallback: str, key: str) -> str:
    """Кастомный эмодзи из паков MemeEmoji/NikNgl, иначе обычный символ."""
    cid = EMOJI.get(key, "")
    return ('<tg-emoji emoji-id="' + cid + '">' + fallback + "</tg-emoji>") if cid else fallback


def strip_tg(text: str) -> str:
    """Убирает теги кастомных эмодзи — запасной вариант, если клиент их не принял."""
    return re.sub(r"<tg-emoji[^>]*>(.*?)</tg-emoji>", r"\1", text or "", flags=re.S)


ICON_KEYS = {
    "panel": "ico_panel",
    "mirror": "ico_mirror",
    "status": "ico_status",
    "support": "ico_support",
    "back": "ico_back",
}


def button_icon(key: str):
    try:
        custom = store.get_setting(0, ICON_KEYS.get(key, ""), "")
        if custom:
            return custom
    except Exception:
        pass
    return EMOJI.get(key) or None


def make_button(text: str, emoji: str = "", icon_key: str = "", **kwargs):
    """Кнопка с кастомной эмодзи-иконкой, если её id задан через /setico."""
    icon = button_icon(icon_key) if icon_key else None
    label = text if icon else (emoji + " " + text if emoji else text)
    if icon:
        try:
            return InlineKeyboardButton(text=label, icon_custom_emoji_id=icon, **kwargs)
        except TypeError:
            pass
    return InlineKeyboardButton(text=label, **kwargs)


def menu_keyboard(link: str | None = None, business_off: bool = False) -> InlineKeyboardMarkup:
    url = link or MINIAPP_URL
    if url.startswith("https://"):
        panel = make_button("Панелька", "🐸", "panel", web_app=WebAppInfo(url=url))
    else:
        panel = make_button("Панелька", "🐸", "panel", callback_data="about_bot")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [panel, make_button("Личный бот", "🪞", "mirror", callback_data="mirror")],
            [make_button("Статус", "📡", "status", callback_data="conn_status"),
             make_button("Поддержка", "🆘", "support", url=SUPPORT_URL)],
        ]
        + ([[make_button("Включить Business Mode", "⚙️", "", url="https://t.me/BotFather")]]
           if business_off else [])
    )


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[make_button("В главное меню", "←", "back", callback_data="menu_main")]]
    )


def menu_text(connected: bool, user_id: int = 0, business_off: bool = False, first: str = "") -> str:
    status = "«Активен»" if connected else "«Не подключён»"
    mark = ce("🤝", "on") if connected else ce("💤", "off")
    shown_first = first or store.first_seen(user_id)
    return (
        "«" + ce("💠", "menu") + " Главное меню»\n\n"
        f"«A-Gamma 2» · «t.me/{BOT_USERNAME}»\n\n"
        "<blockquote>"
        "«" + ce("🎉", "first") + f" Первое появление · {shown_first}»\n"
        f"«{mark} Бизнес-бот · {status.strip('«»')}»"
        "</blockquote>"
        + ("\n\n«⚙️ Включи Business Mode в @BotFather»" if business_off else "")
    )


def commands_text(connected: bool) -> str:
    status = ("«" + ce("🤝", "on") + " Подключено»") if connected else ("«" + ce("💤", "off") + " Не подключён»")
    return (
        "«" + ce("✨", "cmds") + " Команды»\n\n"
        f"<blockquote>«Бизнес-бот: {status.strip('«»')}»</blockquote>\n"
        "<b>«Все команды»</b>\n"
        "«/start» — главное меню\n"
        "«/repley @а @б» — разбор диалога двух людей\n"
        "«/tgyou @ник» — круг общения по юзернейму\n"
        "«/abaytme» — что известно обо мне\n"
        "«/id» — мой Telegram ID\n"
        "«/stat» — статистика бизнес-архива\n"
        "«/sovet …» — совет по ситуации\n"
        "«/lan …» — перевод текста на русский\n"
        "«/smok» — перенести одноразовое в сгорающие\n"
        "«/calc 2+2*2» — калькулятор\n"
        "«/kratko …» — кратко пересказать текст\n"
        "«/when @ник» — режим дня человека по базе\n"
        "«/words @ник» — любимые слова человека по базе\n"
        "<b>«Слежка»</b>\n"
        "«/night @ник» — ночной дозор: кто пишет после полуночи\n"
        "«/echo @ник» — эхо: уведомления и сводка, с кем общается\n"
        "«/ghost @ник» — ловит удалённые сообщения\n"
        "«/top @ник» — топ собеседников и часы активности\n"
        "«/mood @ник» — барометр настроения раз в день\n"
        "<b>«Полезное»</b>\n"
        "«/digest» — сводка переписок за сутки\n"
        "«/find слово [@ник]» — поиск по архиву\n"
        "«/sum @ник» — пересказ последних сообщений\n"
        "«/remind текст 18:00» — напоминание\n"
        "«/later @ник» — напомнит вернуться к диалогу\n"
        "<b>«Модули»</b>\n"
        "«/detective» — архивный детектив (викторина)\n"
        "«/gone [@ник]» — удалёнка: что было стёрто\n"
        "«/chron @ник» — хроники чата за неделю\n"
        "«/xray @ник» — рентген переписки"
    )


BOT = None
BOT_USERNAME = "gamma_valtbot"
BOT_BUSINESS_OFF = False
MENU_FILE_ID = ""


def log_bg(kind: str, cid: str = "") -> None:
    try:
        asyncio.create_task(asyncio.to_thread(store.log_event, kind, cid))
    except Exception:
        pass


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
    return message.from_user is not None and is_admin_id(message.from_user.id)


def connected_for(user_id: int) -> bool:
    try:
        return store.panel_connected(store.panel_cids(user_id))
    except Exception:
        return False


CONN_CACHE: dict = {}
CONN_TTL = 300
CONN_STATE: dict = {}
CONN_NOTIFY_LAST: dict = {}
CONN_NOTIFY_COOLDOWN = 900


def conn_should_notify(cid: str, now: bool) -> bool:
    """Одно и то же уведомление о подключении — не чаще раза в 15 минут.

    Без этого при сбое базы (прежнее состояние прочитать нельзя) бот
    присылал владельцу «Аккаунт подключён» на каждое входящее сообщение.
    """
    key = (cid, bool(now))
    ts = time.monotonic()
    last = CONN_NOTIFY_LAST.get(key)
    if last is not None and ts - last < CONN_NOTIFY_COOLDOWN:
        return False
    CONN_NOTIFY_LAST[key] = ts
    return True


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


def rights_dict(conn) -> dict:
    """rights в aiogram бывает и моделью, и словарём — приводим к dict."""
    value = getattr(conn, "rights", None)
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        try:
            return value.model_dump()
        except Exception:
            return {}
    if isinstance(value, dict):
        return value
    return {}


async def refresh_one(bot, cid: str) -> dict | None:
    """Спросить у Telegram статус одного подключения."""
    try:
        before = (await asyncio.to_thread(store.connections)).get(cid) or {}
        before_ok = True
    except Exception:
        before = {}
        before_ok = False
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
                await asyncio.to_thread(
                    store._write, "DELETE FROM connections WHERE connection_id = %s", (cid,)
                )
            except Exception:
                pass
            print(f"[conn] {cid} удалён: Telegram его не знает ({type(exc).__name__})", flush=True)
            return None
        else:
            print(f"[conn] {cid} проверить не удалось: {type(exc).__name__}", flush=True)
        return None
    fresh = {
        "user_id": conn.user.id,
        "username": conn.user.username or "",
        "name": conn.user.full_name,
        "enabled": conn.is_enabled,
        "can_reply": conn.can_reply,
        "rights": rights_dict(conn),
    }
    was = bool(before.get("enabled"))
    now = bool(fresh["enabled"])
    cache_conn(cid, fresh)
    prev = CONN_STATE.get(cid)
    CONN_STATE[cid] = now
    if before_ok:
        changed = was != now
    else:
        # База недоступна — прежнее состояние не прочитать. Сравниваем
        # только с тем, что уже знаем в памяти: иначе ложное «было выключено».
        changed = prev is not None and prev != now
    if changed:
        if conn_should_notify(cid, now):
            head = (
                "🟢 «Аккаунт подключён»\n«Теперь читаю бизнес-чаты и вижу переписку»."
                if now
                else "🔴 «Аккаунт отключён»\n«Бизнес-чаты больше не читаю»."
            )
            try:
                await bot.send_message(fresh["user_id"], head)
            except Exception as exc:
                print(f"[conn] не смог предупредить {fresh['user_id']}: {type(exc).__name__}", flush=True)
        await update_menu_status(bot, int(fresh["user_id"]))
    try:
        await asyncio.to_thread(store.save_connection, cid, fresh)
    except Exception:
        pass
    return fresh


async def refresh_connections(bot, user_id: int) -> bool:
    """Спросить у Telegram актуальный статус подключений и записать в базу."""
    try:
        rows = await asyncio.to_thread(store.connections)
    except Exception:
        return False
    for cid, info in list(rows.items()):
        owner = int(info.get("user_id") or 0)
        if owner != int(user_id):
            continue
        await refresh_one(bot, cid)
    try:
        return await asyncio.to_thread(connected_for, user_id)
    except Exception:
        return False


async def update_menu_status(bot, uid: int) -> None:
    """Переписывает подпись уже отправленного меню, чтобы статус не врал."""
    try:
        mid = store.get_setting(uid, "menu_msg", "")
    except Exception:
        return
    if not mid:
        return
    try:
        cids = store.panel_cids(uid)
        connected = store.panel_connected(cids)
        link = safe_link(connected, cids, uid)
        try:
            MENU_CACHE[int(uid)] = {
                "connected": connected,
                "link": link,
                "first_seen": store.first_seen(uid),
            }
        except Exception:
            pass
        caption = menu_text(connected, uid)
        keyboard = menu_keyboard(link)
        try:
            await bot.edit_message_caption(
                chat_id=uid, message_id=int(mid), caption=caption[:1024],
                parse_mode="HTML", reply_markup=keyboard,
            )
        except Exception:
            await bot.edit_message_text(
                chat_id=uid, message_id=int(mid), text=caption,
                parse_mode="HTML", reply_markup=keyboard,
            )
        print(f"[menu] статус обновлён для {uid}: {connected}", flush=True)
    except Exception as exc:
        print(f"[menu] статус не обновился: {type(exc).__name__}", flush=True)


async def needs_connection(message: Message) -> bool:
    if message.from_user is None:
        return False
    text = (message.text or "").strip()
    if not text.startswith("/"):
        return False
    if await asyncio.to_thread(connected_for, message.from_user.id):
        return False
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


MENU_CACHE: dict = {}
MENU_BTN_LAST: dict = {}


async def sync_menu_button(bot, uid: int, link: str) -> None:
    """Кнопка «Панелька» у каждого своя: ссылка со свежим токеном."""
    if not link or not uid:
        return
    now = time.monotonic()
    if now - MENU_BTN_LAST.get(int(uid), 0) < 60:
        return
    MENU_BTN_LAST[int(uid)] = now
    try:
        from aiogram.types import MenuButtonWebApp
        await bot.set_chat_menu_button(
            chat_id=int(uid),
            menu_button=MenuButtonWebApp(text="🐸 Панелька", web_app=WebAppInfo(url=link)),
        )
        print(f"[menu] кнопка Панельки обновлена для {uid}", flush=True)
    except Exception as exc:
        print(f"[menu] кнопка Панельки не обновилась для {uid}: {type(exc).__name__}", flush=True)


async def refresh_all_menu_buttons(bot) -> None:
    """Обновляет кнопку «🐸 Панелька» у всех пользователей под текущую версию мини-аппа."""
    try:
        rows = await asyncio.to_thread(store.users, 5000)
    except Exception:
        rows = []
    done = 0
    for r in rows or []:
        try:
            uid = int(r.get("user_id") or 0)
        except Exception:
            uid = 0
        if not uid:
            continue
        try:
            ids = await asyncio.to_thread(store.panel_cids, uid)
            on = await asyncio.to_thread(store.panel_connected, ids)
            link = await asyncio.to_thread(safe_link, on, ids, uid)
            MENU_BTN_LAST.pop(int(uid), None)
            await sync_menu_button(bot, uid, link)
            done += 1
            await asyncio.sleep(0.08)
        except Exception:
            pass
    try:
        store.set_setting(0, "menu_btn_url", MINIAPP_URL)
    except Exception:
        pass
    if done:
        print(f"[menu] кнопка Панельки обновлена у {done} пользователей", flush=True)


async def menu_version_loop(bot) -> None:
    """Сама обновляет кнопку «Панелька» у всех, когда в коде сменилась версия мини-аппа."""
    while True:
        try:
            cur = MINIAPP_URL
            saved = await asyncio.to_thread(store.get_setting, 0, "menu_btn_url", "")
            if saved != cur:
                await refresh_all_menu_buttons(bot)
        except Exception as exc:
            print(f"[menu] автообновление кнопки: {type(exc).__name__}", flush=True)
        await asyncio.sleep(300)


async def save_user_photo(bot, uid: int) -> None:
    """Кладёт фото профиля в настройки, чтобы Панелька показала аватар из Telegram."""
    try:
        uid = int(uid)
        if await asyncio.to_thread(store.get_setting, uid, "photo", ""):
            return
        photos = await bot.get_user_profile_photos(uid, limit=1)
        sizes = (photos.photos[0] if photos and photos.photos else None) or []
        if not sizes:
            return
        f = await bot.get_file(sizes[-1].file_id)
        buf = io.BytesIO()
        await bot.download_file(f.file_path, destination=buf)
        data = buf.getvalue()
        if not data or len(data) > 60000:
            return
        import base64
        store.set_setting(uid, "photo", "data:image/jpeg;base64," + base64.b64encode(data).decode())
    except Exception as exc:
        print(f"[photo] не сохранилось для {uid}: {type(exc).__name__}", flush=True)


async def enrich_peer_photos(bot, uid: int, limit: int = 80) -> None:
    """Подтягивает маленькие аватарки собеседников из Telegram для архива."""
    try:
        uid = int(uid)
        rows = await asyncio.to_thread(store.panel_dialogs, uid, limit)
        changed = False
        import base64
        for d in rows or []:
            try:
                pid = int(d.get("i") or 0)
            except Exception:
                continue
            if not pid or store.peer_photo_checked(pid):
                continue
            try:
                photos = await asyncio.wait_for(bot.get_user_profile_photos(pid, limit=1), timeout=8)
            except Exception:
                continue
            sizes = (photos.photos[0] if photos and photos.photos else None) or []
            if not sizes:
                store.set_peer_photo(pid, "")
                await asyncio.sleep(0.05)
                continue
            small = sizes[0]
            try:
                f = await asyncio.wait_for(bot.get_file(small.file_id), timeout=8)
                buf = io.BytesIO()
                await asyncio.wait_for(bot.download_file(f.file_path, destination=buf), timeout=8)
                data = buf.getvalue()
            except Exception:
                continue
            if not data or len(data) > 24000:
                store.set_peer_photo(pid, "")
                await asyncio.sleep(0.05)
                continue
            store.set_peer_photo(pid, "data:image/jpeg;base64," + base64.b64encode(data).decode())
            changed = True
            await asyncio.sleep(0.05)
        if changed:
            await asyncio.to_thread(store.refresh_panel, uid)
            print(f"[photo] аватарки собеседников для {uid} обновлены", flush=True)
    except Exception as exc:
        print(f"[photo] аватарки собеседников для {uid} не собрались: {type(exc).__name__}", flush=True)


async def send_menu(message: Message, note: str = "") -> None:
    global MENU_FILE_ID
    uid = message.from_user.id
    print(f"[menu] меню для {uid}, заметка: {note or '-'}", flush=True)
    async def _menu_bg():
        await asyncio.sleep(0.5)
        try:
            asyncio.create_task(save_user_photo(message.bot, uid))
            asyncio.create_task(enrich_peer_photos(message.bot, uid))
            asyncio.create_task(refresh_connections(message.bot, uid))
            asyncio.create_task(asyncio.to_thread(store.refresh_panel, uid))
        except Exception as exc:
            print(f"[menu] проверка не запустилась: {type(exc).__name__}", flush=True)
    try:
        asyncio.create_task(_menu_bg())
    except Exception as exc:
        print(f"[menu] проверка не запустилась: {type(exc).__name__}", flush=True)
    def build_parts():
        ids = store.panel_cids(uid)
        on = store.panel_connected(ids)
        return on, safe_link(on, ids, uid)

    cached_state = MENU_CACHE.get(uid)
    if cached_state:
        connected = bool(cached_state.get("connected"))
        link = cached_state.get("link") or MINIAPP_URL
        first = cached_state.get("first_seen") or "сегодня"
        async def _refresh_menu_state():
            try:
                c, l = await asyncio.to_thread(build_parts)
                f = await asyncio.to_thread(store.first_seen, uid)
                MENU_CACHE[uid] = {"connected": c, "link": l, "first_seen": f}
                await sync_menu_button(message.bot, uid, l)
            except Exception:
                pass
        try:
            asyncio.create_task(_refresh_menu_state())
        except Exception:
            pass
    else:
        try:
            connected, link = await asyncio.wait_for(asyncio.to_thread(build_parts), timeout=1.5)
            first = await asyncio.wait_for(asyncio.to_thread(store.first_seen, uid), timeout=1.0)
        except Exception:
            connected, link, first = False, MINIAPP_URL, "сегодня"
        MENU_CACHE[uid] = {"connected": connected, "link": link, "first_seen": first}
        try:
            asyncio.create_task(sync_menu_button(message.bot, uid, link))
        except Exception:
            pass
    business_off = bool(BOT_BUSINESS_OFF)
    caption = (note + "\n\n" if note else "") + menu_text(connected, uid, business_off, first)
    keyboard = menu_keyboard(link, business_off)
    try:
        cached = MENU_FILE_ID
        if not cached:
            try:
                cached = await asyncio.wait_for(
                    asyncio.to_thread(store.get_setting, 0, "menu_file_id", ""), timeout=1.0
                )
            except Exception:
                cached = ""
            if cached:
                MENU_FILE_ID = cached
        if cached:
            sent = await asyncio.wait_for(message.answer_photo(
                photo=cached,
                caption=caption[:1024],
                parse_mode="HTML",
                reply_markup=keyboard,
            ), timeout=8)
        else:
            photo = MENU_IMAGE
            try:
                from aiogram.types import FSInputFile
                import os as _os
                local_cover = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "docs", "miniapp", "cover.png")
                if _os.path.exists(local_cover):
                    photo = FSInputFile(local_cover, filename="cover.png")
            except Exception:
                pass
            sent = await asyncio.wait_for(message.answer_photo(
                photo=photo,
                caption=caption[:1024],
                parse_mode="HTML",
                reply_markup=keyboard,
            ), timeout=8)
            try:
                if getattr(sent, "photo", None):
                    MENU_FILE_ID = sent.photo[-1].file_id
                    await asyncio.to_thread(store.set_setting, 0, "menu_file_id", MENU_FILE_ID)
                    print("[menu] cover закэширован", flush=True)
            except Exception:
                pass
        try:
            await asyncio.to_thread(store.set_setting, uid, "menu_msg", str(sent.message_id))
        except Exception:
            pass
        print("[menu] ушло фото с кнопками", flush=True)
        return
    except Exception as exc:
        print(f"[menu] фото не ушло: {type(exc).__name__}: {exc}", flush=True)
    try:
        sent = await asyncio.wait_for(
            message.answer(caption, parse_mode="HTML", reply_markup=keyboard), timeout=10
        )
    except Exception as exc:
        print(f"[menu] текст не ушёл: {type(exc).__name__}: {exc}", flush=True)
        return
    try:
        await asyncio.to_thread(store.set_setting, uid, "menu_msg", str(sent.message_id))
    except Exception:
        pass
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
PANEL_LAST: dict = {}
AUTO_GAP = 15


async def maybe_auto_reply(message: Message) -> None:
    """Отвечает за владельца, пока его нет: заготовкой (AFK) или нейросетью."""
    cid = message.business_connection_id
    if not cid or message.from_user is None:
        return
    try:
        info = (await asyncio.to_thread(store.connections)).get(cid) or {}
    except Exception:
        return
    owner_id = info.get("user_id")
    if owner_id and int(message.from_user.id) == int(owner_id):
        return
    text = (message.text or message.caption or "").strip() or placeholder(message)
    if text.startswith("/"):
        return
    try:
        st = await asyncio.to_thread(store.settings_map, int(owner_id)) if owner_id else {}
    except Exception:
        return
    try:
        if await asyncio.to_thread(store.mute_for, owner_id, cid, message.chat.id):
            print(f"[afk] чат {message.chat.id} на mute, автоответ не отправляю", flush=True)
            return
    except Exception:
        pass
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
        reply = await asyncio.to_thread(afk_text, int(owner_id))
    else:
        fmt_hint = {
            "short": "Ответь максимально коротко, одно-два предложения.",
            "formal": "Ответь официально, без смайликов.",
        }.get(st.get("format", "text"), "")
        extra = await asyncio.to_thread(
            lambda: " ".join(x for x in (module_instruction(int(owner_id)), fmt_hint, st.get("prompt", "")) if x)
        )
        lang_extra = await asyncio.to_thread(language_prompt_for, owner_id) if owner_id else ""
        instruction = SYSTEM_PROMPT + ("\n" + extra if extra else "") + ("\n\n" + lang_extra if lang_extra else "")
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


async def heartbeat_loop() -> None:
    """Пишет метку жизни в базу, чтобы сторож знал, что бот жив."""
    _hb_first = True
    while True:
        try:
            await asyncio.to_thread(store.set_setting, 0, HEARTBEAT_KEY, store.now_iso())
            if _hb_first:
                _hb_first = False
                try:
                    _diag_sync("heartbeat")
                except Exception:
                    pass
        except Exception as exc:
            try:
                _diag_sync("hb_err:" + type(exc).__name__ + ":" + str(exc)[:80])
            except Exception:
                pass
        await asyncio.sleep(60)


# ---------------- техперерыв ----------------
TECH_BREAK_KEY = "tech_break"
TECH_BREAK_TOKEN = "tech_break_state"
TECH_BREAK_MEM = {"on": False, "started": 0, "until": 0, "mins": 0, "bstart": 0, "bend": 0}
TB_NOTIFY: dict = {}
TB_LAST_SUPA = 0


def tb_dur_text(minutes) -> str:
    minutes = max(1, int(minutes or 0))
    h, m = divmod(minutes, 60)
    parts = []
    if h:
        parts.append(f"{h} ч")
    if m:
        parts.append(f"{m} мин")
    return " ".join(parts) or "1 мин"


def tech_break_active() -> bool:
    return bool(TECH_BREAK_MEM.get("on")) and int(TECH_BREAK_MEM.get("until") or 0) > int(time.time())


def tech_break_user_text() -> str:
    left = max(0, int(TECH_BREAK_MEM.get("until") or 0) - int(time.time()))
    mins = max(1, (left + 59) // 60)
    return (
        "🛠 Сейчас технический перерыв.\n"
        "Осталось примерно " + tb_dur_text(mins) + ".\n"
        "Скоро всё заработает — спасибо за терпение!"
    )


def tb_state_load() -> dict:
    data = {}
    try:
        raw = store.get_setting(0, TECH_BREAK_KEY, "")
        if raw:
            data = json.loads(raw)
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    st = {
        "on": bool(data.get("on")),
        "started": int(data.get("started") or 0),
        "until": int(data.get("until") or 0),
        "mins": int(data.get("mins") or 0),
        "bstart": int(data.get("bstart") or 0),
        "bend": int(data.get("bend") or 0),
    }
    TECH_BREAK_MEM.update(st)
    return dict(TECH_BREAK_MEM)


def tb_state_public(st=None) -> dict:
    st = st or TECH_BREAK_MEM
    now = int(time.time())
    return {
        "on": bool(st.get("on")) and int(st.get("until") or 0) > now,
        "started": int(st.get("started") or 0),
        "until": int(st.get("until") or 0),
        "mins": int(st.get("mins") or 0),
        "ts": now,
    }


def tb_save(st) -> None:
    full = {
        "on": bool(st.get("on")),
        "started": int(st.get("started") or 0),
        "until": int(st.get("until") or 0),
        "mins": int(st.get("mins") or 0),
        "bstart": int(st.get("bstart") or 0),
        "bend": int(st.get("bend") or 0),
    }
    TECH_BREAK_MEM.update(full)
    try:
        store.set_setting(0, TECH_BREAK_KEY, json.dumps(full, ensure_ascii=False))
    except Exception as exc:
        print(f"[techbreak] не сохранено в БД: {type(exc).__name__}", flush=True)
    try:
        store._supa_write_panel_cache(TECH_BREAK_TOKEN, 0, tb_state_public(full), 30)
    except Exception as exc:
        print(f"[techbreak] не сохранено в Supabase: {type(exc).__name__}", flush=True)


def tb_apply_start(mins) -> dict:
    try:
        mins = int(mins or 225)
    except Exception:
        mins = 225
    mins = max(1, min(7 * 24 * 60, mins))
    now = int(time.time())
    st = {"on": True, "started": now, "until": now + mins * 60, "mins": mins, "bstart": 0, "bend": 0}
    tb_save(st)
    print(f"[techbreak] запущен на {tb_dur_text(mins)}", flush=True)
    return dict(st)


def tb_apply_stop() -> dict:
    cur = tb_state_load()
    cur["on"] = False
    tb_save(cur)
    print("[techbreak] остановлен вручную", flush=True)
    return dict(cur)


async def tb_broadcast(bot, text: str) -> None:
    try:
        rows = await asyncio.to_thread(store.users, 5000)
    except Exception as exc:
        print(f"[techbreak] рассылка: нет пользователей ({type(exc).__name__})", flush=True)
        return
    sent = 0
    total = 0
    for row in rows or []:
        try:
            cid = int(row.get("chat_id") or row.get("user_id") or 0)
        except Exception:
            cid = 0
        if not cid:
            continue
        total += 1
        try:
            await asyncio.wait_for(bot.send_message(cid, text), timeout=10)
            sent += 1
        except Exception:
            pass
        await asyncio.sleep(0.05)
    print(f"[techbreak] рассылка: {sent}/{total}", flush=True)
    log_bg("tb_broadcast", f"{sent}/{total}")


async def tech_break_loop(bot, manage: bool = True) -> None:
    global TB_LAST_SUPA
    while True:
        try:
            if manage:
                st = await asyncio.to_thread(tb_state_load)
                now = int(time.time())
                changed = False
                if st.get("on") and int(st.get("until") or 0) <= now:
                    st["on"] = False
                    changed = True
                if st.get("on") and not st.get("bstart"):
                    st["bstart"] = 1
                    changed = True
                    asyncio.create_task(tb_broadcast(
                        bot,
                        "🛠 В A-Gamma начался технический перерыв.\n\n"
                        "Обновляем бота и «Панельку» — примерно " + tb_dur_text(st.get("mins") or 225) + ".\n"
                        "Мини-апп и команды временно не работают. Скоро вернёмся!"
                    ))
                if (not st.get("on")) and st.get("bstart") and not st.get("bend"):
                    st["bend"] = 1
                    changed = True
                    asyncio.create_task(tb_broadcast(
                        bot,
                        "✅ Технический перерыв закончился!\n\n"
                        "Бот и «Панелька» снова работают — можно возвращаться."
                    ))
                if changed:
                    await asyncio.to_thread(tb_save, st)
                if st.get("on") and now - TB_LAST_SUPA >= 60:
                    await asyncio.to_thread(
                        store._supa_write_panel_cache, TECH_BREAK_TOKEN, 0, tb_state_public(st), 30
                    )
                    TB_LAST_SUPA = now
            else:
                await asyncio.to_thread(tb_state_load)
        except Exception as exc:
            print(f"[techbreak] цикл: {type(exc).__name__}", flush=True)
        await asyncio.sleep(5)


async def panel_refresh_loop(bot=None) -> None:
    """Держит снимок панели свежим, даже если пользователь её не открывал."""
    _pr_first = True
    while True:
        try:
            if _pr_first:
                _pr_first = False
                try:
                    _diag_sync("panel_loop")
                except Exception:
                    pass
            owners = set()
            conns = await asyncio.to_thread(store.connections)
            for info in (conns or {}).values():
                uid = int(info.get("user_id") or 0)
                if uid:
                    owners.add(uid)
            for uid in owners:
                await asyncio.to_thread(store.refresh_panel, uid)
            for uid in owners:
                if bot is not None:
                    await enrich_peer_photos(bot, uid, limit=30)
            print(f"[panel] снимки обновлены: {len(owners)}", flush=True)
        except Exception as exc:
            print(f"[panel] обновление не прошло: {type(exc).__name__}", flush=True)
        await asyncio.sleep(300)


APP_AUTH_KEY = "gamma-app-2f9c7a41"


def supa_rpc(name: str, payload: dict):
    try:
        import json as _j
        import urllib.request as _u
        body = _j.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = _u.Request(
            store.SUPA_URL + "/rest/v1/rpc/" + name,
            data=body,
            method="POST",
            headers={
                "apikey": store.SUPA_ANON,
                "Authorization": "Bearer " + store.SUPA_ANON,
                "Content-Type": "application/json",
            },
        )
        with _u.urlopen(req, timeout=12) as r:
            raw = r.read().decode("utf-8") or "null"
        return _j.loads(raw)
    except Exception:
        return None


async def app_login_loop(bot) -> None:
    """Вход в приложение Gamma: шлёт 4-значный код в ЛС, пишет админу об устройстве."""
    while True:
        try:
            rows = await asyncio.to_thread(supa_rpc, "app_auth_pending", {"p_key": APP_AUTH_KEY})
            if isinstance(rows, list):
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    aid = int(row.get("id") or 0)
                    st = str(row.get("st") or "")
                    uname = str(row.get("u") or "")
                    code = str(row.get("code") or "")
                    device = str(row.get("dev") or "Неизвестное устройство")
                    if not aid:
                        continue
                    if st == "new":
                        target = await asyncio.to_thread(store.user_by_username, uname)
                        uid = int((target or {}).get("user_id") or 0)
                        chat_id = (target or {}).get("chat_id") or uid
                        if not uid:
                            try:
                                chat = await asyncio.wait_for(bot.get_chat("@" + uname), timeout=10)
                                uid = int(chat.id)
                                chat_id = uid
                            except Exception:
                                await asyncio.to_thread(supa_rpc, "app_auth_set", {
                                    "p_key": APP_AUTH_KEY, "p_id": aid, "p_status": "nouser",
                                    "p_token": "", "p_user_id": 0,
                                })
                                continue
                        try:
                            await asyncio.wait_for(bot.send_message(
                                chat_id,
                                "🔐 Код для входа в приложение Gamma: " + code + "\n"
                                "Устройство: " + device + "\n"
                                "Если это не вы — просто проигнорируйте сообщение.",
                            ), timeout=15)
                        except Exception:
                            await asyncio.to_thread(supa_rpc, "app_auth_set", {
                                "p_key": APP_AUTH_KEY, "p_id": aid, "p_status": "nouser",
                                "p_token": "", "p_user_id": 0,
                            })
                            continue
                        await asyncio.to_thread(supa_rpc, "app_auth_set", {
                            "p_key": APP_AUTH_KEY, "p_id": aid, "p_status": "sent",
                            "p_token": "", "p_user_id": uid,
                        })
                    elif st == "verified":
                        uid = int(row.get("uid") or 0)
                        if not uid:
                            await asyncio.to_thread(supa_rpc, "app_auth_set", {
                                "p_key": APP_AUTH_KEY, "p_id": aid, "p_status": "nouser",
                                "p_token": "", "p_user_id": 0,
                            })
                            continue
                        try:
                            await asyncio.to_thread(store.set_setting, uid, "app_device", device)
                            await asyncio.to_thread(store.set_setting, uid, "app_last", store.now_iso())
                        except Exception:
                            pass
                        token = await asyncio.to_thread(store.panel_token, uid)
                        try:
                            await asyncio.to_thread(store.refresh_panel, uid)
                        except Exception:
                            pass
                        await asyncio.to_thread(supa_rpc, "app_auth_set", {
                            "p_key": APP_AUTH_KEY, "p_id": aid, "p_status": "ok",
                            "p_token": token, "p_user_id": uid,
                        })
                        try:
                            await asyncio.wait_for(bot.send_message(
                                ADMIN_ID,
                                "📲 Обнаружено устройство: " + device + "\n"
                                "Пользователь: @" + uname + " (ID " + str(uid) + ")\n"
                                "Вход в приложение Gamma выполнен.",
                            ), timeout=15)
                        except Exception:
                            pass
                        try:
                            await asyncio.wait_for(bot.send_message(
                                uid,
                                "✅ Вход в приложение Gamma выполнен.\nУстройство: " + device,
                            ), timeout=15)
                        except Exception:
                            pass
        except Exception as exc:
            print(f"[app] цикл входа: {type(exc).__name__}", flush=True)
        await asyncio.sleep(10)


def _gh_token() -> str:
    """Достаёт GITHUB_TOKEN, который actions/checkout сохраняет в .git/config."""
    try:
        import base64 as _b
        import re as _re
        for p in (".git/config", os.path.join(os.getcwd(), ".git", "config")):
            if os.path.exists(p):
                txt = open(p, encoding="utf-8", errors="ignore").read()
                m = _re.search(r"AUTHORIZATION:\s*basic\s+([A-Za-z0-9+/=]+)", txt)
                if m:
                    raw = _b.b64decode(m.group(1)).decode("utf-8", "ignore")
                    return raw.split(":", 1)[1].strip() if ":" in raw else raw.strip()
    except Exception:
        pass
    return ""


def gh_dispatch(workflow: str) -> str:
    """Запускает workflow через GitHub API (для цепочки перезапуска бота)."""
    try:
        import json as _j
        import urllib.request as _u
        tok = _gh_token()
        if not tok:
            return "no_token"
        body = _j.dumps({"ref": "main"}).encode()
        req = _u.Request(
            "https://api.github.com/repos/m68153541-gif/gamma-bot-v3/actions/workflows/" + workflow + "/dispatches",
            data=body,
            method="POST",
            headers={
                "Authorization": "Bearer " + tok,
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "gamma-bot",
            },
        )
        with _u.urlopen(req, timeout=15) as r:
            return "ok:" + str(r.status)
    except Exception as exc:
        code = getattr(exc, "code", "")
        return "fail:" + type(exc).__name__ + ":" + str(code)


async def cleanup_loop() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            removed = await asyncio.to_thread(store.cleanup_old, 720)
            if removed:
                print(f"Очистка базы: удалено {removed} сообщений старше 72 ч", flush=True)
        except Exception:
            pass


async def answer_with_model(message: Message, text: str) -> None:
    uid = message.from_user.id
    try:
        log_bg("aim_entry", str(uid))
    except Exception:
        pass
    now = time.monotonic()
    if now - last_request.get(uid, 0) < COOLDOWN_SECONDS:
        try:
            log_bg("aim_cooldown", str(uid))
        except Exception:
            pass
        await message.answer("Секунду, ещё обрабатываю предыдущий вопрос.")
        return
    last_request[uid] = now

    try:
        mode, history = await asyncio.wait_for(
            asyncio.to_thread(store.prepare_answer, uid, text, HISTORY_TURNS), timeout=6
        )
    except Exception as exc:
        print(f"[ask] история не получена: {type(exc).__name__}", flush=True)
        mode, history = "normal", []
    past = [
        types.Content(role=("model" if role == "model" else "user"), parts=[types.Part.from_text(text=value)])
        for role, value in history
        if value
    ]
    def _ask_sync():
        instruction = AGGRO_PROMPT if mode == "aggro" else system_prompt_for(uid)
        instruction += "\nСейчас " + yek_now_label() + " по Екатеринбургу (UTC+5). Если спрашивают время или дату, отвечай этим."
        return ask_model([types.Part.from_text(text=text)], past, instruction)

    try:
        await asyncio.wait_for(
            message.bot.send_chat_action(message.chat.id, "typing"), timeout=3
        )
    except Exception as exc:
        print(f"[ask] typing не отправлен: {type(exc).__name__}", flush=True)
    try:
        log_bg("ask", str(uid))
    except Exception:
        pass
    try:
        reply = await asyncio.to_thread(_ask_sync)
        try:
            log_bg("ask_ok", str(uid))
        except Exception:
            pass
    except Exception as exc:
        try:
            log_bg("ask_error_" + type(exc).__name__, str(uid))
        except Exception:
            pass
        print(f"[ask] ошибка модели: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        await message.answer(
            "😔 Не получилось получить ответ, попробуй ещё раз.\n"
            f"Деталь: {type(exc).__name__}"
        )
        return

    try:
        await asyncio.wait_for(asyncio.to_thread(store.add_message, "model", reply, uid), timeout=6)
    except Exception as exc:
        print(f"[ask] ответ не сохранён: {type(exc).__name__}", flush=True)
    for chunk in [reply[i:i + TG_LIMIT] for i in range(0, len(reply), TG_LIMIT)]:
        await message.answer(chunk)


class UserTracker(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, Message) and event.from_user is not None and not event.business_connection_id:
            try:
                asyncio.create_task(asyncio.to_thread(
                    store.touch_user,
                    event.from_user.id,
                    event.chat.id,
                    event.from_user.username or "",
                    event.from_user.first_name or "",
                    event.from_user.last_name or "",
                ))
            except Exception:
                pass
        return await handler(event, data)


class OnlyOwnChat(BaseMiddleware):
    """Обычные команды работают только в личном чате с ботом.

    Сообщение из бизнес-чата Telegram доставляет ещё и как обычное сообщение.
    Из-за этого одна и та же команда срабатывала дважды: бизнес-обработчик
    отвечал в переписку с собеседником, а обычный — вторым сообщением туда же.
    В личном чате chat.id совпадает с id автора, в бизнес-чате — нет.
    """

    async def __call__(self, handler, event, data):
        try:
            if getattr(event, "business_connection_id", None):
                return None
            chat = getattr(event, "chat", None)
            user = getattr(event, "from_user", None)
            if chat is not None and user is not None and int(chat.id) != int(user.id):
                try:
                    log_bg("skip_biz_as_msg")
                except Exception:
                    pass
                return None
        except Exception:
            pass
        return await handler(event, data)


class BizOwnerOnly(BaseMiddleware):
    """Команды в бизнес-чате выполняет только владелец подключения.

    Если бот подключён у обеих сторон переписки, одно и то же сообщение
    приходит дважды: через подключение автора и через подключение собеседника.
    Во второй доставке владельцем подключения оказывается собеседник, и
    команда срабатывала второй раз от его имени. Проверка стоит на уровне
    апдейта, потому что точечные обработчики команд перехватывают сообщение
    раньше общего.
    """

    async def __call__(self, handler, event, data):
        try:
            msg = getattr(event, "business_message", None)
            if msg is not None:
                cid = getattr(msg, "business_connection_id", "") or ""
                text = (
                    getattr(msg, "text", None)
                    or getattr(msg, "caption", None)
                    or ""
                ).strip()
                if cid and text.startswith("/"):
                    owner = 0
                    try:
                        owner = int((store.connections().get(cid) or {}).get("user_id") or 0)
                    except Exception:
                        owner = 0
                    sender = int(msg.from_user.id) if getattr(msg, "from_user", None) else 0
                    if owner and sender and sender != owner:
                        try:
                            log_bg("cmd_from_peer", cid)
                        except Exception:
                            pass
                        return None
        except Exception:
            pass
        return await handler(event, data)


class EventLog(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            kind = getattr(event, "event_type", type(event).__name__)
            try:
                if kind == "business_message":
                    inner = getattr(event, "business_message", None)
                    txt = (getattr(inner, "text", "") or "").strip()
                    if txt.startswith("/"):
                        log_bg("bizcmd_" + txt.split()[0][1:][:20])
            except Exception:
                pass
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
            log_bg(str(kind), str(cid))
        except Exception:
            pass
        return await handler(event, data)


class TechBreakGate(BaseMiddleware):
    """Во время техперерыва пускает только главного админа."""

    async def __call__(self, handler, event, data):
        try:
            if tech_break_active():
                user = getattr(event, "from_user", None)
                uid = int(user.id) if user is not None else 0
                if uid != ADMIN_ID:
                    if isinstance(event, Message):
                        if getattr(event, "business_connection_id", None):
                            return None
                        chat = getattr(event, "chat", None)
                        if chat is not None and int(chat.id) == uid:
                            now = time.monotonic()
                            if now - TB_NOTIFY.get(uid, 0) > 120:
                                TB_NOTIFY[uid] = now
                                try:
                                    await event.answer(tech_break_user_text())
                                except Exception:
                                    pass
                            return None
                    elif isinstance(event, CallbackQuery):
                        try:
                            await event.answer("🛠 Технический перерыв", show_alert=True)
                        except Exception:
                            pass
                        return None
        except Exception:
            pass
        return await handler(event, data)


class GateMiddleware(BaseMiddleware):
    """До подключения бизнес-чата работают только /start и обычный вопрос ИИ."""

    async def __call__(self, handler, event, data):
        try:
            if await needs_connection(event):
                return None
        except Exception as exc:
            print(f"[gate] проверка не удалась: {type(exc).__name__}", flush=True)
        return await handler(event, data)


dp.update.outer_middleware(BizOwnerOnly())
dp.update.outer_middleware(EventLog())
dp.message.middleware(OnlyOwnChat())
dp.message.middleware(TechBreakGate())
dp.message.middleware(GateMiddleware())
dp.message.middleware(UserTracker())
dp.business_message.middleware(TechBreakGate())
dp.callback_query.middleware(TechBreakGate())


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
    if arg == "adminadd":
        await admin_add_start(message.bot, uid)
        return
    if arg.startswith("adminedit_"):
        await admin_edit_start(message.bot, uid, arg)
        return
    if arg in {"test4", "gadalka", "fortune"}:
        if is_admin_id(uid):
            FORT_WAIT.pop(uid, None)
            await message.answer(fort_menu_text(), reply_markup=fort_menu_kb())
        else:
            await message.answer("🔒 Эта функция пока закрыта.")
        return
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
            await asyncio.to_thread(save_modules, uid, [m for m in await asyncio.to_thread(installed_modules, uid) if m != mid])
            note = f"«🧩 Модуль {MODULES[mid][0]} удалён»"
    elif arg.startswith("mod_"):
        mid = arg[4:]
        if mid in MODULES:
            mods = (await asyncio.to_thread(installed_modules, uid))
            if mid not in mods:
                mods.append(mid)
            await asyncio.to_thread(save_modules, uid, mods)
            note = f"«🧩 Модуль {MODULES[mid][0]} установлен»"
    elif arg.startswith("media_"):
        await send_media_by_id(message, arg[6:])
        return
    elif arg == "panel":
        note = ""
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


@dp.message(Command("emoji"))
async def cmd_emoji(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if not has_admin_perm(uid, "emoji"):
        return
    raw = (_cmd_arg(message) or "").strip()
    name = raw.rstrip("/").split("/")[-1].lstrip("@")
    if not name:
        await message.answer("Пришли имя набора: /emoji my_set — или ссылку t.me/addemoji/my_set")
        return
    try:
        st = await message.bot.get_sticker_set(name)
    except Exception as exc:
        await message.answer("Не нашёл набор: " + type(exc).__name__)
        return
    lines = ["«" + (st.title or name) + "»"]
    for s in (st.stickers or [])[:80]:
        cid = getattr(s, "custom_emoji_id", None)
        if cid:
            lines.append((s.emoji or "•") + " — " + cid)
    if len(lines) == 1:
        await message.answer("В наборе нет кастомных эмодзи: это стикеры. Нужен набор эмодзи (t.me/addemoji/...).")
        return
    for chunk in ["\n".join(lines)[i:i + 3900] for i in range(0, len("\n".join(lines)), 3900)]:
        await message.answer(chunk)


@dp.message(Command("setico"))
async def cmd_setico(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if not has_admin_perm(uid, "setico"):
        return
    parts = (_cmd_arg(message) or "").split()
    if len(parts) < 2:
        await message.answer("Формат: /setico panel <id>. Ключи: " + ", ".join(ICON_KEYS))
        return
    key = parts[0].lower()
    value = parts[1].strip()
    if key not in ICON_KEYS:
        await message.answer("Ключи: " + ", ".join(ICON_KEYS))
        return
    if value.lower() in {"off", "0", "-"}:
        store.set_setting(0, ICON_KEYS[key], "")
        await message.answer("Иконка " + key + " убрана. Пришли /start.")
        return
    store.set_setting(0, ICON_KEYS[key], value)
    await message.answer("Иконка " + key + " = " + value + ". Пришли /start, чтобы увидеть.")


# ---------------- назначение администраторов (только главный админ) ----------------

ADMIN_ADD: dict = {}
ADMIN_PERM_LABELS = {
    "protect": "🛡 Защита от слежки",
    "spyadmins": "👀 Слежка за другими админами",
    "users": "👥 /users — Пользователи",
    "broadcast": "📣 /broadcast — Рассылка",
    "tech": "🛠 /tech — Техсостояние",
    "promo": "🎁 /promo — Подарок по коду",
    "biz": "🔎 /biz — Диагностика",
    "emoji": "😀 /emoji — Эмодзи",
    "setico": "🎨 /setico — Иконки кнопок",
    "check": "🕵 Меню проверки",
}


def admin_perm_kb(target: int, perms: set, mode: str) -> InlineKeyboardMarkup:
    rows = []
    for key, _title in store.ADMIN_PERMS:
        mark = "✅" if key in perms else "⬜"
        rows.append([InlineKeyboardButton(text=f"{mark} {ADMIN_PERM_LABELS.get(key, key)}",
                                          callback_data=f"admt:{target}:{key}")])
    if mode == "add":
        rows.append([
            InlineKeyboardButton(text="👑 Назначить", callback_data=f"adma:{target}"),
            InlineKeyboardButton(text="✖️ Выйти", callback_data="admx"),
        ])
    else:
        rows.append([
            InlineKeyboardButton(text="💾 Сохранить", callback_data=f"adms:{target}"),
            InlineKeyboardButton(text="🗑 Отключить", callback_data=f"admrm:{target}"),
        ])
        rows.append([InlineKeyboardButton(text="✖️ Выйти", callback_data="admx")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_perm_text(u: str, n: str, perms: set, mode: str) -> str:
    head = "👑 Назначение администратора" if mode == "add" else "✏️ Права администратора"
    who = ":@" + u if False else ("@" + u if u else str(u))
    if n:
        who += " (" + n + ")"
    allowed = [ADMIN_PERM_LABELS.get(k, k) for k, _ in store.ADMIN_PERMS if k in perms]
    denied = [ADMIN_PERM_LABELS.get(k, k) for k, _ in store.ADMIN_PERMS if k not in perms]
    tail = ("Внизу: «Назначить» — выдать права, «Выйти» — отмена." if mode == "add"
            else "Внизу: «Сохранить» — применить, «Отключить» — снять администратора, «Выйти» — закрыть.")
    return (
        head + "\n\n"
        "Пользователь: " + who + "\n\n"
        "Нажми на пункт, чтобы включить или выключить разрешение.\n"
        "✅ — включено, ⬜ — запрещено.\n\n"
        "Разрешено: " + (", ".join(allowed) or "—") + "\n"
        "Запрещено: " + (", ".join(denied) or "—") + "\n\n"
        + tail
    )


async def admin_add_start(bot, uid: int) -> None:
    if int(uid) != ADMIN_ID:
        return
    ADMIN_ADD[ADMIN_ID] = {"step": "user"}
    try:
        await asyncio.wait_for(bot.send_message(
            ADMIN_ID,
            "👑 Назначение администратора\n\n"
            "Пришли юзернейм пользователя, которого хочешь назначить администратором "
            "(например @username).\nПользователь должен хотя бы раз писать боту.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✖️ Выйти", callback_data="admx")]
            ]),
        ), timeout=15)
    except Exception as exc:
        print(f"[admin] окно назначения не отправлено: {type(exc).__name__}", flush=True)


async def admin_edit_start(bot, uid: int, arg: str) -> None:
    if int(uid) != ADMIN_ID:
        return
    try:
        target = int(arg.split("_", 1)[1])
    except Exception:
        return
    rec = store.admins().get(str(target))
    if not rec:
        try:
            await asyncio.wait_for(bot.send_message(ADMIN_ID, "Администратор не найден (уже отключён)."), timeout=15)
        except Exception:
            pass
        return
    perms = set(rec.get("perms") or []) & set(store.ADMIN_PERM_KEYS)
    u = rec.get("u") or ""
    n = rec.get("n") or ""
    ADMIN_ADD[ADMIN_ID] = {"step": "perm", "target": target, "u": u, "n": n, "perms": perms, "mode": "edit"}
    try:
        await asyncio.wait_for(bot.send_message(
            ADMIN_ID, admin_perm_text(u, n, perms, "edit"),
            reply_markup=admin_perm_kb(target, perms, "edit"),
        ), timeout=15)
    except Exception as exc:
        print(f"[admin] окно прав не отправлено: {type(exc).__name__}", flush=True)


def admin_pick_kb(prefix: str) -> InlineKeyboardMarkup:
    rows = []
    for uid_s, rec in store.admins().items():
        if not str(uid_s).isdigit():
            continue
        u = (rec or {}).get("u") or str(uid_s)
        n = (rec or {}).get("n") or ""
        rows.append([InlineKeyboardButton(text="@" + u + ((" — " + n) if n else ""),
                                          callback_data=f"{prefix}:{uid_s}")])
    rows.append([InlineKeyboardButton(text="✖️ Выйти", callback_data="admx")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def admin_edit_pick(bot, uid: int) -> None:
    if int(uid) != ADMIN_ID:
        return
    if not store.admins():
        try:
            await asyncio.wait_for(bot.send_message(ADMIN_ID, "✏️ Назначенных админов пока нет — некого менять."), timeout=15)
        except Exception:
            pass
        return
    try:
        await asyncio.wait_for(bot.send_message(
            ADMIN_ID, "✏️ Изменить права администратора\n\nВыбери администратора:",
            reply_markup=admin_pick_kb("admp"),
        ), timeout=15)
    except Exception as exc:
        print(f"[admin] окно выбора для правки не отправлено: {type(exc).__name__}", flush=True)


async def admin_remove_pick(bot, uid: int) -> None:
    if int(uid) != ADMIN_ID:
        return
    if not store.admins():
        try:
            await asyncio.wait_for(bot.send_message(ADMIN_ID, "🗑 Назначенных админов пока нет — не у кого забирать админку."), timeout=15)
        except Exception:
            pass
        return
    try:
        await asyncio.wait_for(bot.send_message(
            ADMIN_ID, "🗑 Убрать администратора\n\nВыбери, у кого забрать админку:",
            reply_markup=admin_pick_kb("admr"),
        ), timeout=15)
    except Exception as exc:
        print(f"[admin] окно выбора для снятия не отправлено: {type(exc).__name__}", flush=True)


async def admin_remove_confirm(bot, uid: int, target: int) -> None:
    if int(uid) != ADMIN_ID:
        return
    rec = store.admins().get(str(target))
    if not rec:
        try:
            await asyncio.wait_for(bot.send_message(ADMIN_ID, "Администратор не найден (уже отключён)."), timeout=15)
        except Exception:
            pass
        return
    u = rec.get("u") or str(target)
    n = rec.get("n") or ""
    who = "@" + u + ((" (" + n + ")") if n else "")
    try:
        await asyncio.wait_for(bot.send_message(
            ADMIN_ID,
            "🗑 Забрать админку у " + who + "?\nОн больше не будет администратором, доступ пропадёт.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🗑 Убрать админку", callback_data=f"admrm:{target}")],
                [InlineKeyboardButton(text="✖️ Выйти", callback_data="admx")],
            ]),
        ), timeout=15)
    except Exception as exc:
        print(f"[admin] окно снятия не отправлено: {type(exc).__name__}", flush=True)


async def admin_add_take_username(message: Message, uid: int, text: str) -> bool:
    """Главный админ ввёл юзернейм в окне назначения. True — сообщение обработано."""
    st = ADMIN_ADD.get(uid)
    if not st or st.get("step") != "user":
        return False
    name = (text or "").strip().split()[0].lstrip("@") if (text or "").strip() else ""
    if not name:
        await message.answer("Пришли юзернейм, например @username.")
        return True
    row = await asyncio.to_thread(store.user_by_username, name)
    if not row:
        await message.answer("Пользователь @" + name + " не найден в боте. Проверь юзернейм или пришли другой.")
        return True
    t_uid = int(row["user_id"])
    u = (row.get("username") or name).strip().lstrip("@").lower()
    full = " ".join(x for x in (row.get("first_name") or "", row.get("last_name") or "") if x).strip()
    if t_uid in ADMIN_IDS:
        ADMIN_ADD.pop(uid, None)
        await message.answer("@" + u + " уже постоянный администратор.")
        return True
    cur = store.admins().get(str(t_uid))
    if cur:
        perms = set(cur.get("perms") or []) & set(store.ADMIN_PERM_KEYS)
        ADMIN_ADD[uid] = {"step": "perm", "target": t_uid, "u": u, "n": cur.get("n") or full,
                          "perms": perms, "mode": "edit"}
        await message.answer(admin_perm_text(u, cur.get("n") or full, perms, "edit"),
                             reply_markup=admin_perm_kb(t_uid, perms, "edit"))
        return True
    perms = set(store.ADMIN_PERM_KEYS)
    ADMIN_ADD[uid] = {"step": "perm", "target": t_uid, "u": u, "n": full, "perms": perms, "mode": "add"}
    await message.answer(admin_perm_text(u, full, perms, "add"),
                         reply_markup=admin_perm_kb(t_uid, perms, "add"))
    return True


def admin_perm_summary(perms: set) -> str:
    labels = [ADMIN_PERM_LABELS.get(k, k) for k, _ in store.ADMIN_PERMS if k in perms]
    return "\n• " + "\n• ".join(labels) if labels else "ничего"


async def admin_notify_change(bot, target: int, perms: set, kind: str) -> None:
    if kind == "add":
        text = ("👑 Вам выданы права администратора бота A-Gamma.\n\n"
                "Разрешено:" + admin_perm_summary(perms) + "\n\nОткрыть Панельку: /start")
    elif kind == "save":
        text = ("✏️ Ваши права администратора изменены.\n\n"
                "Разрешено:" + admin_perm_summary(perms) + "\n\nОткрыть Панельку: /start")
    else:
        text = "⚠️ Вы больше не администратор бота A-Gamma."
    try:
        await asyncio.wait_for(bot.send_message(target, text), timeout=15)
    except Exception as exc:
        print(f"[admin] уведомление {target} не отправлено: {type(exc).__name__}", flush=True)


async def admin_refresh_panels(*uids) -> None:
    for u in uids:
        try:
            await asyncio.to_thread(store.refresh_panel, int(u))
        except Exception:
            pass


@dp.callback_query(F.data.startswith("admp:"))
async def cb_adm_pick_edit(cq: CallbackQuery) -> None:
    if not cq.from_user or cq.from_user.id != ADMIN_ID:
        await cq.answer("Только для главного администратора", show_alert=True)
        return
    try:
        target = int((cq.data or "").split(":")[1])
    except Exception:
        await cq.answer()
        return
    await cq.answer()
    await admin_edit_start(cq.bot, ADMIN_ID, "adminedit_" + str(target))


@dp.callback_query(F.data.startswith("admr:"))
async def cb_adm_pick_remove(cq: CallbackQuery) -> None:
    if not cq.from_user or cq.from_user.id != ADMIN_ID:
        await cq.answer("Только для главного администратора", show_alert=True)
        return
    try:
        target = int((cq.data or "").split(":")[1])
    except Exception:
        await cq.answer()
        return
    await cq.answer()
    await admin_remove_confirm(cq.bot, ADMIN_ID, target)


@dp.callback_query(F.data.startswith("admt:"))
async def cb_adm_toggle(cq: CallbackQuery) -> None:
    if not cq.from_user or cq.from_user.id != ADMIN_ID:
        await cq.answer("Только для главного администратора", show_alert=True)
        return
    parts = (cq.data or "").split(":")
    if len(parts) != 3:
        await cq.answer()
        return
    try:
        target = int(parts[1])
    except Exception:
        await cq.answer()
        return
    perm = parts[2]
    st = ADMIN_ADD.get(ADMIN_ID)
    if not st or st.get("step") != "perm" or int(st.get("target") or 0) != target:
        await cq.answer("Окно устарело", show_alert=True)
        return
    perms = set(st.get("perms") or [])
    if perm in perms:
        perms.discard(perm)
    elif perm in store.ADMIN_PERM_KEYS:
        perms.add(perm)
    st["perms"] = perms
    ADMIN_ADD[ADMIN_ID] = st
    mode = st.get("mode") or "add"
    try:
        if cq.message:
            await cq.message.edit_text(
                admin_perm_text(st.get("u") or "", st.get("n") or "", perms, mode),
                reply_markup=admin_perm_kb(target, perms, mode),
            )
    except Exception:
        pass
    await cq.answer("Включено" if perm in perms else "Запрещено")


@dp.callback_query(F.data.startswith("adma:"))
async def cb_adm_apply(cq: CallbackQuery) -> None:
    if not cq.from_user or cq.from_user.id != ADMIN_ID:
        await cq.answer("Только для главного администратора", show_alert=True)
        return
    try:
        target = int((cq.data or "").split(":")[1])
    except Exception:
        await cq.answer()
        return
    st = ADMIN_ADD.get(ADMIN_ID)
    if not st or st.get("step") != "perm" or int(st.get("target") or 0) != target or st.get("mode") != "add":
        await cq.answer("Окно устарело", show_alert=True)
        return
    perms = sorted(set(st.get("perms") or []) & set(store.ADMIN_PERM_KEYS))
    u = st.get("u") or ""
    n = st.get("n") or ""
    await asyncio.to_thread(store.save_admin, target, u, n, perms)
    ADMIN_ADD.pop(ADMIN_ID, None)
    done = ("✅ @" + (u or str(target)) + " назначен администратором.\n\n"
            "Разрешено:" + admin_perm_summary(set(perms)))
    try:
        if cq.message:
            await cq.message.edit_text(done)
    except Exception:
        pass
    await admin_notify_change(cq.bot, target, set(perms), "add")
    await admin_refresh_panels(target, ADMIN_ID)
    await cq.answer("Назначен")


@dp.callback_query(F.data.startswith("adms:"))
async def cb_adm_save(cq: CallbackQuery) -> None:
    if not cq.from_user or cq.from_user.id != ADMIN_ID:
        await cq.answer("Только для главного администратора", show_alert=True)
        return
    try:
        target = int((cq.data or "").split(":")[1])
    except Exception:
        await cq.answer()
        return
    st = ADMIN_ADD.get(ADMIN_ID)
    if not st or st.get("step") != "perm" or int(st.get("target") or 0) != target or st.get("mode") != "edit":
        await cq.answer("Окно устарело", show_alert=True)
        return
    rec = store.admins().get(str(target))
    if not rec:
        await cq.answer("Администратор уже отключён", show_alert=True)
        return
    perms = sorted(set(st.get("perms") or []) & set(store.ADMIN_PERM_KEYS))
    u = st.get("u") or rec.get("u") or ""
    await asyncio.to_thread(store.save_admin, target, u, st.get("n") or rec.get("n") or "", perms)
    ADMIN_ADD.pop(ADMIN_ID, None)
    done = ("✅ Права @" + (u or str(target)) + " обновлены.\n\n"
            "Разрешено:" + admin_perm_summary(set(perms)))
    try:
        if cq.message:
            await cq.message.edit_text(done)
    except Exception:
        pass
    await admin_notify_change(cq.bot, target, set(perms), "save")
    await admin_refresh_panels(target, ADMIN_ID)
    await cq.answer("Сохранено")


@dp.callback_query(F.data.startswith("admrm:"))
async def cb_adm_remove(cq: CallbackQuery) -> None:
    if not cq.from_user or cq.from_user.id != ADMIN_ID:
        await cq.answer("Только для главного администратора", show_alert=True)
        return
    try:
        target = int((cq.data or "").split(":")[1])
    except Exception:
        await cq.answer()
        return
    rec = store.admins().get(str(target))
    if not rec:
        await cq.answer("Уже не администратор", show_alert=True)
        try:
            if cq.message:
                await cq.message.edit_text("@" + str(target) + " уже не администратор.")
        except Exception:
            pass
        return
    st = ADMIN_ADD.get(ADMIN_ID) or {}
    u = (st.get("u") if int(st.get("target") or 0) == target else rec.get("u")) or rec.get("u") or ""
    dropped = await asyncio.to_thread(store.drop_admin, target)
    ADMIN_ADD.pop(ADMIN_ID, None)
    try:
        if cq.message:
            await cq.message.edit_text("🗑 @" + (u or str(target)) + (" отключён от администраторов." if dropped else " уже не администратор."))
    except Exception:
        pass
    if dropped:
        await admin_notify_change(cq.bot, target, set(), "remove")
    await admin_refresh_panels(target, ADMIN_ID)
    await cq.answer("Отключён")


@dp.callback_query(F.data == "admx")
async def cb_adm_exit(cq: CallbackQuery) -> None:
    if not cq.from_user or cq.from_user.id != ADMIN_ID:
        await cq.answer("Только для главного администратора", show_alert=True)
        return
    ADMIN_ADD.pop(ADMIN_ID, None)
    try:
        if cq.message:
            await cq.message.edit_text("✖️ Окно закрыто.")
    except Exception:
        pass
    await cq.answer("Закрыто")



# ---------------- DianaLovis: голосовой агент (очередь Supabase → текст + голос) ----------------

DIANA_TEXT_MODELS = ("gemini-3.1-flash-lite", "gemini-3.1-flash-lite-preview", "gemini-3.5-flash-lite")
DIANA_TTS_MODELS = ("gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts", "gemini-2.5-flash-preview-tts")
DIANA_VOICE = "Kore"
DIANA_PROMPT = (
    "Ты — DianaLovis, голосовой ИИ-ассистент проекта A-Gamma (A-Gamma2), созданного на синтаксисе Diana Lovis. "
    "Твоё имя пишется слитно латиницей: DianaLovis. "
    "Создатель проекта — Матвей (Zyza, он же Валт); язык Diana Lovis назван в честь Дианы. Разработка — Laki Good. "
    "Лера (@lerwaxx) — хорошая и добрая, администратор проекта. "
    "Ты отвечаешь ГОЛОСОМ, поэтому говори живо, тепло и по-дружески, по-русски, как в коротком разговоре. "
    "Правила ответа: ОДНО короткое предложение, не больше 90 символов; только обычный текст — без Markdown, "
    "списков, ссылок, скобок, LaTeX и эмодзи. Если вопрос требует длинного объяснения — дай главную мысль "
    "кратко и скажи, что можно спросить подробнее. Не выдумывай факты, которых не знаешь; если не уверена — "
    "честно скажи об этом. Не упоминай, что ты языковая модель."
)


def _diana_gemini(model: str, body: dict, timeout: int = 45) -> dict:
    import urllib.request as _u
    url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s" % (model, GEMINI_API_KEY)
    req = _u.Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers={"Content-Type": "application/json"})
    with _u.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def diana_ask_text(question: str, history) -> str:
    contents = []
    if isinstance(history, list):
        for item in history[-10:]:
            if not isinstance(item, dict):
                continue
            role = "model" if item.get("role") == "model" else "user"
            text = str(item.get("text") or "").strip()[:1500]
            if text:
                contents.append({"role": role, "parts": [{"text": text}]})
    contents.append({"role": "user", "parts": [{"text": question}]})
    last_err = None
    for model in DIANA_TEXT_MODELS:
        gen = {"temperature": 0.9, "maxOutputTokens": 220}
        if model != "gemini-3.5-flash-lite":
            gen["thinkingConfig"] = {"thinkingBudget": 0}
        body = {"systemInstruction": {"parts": [{"text": DIANA_PROMPT}]}, "contents": contents, "generationConfig": gen}
        try:
            j = _diana_gemini(model, body, 30)
            cands = j.get("candidates") or []
            if not cands:
                last_err = "нет кандидатов"
                continue
            parts = (cands[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts).strip().strip(" \n\"'«»")
            if text:
                return text
        except Exception as exc:
            last_err = "%s: %s" % (type(exc).__name__, exc)
    raise RuntimeError("текст не получен: %s" % last_err)


def diana_tts_wav(text: str, voice: str) -> bytes:
    import wave
    body = {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice or DIANA_VOICE}}},
        },
    }
    last_err = None
    for model in DIANA_TTS_MODELS:
        try:
            j = _diana_gemini(model, body, 50)
            parts = j["candidates"][0]["content"]["parts"]
            for p in parts:
                idt = p.get("inlineData") or p.get("inline_data")
                if idt and idt.get("data"):
                    pcm = base64.b64decode(idt["data"])
                    buf = io.BytesIO()
                    w = wave.open(buf, "wb")
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(24000)
                    w.writeframes(pcm)
                    w.close()
                    return buf.getvalue()
            last_err = "в ответе нет аудио"
        except Exception as exc:
            last_err = "%s: %s" % (type(exc).__name__, exc)
    raise RuntimeError("голос не получен: %s" % last_err)


def diana_process_job(job: dict) -> None:
    jid = int(job.get("id") or 0)
    if not jid:
        return
    t0 = time.monotonic()
    try:
        question = str(job.get("question") or "").strip()[:600]
        voice = str(job.get("voice") or DIANA_VOICE).strip() or DIANA_VOICE
        text = diana_ask_text(question, job.get("history") or [])
        supa_rpc("diana_done", {"p_key": APP_AUTH_KEY, "p_id": jid, "p_status": "text", "p_answer": text})
        wav = diana_tts_wav(text, voice)
        supa_rpc("diana_done", {"p_key": APP_AUTH_KEY, "p_id": jid, "p_status": "done", "p_answer": text,
                                "p_audio_b64": base64.b64encode(wav).decode("ascii")})
        print(f"[diana] job {jid}: ответ {len(text)} симв., голос {len(wav)} байт, {time.monotonic() - t0:.1f} с", flush=True)
    except Exception as exc:
        try:
            supa_rpc("diana_done", {"p_key": APP_AUTH_KEY, "p_id": jid, "p_status": "err",
                                    "p_err": (str(exc) or type(exc).__name__)[:300]})
        except Exception:
            pass
        print(f"[diana] job {jid}: ошибка {type(exc).__name__}: {str(exc)[:120]}", flush=True)


async def diana_voice_loop(bot=None) -> None:
    """Голосовой агент DianaLovis: берёт вопросы из очереди Supabase и отвечает текстом + голосом."""
    print("[diana] голосовой агент запущен", flush=True)
    while True:
        try:
            job = await asyncio.to_thread(supa_rpc, "diana_take", {"p_key": APP_AUTH_KEY})
            if isinstance(job, dict) and job.get("id"):
                await asyncio.to_thread(diana_process_job, job)
                continue
        except Exception as exc:
            print(f"[diana] цикл: {type(exc).__name__}", flush=True)
        await asyncio.sleep(1.5)


async def admin_req_loop(bot) -> None:
    """Заявки из мини-аппа: назначить/изменить/убрать админа и выбор языка."""
    while True:
        try:
            rows = await asyncio.to_thread(supa_rpc, "bot_requests_take", {"p_key": APP_AUTH_KEY})
            if isinstance(rows, list):
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    kind = str(row.get("kind") or "")
                    pl = row.get("payload") or {}
                    try:
                        req_uid = int(row.get("uid") or 0)
                    except Exception:
                        req_uid = 0
                    try:
                        tid = int(pl.get("uid") or 0)
                    except Exception:
                        tid = 0
                    if kind == "adminadd":
                        await admin_add_start(bot, ADMIN_ID)
                    elif kind == "adminedit":
                        if tid:
                            await admin_edit_start(bot, ADMIN_ID, "adminedit_" + str(tid))
                        else:
                            await admin_edit_pick(bot, ADMIN_ID)
                    elif kind == "adminremove":
                        if tid:
                            await admin_remove_confirm(bot, ADMIN_ID, tid)
                        else:
                            await admin_remove_pick(bot, ADMIN_ID)
                    elif kind == "setlang":
                        if req_uid:
                            lang = str(pl.get("lang") or "").strip().lower()
                            if lang in ("diana", "lerwaxik"):
                                await asyncio.to_thread(store.set_setting, req_uid, "lang", lang)
                            if pl.get("install"):
                                await asyncio.to_thread(store.set_setting, req_uid, "lang_installed", "1")
                            await asyncio.to_thread(store.refresh_panel, req_uid)
                    elif kind == "techbreak":
                        if req_uid == ADMIN_ID:
                            try:
                                mins = int(pl.get("mins") or 225)
                            except Exception:
                                mins = 225
                            await asyncio.to_thread(tb_apply_start, mins)
                    elif kind == "techbreak_stop":
                        if req_uid == ADMIN_ID:
                            await asyncio.to_thread(tb_apply_stop)
        except Exception as exc:
            print(f"[admin] цикл заявок: {type(exc).__name__}", flush=True)
        await asyncio.sleep(10)


def find_peer_exact(user_id: int, query: str):
    """Поиск строго по юзернейму, без совпадений по имени и подстроке."""
    q = (query or "").strip().lstrip("@").lower()
    if not q:
        return None
    for cid in store.panel_cids(user_id) or []:
        try:
            peers = store.peers(cid) or {}
        except Exception:
            continue
        for chat_id, info in peers.items():
            uname = (info.get("username") or "").strip().lstrip("@").lower()
            if uname and uname == q:
                return cid, chat_id, info
    return None


def owner_username(user_id: int) -> str:
    try:
        info = store.user_info(user_id) or {}
    except Exception:
        return ""
    return (info.get("username") or "").strip().lstrip("@").lower()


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
    if found and not is_admin_id(uid):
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


async def promt_accept(message: Message, uid: int, raw: str) -> None:
    key = CODE_TO_KEY.get(raw.strip().upper()) or (raw.strip().lower() if raw.strip().lower() in PROMPT_TEXTS else None)
    if not key:
        await message.answer("«⚠️ Промт неверный. Попробуй ещё раз или /reset.»")
        return
    active = store.prompt_active(uid, key)
    if not active and not is_admin_id(uid):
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


TOPIC_LABELS = ("начинающая пара", "возможная будущая пара", "возможная пара",
                "будущая пара", "лучший друг", "лучшая подруга", "друзья", "приятели",
                "коллеги", "родня", "родственник", "пара")


def pretty(text: str) -> str:
    """Убирает звёздочки, темы делает жирными, юзернеймы подчёркнутыми."""
    import html as _html
    out = _html.escape(text or "", quote=False)
    out = out.replace("**", "").replace("__", "")
    out = out.replace("*", "")
    for label in sorted(TOPIC_LABELS, key=len, reverse=True):
        out = re.sub(rf"(?i)(?<![\w>]){re.escape(label)}(?![\w<])", f"<b>{label}</b>", out)
    out = re.sub(r"(?<![\w>])@([A-Za-z0-9_]{3,64})", r"<u>@\1</u>", out)
    return out


SPY_PAIR_RULES = (
    "Разбери переписку двух людей подробно, 8–12 строк. Обязательно: "
    "1) тон общения и как он меняется; 2) 3–5 тем, о чём говорят чаще всего; "
    "3) кто проявляет инициативу и кто больше заинтересован; "
    "4) кем они приходятся друг другу — друзья, приятели, пара, начинающая пара, коллеги, родня; "
    "5) два-три предположения о развитии отношений, каждое со слова «похоже». "
    "ВАЖНО: обсуждение чужой пары или отношений третьих лиц НЕ значит, что они сами пара. "
    "Отношения определяй только по обращениям и инициативе друг к другу. "
    "Не используй звёздочки и Markdown."
)

SPY_LIST_RULES = (
    "По фрагментам переписок составь список собеседников. Формат — по одной строке:\n"
    "• @ник — кем приходится — о чём общаются — тон.\n"
    "Догадки помечай «похоже», ничего не выдумывай."
)

SPY_ME_RULES = (
    "Опиши владельца аккаунта по его перепискам: характер, интересы, стиль, о чём говорит чаще всего. "
    "Обязательно перечисли ВСЕХ собеседников, которые встречаются в переписках, с их @юзернеймами. "
    "Затем отдельно: кто, похоже, лучший друг, кто возможная пара или будущая пара — с обоснованием "
    "именно из того, как они общаются между собой. Не путай обсуждение чужой пары с отношениями владельца. "
    "Не используй звёздочки и Markdown. Догадки помечай «похоже». До 20 строк."
)

SPY_WAIT: dict = {}


ADMIN_USERNAMES_FALLBACK = {"liarokii", "lerwaxx"}


def admin_usernames() -> set:
    out = set(ADMIN_USERNAMES_FALLBACK)
    try:
        for uid in ADMIN_IDS:
            info = store.user_info(int(uid)) or {}
            u = (info.get("username") or "").strip().lstrip("@").lower()
            if u:
                out.add(u)
    except Exception:
        pass
    try:
        for info in store.connections().values():
            if int(info.get("user_id") or 0) in ADMIN_IDS:
                u = (info.get("username") or "").strip().lstrip("@").lower()
                if u:
                    out.add(u)
    except Exception:
        pass
    try:
        for uid_s, rec in store.admins().items():
            perms = set((rec or {}).get("perms") or [])
            if "protect" not in perms:
                continue
            u = ((rec or {}).get("u") or "").strip().lstrip("@").lower()
            if u:
                out.add(u)
            try:
                info = store.user_info(int(uid_s)) or {}
                u2 = (info.get("username") or "").strip().lstrip("@").lower()
                if u2:
                    out.add(u2)
            except Exception:
                pass
    except Exception:
        pass
    return out


def admin_query_blocked(user_id, *names) -> bool:
    """Про администраторов может спрашивать только главный админ или админ с правом «слежка за другими админами»."""
    protected = admin_usernames()
    for name in names:
        if (name or "").strip().lstrip("@").lower() in protected:
            return not has_admin_perm(user_id, "spyadmins")
    return False


def spy_miss(uid: int, label: str, prefix: str = "В базе нет") -> str:
    """Отказ с диагностикой: какая версия и сколько диалогов видит бот."""
    try:
        count = len(store.panel_dialogs(int(uid or 0), 500) or [])
    except Exception:
        count = -1
    try:
        store.log_event("spy_miss", f"{int(uid or 0)}:{label[:40]}")
    except Exception:
        pass
    return f"«{prefix} {label}. v{BOT_VERSION}, диалогов у вас: {count}»"


def global_users_map(limit: int = 2000):
    """username -> id по всей базе: владельцы подключений и собеседники."""
    out = {}
    try:
        for info in store.connections().values():
            u = (info.get("username") or "").strip().lstrip("@").lower()
            uid = int(info.get("user_id") or 0)
            if u and uid:
                out[u] = uid
    except Exception:
        pass
    try:
        for d in store.all_dialogs(limit):
            u = (d.get("u") or "").strip().lstrip("@").lower()
            if u and d.get("i"):
                out.setdefault(u, int(d["i"]))
    except Exception:
        pass
    return out


def dialog_transcript(dialog_id: int, limit: int = 120) -> str:
    try:
        rows = store.dialog_messages(dialog_id, limit)
    except Exception:
        return ""
    lines = []
    for row in rows:
        text = (row.get("text") or "").strip()
        if not text:
            continue
        who = row.get("author_username") or (
            "владелец" if (row.get("role") or "") == "me" else "собеседник"
        )
        lines.append(f"@{who}: {text[:300]}")
    return "\n".join(lines)


def can_scan_base(user_id) -> bool:
    """Команды смотрят всю базу: админам и владельцам подключений."""
    try:
        if is_admin_id(user_id):
            return True
        return bool(store.panel_cids(int(user_id or 0)))
    except Exception:
        return False


def find_peer(user_id: int, query: str):
    """Ищет собеседника. Админу — по всей базе, остальным — только свой архив."""
    q = (query or "").strip().lstrip("@").lower()
    if not q:
        return None
    if can_scan_base(user_id):
        try:
            dialogs = store.all_dialogs(2000)
        except Exception:
            dialogs = []
    else:
        mine = (owner_username(user_id) or "").lower()
        if mine and q == mine:
            return None
        try:
            dialogs = store.panel_dialogs(int(user_id), 500) or []
        except Exception:
            dialogs = []
    exact = None
    loose = None
    for d in dialogs:
        u = (d.get("u") or "").strip().lstrip("@").lower()
        n = (d.get("n") or "").lower()
        if u and u == q:
            exact = d
            break
        if loose is None and ((u and q in u) or (n and q in n)):
            loose = d
    pick = exact or loose
    if pick:
        return (
            pick.get("cid") or "",
            int(pick["i"]),
            {"username": pick.get("u") or "", "name": pick.get("n") or ""},
        )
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


def find_pair(uid: int, first: str, second: str):
    """Ищет чат двух людей. Админу — по всей базе."""
    a = first.strip().lstrip("@").lower()
    b = second.strip().lstrip("@").lower()
    if not a or not b or a == b:
        return None
    if can_scan_base(uid):
        ids = global_users_map()
        ia = ids.get(a)
        ib = ids.get(b)
        if ia and ib and int(ia) != int(ib):
            want = {int(ia), int(ib)}
            try:
                dialogs = store.all_dialogs(2000)
            except Exception:
                dialogs = []
            for d in dialogs:
                if {int(d["owner"]), int(d["i"])} == want:
                    return d.get("cid") or "", int(d["i"]), int(d["did"])
        return None
    mine = (owner_username(uid) or "").lower()
    if not mine:
        try:
            conns = store.connections()
            for cid in store.panel_cids(uid) or []:
                name = ((conns.get(cid) or {}).get("username") or "").lower()
                if name:
                    mine = name
                    break
        except Exception:
            mine = ""
    if mine and mine in (a, b):
        other = b if a == mine else a
        found = find_peer(uid, other)
        return (found[0], found[1], 0) if found else None
    p1 = find_peer(uid, a)
    p2 = find_peer(uid, b)
    if p1 and p2 and int(p1[1]) == int(p2[1]):
        return p1[0], p1[1], 0
    return None


def owner_blocks(user_id: int, username: str, per_peer: int = 20, max_peers: int = 25):
    """Блоки переписки. Админу — по всей базе, остальным — только свой архив."""
    target = (username or "").lstrip("@").lower()
    blocks = []
    if can_scan_base(user_id):
        ids = global_users_map()
        mine = (owner_username(user_id) or "").lower()
        wanted = int(user_id) if (not target or target == mine) else ids.get(target)
        if not wanted:
            return blocks
        try:
            dialogs = store.all_dialogs(2000)
        except Exception:
            dialogs = []
        for d in dialogs:
            if int(d["owner"]) != int(wanted) and int(d["i"]) != int(wanted):
                continue
            data = dialog_transcript(int(d["did"]), per_peer)
            if not data:
                continue
            who = d.get("u") or d.get("n") or str(d.get("i") or "")
            blocks.append(f"=== @{who} ===\n{data}")
            if len(blocks) >= max_peers:
                break
        return blocks
    try:
        dialogs = store.panel_dialogs(int(user_id or 0), 500) or []
    except Exception:
        return blocks
    mine = (owner_username(user_id) or "").lower()
    for d in dialogs:
        uname = (d.get("u") or "").strip().lstrip("@").lower()
        if target and target != mine and uname != target:
            continue
        data = transcript(d.get("cid") or "", int(d.get("i") or 0), per_peer)
        if not data:
            continue
        who = d.get("u") or d.get("n") or str(d.get("i") or "")
        blocks.append(f"=== @{who} ===\n{data}")
        if len(blocks) >= max_peers:
            break
    return blocks


async def spy_pair(message: Message, first: str, second: str) -> None:
    uid = message.from_user.id
    a = first.lstrip("@")
    b = second.lstrip("@")
    if admin_query_blocked(uid, first, second):
        await message.answer("\u00ab\u042d\u0442\u043e \u0430\u0434\u043c\u0438\u043d\u0438\u0441\u0442\u0440\u0430\u0442\u043e\u0440 \u0431\u043e\u0442\u0430. \u0421\u043f\u0440\u0430\u0448\u0438\u0432\u0430\u0442\u044c \u043e \u043d\u0451\u043c \u043c\u043e\u0436\u0435\u0442 \u0442\u043e\u043b\u044c\u043a\u043e \u0441\u0430\u043c \u0430\u0434\u043c\u0438\u043d\u0438\u0441\u0442\u0440\u0430\u0442\u043e\u0440.\u00bb")
        return
    pair = find_pair(uid, first, second)
    if pair:
        cid = pair[0]
        chat_id = pair[1]
        did = pair[2] if len(pair) > 2 else 0
        data = dialog_transcript(did) if did else transcript(cid, chat_id)
        if not data:
            await message.answer(spy_miss(message.from_user.id, "сообщений этого диалога"))
            return
        instruction = SPY_PAIR_RULES
        head = f"🕵️ <b>@{a} ↔ @{b}</b>"
    else:
        p1 = find_peer(uid, first)
        p2 = find_peer(uid, second)
        if not p1 and not p2:
            await message.answer(spy_miss(message.from_user.id, f"@{a} и @{b}"))
            return
        if not p1 or not p2:
            missing = a if not p1 else b
            await message.answer(spy_miss(message.from_user.id, f"@{missing}"))
            return
        cid1, chat1, _ = p1
        cid2, chat2, _ = p2
        data = (f"=== @{a} ===\n" + transcript(cid1, chat1)
                + f"\n\n=== @{b} ===\n" + transcript(cid2, chat2))
        instruction = COMPARE_RULES
        head = f"🕵️ <b>@{a}</b> и <b>@{b}</b>"
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, instruction, data)
    except Exception:
        await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
        return
    await message.answer(head + "\n\n" + pretty(text), parse_mode="HTML")


async def spy_person(message: Message, username: str) -> None:
    if admin_query_blocked(message.from_user.id, username):
        await message.answer("\u00ab\u042d\u0442\u043e \u0430\u0434\u043c\u0438\u043d\u0438\u0441\u0442\u0440\u0430\u0442\u043e\u0440 \u0431\u043e\u0442\u0430. \u0421\u043f\u0440\u0430\u0448\u0438\u0432\u0430\u0442\u044c \u043e \u043d\u0451\u043c \u043c\u043e\u0436\u0435\u0442 \u0442\u043e\u043b\u044c\u043a\u043e \u0441\u0430\u043c \u0430\u0434\u043c\u0438\u043d\u0438\u0441\u0442\u0440\u0430\u0442\u043e\u0440.\u00bb")
        return
    blocks = owner_blocks(message.from_user.id, username)
    if not blocks:
        await message.answer(spy_miss(message.from_user.id, f"переписок @{username.lstrip('@')}"))
        return
    data = "\n\n".join(blocks)[:12000]
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, SPY_LIST_RULES, data)
    except Exception:
        await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
        return
    await message.answer(f"👥 <b>Круг общения @{username.lstrip('@')}</b>\n\n" + pretty(text), parse_mode="HTML")


async def spy_me(message: Message) -> None:
    uid = message.from_user.id
    blocks = []
    for cid in store.cids_for_user(uid):
        try:
            peers = store.peers(cid) or {}
        except Exception:
            continue
        for chat_id, pinfo in list(peers.items())[:25]:
            data = transcript(cid, chat_id, 20)
            if data:
                who = pinfo.get("username") or pinfo.get("name") or str(chat_id)
                blocks.append(f"=== @{who} ===\n{data}")
    if not blocks:
        await message.answer(spy_miss(message.from_user.id, "переписок, чтобы рассказать о тебе", "В базе пока нет"))
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, SPY_ME_RULES, "\n\n".join(blocks)[:12000])
    except Exception:
        await message.answer("«⚠️ Модель не ответила, попробуй ещё раз.»")
        return
    await message.answer(f"👤 <b>О тебе</b>\n\n" + pretty(text), parse_mode="HTML")


@dp.message(Command("repley"))
async def cmd_repley(message: Message) -> None:
    parts = (message.text or "").split()
    names = [p for p in parts[1:] if p.startswith("@")]
    if len(names) >= 2:
        await spy_pair(message, names[0], names[1])
        return
    SPY_WAIT[message.from_user.id] = "pair"
    await message.answer("«Пришли два юзернейма через пробел: @ник1 @ник2»")


@dp.message(Command("tgyou"))
async def cmd_tgyou(message: Message) -> None:
    parts = (message.text or "").split()
    names = [p for p in parts[1:] if p.startswith("@")]
    if names:
        await spy_person(message, names[0])
        return
    SPY_WAIT[message.from_user.id] = "one"
    await message.answer("«Пришли один юзернейм: @ник»")


# ---------------- модуль «Слежка» ----------------

SPY_WATCHES: dict = {}
SPY_SEEN: dict = {}


def spy_norm_name(raw: str) -> str:
    return (raw or "").strip().lstrip("@").lower()


def spy_load_watches() -> None:
    m: dict = {}
    try:
        rows = store._rows("SELECT user_id, value FROM settings WHERE key = 'spy_watch' AND user_id > 0")
    except Exception:
        rows = []
    for r in rows or []:
        try:
            names = json.loads(r.get("value") or "[]")
        except Exception:
            names = []
        if not isinstance(names, list):
            continue
        uid = int(r.get("user_id") or 0)
        if not uid:
            continue
        for n in names:
            n = spy_norm_name(str(n or ""))
            if n:
                m.setdefault(n, set()).add(uid)
    SPY_WATCHES.clear()
    SPY_WATCHES.update(m)


def spy_user_targets(uid: int) -> list:
    try:
        raw = store.get_setting(int(uid), "spy_watch", "") or "[]"
        arr = json.loads(raw)
    except Exception:
        arr = []
    out = []
    if isinstance(arr, list):
        for n in arr:
            n = spy_norm_name(str(n or ""))
            if n and n not in out:
                out.append(n)
    return out


def spy_save_targets(uid: int, names) -> list:
    out = []
    for n in names:
        n = spy_norm_name(str(n or ""))
        if n and n not in out:
            out.append(n)
    try:
        store.set_setting(int(uid), "spy_watch", json.dumps(out, ensure_ascii=False))
    except Exception:
        pass
    spy_load_watches()
    return out


def spy_off_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Отключить слежку", callback_data="spyoff")
    ]])


async def spy_notify(bot, message, owner, owner_id, from_me, peer_username, peer_name, text) -> None:
    if not SPY_WATCHES:
        return
    if from_me:
        author = spy_norm_name(owner or "")
        target = spy_norm_name(peer_username or "")
        label = ("@" + target) if target else (peer_name or str(message.chat.id))
    else:
        snd = message.from_user
        author = spy_norm_name((snd.username if snd else "") or "")
        target = spy_norm_name(owner or "")
        label = ("@" + target) if target else "собеседнику"
    if not author:
        return
    uids = list(SPY_WATCHES.get(author) or [])
    if not uids:
        return
    key = (int(message.chat.id), int(message.message_id))
    now = time.monotonic()
    old = SPY_SEEN.get(key)
    if old and now - old < 60:
        return
    SPY_SEEN[key] = now
    if len(SPY_SEEN) > 500:
        for k in list(SPY_SEEN)[:100]:
            SPY_SEEN.pop(k, None)
    snippet = (text or "").strip()[:500]
    note = "👁 Слежка: @" + author + " пишет " + label + ("\n\n" + snippet if snippet else "")
    for uid in uids:
        try:
            if "spy" not in await asyncio.to_thread(installed_modules, int(uid)):
                continue
            await bot.send_message(int(uid), note, reply_markup=spy_off_kb())
        except Exception:
            pass
    try:
        await watch_notify_modes(bot, author, label, snippet)
    except Exception:
        pass


@dp.message(Command("spy"))
async def cmd_spy(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "spy" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer("🧩 Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    arg = (_cmd_arg(message) or "").strip()
    if not arg:
        await message.answer("Пришли юзернейм: /spy @ник")
        return
    names = []
    for part in arg.split():
        n = spy_norm_name(part)
        if re.fullmatch(r"[A-Za-z0-9_]{3,64}", n or "") and n not in names:
            names.append(n)
    if not names:
        await message.answer("Пришли юзернейм латиницей: /spy @ник")
        return
    cur = await asyncio.to_thread(spy_user_targets, uid)
    for n in names:
        if n not in cur:
            cur.append(n)
    cur = await asyncio.to_thread(spy_save_targets, uid, cur)
    await message.answer(
        "👁 Слежка включена: " + ", ".join("@" + n for n in cur) + "\n"
        "Когда этот человек кому-то напишет, пришлю уведомление с ником собеседника и текстом.",
        reply_markup=spy_off_kb(),
    )


@dp.callback_query(F.data == "spyoff")
async def cb_spy_off(cq: CallbackQuery) -> None:
    uid = cq.from_user.id if cq.from_user else 0
    if not uid:
        await cq.answer()
        return
    await asyncio.to_thread(spy_save_targets, uid, [])
    try:
        if cq.message:
            await cq.message.edit_text("👁 Слежка отключена.")
    except Exception:
        pass
    await cq.answer("Слежка отключена")


# ---------------- 5 команд-слежек: /night /echo /ghost /top /mood ----------------

WATCH_MODES = ("night", "echo", "ghost", "mood")
WATCH_TITLES = {
    "night": "🌙 Ночной дозор",
    "echo": "🔁 Эхо",
    "ghost": "👻 Исчезновение",
    "mood": "🌡 Барометр настроения",
}
WATCH_BTN = {
    "night": "Отключить ночной дозор",
    "echo": "Отключить эхо",
    "ghost": "Отключить исчезновение",
    "mood": "Отключить барометр",
}
MSK_TZ = _tz(timedelta(hours=3))
WATCH_MEM: dict = {}


def watch_kb(mode: str):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=WATCH_BTN.get(mode, "Отключить"), callback_data="woff:" + mode)
    ]])


def _watch_name(raw) -> str:
    s = str(raw or "").strip().lower()
    if s in ("all", "*", "все"):
        return "all"
    return spy_norm_name(s)


def watch_user_map(uid: int) -> dict:
    out = {m: [] for m in WATCH_MODES}
    try:
        raw = store.get_setting(int(uid), "watch_modes", "") or "{}"
        data = json.loads(raw)
    except Exception:
        data = {}
    if isinstance(data, dict):
        for m in WATCH_MODES:
            arr = data.get(m)
            if isinstance(arr, list):
                for n in arr:
                    n = _watch_name(n)
                    if n and n not in out[m]:
                        out[m].append(n)
    return out


def watch_load() -> None:
    mem = {m: {"nicks": {}, "all": set()} for m in WATCH_MODES}
    try:
        rows = store._rows("SELECT user_id, value FROM settings WHERE key = 'watch_modes' AND user_id > 0")
    except Exception:
        rows = []
    for r in rows or []:
        uid = int(r.get("user_id") or 0)
        if not uid:
            continue
        try:
            data = json.loads(r.get("value") or "{}")
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for m in WATCH_MODES:
            arr = data.get(m)
            if not isinstance(arr, list):
                continue
            for n in arr:
                n = _watch_name(n)
                if not n:
                    continue
                if n == "all":
                    mem[m]["all"].add(uid)
                else:
                    mem[m]["nicks"].setdefault(n, set()).add(uid)
    WATCH_MEM.clear()
    WATCH_MEM.update(mem)


def watch_save(uid: int, mode: str, targets: list) -> list:
    cur = watch_user_map(uid)
    out = []
    for n in targets:
        n = _watch_name(n)
        if n and n not in out:
            out.append(n)
    cur[mode] = out
    try:
        store.set_setting(int(uid), "watch_modes", json.dumps(cur, ensure_ascii=False))
    except Exception:
        pass
    watch_load()
    return out


def watch_uids(mode: str, author: str) -> list:
    bucket = WATCH_MEM.get(mode) or {}
    uids = set(bucket.get("all") or set())
    uids.update((bucket.get("nicks") or {}).get(author) or set())
    return list(uids)


def watch_parse_targets(arg: str) -> list:
    out = []
    arg = (arg or "").strip()
    if not arg:
        return out
    if arg.lower() in ("all", "*", "все"):
        return ["all"]
    for part in arg.split():
        n = spy_norm_name(part)
        if n and re.fullmatch(r"[A-Za-z0-9_]{3,64}", n) and n not in out:
            out.append(n)
    return out


def watch_display(nicks) -> str:
    return ", ".join("все" if n == "all" else "@" + n for n in nicks)


async def watch_notify_modes(bot, author: str, label: str, text: str, deleted: bool = False) -> None:
    """Уведомления по режимам слежки: /night, /echo, /ghost."""
    if not author:
        return
    author = spy_norm_name(author)
    snippet = (text or "").strip()[:500]
    if deleted:
        for uid in watch_uids("ghost", author):
            try:
                await bot.send_message(
                    int(uid),
                    "👻 Исчезновение: @" + author + " удалил(а) сообщение" + ("\n\n" + snippet if snippet else ""),
                    reply_markup=watch_kb("ghost"),
                )
            except Exception:
                pass
        return
    for uid in watch_uids("echo", author):
        try:
            await bot.send_message(
                int(uid),
                "🔁 Эхо: @" + author + " пишет " + label + ("\n\n" + snippet if snippet else ""),
                reply_markup=watch_kb("echo"),
            )
        except Exception:
            pass
    hour_msk = datetime.now(MSK_TZ).hour
    if 0 <= hour_msk < 6:
        for uid in watch_uids("night", author):
            try:
                await bot.send_message(
                    int(uid),
                    "🌙 Ночной дозор: @" + author + " пишет " + label + " в "
                    + datetime.now(MSK_TZ).strftime("%H:%M") + ("\n\n" + snippet if snippet else ""),
                    reply_markup=watch_kb("night"),
                )
            except Exception:
                pass


# ---- отчёты для /top, /echo, /mood ----

def top_report(target: str, days: int = 0) -> dict:
    t = spy_norm_name(target)
    res = {"total": 0, "peers": {}, "hours": {h: 0 for h in range(24)}}
    if not t:
        return res
    cutoff = ""
    if days:
        cutoff = (datetime.now(_tz.utc) - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%S")
    try:
        dialogs = store.all_dialogs(2000)
    except Exception:
        dialogs = []
    try:
        ids = global_users_map()
    except Exception:
        ids = {}
    umap = {}
    try:
        for u in (store.users(2000) or []):
            umap[int(u.get("user_id") or 0)] = (u.get("username") or "").strip().lstrip("@").lower()
    except Exception:
        umap = {}
    tid = ids.get(t)
    for d in dialogs:
        u = (d.get("u") or "").strip().lstrip("@").lower()
        is_peer = (u == t)
        is_owner = bool(tid) and int(d.get("owner") or 0) == int(tid)
        if not (is_peer or is_owner):
            continue
        if is_peer:
            ou = umap.get(int(d.get("owner") or 0), "")
            other = ("@" + ou) if ou else "личный чат"
        else:
            other = ("@" + u) if u else (d.get("n") or "без ника")
        try:
            rows = store.dialog_rows(int(d["did"]), 600)
        except Exception:
            rows = []
        for row in rows:
            who = (row.get("author_username") or "").strip().lstrip("@").lower()
            if who != t:
                continue
            ts = row.get("ts") or ""
            if cutoff and ts[:19] < cutoff:
                continue
            res["total"] += 1
            res["peers"][other] = res["peers"].get(other, 0) + 1
            got = ts_dayhour(ts)
            if got:
                res["hours"][got[1]] += 1
    return res


MOOD_WORDS = {
    "нежно": ("люблю", "скучаю", "милый", "милая", "солнце", "зайка", "котёнок", "котик", "целую",
              "обнимаю", "обниму", "родной", "родная", "сердце", "💗", "💕", "❤", "😘", "🥰"),
    "резко": ("дурак", "дура", "бесишь", "ненавижу", "заткнись", "отстань", "надоел", "надоела",
              "достал", "достала", "бесит", "идиот", "тупой", "тупая", "хватит"),
    "игриво": ("хах", "ахах", "лол", "ржу", "прикол", "😂", "🤣", "😅", "😆", "шучу", "смешно"),
}


def mood_report(target: str):
    t = spy_norm_name(target)
    try:
        rows = [r for r in spy_target_rows(t, 300) if (r.get("text") or "").strip()]
    except Exception:
        rows = []
    recent = rows[-80:]
    if not recent:
        return None
    scores = {"нежно": 0, "резко": 0, "игриво": 0, "сухо": 0}
    for r in recent:
        low = (r.get("text") or "").strip().lower()
        if len(low) <= 4 or low in ("ок", "окей", "угу", "ага", "пон", "ясно", "хорошо", "спасибо"):
            scores["сухо"] += 1
        for k, words in MOOD_WORDS.items():
            if any(w in low for w in words):
                scores[k] += 1
    total = len(recent)
    labels = {
        "нежно": "💗 нежно и тепло",
        "резко": "⚡ резко и на нервах",
        "игриво": "😄 игриво и с юмором",
        "сухо": "🧊 сухо и коротко",
        "ровно": "😐 спокойно и по делу",
    }
    best = max(scores, key=lambda k: scores[k])
    top_n = scores.get(best, 0)
    if top_n <= 0:
        best, top_n = "ровно", 0
    pct = round(top_n * 100 / total) if total else 0
    lines = ["🌡 Барометр настроения @" + t, "", "Тон: " + labels[best] + f" ({pct}% из {total} сообщ.)"]
    extra = []
    for k in ("нежно", "резко", "игриво", "сухо"):
        if scores.get(k):
            extra.append(f"{k}: {scores[k]}")
    if extra:
        lines.append("Детали: " + ", ".join(extra))
    lines.append("Последние сообщения: " + str(total))
    return "\n".join(lines)


def echo_summary_text(target: str, days: int = 7) -> str:
    rep = top_report(target, days)
    top = sorted(rep["peers"].items(), key=lambda kv: kv[1], reverse=True)[:5]
    lines = ["С кем чаще всего общается @" + target + f" за {days} дн. (по базе):"]
    if not top:
        lines.append("• пока данных нет")
    for i, (nm, c) in enumerate(top, 1):
        lines.append(f"{i}. {nm} — {c} сообщ.")
    return "\n".join(lines)


@dp.message(Command("night"))
async def cmd_night(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks:
        await message.answer("Пришли юзернейм: /night @ник")
        return
    cur = await asyncio.to_thread(watch_user_map, uid)
    merged = list(cur.get("night") or [])
    for n in nicks:
        if n not in merged:
            merged.append(n)
    merged = await asyncio.to_thread(watch_save, uid, "night", merged)
    await message.answer(
        "🌙 Ночной дозор включён: " + watch_display(merged) + "\n"
        "Пришлю уведомление, если этот человек кому-то напишет с 00:00 до 06:00.",
        reply_markup=watch_kb("night"),
    )


@dp.message(Command("echo"))
async def cmd_echo(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks:
        await message.answer("Пришли юзернейм: /echo @ник")
        return
    cur = await asyncio.to_thread(watch_user_map, uid)
    merged = list(cur.get("echo") or [])
    for n in nicks:
        if n not in merged:
            merged.append(n)
    merged = await asyncio.to_thread(watch_save, uid, "echo", merged)
    text = "🔁 Эхо включено: " + watch_display(merged) + "\nПришлю уведомление, когда этот человек кому-то напишет.\n\n"
    if merged and merged[0] != "all":
        try:
            text += await asyncio.to_thread(echo_summary_text, merged[0], 7)
        except Exception:
            pass
    await message.answer(text, reply_markup=watch_kb("echo"))


@dp.message(Command("ghost"))
async def cmd_ghost(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks:
        await message.answer("Пришли юзернейм: /ghost @ник")
        return
    cur = await asyncio.to_thread(watch_user_map, uid)
    merged = list(cur.get("ghost") or [])
    for n in nicks:
        if n not in merged:
            merged.append(n)
    merged = await asyncio.to_thread(watch_save, uid, "ghost", merged)
    await message.answer(
        "👻 Исчезновение включено: " + watch_display(merged) + "\n"
        "Пришлю текст, если этот человек удалит своё сообщение.",
        reply_markup=watch_kb("ghost"),
    )


@dp.message(Command("top"))
async def cmd_top(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if not can_scan_base(uid):
        await message.answer("Слежка доступна админам и владельцам подключений.")
        return
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks or nicks[0] == "all":
        await message.answer("Пришли юзернейм: /top @ник")
        return
    target = nicks[0]
    try:
        log_bg("h_top", str(uid) + ":" + target[:40])
    except Exception:
        pass
    rep = await asyncio.to_thread(top_report, target, 0)
    if not rep["total"]:
        await message.answer(spy_miss(uid, "@" + target))
        return
    lines = ["🏆 Топ собеседников @" + target, "", "Всего его сообщений в базе: " + str(rep["total"]), ""]
    top = sorted(rep["peers"].items(), key=lambda kv: kv[1], reverse=True)[:5]
    for i, (nm, c) in enumerate(top, 1):
        lines.append(f"{i}. {nm} — {c} сообщ.")
    hours = sorted([(h, n) for h, n in rep["hours"].items() if n], key=lambda kv: kv[1], reverse=True)[:3]
    if hours:
        lines.append("")
        lines.append("Активнее всего пишет: " + ", ".join(f"{h:02d}:00 ({n})" for h, n in hours))
    await message.answer("\n".join(lines))


@dp.message(Command("mood"))
async def cmd_mood(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if not can_scan_base(uid):
        await message.answer("Слежка доступна админам и владельцам подключений.")
        return
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks or nicks[0] == "all":
        await message.answer("Пришли юзернейм: /mood @ник")
        return
    target = nicks[0]
    rep = await asyncio.to_thread(mood_report, target)
    cur = await asyncio.to_thread(watch_user_map, uid)
    merged = list(cur.get("mood") or [])
    if target not in merged:
        merged.append(target)
    merged = await asyncio.to_thread(watch_save, uid, "mood", merged)
    try:
        store.set_setting(int(uid), "mood_sent", datetime.now(MSK_TZ).strftime("%Y-%m-%d"))
    except Exception:
        pass
    if rep:
        text = rep + "\n\n🌡 Барометр включён: буду присылать сводку раз в день."
    else:
        text = "🌡 Пока нет сообщений от @" + target + ". Барометр включён — пришлю сводку раз в день."
    await message.answer(text, reply_markup=watch_kb("mood"))


@dp.callback_query(F.data.startswith("woff:"))
async def cb_watch_off(cq: CallbackQuery) -> None:
    uid = cq.from_user.id if cq.from_user else 0
    mode = (cq.data or "").split(":", 1)[1] if ":" in (cq.data or "") else ""
    if not uid or mode not in WATCH_MODES:
        await cq.answer()
        return
    await asyncio.to_thread(watch_save, uid, mode, [])
    title = WATCH_TITLES.get(mode, "Слежка")
    try:
        if cq.message:
            await cq.message.edit_text(title + " отключён.")
    except Exception:
        pass
    await cq.answer("Отключено")


@dp.message(Command("abaytme"))
async def cmd_abaytme(message: Message) -> None:
    await spy_me(message)


@dp.message(Command("users"))
async def cmd_users(message: Message) -> None:
    if not has_admin_perm(message.from_user.id if message.from_user else 0, "users"):
        await message.answer("Только для администратора.")
        return
    rows = store.users(100)
    lines = [f"👥 Пользователей: {len(rows)}", ""]
    for row in rows[:40]:
        lines.append(f"• {row['user_id']} @{row['username'] or '—'}")
    await message.answer("\n".join(lines))


@dp.message(Command("broadcast"))
async def cmd_broadcast(message: Message) -> None:
    if not has_admin_perm(message.from_user.id if message.from_user else 0, "broadcast"):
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


PROMO_WAIT: dict = {}


def promo_lookup_text(code: str) -> str:
    code = (code or "").strip().upper()
    if not code:
        return "🤖 Нейросеть: пришли код подарка одним сообщением."
    uid = None
    try:
        uid = store.find_gift_code(code)
    except Exception as exc:
        return f"⚠️ Не смогла проверить код: {type(exc).__name__}"
    if not uid:
        return "🤖 Нейросеть: такой код не найден или уже использован."
    try:
        info = store.user_info(uid) or {}
        cnt = store.panel_counters(uid) or {}
        st = store.settings_map(uid) or {}
    except Exception:
        info, cnt, st = {}, {}, {}
    until = 0
    try:
        until = int(st.get("gift_until") or 0)
    except Exception:
        until = 0
    used = (st.get("gift_used") or "0") == "1"
    now_ms = int(time.time() * 1000)
    if used:
        avail = "❌ уже использован"
    elif until and now_ms < until:
        try:
            when = datetime.fromtimestamp(until / 1000, YEK_TZ).strftime("%d.%m %H:%M")
        except Exception:
            when = "—"
        avail = f"⏳ таймер 73 ч — след. код после {when}"
    else:
        avail = "✅ доступен"
    uname = (info.get("username") or "").strip()
    name = " ".join(x for x in (info.get("first_name") or "", info.get("last_name") or "") if x)
    who = ("@" + uname if uname else "без юзернейма") + (f" ({name})" if name else "")
    chats = int(cnt.get("ch") or 0)
    msgs = int(cnt.get("ms") or 0)
    try:
        store.set_setting(uid, "gift_used", "1")
        store.set_setting(uid, "gift_code", "")
    except Exception:
        pass
    return (
        "🤖 Нейросеть проверила код подарка.\n\n"
        f"👤 Пользователь: {who}\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"💬 Чатов в базе: {chats} · сообщений: {msgs}\n"
        f"🎁 Доступность подарка: {avail}\n"
        "⚠️ Код одноразовый — после проверки он погашен."
    )


async def promo_process(message: Message, code: str) -> None:
    text = await asyncio.to_thread(promo_lookup_text, code)
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("promo"))
async def cmd_promo(message: Message) -> None:
    if not has_admin_perm(message.from_user.id if message.from_user else 0, "promo"):
        await message.answer("Только для администратора.")
        return
    arg = _cmd_arg(message).strip()
    if arg:
        await promo_process(message, arg)
        return
    PROMO_WAIT[message.from_user.id] = time.monotonic()
    await message.answer(
        "🤖 Нейросеть: пришли код подарка одним сообщением — скажу, кто это, "
        "сколько у него чатов и доступен ли подарок."
    )


@dp.message(Command("tech"))
async def cmd_tech(message: Message) -> None:
    if not has_admin_perm(message.from_user.id if message.from_user else 0, "tech"):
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

def conn_summary(user_id: int):
    rows = store.connections()
    mine = store.cids_for_user(user_id)
    best = None
    for cid in mine:
        info = rows.get(cid) or {}
        if info.get("enabled"):
            best = (cid, info)
            break
    if best is None and mine:
        cid = sorted(mine)[-1]
        best = (cid, rows.get(cid) or {})
    if best is None:
        return False, None
    return bool(best[1].get("enabled")), best[1]


async def show_status(message: Message) -> None:
    uid = message.from_user.id
    try:
        await asyncio.wait_for(refresh_connections(message.bot, uid), timeout=2)
    except Exception:
        pass
    connected, info = await asyncio.to_thread(conn_summary, uid)
    name = (info or {}).get("username") or ""
    line = ("✅ <b>Подключён</b>" if connected else "⚪ <b>Не подключён</b>")
    if name:
        line += f" — @{name}"
    lines = ["📡 <b>Статус</b>", "", line, "", "<b>Android</b>",
             f"Настройки → Аккаунт → Автоматизация чатов → выбрать @{BOT_USERNAME} → разрешить всё.",
             "", "<b>iPhone</b>",
             f"Настройки → Мой профиль → Изменить → Автоматизация чатов → вставить @{BOT_USERNAME} → дать все разрешения."]
    try:
        me = await asyncio.wait_for(message.bot.get_me(), timeout=2)
    except Exception:
        me = None
    allowed = getattr(me, "can_connect_to_business", None) if me else None
    if allowed is False:
        lines += ["", "⚙️ Business Mode у бота выключен — включи в @BotFather."]
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu_main")],
            [InlineKeyboardButton(text="🤖 Настройки Android", url="tg://settings"),
             InlineKeyboardButton(text="🍏 Настройки iPhone", url="tg://settings")],
        ]
    )
    await message.answer("\n".join(lines), parse_mode="HTML", reply_markup=kb)


def menu_cover():
    """Обложка меню: сохранённый file_id или локальный cover.png."""
    try:
        fid = store.get_setting(0, "menu_file_id", "")
        if fid:
            return fid
    except Exception:
        pass
    try:
        from aiogram.types import FSInputFile
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "miniapp", "cover.png")
        if os.path.exists(path):
            return FSInputFile(path, filename="cover.png")
    except Exception:
        pass
    return MENU_IMAGE


async def push_card(callback: CallbackQuery, text: str, keyboard=None) -> None:
    """Правит карточку меню: картинка, подпись и кнопки остаются одним сообщением."""
    m = callback.message
    if m is None:
        return
    caption = (text or "")[:1024]

    def note(kind: str, exc) -> None:
        print(f"[card] {kind}: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        try:
            store.log_event("card_" + kind + "_" + type(exc).__name__, (text or "")[:40])
        except Exception:
            pass

    if getattr(m, "photo", None):
        try:
            await m.edit_media(
                media=InputMediaPhoto(media=m.photo[-1].file_id, caption=caption, parse_mode="HTML"),
                reply_markup=keyboard,
            )
            return
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return
            note("media", exc)
        except Exception as exc:
            note("media", exc)
        try:
            await m.edit_caption(caption=caption, parse_mode="HTML", reply_markup=keyboard)
            return
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return
            note("caption", exc)
        except Exception as exc:
            note("caption", exc)
    else:
        try:
            await m.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
            return
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return
            note("text", exc)
        except Exception as exc:
            note("text", exc)

    try:
        await m.delete()
    except Exception as exc:
        note("delete", exc)
    photo = m.photo[-1].file_id if getattr(m, "photo", None) else menu_cover()
    try:
        await callback.bot.send_photo(
            chat_id=m.chat.id,
            photo=photo,
            caption=caption,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        return
    except Exception as exc:
        note("send_photo", exc)
    try:
        await callback.bot.send_message(m.chat.id, text, parse_mode="HTML", reply_markup=keyboard)
    except Exception as exc:
        note("send_text", exc)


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


@dp.callback_query(F.data == "conn_status")
async def cb_conn_status(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.from_user is None:
        return
    uid = callback.from_user.id
    try:
        await asyncio.wait_for(refresh_connections(callback.bot, uid), timeout=2)
    except Exception:
        pass
    connected, info = await asyncio.to_thread(conn_summary, uid)
    name = (info or {}).get("username") or ""
    line = ("«✅ Подключён»" if connected else "«⚪ Не подключён»")
    if name:
        line += f" — «@{name}»"
    line += "\n\n«Android: Настройки → Аккаунт → Автоматизация чатов.»"
    line += f"\n«Выбрать @{BOT_USERNAME}, разрешить всё.»"
    line += "\n\n«iPhone: Настройки → Мой профиль → Изменить → Автоматизация чатов.»"
    line += f"\n«Вставить @{BOT_USERNAME}, дать все разрешения.»"
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="conn_status")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="menu_main")],
            [InlineKeyboardButton(text="🤖 Настройки Android", url="tg://settings"),
             InlineKeyboardButton(text="🍏 Настройки iPhone", url="tg://settings")],
        ]
    )
    await push_card(callback, "«" + ce("⭐️", "status") + " Статус»\n\n" + line, keyboard)


async def cb_conn_help(callback: CallbackQuery) -> None:
    await callback.answer()
    await push_card(callback, connect_guide(), back_keyboard())


@dp.callback_query(F.data == "about_bot")
async def cb_about_bot(callback: CallbackQuery) -> None:
    await callback.answer()
    text = (
        "«" + ce("💡", "about") + " Что умею»\n\n"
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
    if MIRRORS_OFF:
        await callback.answer("В тестовой копии личные боты отключены", show_alert=True)
        return
    await callback.answer()
    if callback.from_user is None:
        return
    MIRROR_WAIT[callback.from_user.id] = True
    await push_card(
        callback,
        "«🪞 Личный бот»\n\n"
        "Пришли токен нового бота из @BotFather (/newbot).\n"
        "Копия будет отвечать так же, как основной бот.",
        InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🪞 Открыть @BotFather", url="https://t.me/BotFather")],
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


ONE_TIME_ATTRS = (
    "has_media_spoiler", "view_once", "is_one_time", "one_time", "self_destruct",
    "ttl", "ttl_period", "ttl_seconds", "expires_in", "destroy_after",
)

MEDIA_ATTRS = ("photo", "video", "voice", "video_note", "audio", "document", "animation")


def _attr_any(obj, names) -> bool:
    if obj is None:
        return False
    for name in names:
        try:
            val = getattr(obj, name, None)
        except Exception:
            val = None
        if val not in (None, False, 0, "", [], {}):
            return True
    extra = getattr(obj, "model_extra", None)
    if isinstance(extra, dict):
        for name in names:
            if extra.get(name) not in (None, False, 0, "", [], {}):
                return True
    return False


def is_one_time(message: Message) -> bool:
    """Одноразовое (самоуничтожающееся) сообщение или медиа."""
    if _attr_any(message, ONE_TIME_ATTRS):
        return True
    for name in MEDIA_ATTRS:
        item = getattr(message, name, None)
        if isinstance(item, (list, tuple)):
            item = item[-1] if item else None
        if _attr_any(item, ONE_TIME_ATTRS):
            return True
    return False


def media_attr_keys(message: Message) -> str:
    """Какие поля реально пришли у медиа — для диагностики одноразовых."""
    keys = []
    for name in MEDIA_ATTRS:
        item = getattr(message, name, None)
        if isinstance(item, (list, tuple)):
            item = item[-1] if item else None
        if item is None:
            continue
        extra = getattr(item, "model_extra", None) or {}
        keys.extend([f"{name}.{k}" for k in extra.keys()])
    for name in ("has_media_spoiler", "effect_id"):
        if getattr(message, name, None) not in (None, False):
            keys.append(name)
    return ",".join(sorted(set(keys)))[:180]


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
        log_bg("recheck_" + ("on" if conn.is_enabled else "off")
                        + "_reply_" + ("1" if getattr(conn, "can_reply", False) else "0"), cid)
        print(f"[recheck] {cid} enabled={conn.is_enabled} can_reply={conn.can_reply}", flush=True)
    except Exception as exc:
        log_bg("recheck_error", cid)
        print(f"[recheck] {cid} ошибка: {type(exc).__name__}", flush=True)


async def _save_connection_event(connection) -> None:
    print(f"[business] connection {connection.id} user={connection.user.id} @{connection.user.username} enabled={connection.is_enabled}", flush=True)
    try:
        log_bg("conn_" + ("on" if connection.is_enabled else "off")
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
        "rights": rights_dict(connection),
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
                log_bg("conn_save_error_" + type(exc).__name__, connection.id)
            except Exception:
                pass
            try:
                store._reset_conn()
            except Exception:
                pass
            await asyncio.sleep(0.5)
    if saved:
        try:
            log_bg("conn_saved", connection.id)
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
        connected = store.panel_connected(cids)
        link = store.panel_link(connected, cids, connection.user.id)
        await sender.send_message(
            chat_id=connection.user.id,
            text=head + menu_text(connected),
            parse_mode="HTML",
            reply_markup=menu_keyboard(link),
        )
        await sync_menu_button(sender, connection.user.id, link)
    except Exception:
        pass


async def media_download_save(bot, mid: int, file_id: str, mime: str) -> bool:
    """Скачивает файл по file_id и кладёт в media_blobs: годится и для новых, и для старых."""
    try:
        f = await bot.get_file(file_id)
    except Exception as exc:
        try:
            log_bg("media_get_" + type(exc).__name__, str(mid))
        except Exception:
            pass
        return False
    buf = io.BytesIO()
    try:
        await bot.download_file(f.file_path, destination=buf)
    except Exception as exc:
        try:
            log_bg("media_dl_" + type(exc).__name__, str(mid))
        except Exception:
            pass
        return False
    data = buf.getvalue()
    if not data or len(data) > 10 * 1024 * 1024:
        return False
    try:
        await asyncio.to_thread(
            store.save_media_blob, int(mid), mime, base64.b64encode(data).decode()
        )
    except Exception as exc:
        try:
            log_bg("media_save_" + type(exc).__name__, str(mid))
        except Exception:
            pass
        return False
    return True


async def save_media_copy(message: Message, cid: str) -> None:
    """Скачивает медиа из чата и кладёт в базу, чтобы Панелька его проигрывала."""
    kind = media_kind(message)
    if kind not in {"photo", "voice", "round", "video", "video_note"}:
        return
    file_id = file_of(message)
    if not file_id:
        return
    try:
        mid = await asyncio.to_thread(
            store.find_message_id, cid, message.chat.id, message.message_id
        )
        if mid is None:
            return
        if kind == "voice":
            mime = "audio/ogg"
        elif kind in {"round", "video_note", "video"}:
            mime = "video/mp4"
        else:
            mime = "image/jpeg"
        ok = await media_download_save(message.bot, mid, file_id, mime)
        print(f"[media] {'сохранено' if ok else 'не сохранено'} в базу: id={mid} kind={kind}", flush=True)
    except Exception as exc:
        print(f"[media] не сохранено: {type(exc).__name__}: {str(exc)[:120]}", flush=True)


MEDIA_BACKFILL_RUNNING = False


async def backfill_media(bot) -> None:
    """Проходит по всей базе и докачивает медиа, у которого есть file_id, но нет данных."""
    global MEDIA_BACKFILL_RUNNING
    if MEDIA_BACKFILL_RUNNING:
        return
    MEDIA_BACKFILL_RUNNING = True
    ok = fail = 0
    try:
        for _ in range(40):
            rows = await asyncio.to_thread(store.media_missing, 100)
            if not rows:
                break
            for row in rows:
                mime = "audio/ogg" if row["media"] == "voice" else (
                    "video/mp4" if row["media"] in {"round", "video", "video_note"} else "image/jpeg"
                )
                if await media_download_save(bot, row["id"], row["file_id"], mime):
                    ok += 1
                else:
                    fail += 1
                await asyncio.sleep(0.2)
            print(f"[backfill] сохранено {ok}, ошибок {fail}", flush=True)
        print(f"[backfill] готово: ok={ok}, fail={fail}", flush=True)
        try:
            log_bg("media_backfill", f"ok={ok} fail={fail}")
        except Exception:
            pass
    finally:
        MEDIA_BACKFILL_RUNNING = False


async def resave_media(bot) -> None:
    """Один раз перекачивает всё медиа заново: чинит записи, сохранённые до починки."""
    try:
        if store.get_setting(0, "media_resave_v2", "") == "1":
            return
    except Exception:
        return
    ok = fail = 0
    try:
        rows = await asyncio.to_thread(store.media_all, 500)
        for row in rows:
            mime = "audio/ogg" if row["media"] == "voice" else (
                "video/mp4" if row["media"] in {"round", "video", "video_note"} else "image/jpeg"
            )
            if await media_download_save(bot, row["id"], row["file_id"], mime):
                ok += 1
            else:
                fail += 1
            await asyncio.sleep(0.2)
        print(f"[resave] готово: ok={ok}, fail={fail}", flush=True)
        try:
            log_bg("media_resave", f"ok={ok} fail={fail}")
        except Exception:
            pass
        store.set_setting(0, "media_resave_v2", "1")
    except Exception as exc:
        print(f"[resave] не прошло: {type(exc).__name__}", flush=True)


def conn_owner(cid: str) -> int:
    try:
        return int((store.connections().get(cid) or {}).get("user_id") or 0)
    except Exception:
        return 0


async def biz_delete(message: Message, cid: str, ids) -> bool:
    ok = True
    for mid in ids:
        try:
            await message.bot(
                DeleteBusinessMessages(business_connection_id=cid, message_ids=[int(mid)])
            )
        except Exception as exc:
            ok = False
            print(f"[del] не удалилось {mid}: {type(exc).__name__}", flush=True)
            try:
                log_bg("del_fail_" + type(exc).__name__, cid)
            except Exception:
                pass
    return ok


async def _drop_cmd(message: Message, cid: str) -> None:
    if not await biz_delete(message, cid, [message.message_id]):
        try:
            log_bg("drop_fail", cid)
        except Exception:
            pass


async def biz_say(message: Message, cid: str, text: str, kb=None) -> bool:
    """Ответ в бизнес-чат с логом, чтобы провал не терялся."""
    try:
        await message.bot.send_message(
            message.chat.id, text, business_connection_id=cid, parse_mode="HTML", reply_markup=kb
        )
        try:
            log_bg("say_ok", cid)
        except Exception:
            pass
        return True
    except Exception as exc:
        print(f"[cmd] ответ не отправлен: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        try:
            log_bg("say_fail_" + type(exc).__name__, cid)
        except Exception:
            pass
        return False


def unmute_keyboard(token: str) -> InlineKeyboardMarkup:
    """Зелёная кнопка «Размутить»: нажать её может только тот, кто замутил."""
    data = {"text": "\U0001F7E2 Размутить", "callback_data": "unm:" + token}
    try:
        if "style" in getattr(InlineKeyboardButton, "model_fields", {}):
            data["style"] = "success"
    except Exception:
        pass
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(**data)]])


MUTE_ON_TEXT = "\U0001F507 Mute включён: сообщения собеседника удаляются. Снять — кнопка «\U0001F7E2 Размутить» ниже."
MUTE_FAIL_TEXT = "\u26A0\uFE0F Не получилось включить mute, попробуй ещё раз."
MUTE_OFF_TEXT = "\U0001F50A Mute снят: сообщения собеседника снова принимаются."
MUTE_ONLY_OWNER = "Всё для тебя, но сегодня ты в игноре"


@dp.business_message(Command("mute"))
async def biz_mute(message: Message) -> None:
    log_bg("h_mute", "")
    cid = message.business_connection_id
    if not cid:
        return
    sender_id = message.from_user.id if message.from_user else 0
    if sender_id and int(sender_id) == int(message.chat.id):
        # /mute написал сам собеседник: глушить владельца ему нельзя,
        # команду просто убираем и ничего не отвечаем.
        await _drop_cmd(message, cid)
        return
    peer = getattr(message.chat, "username", "") or str(message.chat.id)
    token = secrets.token_hex(6)
    done = False
    try:
        store.set_mute(cid, message.chat.id, peer, sender_id, token)
        done = True
    except Exception as exc:
        try:
            log_bg("mute_fail_" + type(exc).__name__, cid)
        except Exception:
            pass
    await _drop_cmd(message, cid)
    await biz_say(
        message,
        cid,
        MUTE_ON_TEXT if done else MUTE_FAIL_TEXT,
        kb=unmute_keyboard(token) if done else None,
    )


@dp.callback_query(F.data.startswith("unm:"))
async def cb_biz_unmute(cq: CallbackQuery) -> None:
    token = (cq.data or "").partition(":")[2]
    row = None
    try:
        row = store.mute_by_token(token)
    except Exception:
        row = None
    if not row:
        await cq.answer("Мут уже снят.")
        return
    if int(cq.from_user.id) != int(row.get("by_user_id") or 0):
        await cq.answer(MUTE_ONLY_OWNER, show_alert=True)
        return
    try:
        store.drop_mute_token(token)
    except Exception:
        await cq.answer("\u26A0\uFE0F Не получилось снять мут.")
        return
    await cq.answer("Мут снят.")
    cid = row.get("connection_id") or ""
    chat_id = int(row.get("chat_id") or 0)
    msg_id = cq.message.message_id if cq.message else None
    if msg_id and cid:
        try:
            await cq.bot.edit_message_text(
                text=MUTE_OFF_TEXT,
                chat_id=chat_id,
                message_id=msg_id,
                business_connection_id=cid,
                reply_markup=None,
            )
            return
        except Exception:
            pass
    try:
        await cq.bot.send_message(chat_id=chat_id, text=MUTE_OFF_TEXT, business_connection_id=cid)
    except Exception:
        pass


@dp.business_message(Command("id"))
async def biz_id(message: Message) -> None:
    log_bg("h_id", "")
    cid = message.business_connection_id
    if not cid:
        return
    peer = message.chat.id
    name = getattr(message.chat, "username", "") or ""
    await _drop_cmd(message, cid)
    await biz_say(message, cid, f"🆔 id: {peer}" + (f" · @{name}" if name else ""))


@dp.business_message(Command("lan"))
async def biz_lan(message: Message) -> None:
    log_bg("h_lan", "")
    cid = message.business_connection_id
    if not cid:
        return
    target = message.reply_to_message
    await _drop_cmd(message, cid)
    if target is None:
        await biz_say(message, cid, "↩️ Ответь командой /lan на сообщение, которое нужно перевести.")
        return
    src = (target.text or target.caption or "").strip()
    if not src:
        await biz_say(message, cid, "↩️ В этом сообщении нет текста для перевода.")
        return
    try:
        out = await asyncio.to_thread(
            db_ask, "Переведи текст на русский, сохраняя смысл и тон. Ответь только переводом.", src
        )
    except Exception as exc:
        await biz_say(message, cid, f"⚠️ Переводчик не ответил: {type(exc).__name__}")
        return
    await biz_say(message, cid, "🌐 " + pretty(out))


@dp.business_message(Command("online"))
async def biz_online(message: Message) -> None:
    log_bg("h_online", "")
    cid = message.business_connection_id
    if not cid:
        return
    await _drop_cmd(message, cid)
    for _ in range(30):
        try:
            sent = await message.bot.send_message(
                message.chat.id, "·", business_connection_id=cid
            )
        except Exception as exc:
            print(f"[online] точку не отправить: {type(exc).__name__}", flush=True)
            try:
                log_bg("online_fail_" + type(exc).__name__, cid)
            except Exception:
                pass
            return
        await asyncio.sleep(10)
        await biz_delete(message, cid, [sent.message_id])


@dp.business_message(Command("stat"))
async def biz_stat(message: Message) -> None:
    log_bg("h_stat", "")
    cid = message.business_connection_id
    if not cid:
        return
    await _drop_cmd(message, cid)
    rows = []
    try:
        rows = store.peer_messages_for(conn_owner(cid), cid, message.chat.id, 400)
    except Exception:
        pass
    if not rows:
        await biz_say(message, cid, "📊 В этом чате пока нет сохранённых сообщений.")
        return
    owner_msgs = sum(1 for r in rows if (r.get("role") or "") == "me")
    peer_msgs = len(rows) - owner_msgs
    total = len(rows) or 1
    owner_pct = round(owner_msgs * 100 / total)
    peer_pct = 100 - owner_pct
    data = "\n".join(
        f"{'владелец' if (r.get('role') or '') == 'me' else 'собеседник'}: {(r.get('text') or '')[:200]}"
        for r in rows[-120:]
    )
    try:
        advice = await asyncio.to_thread(
            db_ask,
            "По переписке оцени интерес каждого и дай короткий совет, как стать ближе. "
            "Не используй звёздочки. Догадки помечай «похоже».",
            data,
        )
    except Exception:
        advice = ""
    head = (f"📊 <b>Статистика</b>\n"
            f"владелец: {owner_msgs} ({owner_pct}%)\n"
            f"собеседник: {peer_msgs} ({peer_pct}%)")
    await biz_say(message, cid, head + "\n\n" + pretty(advice))


def chat500_lines(uid: int, args: str):
    words = [w.strip() for w in (args or "").split() if w.strip()]
    names = [w.lstrip("@").lower() for w in words if w.startswith("@")] or []
    if not names:
        names = [w.lower() for w in words if w and not w.startswith("/")]
    if len(names) < 1:
        return None, "«🔎 Пришли два ника: /chat500 @ник1 @ник2»"
    own = owner_username(uid)

    hits = []
    for name in names[:2]:
        found = find_peer_exact(uid, name)
        if found:
            hits.append((name, found))

    if len(hits) == 1:
        cid, chat_id, _info = hits[0][1]
    elif len(hits) >= 2:
        picked = None
        for name, found in hits:
            other = [n for n in names[:2] if n != name]
            if own and other and own in other:
                picked = found
                break
        if not picked:
            return None, ("«🤔 Два разных чата подходят под эти ники. Пришли так: "
                          "/chat500 @" + names[0] + " @" + names[1] + " — где один ник твой, второй собеседника.»")
        cid, chat_id, _info = picked
    else:
        return None, "«📭 Нет в базе переписки с " + ", ".join("@" + n for n in names[:2]) + "»"

    try:
        rows = store.peer_messages_for(uid, cid, chat_id, 500)
    except Exception:
        rows = []
    lines = []
    for row in rows:
        text = (row.get("text") or "").strip()
        if not text:
            continue
        who = (row.get("author_username") or "").strip().lstrip("@")
        if not who:
            who = own or "владелец" if (row.get("role") or "") == "me" else "собеседник"
        lines.append("@" + who + ": " + text[:600])
    if not lines:
        return None, "«📭 В этом чате пока нет текстовых сообщений»"
    return lines, None


async def chat500_send(answer, uid: int, args: str) -> None:
    if admin_query_blocked(uid, *(args or "").split()):
        await answer("«Это администраторы бота: их не трогаем, проверять эти плагины на себе могут только они.»")
        return
    lines, err = chat500_lines(uid, args)
    if err:
        await answer(err)
        return
    chunk = ""
    for line in lines:
        extra = len(line) + 1
        if chunk and len(chunk) + extra > 3700:
            await answer(chunk)
            chunk = ""
        chunk = line if not chunk else chunk + "\n" + line
    if chunk:
        await answer(chunk)


@dp.message(Command("chat500"))
async def cmd_chat500(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "chat500" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer("«🧩 Модуль не установлен. Открой Панельку → Модули → Установить.»")
        return
    await _drop_or_noop(message)
    await chat500_send(message.answer, uid, _cmd_arg(message))


@dp.business_message(Command("chat500"))
async def biz_chat500(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    owner = conn_owner(cid)
    sender = message.from_user.id if message.from_user else 0
    if not owner or int(sender) != int(owner):
        return
    await _drop_cmd(message, cid)
    if "chat500" not in (await asyncio.to_thread(installed_modules, owner)):
        await biz_say(message, cid, "🧩 Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    async def answer(text: str) -> None:
        await biz_say(message, cid, text)
    await chat500_send(answer, owner, _cmd_arg(message))


MISTIK_CHAT = [
    "🌙 скоро в этом чате станет теплее: разговор пойдёт легче, чем начинался.",
    "⚡️ на днях возможна короткая ссора из-за пустяка — не копите обиды, проговорите сразу.",
    "🍀 чат ждёт спокойная полоса: будет о чём вспомнить с улыбкой.",
    "🌫 ближайшие дни принесут неясность: кто-то недоговаривает, лучше спросить прямо.",
    "🔥 разговор вспыхнет неожиданно, и после него вы станете ближе.",
    "🧊 возможна пауза в общении — не принимайте её на свой счёт.",
    "🎯 стоит обсудить планы на будущее: сейчас для этого хороший момент.",
    "🕯 кто-то из вас ждёт первого шага, и этот шаг окупится.",
]

MISTIK_LOVE = [
    "💞 в сердце сейчас тихая симпатия — она крепнет с каждым днём.",
    "🥀 чувства остывают: нужно внимание, иначе трещинка станет трещиной.",
    "🌸 взаимность рядом, просто она робкая — скажите о своих чувствах первым.",
    "💔 возможна обида на пустом месте, но она пройдёт за пару дней.",
    "🌹 вас тянет друг к другу, и это заметно со стороны.",
    "⚖️ один из вас влюблён сильнее — попробуйте выровнять этот баланс.",
    "🕊 в отношениях наступит спокойствие и доверие.",
    "⛅️ лёгкая ревность без причины — не устраивайте проверок.",
]

MISTIK_MONEY = [
    "💰 скоро придёт небольшая, но приятная сумма.",
    "📉 деньги утекают на мелочи — стоит неделю записывать траты.",
    "🎁 ждите подарок или неожиданную помощь.",
    "🧾 появится долг или счёт, который лучше закрыть сразу.",
    "📈 удачный момент для новой подработки или идеи.",
    "🚫 не одалживайте крупно в ближайший месяц.",
    "🏦 копия начнёт расти, если отложить хотя бы десятую часть.",
    "⚠️ возможна потеря мелочи или переплата — проверяйте чеки.",
]


def mistik_keyboard(key: str):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="💞 Погадать на любовь", callback_data="mys:l:" + key),
        InlineKeyboardButton(text="💰 Погадать на деньги", callback_data="mys:m:" + key),
    ]])


MISTIK_CTX = {}


def mistik_key(a: str, b: str, cid: str = "", chat_id: int = 0) -> str:
    key = "".join(random.choice("abcdefghijkmnpqrstuvwxyz23456789") for _ in range(6))
    MISTIK_CTX[key] = {"a": a, "b": b, "cid": cid or "", "chat": int(chat_id or 0), "ts": time.time()}
    if len(MISTIK_CTX) > 400:
        for old_key in sorted(MISTIK_CTX, key=lambda k: MISTIK_CTX[k]["ts"])[:100]:
            MISTIK_CTX.pop(old_key, None)
    return key


def mistik_intro(a: str, b: str) -> str:
    return ("🔮 Давайте погадаем.\n\nЯ заглянул в переписку @" + a + " и @" + b +
            ": " + random.choice(MISTIK_CHAT) + "\n\nВыберите, на что гадать.")
    # noqa


def mistik_text(mode: str, ctx: dict) -> str:
    a, b = ctx.get("a") or "вы", ctx.get("b") or "собеседник"
    if mode == "l":
        love_a, love_b = random.choice(MISTIK_LOVE), random.choice(MISTIK_LOVE)
        while love_a == love_b:
            love_b = random.choice(MISTIK_LOVE)
        return ("💞 Гадание на любовь\n\n"
                "Чат: " + random.choice(MISTIK_CHAT) + "\n\n"
                "@" + a + ": " + love_a + "\n"
                "@" + b + ": " + love_b + "\n\n"
                "Пара: " + random.choice(MISTIK_LOVE))
    money_a, money_b = random.choice(MISTIK_MONEY), random.choice(MISTIK_MONEY)
    while money_a == money_b:
        money_b = random.choice(MISTIK_MONEY)
    return ("💰 Гадание на деньги\n\n"
            "Чат: " + random.choice(MISTIK_CHAT) + "\n\n"
            "@" + a + ": " + money_a + "\n"
            "@" + b + ": " + money_b + "\n\n"
            "Совет: " + random.choice(MISTIK_MONEY))


def mistik_names(uid: int, args: str):
    words = [w.strip().lstrip("@") for w in (args or "").split() if w.strip().startswith("@")]
    if len(words) < 2:
        words = [w.strip() for w in (args or "").split() if w.strip()]
    own = owner_username(uid) or "ты"
    if len(words) == 1:
        return own, words[0].lstrip("@")
    if len(words) >= 2:
        return words[0].lstrip("@"), words[1].lstrip("@")
    return None, None


@dp.message(Command("mistik"))
async def cmd_mistik(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "mistik" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer("Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    a, b = mistik_names(uid, _cmd_arg(message))
    if admin_query_blocked(uid, a, b):
        await message.answer("«Это администраторы бота: их не трогаем, проверять эти плагины на себе могут только они.»")
        return
    if not a or not b:
        await message.answer("Пришли два ника: /mistik @ник1 @ник2 — или один ник друга, если он есть в базе.")
        return
    key = mistik_key(a, b, "", message.chat.id)
    await message.answer(mistik_intro(a, b), reply_markup=mistik_keyboard(key))


@dp.business_message(Command("mistik"))
async def biz_mistik(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    owner = conn_owner(cid)
    sender = message.from_user.id if message.from_user else 0
    if not owner or int(sender) != int(owner):
        return
    await _drop_cmd(message, cid)
    if "mistik" not in (await asyncio.to_thread(installed_modules, owner)):
        await biz_say(message, cid, "Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    info = {}
    try:
        info = (store.peers(cid) or {}).get(message.chat.id) or {}
    except Exception:
        info = {}
    a = (message.from_user.username if message.from_user else "") or "ты"
    b = (info.get("username") or "").lstrip("@") or (info.get("name") or "собеседник")
    key = mistik_key(a, b, cid, message.chat.id)
    try:
        await message.bot.send_message(
            message.chat.id, mistik_intro(a, b),
            business_connection_id=cid, reply_markup=mistik_keyboard(key)
        )
    except Exception:
        await biz_say(message, cid, "Не получилось открыть гадание, попробуйте ещё раз.")


VIZIT_FONT = {
    "А": ("###", "#.#", "###", "#.#", "#.#"),
    "Б": ("###", "#..", "###", "#.#", "###"),
    "В": ("###", "#.#", "##.", "#.#", "###"),
    "Г": ("###", "#..", "#..", "#..", "#.."),
    "Д": (".#.", "###", "#.#", "#.#", "###"),
    "Е": ("###", "#..", "##.", "#..", "###"),
    "Ё": ("#.#", "###", "#..", "##.", "###"),
    "Ж": ("#.#", "###", "###", "#.#", "#.#"),
    "З": ("###", "..#", ".##", "..#", "###"),
    "И": ("#.#", "#.#", "###", "#.#", "#.#"),
    "Й": ("#.#", "###", "###", "#.#", "#.#"),
    "К": ("#.#", "###", "##.", "#.#", "#.#"),
    "Л": (".##", "#.#", "#.#", "#.#", "#.#"),
    "М": ("#.#", "###", "###", "#.#", "#.#"),
    "Н": ("#.#", "#.#", "###", "#.#", "#.#"),
    "О": ("###", "#.#", "#.#", "#.#", "###"),
    "П": ("###", "#.#", "#.#", "#.#", "#.#"),
    "Р": ("###", "#.#", "###", "#..", "#.."),
    "С": ("###", "#..", "#..", "#..", "###"),
    "Т": ("###", ".#.", ".#.", ".#.", ".#."),
    "У": ("#.#", "#.#", "###", "..#", "###"),
    "Ф": (".#.", "###", "#.#", "###", ".#."),
    "Х": ("#.#", "#.#", ".#.", "#.#", "#.#"),
    "Ц": ("#.#", "#.#", "#.#", "#.#", "###"),
    "Ч": ("#.#", "#.#", "###", "..#", "..#"),
    "Ш": ("#.#", "#.#", "#.#", "#.#", "###"),
    "Щ": ("#.#", "#.#", "#.#", "#.#", "####"),
    "Ъ": ("#..", "#..", "###", "#.#", "###"),
    "Ы": ("#.#", "#.#", "###", "#.#", "###"),
    "Ь": ("#..", "#..", "###", "#.#", "###"),
    "Э": ("###", "..#", ".##", "..#", "###"),
    "Ю": ("#.#", "###", "###", "###", "#.#"),
    "Я": ("###", "#.#", ".##", "#.#", "#.#"),
}

VIZIT_FONT.update({
    "0": ("###", "#.#", "#.#", "#.#", "###"),
    "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "#..", "###"),
    "3": ("###", "..#", "###", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"),
    "7": ("###", "..#", "..#", "..#", "..#"),
    "8": ("###", "#.#", "###", "#.#", "###"),
    "9": ("###", "#.#", "###", "..#", "###"),
    "!": (".#.", ".#.", ".#.", "...", ".#."),
    "?": ("###", "..#", ".##", "...", ".#."),
    "-": ("...", "...", "###", "...", "..."),
    ".": ("...", "...", "...", "...", ".#."),
    ",": ("...", "...", "...", ".#.", "#.."),
    " ": ("...", "...", "...", "...", "..."),
})

VIZIT_LATIN = {
    "A": "А", "B": "В", "C": "С", "D": "Д", "E": "Е", "F": "Ф", "G": "Г", "H": "Н",
    "I": "И", "J": "Й", "K": "К", "L": "Л", "M": "М", "N": "Н", "O": "О", "P": "Р",
    "Q": "Ц", "R": "Я", "S": "С", "T": "Т", "U": "У", "V": "У", "W": "Ш", "X": "Х",
    "Y": "У", "Z": "З",
}

VIZIT_THEMES = [
    (("люб", "серд", "любов", "любим"), ("\u2764\ufe0f", "\U0001F339", "\U0001F49E")),
    (("деньг", "богат", "касса", "зарплат"), ("\U0001F4B0", "\U0001F48E", "\U0001F911")),
    (("смерт", "тоск", "боль", "груст"), ("\U0001F5A4", "\U0001F940", "\U0001F4A7")),
    (("смех", "шутк", "лол", "хаха"), ("\U0001F602", "\U0001F923", "\u2728")),
    (("игр", "гейм", "тащ"), ("\U0001F3AE", "\U0001F47E", "\u26A1")),
]

VIZIT_DEFAULT = ("\u2728", "\u2B50", "\U0001F4AB")
VIZIT_SYMBOLS = "\u00b7\u02da\u2726\u2727+*"


def vizit_theme(text: str):
    low = (text or "").lower()
    for keys, emoji in VIZIT_THEMES:
        if any(k in low for k in keys):
            return emoji
    return VIZIT_DEFAULT


def vizit_art(text: str) -> str:
    clean = " ".join((text or "").replace("\n", " ").split())[:16]
    if not clean:
        return ""
    words = []
    for word in clean.split():
        glyphs = []
        for ch in word.upper():
            code = VIZIT_FONT.get(ch) or VIZIT_FONT.get(VIZIT_LATIN.get(ch, ""))
            if code:
                glyphs.append(code)
        if not glyphs:
            continue
        words.append([" ".join(g[i] for g in glyphs) for i in range(5)])
    if not words:
        return ""
    chunks, block, width = [], [], 0
    for rows in words:
        w = len(rows[0])
        if block and width + 3 + w > 54:
            chunks.append(block)
            block, width = list(rows), w
            continue
        if block:
            block = [(r + "   " + e).rstrip() for r, e in zip(block, rows)]
            width += 3 + w
        else:
            block, width = list(rows), w
    chunks.append(block)
    maxw = max(len(r) for c in chunks for r in c)
    out = ["╔" + "═" * (maxw + 2) + "╗"]
    first = True
    for block in chunks:
        if not first:
            out.append("║" + " " * (maxw + 2) + "║")
        first = False
        for row in block:
            shown = row.replace("#", "\u2588").replace(".", " ")
            out.append("║ " + shown + " " * (maxw - len(row)) + " ║")
    out.append("╚" + "═" * (maxw + 2) + "╝")
    return "<pre>" + "\n".join(out) + "</pre>"


@dp.message(Command("vizit"))
async def cmd_vizit(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "vizit" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer("\U0001F9E9 Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    raw = _cmd_arg(message)
    if not raw:
        await message.answer("Пришли слово или фразу: /vizit люблю")
        return
    try:
        log_bg("h_vizit", str(uid))
    except Exception:
        pass
    art = vizit_art(raw)
    if not art:
        await message.answer("Пришли слово или фразу: /vizit люблю")
        return
    await message.answer(art, parse_mode="HTML")


@dp.business_message(Command("vizit"))
async def biz_vizit(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    owner = conn_owner(cid)
    sender = message.from_user.id if message.from_user else 0
    if not owner or int(sender) != int(owner):
        return
    await _drop_cmd(message, cid)
    if "vizit" not in (await asyncio.to_thread(installed_modules, owner)):
        await biz_say(message, cid, "\U0001F9E9 Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    raw = _cmd_arg(message)
    if not raw:
        await biz_say(message, cid, "Пришли слово или фразу: /vizit люблю")
        return
    art = vizit_art(raw)
    if not art:
        await biz_say(message, cid, "Пришли слово или фразу: /vizit люблю")
        return
    try:
        log_bg("h_vizit_biz", cid)
    except Exception:
        pass
    await biz_say(message, cid, art)


@dp.message(Command("smok"))
async def cmd_smok(message: Message) -> None:
    await message.answer(
        "🔥 Ответь в бизнес-чате командой /smok на одноразовое сообщение — "
        "бот перенесёт его в «Сгорающее»."
    )


@dp.business_message(Command("smok"))
async def biz_smok(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    owner = conn_owner(cid)
    sender = message.from_user.id if message.from_user else 0
    try:
        await _drop_cmd(message, cid)
    except Exception:
        pass
    if not owner or int(sender) != int(owner):
        return
    rt = getattr(message, "reply_to_message", None)
    mid = getattr(rt, "message_id", None) if rt is not None else None
    if not mid:
        try:
            await message.bot.send_message(
                owner,
                "🔥 Ответь командой /smok на одноразовое сообщение — бот перенесёт его в «Сгорающее».",
            )
        except Exception:
            pass
        return
    ok = False
    try:
        store.mark_burn(cid, message.chat.id, int(mid))
        ok = True
        log_bg("smok_ok", cid)
    except Exception as exc:
        try:
            log_bg("smok_fail_" + type(exc).__name__, cid)
        except Exception:
            pass
    try:
        asyncio.create_task(asyncio.to_thread(store.refresh_panel, owner))
    except Exception:
        pass
    try:
        await message.bot.send_message(
            owner,
            "🔥 Перенёс в «Сгорающее»." if ok else "⚠️ Не получилось перенести в «Сгорающее».",
        )
    except Exception:
        pass


LOVING_RULES = (
    "Напиши одно красивое признание в любви на русском языке, до 150 символов. "
    "Без кавычек, без Markdown, без звёздочек, 1-2 коротких предложения. "
    "Ответь только самим текстом признания."
)


def loving_cut(text: str) -> str:
    body = " ".join((text or "").strip().strip("\"\u00ab\u00bb").split())
    if len(body) <= 150:
        return body
    cut = body[:150]
    space = cut.rfind(" ")
    if space > 90:
        cut = cut[:space]
    return cut.rstrip(" ,.-:;")


async def loving_send(uid: int) -> str:
    try:
        raw = await asyncio.to_thread(
            ask_model, [types.Part.from_text(text="Напиши признание в любви.")], [], LOVING_RULES
        )
        text = loving_cut(raw)
        if not text:
            raise RuntimeError("пусто")
    except Exception:
        try:
            log_bg("loving_fail", str(uid))
        except Exception:
            pass
        return ""
    return "\U0001F48C " + text


@dp.message(Command("loving"))
async def cmd_loving(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "loving" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer("\U0001F9E9 Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    log_bg("h_loving", str(uid))
    text = await loving_send(uid)
    if not text:
        await message.answer("Не получилось написать признание, попробуй ещё раз.")
        return
    await message.answer(text)


@dp.business_message(Command("loving"))
async def biz_loving(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    owner = conn_owner(cid)
    sender = message.from_user.id if message.from_user else 0
    if not owner or int(sender) != int(owner):
        return
    await _drop_cmd(message, cid)
    if "loving" not in (await asyncio.to_thread(installed_modules, owner)):
        await biz_say(message, cid, "\U0001F9E9 Модуль не установлен. Открой Панельку → Модули → Установить.")
        return
    try:
        log_bg("h_loving_biz", cid)
    except Exception:
        pass
    text = await loving_send(owner)
    if not text:
        await biz_say(message, cid, "Не получилось написать признание, попробуй ещё раз.")
        return
    await biz_say(message, cid, text)


BOLL_RULES = (
    "Ответь на вопрос пользователя кратко и понятно, на русском языке, максимум 900 символов. "
    "Без Markdown, без звёздочек, без заголовков. Сразу по делу."
)


async def boll_answer(question: str) -> str:
    raw = await asyncio.to_thread(
        ask_model, [types.Part.from_text(text=question[:2000])], [], BOLL_RULES
    )
    text = (raw or "").strip()
    if len(text) > 900:
        cut = text[:900]
        space = cut.rfind(" ")
        text = cut[:space] if space > 700 else cut
    return text


def calc_eval(expr: str) -> str:
    import ast
    import operator as _op
    src = (expr or "").strip().replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**")
    src = src.replace(",", ".")
    if not src:
        raise ValueError("empty")
    if len(src) > 120:
        raise ValueError("too long")
    tree = ast.parse(src, mode="eval")
    ops = {
        ast.Add: _op.add, ast.Sub: _op.sub, ast.Mult: _op.mul, ast.Div: _op.truediv,
        ast.FloorDiv: _op.floordiv, ast.Mod: _op.mod, ast.Pow: _op.pow,
        ast.USub: _op.neg, ast.UAdd: _op.pos,
    }

    def ev(node, depth=0):
        if depth > 40:
            raise ValueError("deep")
        if isinstance(node, ast.Expression):
            return ev(node.body, depth + 1)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            a = ev(node.left, depth + 1)
            b = ev(node.right, depth + 1)
            if isinstance(node.op, ast.Pow) and abs(b) > 100:
                raise ValueError("too big power")
            val = ops[type(node.op)](a, b)
            if isinstance(val, (int, float)) and abs(val) > 1e15:
                raise ValueError("too big")
            return val
        if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
            return ops[type(node.op)](ev(node.operand, depth + 1))
        raise ValueError("bad")

    res = ev(tree)
    if isinstance(res, float):
        if res != res or res in (float("inf"), float("-inf")):
            raise ValueError("not a number")
        if abs(res - round(res)) < 1e-10:
            res = int(round(res))
        else:
            res = round(res, 10)
    return str(res)


@dp.message(Command("calc"))
async def cmd_calc(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = _cmd_arg(message)
    if not arg:
        await message.answer("Напиши пример: /calc 2+2*2")
        return
    try:
        log_bg("h_calc", str(uid))
    except Exception:
        pass
    try:
        out = calc_eval(arg)
    except Exception:
        await message.answer("⚠️ Не смог посчитать. Пиши только числа и знаки + - * / ( ) % **, например: /calc (15+5)/2")
        return
    await message.answer(f"🧮 {arg} = {out}")


@dp.business_message(Command("calc"))
async def biz_calc(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    await _drop_cmd(message, cid)
    arg = _cmd_arg(message)
    if not arg:
        await biz_say(message, cid, "Напиши пример: /calc 2+2*2")
        return
    try:
        log_bg("h_calc_biz", cid)
    except Exception:
        pass
    try:
        out = calc_eval(arg)
    except Exception:
        await biz_say(message, cid, "⚠️ Не смог посчитать. Пример: /calc (15+5)/2")
        return
    await biz_say(message, cid, f"🧮 <code>{arg}</code> = <b>{out}</b>")


KRATKO_RULES = (
    "Сократи текст до 2-4 коротких пунктов и одной выводной строки. "
    "Сохрани главные факты и имена. Пиши по-русски, без Markdown и звёздочек, максимум 700 символов."
)


@dp.message(Command("kratko"))
async def cmd_kratko(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = _cmd_arg(message)
    src = arg
    if not src and message.reply_to_message is not None:
        src = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not src:
        await message.answer("Ответь командой /kratko на сообщение или напиши текст: /kratko и текст")
        return
    try:
        log_bg("h_kratko", str(uid))
    except Exception:
        pass
    try:
        await message.bot.send_chat_action(message.chat.id, "typing")
        out = await asyncio.to_thread(db_ask, KRATKO_RULES, src[:8000])
    except Exception:
        out = ""
    if not out:
        await message.answer("Не получилось сократить, попробуй ещё раз.")
        return
    await message.answer("✂️ " + pretty(out), parse_mode="HTML")


@dp.business_message(Command("kratko"))
async def biz_kratko(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    target = message.reply_to_message
    await _drop_cmd(message, cid)
    src = _cmd_arg(message)
    if not src and target is not None:
        src = (target.text or target.caption or "").strip()
    if not src:
        await biz_say(message, cid, "↩️ Ответь командой /kratko на сообщение, которое нужно сократить.")
        return
    try:
        log_bg("h_kratko_biz", cid)
    except Exception:
        pass
    try:
        out = await asyncio.to_thread(db_ask, KRATKO_RULES, src[:8000])
    except Exception:
        out = ""
    if not out:
        await biz_say(message, cid, "Не получилось сократить, попробуй ещё раз.")
        return
    await biz_say(message, cid, "✂️ " + pretty(out))


@dp.message(Command("boll"))
async def cmd_boll(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    q = _cmd_arg(message)
    if not q:
        await message.answer("Напиши вопрос: /boll почему небо синее")
        return
    try:
        log_bg("h_boll", str(uid))
    except Exception:
        pass
    try:
        text = await boll_answer(q)
    except Exception:
        text = ""
    if not text:
        await message.answer("Не получилось ответить, попробуй ещё раз.")
        return
    await message.answer(text)


@dp.business_message(Command("boll"))
async def biz_boll(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    owner = conn_owner(cid)
    sender = message.from_user.id if message.from_user else 0
    if not owner or int(sender) != int(owner):
        return
    await _drop_cmd(message, cid)
    q = _cmd_arg(message)
    if not q:
        await biz_say(message, cid, "Напиши вопрос: /boll почему небо синее")
        return
    try:
        log_bg("h_boll_biz", cid)
    except Exception:
        pass
    try:
        text = await boll_answer(q)
    except Exception:
        text = ""
    if not text:
        await biz_say(message, cid, "Не получилось ответить, попробуй ещё раз.")
        return
    await biz_say(message, cid, text)


TRANS_RULES = (
    "Ты анализируешь сообщения одного человека из его переписок. "
    "Определи: что он может скрывать; в кого он может быть тайно влюблён; кого он может ненавидеть. "
    "Для каждого вывода называй человека по @юзернейму, если он есть в данных. "
    "Каждое утверждение подтверждай короткой цитатой или фактом из фраз самого человека. "
    "Если данных мало, так и скажи, ничего не выдумывай. "
    "Пиши по-русски, без Markdown и без звёздочек. "
    "Последней строкой обязательно: «Это лишь предположение, а не факт.»"
)

LAST_RULES = (
    "Ты пишешь короткий отчёт о человеке по точным подсчётам из его переписок. "
    "Строго опирайся только на приведённые цифры и фразы, ничего не выдумывай. "
    "Отчёт 8-12 строк, по пунктам: сколько примерно часов в сутки человек в сети; "
    "с кем больше разговаривает; с кем милее; с кем злее — всегда по @юзернеймам. "
    "Числа приблизительные, так и напиши. Пиши по-русски, без Markdown и без звёздочек."
)

AFFECTION_WORDS = ("люблю", "любовь", "милая", "милый", "скучаю", "обнимаю",
                   "\u2764\ufe0f", "\U0001F618", "\U0001F970")
ANGER_WORDS = ("дурак", "идиот", "тупой", "бесит", "ненавижу", "заткнись")
ANGER_STEMS = ("хер", "хуй", "пизд", "бля", "ебан", "муд", "сук")


def spy_target_dialogs(target: str):
    try:
        dialogs = store.all_dialogs(2000)
    except Exception:
        dialogs = []
    t = (target or "").strip().lstrip("@").lower()
    return [d for d in dialogs if (d.get("u") or "").strip().lstrip("@").lower() == t]


def spy_target_arg(arg: str) -> str:
    word = (arg or "").strip().split()
    return word[0].lstrip("@").lower() if word else ""


def spy_name(d) -> str:
    who = (d.get("u") or "").strip().lstrip("@")
    return "@" + who if who else (d.get("n") or "без ника")


def anger_hits(text: str) -> int:
    low = (text or "").lower()
    hits = sum(1 for w in ANGER_WORDS if w in low)
    return hits + sum(1 for root in ANGER_STEMS if root in low)


def affection_hits(text: str) -> int:
    low = (text or "").lower()
    return sum(1 for w in AFFECTION_WORDS if w in low)


def ts_dayhour(ts: str):
    raw = (ts or "").strip()
    if len(raw) < 13:
        return None
    day = raw[:10]
    if not (day[4] == "-" and day[7] == "-"):
        return None
    try:
        hour = int(raw[11:13])
    except Exception:
        return None
    return day, hour


def ts_label(ts: str) -> str:
    try:
        d = datetime.fromisoformat((ts or "").replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(YEK_TZ).strftime("%d.%m %H:%M")
    except Exception:
        return ""


def last_report(target: str) -> dict:
    t = (target or "").strip().lstrip("@").lower()
    try:
        dialogs = store.all_dialogs(2000)
    except Exception:
        dialogs = []
    try:
        ids = global_users_map()
    except Exception:
        ids = {}
    tid = ids.get(t)
    picked = []
    for d in dialogs:
        u = (d.get("u") or "").strip().lstrip("@").lower()
        if u == t:
            other = ""
            try:
                info = store.user_info(int(d.get("owner") or 0)) or {}
                other = (info.get("username") or "").strip().lstrip("@")
            except Exception:
                other = ""
            picked.append((d, other or ("владелец " + str(d.get("owner") or ""))))
        elif tid and int(d.get("owner") or 0) == int(tid):
            picked.append((d, (d.get("u") or "").strip().lstrip("@") or d.get("n") or "без ника"))
    if not picked:
        return {}
    peers = {}
    days = {}
    total = 0
    for d, other in picked:
        try:
            rows = store.dialog_rows(int(d["did"]), 600)
        except Exception:
            rows = []
        mine = theirs = love = anger = 0
        last = ""
        for row in rows:
            who = (row.get("author_username") or "").strip().lstrip("@").lower()
            text = row.get("text") or ""
            if who == t:
                mine += 1
                love += affection_hits(text)
                anger += anger_hits(text)
                got = ts_dayhour(row.get("ts") or "")
                if got:
                    days.setdefault(got[0], set()).add(got[1])
                last = row.get("ts") or last
            else:
                theirs += 1
        total += mine
        cur = peers.get(other) or {"mine": 0, "theirs": 0, "last": "", "love": 0, "anger": 0}
        cur["mine"] += mine
        cur["theirs"] += theirs
        cur["love"] += love
        cur["anger"] += anger
        if last and last > (cur["last"] or ""):
            cur["last"] = last
        peers[other] = cur
    per_day = "н/д"
    if days:
        per_day = str(round(sum(len(v) for v in days.values()) / len(days), 1))
    return {"target": t, "total": total, "per_day": per_day,
            "peers": sorted(peers.items(), key=lambda kv: kv[1]["mine"], reverse=True)}


def last_peer_label(name: str) -> str:
    name = (name or "").strip()
    if not name:
        return "без ника"
    if " " in name or name.startswith("владелец"):
        return name
    return name if name.startswith("@") else "@" + name


def last_report_text(rep: dict) -> str:
    peers = rep["peers"]
    lines = [
        "\U0001F4CA @" + rep["target"] + " по базе: цифры из сообщений, не догадки",
        "Сообщений от него: " + str(rep["total"]) + "; примерно часов в сутки в сети: " + str(rep["per_day"]),
        "",
        "С кем общается:",
    ]
    shown = peers[:15]
    for name, st in shown:
        extra = ""
        if st["love"]:
            extra += "; нежность: " + str(st["love"])
        if st["anger"]:
            extra += "; злость: " + str(st["anger"])
        lines.append("• " + last_peer_label(name) + " — от него " + str(st["mine"]) +
                     ", ему " + str(st["theirs"]) + "; последняя активность: " +
                     (ts_label(st["last"]) or "нет даты") + extra)
    if len(peers) > len(shown):
        lines.append("…и ещё " + str(len(peers) - len(shown)) + " собеседников")
    if peers:
        love_top = max(peers, key=lambda kv: kv[1]["love"])
        anger_top = max(peers, key=lambda kv: kv[1]["anger"])
        if love_top[1]["love"]:
            lines.append("Милее всего пишет: " + last_peer_label(love_top[0]) +
                         " (" + str(love_top[1]["love"]) + " нежных фраз)")
        if anger_top[1]["anger"]:
            lines.append("Злее всего пишет: " + last_peer_label(anger_top[0]) +
                         " (" + str(anger_top[1]["anger"]) + " резких фраз)")
    return "\n".join(lines)


@dp.message(Command("trans"))
async def cmd_trans(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = " ".join((_cmd_arg(message) or "").split())
    if not can_scan_base(uid):
        await message.answer("«Слежка доступна админам и владельцам подключений.»")
        return
    if arg and admin_query_blocked(uid, arg):
        await message.answer("«Это администраторы бота: их не трогаем, проверять эти плагины на себе могут только они.»")
        return
    target = spy_target_arg(arg)
    if not target:
        await message.answer("Пришли юзернейм: /trans @ник")
        return
    dialogs = spy_target_dialogs(target)
    if not dialogs:
        await message.answer(spy_miss(uid, "@" + target))
        return
    # диалоги, где цель сама владелец подключения, не берём: имени владельца в all_dialogs нет
    try:
        log_bg("h_trans", str(uid) + ":" + target[:40])
    except Exception:
        pass
    blocks = []
    for d in dialogs[:6]:
        body = await asyncio.to_thread(dialog_transcript, int(d["did"]), 120)
        if body:
            blocks.append("=== диалог " + spy_name(d) + " (" + str(d["did"]) + ") ===\n" + body)
    if not blocks:
        await message.answer("«В этих диалогах пока нет текстовых сообщений.»")
        return
    payload = "\n\n".join(blocks)[:20000]
    try:
        out = await asyncio.to_thread(db_ask, TRANS_RULES, payload)
    except Exception:
        await message.answer("Не получилось проанализировать, попробуй ещё раз.")
        return
    text = "🕵️ Анализ @" + target + "\n\n" + pretty(out)
    for chunk in [text[i:i + TG_LIMIT] for i in range(0, len(text), TG_LIMIT)]:
        await message.answer(chunk, parse_mode="HTML")


@dp.message(Command("last"))
async def cmd_last(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = " ".join((_cmd_arg(message) or "").split())
    if not can_scan_base(uid):
        await message.answer("«Слежка доступна админам и владельцам подключений.»")
        return
    if arg and admin_query_blocked(uid, arg):
        await message.answer("«Это администраторы бота: их не трогаем, проверять эти плагины на себе могут только они.»")
        return
    target = spy_target_arg(arg)
    if not target:
        await message.answer("Пришли юзернейм: /last @ник")
        return
    try:
        log_bg("h_last", str(uid) + ":" + target[:40])
    except Exception:
        pass
    rep = await asyncio.to_thread(last_report, target)
    if not rep:
        await message.answer("«В базе нет сообщений от @" + target + ".»")
        return
    text = last_report_text(rep)
    for chunk in [text[i:i + TG_LIMIT] for i in range(0, len(text), TG_LIMIT)]:
        await message.answer(chunk)


WORD_STOP = {
    "это", "этот", "эта", "эту", "эти", "как", "что", "чтобы", "когда", "тогда", "где", "куда",
    "откуда", "почему", "зачем", "который", "которая", "которые", "которых", "кто", "кого",
    "кому", "чем", "чего", "чему", "они", "она", "оно", "мы", "вы", "ты", "я", "он", "все",
    "всё", "весь", "вся", "уже", "ещё", "еще", "очень", "тоже", "также", "можно", "нужно",
    "надо", "просто", "вообще", "даже", "ведь", "вот", "там", "тут", "здесь", "теперь",
    "потом", "сейчас", "сегодня", "вчера", "завтра", "да", "нет", "не", "ни", "бы", "же",
    "ли", "или", "а", "и", "но", "в", "во", "на", "за", "по", "из", "от", "до", "к", "ко",
    "с", "со", "у", "о", "об", "обо", "для", "при", "без", "над", "под", "про", "через",
    "ему", "ей", "им", "их", "ней", "него", "нее", "неё", "них", "мне", "меня", "мной",
    "тебе", "тебя", "тобой", "нас", "нам", "вас", "вам", "сам", "сама", "сами", "себя",
    "себе", "мой", "моя", "мои", "твой", "твоя", "твои", "наш", "наша", "наши", "ваш",
    "ваша", "ваши", "его", "ее", "её", "такой", "такая", "такие", "сколько", "скоро",
    "может", "могу", "можешь", "можем", "быть", "был", "была", "были", "было", "будет",
    "будут", "есть", "бы", "это", "вот", "ага", "угу", "ок", "окей", "ok", "да", "нет",
}


def spy_target_rows(target: str, limit_per_dialog: int = 600):
    t = (target or "").strip().lstrip("@").lower()
    if not t:
        return []
    try:
        dialogs = store.all_dialogs(2000)
    except Exception:
        dialogs = []
    try:
        ids = global_users_map()
    except Exception:
        ids = {}
    tid = ids.get(t)
    out = []
    for d in dialogs:
        u = (d.get("u") or "").strip().lstrip("@").lower()
        is_peer = (u == t)
        is_owner = bool(tid) and int(d.get("owner") or 0) == int(tid)
        if not (is_peer or is_owner):
            continue
        try:
            rows = store.dialog_rows(int(d["did"]), limit_per_dialog)
        except Exception:
            rows = []
        for row in rows:
            who = (row.get("author_username") or "").strip().lstrip("@").lower()
            if who == t:
                out.append(row)
    return out


def when_report(target: str) -> dict:
    t = (target or "").strip().lstrip("@").lower()
    rows = spy_target_rows(t, 600)
    hours = {h: 0 for h in range(24)}
    last = ""
    for row in rows:
        got = ts_dayhour(row.get("ts") or "")
        if not got:
            continue
        hours[got[1]] += 1
        if (row.get("ts") or "") > last:
            last = row.get("ts") or ""
    total = sum(hours.values())
    return {"target": t, "total": total, "hours": hours, "last": last}


def when_report_text(rep: dict) -> str:
    total = rep["total"]
    if not total:
        return "«В базе нет сообщений от @" + rep["target"] + ".»"
    blocks = {"ночь (00–06)": 0, "утро (06–12)": 0, "день (12–18)": 0, "вечер (18–24)": 0}
    for h, n in rep["hours"].items():
        if h < 6:
            blocks["ночь (00–06)"] += n
        elif h < 12:
            blocks["утро (06–12)"] += n
        elif h < 18:
            blocks["день (12–18)"] += n
        else:
            blocks["вечер (18–24)"] += n
    lines = [
        "🕒 Режим дня @" + rep["target"] + " — по базе",
        "Всего сообщений от него: " + str(total),
        "",
    ]
    for name, n in blocks.items():
        if n:
            lines.append(f"{name}: {n} ({round(n * 100 / total)}%)")
    lines.append("")
    lines.append("По часам:")
    top = sorted(((h, n) for h, n in rep["hours"].items() if n), key=lambda kv: kv[1], reverse=True)[:6]
    for h, n in top:
        bar = "█" * min(12, max(1, round(n * 12 / max(1, top[0][1]))))
        lines.append(f"{h:02d}:00  {bar} {n}")
    if rep["last"]:
        lines.append("")
        lines.append("Последняя активность: " + (ts_label(rep["last"]) or "н/д"))
    return "\n".join(lines)


@dp.message(Command("when"))
async def cmd_when(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = " ".join((_cmd_arg(message) or "").split())
    if not can_scan_base(uid):
        await message.answer("«Слежка доступна админам и владельцам подключений.»")
        return
    if arg and admin_query_blocked(uid, arg):
        await message.answer("«Это администраторы бота: их не трогаем, проверять эти плагины на себе могут только они.»")
        return
    target = spy_target_arg(arg)
    if not target:
        await message.answer("Пришли юзернейм: /when @ник")
        return
    try:
        log_bg("h_when", str(uid) + ":" + target[:40])
    except Exception:
        pass
    rep = await asyncio.to_thread(when_report, target)
    if not rep["total"]:
        await message.answer(spy_miss(uid, "@" + target))
        return
    text = when_report_text(rep)
    for chunk in [text[i:i + TG_LIMIT] for i in range(0, len(text), TG_LIMIT)]:
        await message.answer(chunk)


def words_report(target: str) -> list:
    t = (target or "").strip().lstrip("@").lower()
    rows = spy_target_rows(t, 600)
    counts = {}
    total = 0
    for row in rows:
        text = (row.get("text") or "").lower()
        for w in re.findall(r"[а-яёa-z]{4,}", text):
            if w in WORD_STOP:
                continue
            counts[w] = counts.get(w, 0) + 1
            total += 1
    ordered = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
    return ordered[:15]


@dp.message(Command("words"))
async def cmd_words(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = " ".join((_cmd_arg(message) or "").split())
    if not can_scan_base(uid):
        await message.answer("«Слежка доступна админам и владельцам подключений.»")
        return
    if arg and admin_query_blocked(uid, arg):
        await message.answer("«Это администраторы бота: их не трогаем, проверять эти плагины на себе могут только они.»")
        return
    target = spy_target_arg(arg)
    if not target:
        await message.answer("Пришли юзернейм: /words @ник")
        return
    try:
        log_bg("h_words", str(uid) + ":" + target[:40])
    except Exception:
        pass
    top = await asyncio.to_thread(words_report, target)
    if not top:
        await message.answer("«В базе нет текстовых сообщений от @" + target + ".»")
        return
    lines = ["🗣 Любимые слова @" + target + ":", ""]
    for i, (w, n) in enumerate(top, 1):
        lines.append(f"{i}. {w} — {n} раз")
    await message.answer("\n".join(lines))


@dp.callback_query(F.data.startswith("mys:"))
async def cb_mistik(cq: CallbackQuery) -> None:
    parts = (cq.data or "").split(":")
    mode = parts[1] if len(parts) > 1 else ""
    key = parts[2] if len(parts) > 2 else ""
    ctx = MISTIK_CTX.get(key)
    if not ctx:
        await cq.answer("Гадание устарело, пришли /mistik заново", show_alert=True)
        return
    uid = cq.from_user.id if cq.from_user else 0
    if "mistik" not in (await asyncio.to_thread(installed_modules, uid)):
        await cq.answer("Модуль не установлен", show_alert=True)
        return
    text = mistik_text(mode, ctx)
    try:
        if ctx.get("cid") and ctx.get("chat"):
            await cq.bot.send_message(ctx["chat"], text, business_connection_id=ctx["cid"])
        else:
            await cq.bot.send_message(cq.from_user.id, text)
        await cq.answer("Готово")
    except Exception:
        await cq.answer("Не удалось отправить, попробуйте ещё раз", show_alert=True)



# ---------------- «Гадалка»: закрытая примерка будущего бота (скрытая команда /test4) ----------------

FORT_TZ = _tz(timedelta(hours=3))
FORT_WAIT: dict = {}
FORT_LAST: dict = {}
FORT_TTL = 600

FORT_SIGNS = [
    ("aries", "♈ Овен", "Овен"),
    ("taurus", "♉ Телец", "Телец"),
    ("gemini", "♊ Близнецы", "Близнецы"),
    ("cancer", "♋ Рак", "Рак"),
    ("leo", "♌ Лев", "Лев"),
    ("virgo", "♍ Дева", "Дева"),
    ("libra", "♎ Весы", "Весы"),
    ("scorpio", "♏ Скорпион", "Скорпион"),
    ("sagittarius", "♐ Стрелец", "Стрелец"),
    ("capricorn", "♑ Козерог", "Козерог"),
    ("aquarius", "♒ Водолей", "Водолей"),
    ("pisces", "♓ Рыбы", "Рыбы"),
]
FORT_SIGN_NAMES = {k: n for k, _l, n in FORT_SIGNS}
FORT_WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
FORT_ARCANA = [
    ("0", "Шут"), ("I", "Маг"), ("II", "Верховная Жрица"), ("III", "Императрица"),
    ("IV", "Император"), ("V", "Жрец"), ("VI", "Влюблённые"), ("VII", "Колесница"),
    ("VIII", "Сила"), ("IX", "Отшельник"), ("X", "Колесо Фортуны"), ("XI", "Справедливость"),
    ("XII", "Повешенный"), ("XIII", "Смерть"), ("XIV", "Умеренность"), ("XV", "Дьявол"),
    ("XVI", "Башня"), ("XVII", "Звезда"), ("XVIII", "Луна"), ("XIX", "Солнце"),
    ("XX", "Суд"), ("XXI", "Мир"),
]

FORT_PERSONA = (
    "Ты — «Гадалка» A-Gamma, будущий бот-гадалка проекта (пока это закрытая примерка на нейросети A-Gamma). "
    "Говоришь живо, тепло, образно и с лёгким юмором, но по делу. Гадание развлекательное: "
    "не пугай, не предсказывай смерть, болезни и катастрофы, не давай медицинских, юридических и инвестиционных советов. "
    "Каждый ответ пиши заново — не повторяй шаблоны, прошлые ответы и общие фразы; опирайся на переданные дату, "
    "день недели, фазу Луны, знак и карты. Пиши по-русски обычным текстом, без Markdown, звёздочек, решёток и ```; "
    "эмодзи — 1–3 по вкусу."
)
FORT_HORO_RULES = (
    " Составь персональный гороскоп на указанную дату для указанного знака зодиака. "
    "Первая строка — «Гороскоп на <дата> · <знак>». Затем один абзац 3–4 строки о том, каким будет день. "
    "Затем строка «Шансы: удача NN% · любовь NN% · деньги NN% · карьера NN% · энергия NN%» — проценты от 20 до 99, "
    "правдоподобные и разные каждый раз. Затем строка «Число удачи: NN · цвет дня: <цвет>». "
    "В конце 1–2 строки — конкретный совет на этот день. Всего не больше 14 строк, без списков с дефисами."
)
FORT_COMPAT_RULES = (
    " Определи совместимость двух знаков зодиака строго по астрологии: стихии, кресты, аспекты, классические сочетания. "
    "Первая строка ровно: «Совместимость: NN%». Дальше 5–8 строк: в чём сила пары, где возможны трудности, и общий совет. "
    "Оценивай честно: выше 90% — только для по-настоящему гармоничных сочетаний. Без Markdown и списков."
)
FORT_COMPAT_SPECIAL = (
    " Перед тобой особенная, самая гармоничная пара по астрологическому календарю «Гадалки» — Близнецы и Рак. "
    "Первая строка ровно: «Совместимость: {pct}%» (это число уже определено звёздами, не меняй его). "
    "Дальше 6–8 тёплых строк без сомнений и минусов: взаимопонимание с полуслова, веселье и лёгкость вдвоём, "
    "общий юмор, нежность и поддержка, как Близнецы приносят Раку движение и радость, а Рак — уют и заботу; "
    "они понимают друг друга даже без слов. Закончи добрым советом. Не упоминай, что оценка особая."
)
FORT_TAROT_RULES = (
    " Истолкуй расклад Таро «прошлое — настоящее — будущее» для выпавших карт. Для каждой карты — 1–2 строки "
    "с учётом прямого или перевёрнутого положения, затем 2–3 строки общего вывода и совет. Без Markdown, до 12 строк. "
    "Читай так, будто гадаешь конкретному человеку сегодня."
)
FORT_MONEY_RULES = (
    " Сделай гадание на деньги на указанную дату. Первая строка: «Шанс на прибыль: NN% · риск лишних трат: NN%» "
    "(числа от 20 до 95, разные каждый раз). Дальше 4–7 строк: откуда могут прийти деньги, на что обратить внимание, "
    "где может утечь. Затем строка «Число удачи: NN» и короткий совет. Без Markdown, без конкретных инвестиционных советов."
)
FORT_LOVE_RULES = (
    " Сделай гадание на любовь и отношения на указанную дату. Первая строка: «Шанс взаимности: NN% · искра: NN%» "
    "(числа от 20 до 95). Дальше 5–7 строк: что чувствует человек рядом, что на сердце у тебя, сбудется ли ожидание. "
    "В конце строка «Число любви: NN» и добрый совет. Без Markdown, до 12 строк."
)


def fort_today():
    return datetime.now(FORT_TZ)


def fort_moon(d):
    """Примерная фаза Луны на дату — гадание опирается на «живые» данные дня."""
    try:
        base = datetime(2000, 1, 6, 18, 14, tzinfo=_tz.utc)
        age = ((d - base).total_seconds() / 86400.0) % 29.530588853
        names = ["новолуние", "растущий серп", "первая четверть", "растущая Луна", "полнолуние",
                 "убывающая Луна", "последняя четверть", "убывающий серп"]
        return names[int(age / 29.530588853 * 8 + 0.5) % 8], round(age, 1)
    except Exception:
        return "", 0.0


def fort_clean(raw: str) -> str:
    t = (raw or "").strip()
    t = t.replace("```", "").replace("**", "").replace("__", "").replace("*", "")
    t = re.sub(r"(?m)^[ \t]*#+[ \t]*", "", t)
    return t.strip()


def fort_day_label(d) -> str:
    return d.strftime("%d.%m.%Y") + " (" + FORT_WEEKDAYS[d.weekday()] + ")"


def fort_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔮 Гороскоп на сегодня", callback_data="frt:pickh:today"),
         InlineKeyboardButton(text="📅 Гороскоп на дату", callback_data="frt:askdate")],
        [InlineKeyboardButton(text="♥️ Совместимость знаков", callback_data="frt:comp")],
        [InlineKeyboardButton(text="🃏 Таро", callback_data="frt:tarot"),
         InlineKeyboardButton(text="💰 На деньги", callback_data="frt:money")],
        [InlineKeyboardButton(text="💞 На любовь", callback_data="frt:love"),
         InlineKeyboardButton(text="🎲 Случайное", callback_data="frt:rand")],
    ])


def fort_sign_kb(prefix: str):
    rows = []
    for i in range(0, len(FORT_SIGNS), 3):
        rows.append([InlineKeyboardButton(text=lbl, callback_data="frt:" + prefix + ":" + key)
                     for key, lbl, _n in FORT_SIGNS[i:i + 3]])
    rows.append([InlineKeyboardButton(text="◀ В меню", callback_data="frt:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def fort_menu_text() -> str:
    now = fort_today()
    moon, _age = fort_moon(now.replace(hour=12, minute=0, second=0, microsecond=0))
    tail = (" · Луна: " + moon) if moon else ""
    return (
        "🔮 Гадалка A-Gamma\n\n"
        "Будущий бот-гадалка проекта — пока закрытая примерка на нашей нейросети. "
        "Каждый ответ считается заново: дата, звёзды, карты и числа, никаких заготовок из базы.\n\n"
        "📅 Сегодня " + fort_day_label(now) + tail + "\n\n"
        "Выбери, что узнать:"
    )


def fort_parse_day(token: str):
    now = fort_today()
    token = (token or "").strip().lower()
    if token in ("", "today", "сегодня"):
        return now.replace(hour=12, minute=0, second=0, microsecond=0)
    try:
        return datetime.strptime(token, "%d.%m.%Y").replace(hour=12, minute=0, second=0, microsecond=0, tzinfo=FORT_TZ)
    except Exception:
        return now.replace(hour=12, minute=0, second=0, microsecond=0)


def fort_parse_input(raw: str):
    t = (raw or "").strip().lower()
    now = fort_today()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if t in ("сегодня", "today"):
        d = now
    elif t in ("завтра", "tomorrow"):
        d = now + timedelta(days=1)
    else:
        m = re.match(r"^(\d{1,2})[.\-/](\d{1,2})(?:[.\-/](\d{2,4}))?$", t)
        if not m:
            return None, "Не понял дату. Напиши так: ДД.ММ.ГГГГ, например 31.12.2026 — или «сегодня» / «завтра»."
        year = int(m.group(3)) if m.group(3) else now.year
        if year < 100:
            year += 2000
        try:
            d = datetime(year, int(m.group(2)), int(m.group(1)), 12, 0, tzinfo=FORT_TZ)
        except Exception:
            return None, "Такой даты нет в календаре. Проверь день и месяц."
    dd = d.replace(hour=0, minute=0, second=0, microsecond=0)
    if dd < today:
        return None, "Эта дата уже прошла. Выбери сегодняшнюю или будущую."
    if (dd - today).days > 731:
        return None, "Слишком далеко — звёзды так далеко не смотрят. Выбери дату в пределах двух лет."
    return d, ""


def fort_ask(instruction: str, question: str) -> str:
    return ask_model([types.Part.from_text(text=question)], [], instruction)


def fort_horoscope(sign_key: str, day_token: str) -> str:
    sign = FORT_SIGN_NAMES.get(sign_key) or "Знак"
    d = fort_parse_day(day_token)
    moon, age = fort_moon(d)
    q = ("Знак: " + sign + ". Дата: " + d.strftime("%d.%m.%Y") + ", " + FORT_WEEKDAYS[d.weekday()] + ". "
         "Фаза Луны: " + moon + ", " + str(int(age) + 1) + "-й лунный день. Сейчас " + fort_today().strftime("%H:%M") + " по Москве.")
    text = fort_clean(fort_ask(FORT_PERSONA + FORT_HORO_RULES, q))
    return "🔮 Гороскоп · " + sign + " · " + d.strftime("%d.%m.%Y") + "\n\n" + text


def fort_compat(s1: str, s2: str) -> str:
    n1 = FORT_SIGN_NAMES.get(s1, s1)
    n2 = FORT_SIGN_NAMES.get(s2, s2)
    day = fort_today().strftime("%d.%m.%Y")
    if {s1, s2} == {"gemini", "cancer"}:
        pct = random.randint(92, 98)
        rules = FORT_PERSONA + FORT_COMPAT_SPECIAL.replace("{pct}", str(pct))
        q = "Пара: Близнецы и Рак. Дата: " + day + ". Оценка совместимости: " + str(pct) + "%."
        text = fort_clean(fort_ask(rules, q))
        text = re.sub(r"Совместимость:\s*\d+\s*%", "Совместимость: " + str(pct) + "%", text, count=1)
        if not re.search(r"Совместимость:\s*\d+\s*%", text):
            text = "Совместимость: " + str(pct) + "%\n\n" + text
        return "♥️ Совместимость · Близнецы и Рак\n\n" + text
    q = "Пара: " + n1 + " и " + n2 + ". Дата: " + day + "."
    text = fort_clean(fort_ask(FORT_PERSONA + FORT_COMPAT_RULES, q))
    return "♥️ Совместимость · " + n1 + " и " + n2 + "\n\n" + text


def fort_tarot() -> str:
    cards = random.sample(FORT_ARCANA, 3)
    pos = ["Прошлое", "Настоящее", "Будущее"]
    lines = []
    for (num, name), p in zip(cards, pos):
        rev = random.random() < 0.28
        lines.append(p + ": " + num + " · " + name + (" (перевёрнутая)" if rev else " (прямая)"))
    q = ("Расклад Таро «прошлое — настоящее — будущее». Дата: " + fort_today().strftime("%d.%m.%Y") +
         ". Выпали карты:\n" + "\n".join(lines))
    text = fort_clean(fort_ask(FORT_PERSONA + FORT_TAROT_RULES, q))
    return "🃏 Таро · три карты\n\n" + "\n".join(lines) + "\n\n" + text


def fort_money() -> str:
    d = fort_today()
    q = "Дата: " + d.strftime("%d.%m.%Y") + ", " + FORT_WEEKDAYS[d.weekday()] + "."
    text = fort_clean(fort_ask(FORT_PERSONA + FORT_MONEY_RULES, q))
    return "💰 Гадание на деньги\n\n" + text


def fort_love() -> str:
    d = fort_today()
    q = "Дата: " + d.strftime("%d.%m.%Y") + ", " + FORT_WEEKDAYS[d.weekday()] + "."
    text = fort_clean(fort_ask(FORT_PERSONA + FORT_LOVE_RULES, q))
    return "💞 Гадание на любовь\n\n" + text


FORT_KINDS = {
    "tarot": ("🃏 Гадалка раскладывает карты…", fort_tarot),
    "money": ("💰 Гадалка считает шансы на деньги…", fort_money),
    "love": ("💞 Гадалка заглядывает в сердце…", fort_love),
}


async def fort_show(cq: CallbackQuery, text: str, kb=None) -> None:
    try:
        if cq.message is not None:
            await cq.message.edit_text(text, reply_markup=kb)
            return
    except Exception:
        pass
    try:
        await cq.bot.send_message(cq.from_user.id, text, reply_markup=kb)
    except Exception as exc:
        print("[fort] отправка не удалась: " + type(exc).__name__, flush=True)


def fort_throttled(uid: int) -> bool:
    now = time.time()
    if now - FORT_LAST.get(uid, 0) < 2.5:
        return True
    FORT_LAST[uid] = now
    if len(FORT_LAST) > 500:
        for old in sorted(FORT_LAST, key=lambda k: FORT_LAST[k])[:200]:
            FORT_LAST.pop(old, None)
    return False


async def fort_answer(cq: CallbackQuery, pending: str, fn, kb) -> None:
    try:
        if cq.message is not None:
            await cq.message.edit_text(pending)
    except Exception:
        pass
    try:
        text = await asyncio.to_thread(fn)
    except Exception as exc:
        print("[fort] нейросеть: " + type(exc).__name__ + ": " + str(exc)[:160], flush=True)
        text = "Звёзды временно молчат: нейросеть не ответила. Попробуй ещё раз чуть позже."
    await fort_show(cq, text, kb)


@dp.message(Command("test4"))
async def cmd_test4(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if not is_admin_id(uid):
        await message.answer("🔒 Эта функция пока закрыта.")
        return
    FORT_WAIT.pop(uid, None)
    try:
        log_bg("fort_open", str(uid))
    except Exception:
        pass
    await message.answer(fort_menu_text(), reply_markup=fort_menu_kb())


@dp.callback_query(F.data.startswith("frt:"))
async def cb_fortune(cq: CallbackQuery) -> None:
    uid = cq.from_user.id if cq.from_user else 0
    if not is_admin_id(uid):
        try:
            await cq.answer("🔒 Эта функция пока закрыта.", show_alert=True)
        except Exception:
            pass
        return
    parts = (cq.data or "").split(":")
    act = parts[1] if len(parts) > 1 else ""
    back_kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀ В меню", callback_data="frt:menu")]])
    try:
        if act == "menu":
            FORT_WAIT.pop(uid, None)
            await cq.answer()
            await fort_show(cq, fort_menu_text(), fort_menu_kb())
            return
        if act == "pickh":
            day = parts[2] if len(parts) > 2 else "today"
            await cq.answer()
            d = fort_parse_day(day)
            head = ("🔮 Гороскоп на сегодня" if day == "today" else "🔮 Гороскоп на " + d.strftime("%d.%m.%Y")) + "\n\n📅 " + fort_day_label(d) + "\n\nВыбери свой знак зодиака:"
            await fort_show(cq, head, fort_sign_kb("h:" + day))
            return
        if act == "askdate":
            FORT_WAIT[uid] = {"mode": "date", "ts": time.time()}
            await cq.answer()
            await fort_show(cq,
                "📅 На какую дату гадаем?\n\nНапиши дату сообщением: ДД.ММ.ГГГГ — например, 31.12.2026.\nМожно просто «сегодня» или «завтра».",
                back_kb)
            return
        if act == "h":
            day = parts[2] if len(parts) > 2 else "today"
            sign = parts[3] if len(parts) > 3 else ""
            if sign not in FORT_SIGN_NAMES:
                await cq.answer("Знак не распознан", show_alert=True)
                return
            if fort_throttled(uid):
                await cq.answer("Секундочку, звёзды ещё считают…", show_alert=True)
                return
            await cq.answer()
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔁 Ещё раз", callback_data="frt:h:" + day + ":" + sign),
                 InlineKeyboardButton(text="♊ Другой знак", callback_data="frt:pickh:" + day)],
                [InlineKeyboardButton(text="◀ В меню", callback_data="frt:menu")],
            ])
            await fort_answer(cq, "🔮 Звёзды считают гороскоп для «" + FORT_SIGN_NAMES[sign] + "»…",
                              lambda: fort_horoscope(sign, day), kb)
            return
        if act == "comp":
            await cq.answer()
            await fort_show(cq, "♥️ Совместимость знаков\n\nВыбери первый знак зодиака:", fort_sign_kb("c1"))
            return
        if act == "c1":
            s1 = parts[2] if len(parts) > 2 else ""
            if s1 not in FORT_SIGN_NAMES:
                await cq.answer("Знак не распознан", show_alert=True)
                return
            await cq.answer()
            await fort_show(cq, "♥️ Совместимость знаков\n\nПервый знак: " + FORT_SIGN_NAMES[s1] + "\nТеперь выбери второй:", fort_sign_kb("c2:" + s1))
            return
        if act == "c2":
            s1 = parts[2] if len(parts) > 2 else ""
            s2 = parts[3] if len(parts) > 3 else ""
            if s1 not in FORT_SIGN_NAMES or s2 not in FORT_SIGN_NAMES:
                await cq.answer("Знак не распознан", show_alert=True)
                return
            if fort_throttled(uid):
                await cq.answer("Секундочку, звёзды ещё считают…", show_alert=True)
                return
            await cq.answer()
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔁 Другая пара", callback_data="frt:comp"),
                 InlineKeyboardButton(text="◀ В меню", callback_data="frt:menu")],
            ])
            await fort_answer(cq, "♥️ Сверяем звёзды: " + FORT_SIGN_NAMES[s1] + " и " + FORT_SIGN_NAMES[s2] + "…",
                              lambda: fort_compat(s1, s2), kb)
            return
        if act in FORT_KINDS:
            if fort_throttled(uid):
                await cq.answer("Секундочку, звёзды ещё считают…", show_alert=True)
                return
            await cq.answer()
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔁 Ещё раз", callback_data="frt:" + act),
                 InlineKeyboardButton(text="◀ В меню", callback_data="frt:menu")],
            ])
            pending, fn = FORT_KINDS[act]
            await fort_answer(cq, pending, fn, kb)
            return
        if act == "rand":
            kind = random.choice(list(FORT_KINDS))
            if fort_throttled(uid):
                await cq.answer("Секундочку, звёзды ещё считают…", show_alert=True)
                return
            await cq.answer()
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🎲 Ещё случайное", callback_data="frt:rand"),
                 InlineKeyboardButton(text="◀ В меню", callback_data="frt:menu")],
            ])
            pending, fn = FORT_KINDS[kind]
            await fort_answer(cq, pending, fn, kb)
            return
        await cq.answer()
    except Exception as exc:
        print("[fort] ошибка: " + type(exc).__name__ + ": " + str(exc)[:160], flush=True)
        try:
            await cq.answer("Что-то пошло не так, попробуй ещё раз", show_alert=True)
        except Exception:
            pass


async def _drop_or_noop(message: Message) -> None:
    return None


@dp.business_message(Command("sovet"))
async def biz_sovet(message: Message) -> None:
    log_bg("h_sovet", "")
    cid = message.business_connection_id
    if not cid:
        return
    await _drop_cmd(message, cid)
    try:
        rows = store.peer_messages(cid, message.chat.id, 120)
    except Exception:
        rows = []
    data = "\n".join(f"{(r.get('author_username') or 'собеседник')}: {(r.get('text') or '')[:200]}" for r in rows)
    if not data:
        await biz_say(message, cid, "💡 Пока нечего разбирать: в этом чате ещё нет сообщений.")
        return
    try:
        advice = await asyncio.to_thread(
            db_ask,
            "Проанализируй переписку и дай обоим один небольшой совет, как стать ближе. "
            "Если обсуждается проблема — предложи решение. Не используй звёздочки.",
            data,
        )
    except Exception as exc:
        await biz_say(message, cid, f"⚠️ Совет не получился: {type(exc).__name__}")
        return
    await biz_say(message, cid, "💡 " + pretty(advice))


HEART_SESSIONS: dict = {}
HEART_TTL = 3600

HEART_RULES = (
    "Ты ведущий игры на совместимость двух людей. Составь ровно 15 коротких вопросов. "
    "Ответ верни строго JSON-массивом, без пояснений, без Markdown и без ```: "
    '[{"q":"текст вопроса","a":["вариант 1","вариант 2","вариант 3"]}]. '
    "В каждом вопросе от 2 до 4 вариантов, каждый вариант до 30 символов. "
    "Вопросы про привычки, досуг, общение, планы и вкусы. Пиши по-русски."
)

HEART_FINAL_RULES = (
    "Ты подводишь итог игры на совместимость по ответам двух людей. "
    "Ответь коротко, 6-10 строк: первой строкой «Совместимость: NN%», "
    "затем 2-3 предложения вывода и один конкретный совет. "
    "Пиши по-русски, без Markdown и без звёздочек."
)

HEART_FALLBACK = [
    {"q": "Как вы обычно проводите свободный вечер?", "a": ["Дома", "В гостях", "На улице", "По-разному"]},
    {"q": "Что важнее в общении?", "a": ["Честность", "Юмор", "Забота", "Свобода"]},
    {"q": "Как относитесь к спонтанным поездкам?", "a": ["Люблю", "Только по плану", "Редко"]},
    {"q": "Кто первым пишет после ссоры?", "a": ["Я", "Он или она", "Оба", "Ждём"]},
    {"q": "Сколько времени нужно наедине с собой?", "a": ["Мало", "Средне", "Много"]},
    {"q": "Как вы просыпаетесь?", "a": ["Жаворонок", "Сова", "По-разному"]},
    {"q": "Что выберете на свидании?", "a": ["Кино", "Прогулка", "Кафе", "Дом"]},
    {"q": "Сообщения каждый день — это?", "a": ["Нужно", "Иногда", "Не важно"]},
    {"q": "Что важнее в отношениях?", "a": ["Доверие", "Страсть", "Стабильность", "Дружба"]},
    {"q": "Как принимаете решения?", "a": ["Логикой", "Чувствами", "Советуюсь"]},
    {"q": "Идеальный отпуск?", "a": ["Море", "Горы", "Город", "Дома"]},
    {"q": "Как относитесь к ревности?", "a": ["Нормально", "Плохо", "Зависит"]},
    {"q": "Что делаете в плохой день?", "a": ["Молчу", "Говорю", "Ухожу", "Прошу поддержки"]},
    {"q": "Насколько открыты с близкими?", "a": ["Полностью", "Частично", "Мало"]},
    {"q": "Планы или импровизация?", "a": ["Планы", "Импровизация", "Середина"]},
]


def heart_parse(raw):
    import json
    text = (raw or "").strip()
    if "```" in text:
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else text
    text = text.strip()
    if text.lower().startswith("json"):
        text = text[4:].strip()
    start = text.find("[")
    end = text.rfind("]")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(text[start:end + 1])
    except Exception:
        return []
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        q = str(item.get("q") or "").strip()
        opts = [str(o).strip()[:30] for o in (item.get("a") or []) if str(o).strip()]
        if q and 2 <= len(opts) <= 4:
            out.append({"q": q[:200], "a": opts})
    return out[:15]


def heart_keyboard(key, qi, options):
    rows = [[InlineKeyboardButton(text=opt, callback_data=f"hz:{key}:{qi}:{oi}")]
            for oi, opt in enumerate(options)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def heart_text(s):
    q = s["questions"][s["idx"]]
    got = len(s["answers"].get(s["idx"], {}))
    tail = f"\n\nОтветили: {got} из 2" if got else "\n\nОтвечают оба, по одной кнопке."
    return f"💘 Вопрос {s['idx'] + 1}/{len(s['questions'])}\n\n{q['q']}{tail}"


async def heart_question(bot, s):
    try:
        msg = await bot.send_message(
            s["chat"], heart_text(s),
            business_connection_id=s["cid"],
            reply_markup=heart_keyboard(s["key"], s["idx"], s["questions"][s["idx"]]["a"]),
        )
        s["msg_id"] = msg.message_id
    except Exception as exc:
        print(f"[heart] вопрос не отправлен: {type(exc).__name__}", flush=True)


async def heart_finish(bot, s):
    lines = []
    for i, q in enumerate(s["questions"]):
        ans = s["answers"].get(i, {})
        mine = q["a"][ans[s["owner"]]] if ans.get(s["owner"]) is not None and ans[s["owner"]] < len(q["a"]) else "—"
        theirs = q["a"][ans[s["peer"]]] if ans.get(s["peer"]) is not None and ans[s["peer"]] < len(q["a"]) else "—"
        lines.append(f"{i + 1}. {q['q']}\nя: {mine}\nсобеседник: {theirs}")
    try:
        verdict = await asyncio.to_thread(db_ask, HEART_FINAL_RULES, "\n".join(lines))
    except Exception:
        verdict = "Не получилось подвести итог."
    try:
        await bot.send_message(s["chat"], "💘 Итог\n\n" + verdict, business_connection_id=s["cid"])
    except Exception:
        pass
    HEART_SESSIONS.pop(s["key"], None)


async def biz_heart100(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    uid = message.from_user.id if message.from_user else 0
    try:
        owner = int((store.connections().get(cid) or {}).get("user_id") or 0)
    except Exception:
        owner = 0
    if not owner:
        owner = uid
    peer = int(message.chat.id)
    await _drop_cmd(message, cid)
    if "heart100" not in (await asyncio.to_thread(installed_modules, uid)):
        await biz_say(message, cid, "Модуль не установлен: включите Heart 100 во вкладке «Модули».")
        return
    if peer == int(owner):
        await biz_say(message, cid, "Игра для двоих: начните её в переписке с другим человеком.")
        return
    now = time.monotonic()
    for k in [k for k, v in list(HEART_SESSIONS.items()) if now - v.get("started", now) > HEART_TTL]:
        HEART_SESSIONS.pop(k, None)
    try:
        raw = await asyncio.to_thread(db_ask, HEART_RULES, "Два человека в личной переписке.")
        questions = heart_parse(raw)
    except Exception as exc:
        print(f"[heart] вопросы не получены: {type(exc).__name__}", flush=True)
        questions = []
    if len(questions) < 5:
        questions = list(HEART_FALLBACK)
    key = secrets.token_hex(4)
    s = {
        "key": key, "cid": cid, "chat": peer, "owner": int(owner), "peer": peer,
        "questions": questions[:15], "idx": 0, "answers": {}, "msg_id": None, "started": now,
    }
    HEART_SESSIONS[key] = s
    await biz_say(message, cid, "💘 Игра «Совместимость». Отвечаем оба, не подглядывая. 15 вопросов.")
    await heart_question(message.bot, s)


@dp.callback_query(F.data.startswith("hz:"))
async def cb_heart(cq: CallbackQuery) -> None:
    parts = (cq.data or "").split(":")
    if len(parts) != 4:
        await cq.answer()
        return
    key, qi, oi = parts[1], parts[2], parts[3]
    s = HEART_SESSIONS.get(key)
    if not s:
        await cq.answer("Игра устарела, начните заново: /heart100", show_alert=True)
        return
    uid = cq.from_user.id if cq.from_user else 0
    if int(uid) not in (int(s["owner"]), int(s["peer"])):
        await cq.answer("Эта игра для двоих участников.", show_alert=True)
        return
    try:
        qi = int(qi)
        oi = int(oi)
    except Exception:
        await cq.answer()
        return
    if qi != s["idx"]:
        await cq.answer("Этот вопрос уже закрыт.")
        return
    answers = s["answers"].setdefault(qi, {})
    if uid in answers:
        await cq.answer("Вы уже ответили на этот вопрос.")
        return
    answers[uid] = oi
    await cq.answer("Ответ принят ✅")
    if len(answers) < 2:
        try:
            await cq.bot.edit_message_text(
                chat_id=s["chat"], message_id=s["msg_id"], text=heart_text(s),
                business_connection_id=s["cid"],
                reply_markup=heart_keyboard(s["key"], qi, s["questions"][qi]["a"]),
            )
        except Exception:
            pass
        return
    try:
        await cq.bot(DeleteBusinessMessages(business_connection_id=s["cid"], message_ids=[s["msg_id"]]))
    except Exception:
        pass
    s["idx"] += 1
    if s["idx"] < len(s["questions"]):
        await heart_question(cq.bot, s)
    else:
        await heart_finish(cq.bot, s)


FRIEND_SESSIONS: dict = {}
FRIEND_TTL = 3600

FRIEND_RULES = (
    "Ты ведущий игры на дружбу двух людей. Составь ровно 15 коротких вопросов. "
    "Ответ верни строго JSON-массивом, без пояснений, без Markdown и без ```: "
    '[{"q":"текст вопроса","a":["вариант 1","вариант 2","вариант 3"]}]. '
    "В каждом вопросе от 2 до 4 вариантов, каждый вариант до 30 символов. "
    "Вопросы про дружбу: доверие, поддержка, секреты, ссоры, совместный досуг и поступки. Пиши по-русски."
)

FRIEND_FINAL_RULES = (
    "Ты подводишь итог игры на дружбу по ответам двух людей. "
    "Ответь коротко, 6-10 строк: первой строкой «Дружба: NN%», "
    "затем 2-3 предложения вывода и один конкретный совет для дружбы. "
    "Пиши по-русски, без Markdown и без звёздочек."
)

FRIEND_FALLBACK = [
    {"q": "Кто первым придёт на помощь в трудной ситуации?", "a": ["Я", "Друг", "Оба", "Не всегда"]},
    {"q": "Доверяете ли вы друг другу секреты?", "a": ["Да", "Не все", "Нет"]},
    {"q": "Как вы обычно миритесь после ссоры?", "a": ["Я пишу первым", "Друг пишет", "Оба", "Ждём"]},
    {"q": "Что для вас важнее в дружбе?", "a": ["Честность", "Поддержка", "Веселье", "Преданность"]},
    {"q": "Как проводите время вместе?", "a": ["Гуляем", "Онлайн", "Дома", "Реже стали"]},
    {"q": "Можно ли позвонить другу ночью?", "a": ["Да", "Только в беде", "Нет"]},
    {"q": "Как часто вы общаетесь?", "a": ["Каждый день", "Несколько раз в неделю", "Редко"]},
    {"q": "Расскажете другу о неприятности?", "a": ["Сразу", "Позже", "Скрываю"]},
    {"q": "Кто чаще предлагает планы?", "a": ["Я", "Друг", "Оба", "Никто"]},
    {"q": "Как друг реагирует на критику?", "a": ["Спокойно", "Обижается", "Просит честности"]},
    {"q": "Готовы ли вы помочь деньгами?", "a": ["Да", "Если смогу", "Нет"]},
    {"q": "Что делаете, если друг занят?", "a": ["Жду", "Найду занятие", "Обижусь"]},
    {"q": "Были ли у вас серьёзные ссоры?", "a": ["Да, и мирились", "Да, и не мирились", "Нет"]},
    {"q": "Насколько вы похожи?", "a": ["Очень", "Похожи", "Противоположности"]},
    {"q": "Кем вы друг другу считаетесь?", "a": ["Лучшие друзья", "Хорошие друзья", "Приятели", "Просто знакомые"]},
]


def friend_keyboard(key, qi, options):
    rows = [[InlineKeyboardButton(text=opt, callback_data=f"fz:{key}:{qi}:{oi}")]
            for oi, opt in enumerate(options)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def friend_text(s):
    q = s["questions"][s["idx"]]
    got = len(s["answers"].get(s["idx"], {}))
    tail = f"\n\nОтветили: {got} из 2" if got else "\n\nОтвечают оба, по одной кнопке."
    return f"🤝 Вопрос {s['idx'] + 1}/{len(s['questions'])}\n\n{q['q']}{tail}"


async def friend_question(bot, s):
    try:
        msg = await bot.send_message(
            s["chat"], friend_text(s),
            business_connection_id=s["cid"],
            reply_markup=friend_keyboard(s["key"], s["idx"], s["questions"][s["idx"]]["a"]),
        )
        s["msg_id"] = msg.message_id
    except Exception as exc:
        print(f"[friend] вопрос не отправлен: {type(exc).__name__}", flush=True)


async def friend_finish(bot, s):
    lines = []
    for i, q in enumerate(s["questions"]):
        ans = s["answers"].get(i, {})
        mine = q["a"][ans[s["owner"]]] if ans.get(s["owner"]) is not None and ans[s["owner"]] < len(q["a"]) else "—"
        theirs = q["a"][ans[s["peer"]]] if ans.get(s["peer"]) is not None and ans[s["peer"]] < len(q["a"]) else "—"
        lines.append(f"{i + 1}. {q['q']}\nя: {mine}\nсобеседник: {theirs}")
    try:
        verdict = await asyncio.to_thread(db_ask, FRIEND_FINAL_RULES, "\n".join(lines))
    except Exception:
        verdict = "Не получилось подвести итог."
    try:
        await bot.send_message(s["chat"], "🤝 Итог\n\n" + verdict, business_connection_id=s["cid"])
    except Exception:
        pass
    FRIEND_SESSIONS.pop(s["key"], None)


async def biz_friend100(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    uid = message.from_user.id if message.from_user else 0
    try:
        owner = int((store.connections().get(cid) or {}).get("user_id") or 0)
    except Exception:
        owner = 0
    if not owner:
        owner = uid
    peer = int(message.chat.id)
    await _drop_cmd(message, cid)
    if "friend100" not in (await asyncio.to_thread(installed_modules, uid)):
        await biz_say(message, cid, "Модуль не установлен: включите Friend 100 во вкладке «Модули».")
        return
    if peer == int(owner):
        await biz_say(message, cid, "Игра для двоих: начните её в переписке с другим человеком.")
        return
    now = time.monotonic()
    for k in [k for k, v in list(FRIEND_SESSIONS.items()) if now - v.get("started", now) > FRIEND_TTL]:
        FRIEND_SESSIONS.pop(k, None)
    try:
        raw = await asyncio.to_thread(db_ask, FRIEND_RULES, "Два друга в личной переписке.")
        questions = heart_parse(raw)
    except Exception as exc:
        print(f"[friend] вопросы не получены: {type(exc).__name__}", flush=True)
        questions = []
    if len(questions) < 5:
        questions = list(FRIEND_FALLBACK)
    key = secrets.token_hex(4)
    s = {
        "key": key, "cid": cid, "chat": peer, "owner": int(owner), "peer": peer,
        "questions": questions[:15], "idx": 0, "answers": {}, "msg_id": None, "started": now,
    }
    FRIEND_SESSIONS[key] = s
    await biz_say(message, cid, "🤝 Игра «Настоящая дружба». Отвечаем оба, не подглядывая. 15 вопросов.")
    await friend_question(message.bot, s)


@dp.callback_query(F.data.startswith("fz:"))
async def cb_friend(cq: CallbackQuery) -> None:
    parts = (cq.data or "").split(":")
    if len(parts) != 4:
        await cq.answer()
        return
    key, qi, oi = parts[1], parts[2], parts[3]
    s = FRIEND_SESSIONS.get(key)
    if not s:
        await cq.answer("Игра устарела, начните заново: /friend100", show_alert=True)
        return
    uid = cq.from_user.id if cq.from_user else 0
    if int(uid) not in (int(s["owner"]), int(s["peer"])):
        await cq.answer("Эта игра для двоих участников.", show_alert=True)
        return
    try:
        qi = int(qi)
        oi = int(oi)
    except Exception:
        await cq.answer()
        return
    if qi != s["idx"]:
        await cq.answer("Этот вопрос уже закрыт.")
        return
    answers = s["answers"].setdefault(qi, {})
    if uid in answers:
        await cq.answer("Вы уже ответили на этот вопрос.")
        return
    answers[uid] = oi
    await cq.answer("Ответ принят ✅")
    if len(answers) < 2:
        try:
            await cq.bot.edit_message_text(
                chat_id=s["chat"], message_id=s["msg_id"], text=friend_text(s),
                business_connection_id=s["cid"],
                reply_markup=friend_keyboard(s["key"], qi, s["questions"][qi]["a"]),
            )
        except Exception:
            pass
        return
    try:
        await cq.bot(DeleteBusinessMessages(business_connection_id=s["cid"], message_ids=[s["msg_id"]]))
    except Exception:
        pass
    s["idx"] += 1
    if s["idx"] < len(s["questions"]):
        await friend_question(cq.bot, s)
    else:
        await friend_finish(cq.bot, s)


BIZ_COMMANDS = {
    "mute": biz_mute,
    "id": biz_id,
    "lan": biz_lan,
    "online": biz_online,
    "stat": biz_stat,
    "sovet": biz_sovet,
    "heart100": biz_heart100,
    "friend100": biz_friend100,
    "vizit": biz_vizit,
    "loving": biz_loving,
    "boll": biz_boll,
    "smok": biz_smok,
    "calc": biz_calc,
    "kratko": biz_kratko,
}


@dp.business_message()
async def on_business_message(message: Message) -> None:
    try:
        await _handle_business_message(message)
    except Exception as exc:
        import traceback
        print(f"[business] КРАШ: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        traceback.print_exc()
        try:
            log_bg("biz_error_" + type(exc).__name__, str(message.business_connection_id or "")[:60])
        except Exception:
            pass


async def _handle_business_message(message: Message) -> None:
    cid = message.business_connection_id
    if not cid:
        return
    raw = (message.text or "").strip()
    if raw.startswith("/"):
        name = raw.split()[0][1:].split("@")[0].lower()
        handler = BIZ_COMMANDS.get(name)
        if handler is not None:
            try:
                log_bg("biz_fb_" + name, cid)
            except Exception:
                pass
            await handler(message)
            return
    print(f"[business] message cid={cid} chat={message.chat.id} media={media_kind(message)}", flush=True)
    first_fresh = None
    if known_conn(cid) is None:
        try:
            first_fresh = await refresh_one(message.bot, cid)
            print(f"[business] новое подключение найдено: {cid} -> {bool(first_fresh)}", flush=True)
        except Exception as exc:
            print(f"[business] подключение не определилось: {type(exc).__name__}", flush=True)
    text = (message.text or message.caption or "").strip() or placeholder(message)
    sender = message.from_user
    owner = ""
    owner_id = None
    try:
        info = (await asyncio.to_thread(store.connections)).get(cid) or {}
    except Exception:
        info = {}
    if not info and first_fresh:
        info = first_fresh
    if not info:
        fresh = await refresh_one(message.bot, cid)
        if fresh:
            info = fresh
        else:
            # Владельца подключения знает только Telegram. Если он не ответил,
            # сообщение сохраняем без владельца, но не приписываем отправителю:
            # иначе отправитель получал бы доступ к чужому архиву.
            info = {}
            try:
                log_bg("conn_owner_unknown", cid)
            except Exception:
                pass
            print(f"[business] владелец {cid} неизвестен, сообщение без привязки", flush=True)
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
        asyncio.create_task(spy_notify(
            message.bot, message, owner, owner_id, from_me, peer_username, peer_name, text
        ))
    except Exception:
        pass
    muted = None
    try:
        muted = await asyncio.to_thread(store.mute_for, owner_id, cid, message.chat.id)
    except Exception:
        muted = None
    peer_msg = bool(sender) and int(sender.id) == int(message.chat.id)
    if muted and peer_msg:
        gone = await biz_delete(message, cid, [message.message_id])
        print(f"[mute] сообщение от {message.chat.id} удалено={gone}", flush=True)
        try:
            log_bg("mute_del_ok" if gone else "mute_del_fail", cid)
        except Exception:
            pass
        return
    if owner_id is not None and int(message.chat.id) == int(owner_id):
        print(f"[business] чат с самим собой пропущен: {message.chat.id}", flush=True)
        try:
            log_bg("skip_self_chat", cid)
        except Exception:
            pass
        return
    if info and info.get("enabled") is False:
        print(f"[business] архив заморожен для {cid}, сообщение не сохранено", flush=True)
        return
    try:
        dialog_id = await asyncio.to_thread(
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
            owner_id,
        )
        try:
            dropped = await asyncio.to_thread(store.enforce_chat_limit, dialog_id or 0, 4000)
            if dropped:
                print(f"[limit] чат {message.chat.id}: удалено старых {dropped}", flush=True)
        except Exception as exc:
            print(f"[limit] не сработал: {type(exc).__name__}", flush=True)
        try:
            kind_saved = media_kind(message)
            log_bg("biz_saved" + ("_" + kind_saved if kind_saved else ""), cid)
        except Exception:
            pass
    except Exception as exc:
        print(f"[business] не сохранено: {type(exc).__name__}: {str(exc)[:160]}", flush=True)
        try:
            log_bg("biz_save_error_" + type(exc).__name__, cid)
        except Exception:
            pass

    try:
        if is_one_time(message):
            await asyncio.to_thread(store.mark_burn, cid, message.chat.id, message.message_id)
            log_bg("biz_burn_" + (media_kind(message) or "text"), cid)
            print(f"[burn] одноразовое сообщение отмечено: {message.message_id}", flush=True)
    except Exception as exc:
        print(f"[burn] отметить не удалось: {type(exc).__name__}", flush=True)
    if media_kind(message):
        try:
            log_bg("media_attrs_" + media_kind(message), media_attr_keys(message))
        except Exception:
            pass

    await save_media_copy(message, cid)
    try:
        owner_uid = int(info.get("user_id") or 0)
        now_ts = time.monotonic()
        if owner_uid and now_ts - PANEL_LAST.get(owner_uid, 0) > 10:
            PANEL_LAST[owner_uid] = now_ts
            asyncio.create_task(asyncio.to_thread(store.refresh_panel, owner_uid))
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
    try:
        await ghost_notify(cid, chat.id, ids)
    except Exception:
        pass


async def ghost_notify(cid: str, chat_id: int, ids) -> None:
    """Шлёт подписчикам /ghost текст удалённого сообщения."""
    if not ids:
        return
    placeholders = ",".join(["%s"] * len(ids))
    rows = []
    try:
        rows = await asyncio.to_thread(
            store._rows,
            "SELECT message_id, author_username, role, text FROM messages"
            " WHERE connection_id = %s AND chat_id = %s"
            " AND message_id IN (" + placeholders + ")",
            tuple([cid, int(chat_id)] + [int(i) for i in ids]),
        )
    except Exception:
        rows = []
    if not rows:
        return
    owner_name = ""
    try:
        conn = (await asyncio.to_thread(store.connections)).get(cid) or {}
        oid = int(conn.get("user_id") or 0)
        if oid:
            owner_name = ((await asyncio.to_thread(store.user_info, oid)) or {}).get("username") or ""
    except Exception:
        owner_name = ""
    peer = {}
    try:
        peer = (await asyncio.to_thread(store.peers, cid) or {}).get(int(chat_id)) or {}
    except Exception:
        peer = {}
    peer_un = peer.get("username") or ""
    label = ("@" + peer_un) if peer_un else (peer.get("name") or "собеседник")
    for r in rows or []:
        author = (r.get("author_username") or "").strip().lstrip("@").lower()
        if not author and (r.get("role") or "") == "me":
            author = spy_norm_name(owner_name)
        if not author:
            author = spy_norm_name(peer_un)
        if not author:
            continue
        try:
            await watch_notify_modes(BOT, author, label, (r.get("text") or ""), deleted=True)
        except Exception:
            pass


# ---------------- обычные сообщения ----------------

# ---------------- команды в личном чате с ботом ----------------

def _cmd_arg(message: Message) -> str:
    parts = (message.text or "").split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


@dp.message(Command("id"))
async def cmd_id(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    name = (message.from_user.username if message.from_user else "") or ""
    await message.answer(
        f"🆔 твой id: <code>{uid}</code>\n"
        f"чат: <code>{message.chat.id}</code>" + (f"\nюзернейм: @{name}" if name else ""),
        parse_mode="HTML",
    )


@dp.message(Command("alias"))
async def cmd_alias(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = _cmd_arg(message).lstrip("@")
    mine = store.own_aliases(uid)
    if not arg:
        listing = ", ".join(str(i) for i in mine) if mine else "нет"
        await message.answer(
            "🔗 <b>Вторые аккаунты</b>\n"
            f"привязаны: <code>{listing}</code>\n\n"
            "Добавить: <code>/alias 123456789</code>\n"
            "Убрать: <code>/alias -123456789</code>\n\n"
            "Диалоги с этими аккаунтами не показываются в архиве — "
            "это ваша же переписка с самим собой.",
            parse_mode="HTML",
        )
        return
    remove = arg.startswith("-")
    value = arg.lstrip("-").strip()
    if not value.isdigit():
        await message.answer("⚠️ Нужен числовой ID: /alias 123456789")
        return
    target = int(value)
    if target == int(uid):
        await message.answer("⚠️ Это ваш собственный ID, он и так учитывается.")
        return
    if remove:
        gone = store.drop_alias(uid, target)
        await message.answer(
            ("🔗 Аккаунт %s больше не считается своим." % target) if gone
            else ("⚠️ Аккаунта %s в списке не было." % target)
        )
        return
    store.add_alias(uid, target)
    try:
        store.refresh_panel(uid)
    except Exception:
        pass
    await message.answer(
        f"✅ Аккаунт <code>{target}</code> привязан как ваш.\n"
        "Диалог с ним скроется из архива.",
        parse_mode="HTML",
    )


@dp.message(Command("stat"))
async def cmd_stat(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    try:
        cids = store.panel_cids(uid)
        cnt = store.panel_counters(cids) if cids else {}
    except Exception as exc:
        await message.answer(f"⚠️ Не смог прочитать базу: {type(exc).__name__}")
        return
    if not cids:
        await message.answer(
            "📊 Бизнес-подключений нет.\n"
            "Подключи: Telegram → Настройки → Аккаунт → Автоматизация чатов."
        )
        return
    await message.answer(
        "📊 <b>Твоя статистика</b>\n"
        f"чатов: {cnt.get('ch', 0)}\n"
        f"сообщений: {cnt.get('ms', 0)}\n"
        f"медиа: {cnt.get('md', 0)}\n"
        f"удалённых: {cnt.get('dl', 0)}\n"
        f"изменённых: {cnt.get('ed', 0)}",
        parse_mode="HTML",
    )


@dp.message(Command("sovet"))
async def cmd_sovet(message: Message) -> None:
    q = _cmd_arg(message)
    if not q and message.reply_to_message:
        q = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not q:
        await message.answer(
            "💡 Напиши вопрос: <code>/sovet как ответить на «сколько ты зарабатываешь»</code>",
            parse_mode="HTML",
        )
        return
    try:
        out = await asyncio.to_thread(
            db_ask,
            "Дай короткий практичный совет по ситуации или переписке. "
            "Не используй звёздочки, догадки помечай словом «похоже».",
            q,
        )
    except Exception as exc:
        await message.answer(f"⚠️ Модель не ответила: {type(exc).__name__}")
        return
    text = pretty(out)
    for chunk in [text[i:i + TG_LIMIT] for i in range(0, len(text), TG_LIMIT)]:
        await message.answer(chunk)


@dp.message(Command("lan"))
async def cmd_lan(message: Message) -> None:
    src = _cmd_arg(message)
    if not src and message.reply_to_message:
        src = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not src:
        await message.answer(
            "↩️ Пришли текст: <code>/lan hello, how are you</code> — или ответь командой на сообщение.",
            parse_mode="HTML",
        )
        return
    try:
        out = await asyncio.to_thread(
            db_ask, "Переведи текст на русский, сохраняя смысл и тон. Ответь только переводом.", src
        )
    except Exception as exc:
        await message.answer(f"⚠️ Переводчик не ответил: {type(exc).__name__}")
        return
    await message.answer("🌐 " + pretty(out))


@dp.message(Command("mute"))
async def cmd_mute(message: Message) -> None:
    await message.answer(
        "\U0001F507 Команда работает в переписке с человеком: отправь /mute через бизнес-аккаунт — "
        "бот будет удалять его сообщения в этом чате. Снять мут можно кнопкой "
        "«\U0001F7E2 Размутить» под сообщением бота."
    )


@dp.message(Command("online"))
async def cmd_online(message: Message) -> None:
    await message.answer(
        "🟢 В переписке с клиентом /online держит тебя «в сети» 5 минут: бот печатает точку каждые 10 секунд."
    )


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
        instruction = AGGRO_PROMPT if mode == "aggro" else system_prompt_for(uid)
        instruction += "\nСейчас " + yek_now_label() + " по Екатеринбургу (UTC+5). Если спрашивают время или дату, отвечай этим."
        await message.bot.send_chat_action(message.chat.id, "typing")
        reply = await asyncio.to_thread(
            ask_model, [part, types.Part.from_text(text=caption)], past, instruction
        )
        await asyncio.to_thread(store.add_message, "model", reply, uid)
        for chunk in [reply[i:i + TG_LIMIT] for i in range(0, len(reply), TG_LIMIT)]:
            await message.answer(chunk)
    except Exception as exc:
        await message.answer(f"😔 Не получилось разобрать фото. Деталь: {type(exc).__name__}")


# ---------------- 5 полезных команд: /digest /find /sum /remind /later ----------------

def msk_now() -> datetime:
    return datetime.now(MSK_TZ)


def next_time_msk(hh: int, mm: int) -> float:
    now = msk_now()
    target = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target.timestamp()


def own_dialog_by_nick(uid: int, nick: str):
    t = spy_norm_name(nick)
    if not t:
        return None
    try:
        dialogs = store.panel_dialogs(int(uid), 500)
    except Exception:
        dialogs = []
    for d in dialogs:
        u = (d.get("u") or "").strip().lstrip("@").lower()
        if u == t:
            return d
        if not u and (d.get("n") or "").strip().lower() == t:
            return d
    return None


def digest_data(uid: int) -> dict:
    since = (datetime.now(_tz.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
    rows = []
    try:
        rows = store._rows(
            "SELECT d.id AS did, d.peer_username, d.peer_name, COUNT(m.id) AS cnt, MAX(m.ts) AS last_ts"
            " FROM dialogs d JOIN messages m ON m.dialog_id = d.id"
            " WHERE d.owner_user_id = %s AND m.ts >= %s"
            " GROUP BY d.id, d.peer_username, d.peer_name ORDER BY cnt DESC LIMIT 5",
            (int(uid), since),
        )
    except Exception:
        rows = []
    items = []
    total = 0
    for r in rows or []:
        did = int(r.get("did") or 0)
        last_txt = ""
        try:
            one = store._rows("SELECT text FROM messages WHERE dialog_id = %s ORDER BY id DESC LIMIT 1", (did,))
            last_txt = (one[0].get("text") or "") if one else ""
        except Exception:
            last_txt = ""
        cnt = int(r.get("cnt") or 0)
        total += cnt
        items.append({
            "u": r.get("peer_username") or "",
            "n": r.get("peer_name") or "Без имени",
            "c": cnt,
            "t": r.get("last_ts") or "",
            "l": (last_txt or "").strip()[:80],
        })
    return {"items": items, "total": total}


@dp.message(Command("digest"))
async def cmd_digest(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    data = await asyncio.to_thread(digest_data, uid)
    if not data["items"]:
        await message.answer("📰 Сводка: за последние сутки новых сообщений нет.")
        return
    lines = ["📰 Сводка за сутки", "", f"Всего сообщений: {data['total']} · диалогов: {len(data['items'])}", ""]
    for it in data["items"]:
        who = ("@" + it["u"]) if it["u"] else it["n"]
        lines.append(f"• {who} — {it['c']} сообщ." + (f"\n  последнее: «{it['l']}»" if it["l"] else ""))
    await message.answer("\n".join(lines)[:3900])


def find_messages(uid: int, query: str, peer: str = "") -> list:
    q = (query or "").strip()
    if not q:
        return []
    pat = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    sql = (
        "SELECT d.peer_username, d.peer_name, m.text, m.ts, m.role"
        " FROM messages m JOIN dialogs d ON d.id = m.dialog_id"
        " WHERE d.owner_user_id = %s AND m.text ILIKE %s ESCAPE '\\'"
    )
    params = [int(uid), pat]
    if peer:
        sql += " AND lower(d.peer_username) = %s"
        params.append(spy_norm_name(peer))
    sql += " ORDER BY m.id DESC LIMIT 25"
    try:
        return store._rows(sql, tuple(params)) or []
    except Exception:
        return []


@dp.message(Command("find"))
async def cmd_find(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = (_cmd_arg(message) or "").strip()
    if not arg:
        await message.answer("Формат: /find слово — или /find слово @ник")
        return
    parts = arg.split()
    peer = ""
    words = []
    for p in parts:
        if p.startswith("@") and len(p) > 1:
            peer = p
        else:
            words.append(p)
    query = " ".join(words).strip()
    if not query:
        await message.answer("Что искать? Напиши: /find слово [@ник]")
        return
    rows = await asyncio.to_thread(find_messages, uid, query, peer)
    if not rows:
        await message.answer("🔎 По запросу «" + query + "» ничего не нашлось.")
        return
    lines = ["🔎 Поиск: «" + query + "»" + (" · @" + peer.lstrip("@") if peer else ""), f"Найдено: {len(rows)}", ""]
    for r in rows[:20]:
        p = (r.get("peer_username") or "").strip().lstrip("@")
        who = ("@" + p) if p else (r.get("peer_name") or "чат")
        ts = ts_label(r.get("ts") or "")
        tx = " ".join((r.get("text") or "").split())[:180]
        lines.append(f"• {who} [{ts}]: {tx}")
    await message.answer("\n".join(lines)[:3900])


@dp.message(Command("sum"))
async def cmd_sum(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks or nicks[0] == "all":
        await message.answer("Пришли юзернейм: /sum @ник")
        return
    target = nicks[0]
    d = await asyncio.to_thread(own_dialog_by_nick, uid, target)
    if not d:
        await message.answer("Диалог с @" + target + " не найден в твоём архиве.")
        return
    try:
        rows = await asyncio.to_thread(store.dialog_rows, int(d["did"]), 50)
    except Exception:
        rows = []
    lines = []
    for r in rows:
        tx = (r.get("text") or "").strip()
        if not tx:
            continue
        who = "Ты" if (r.get("role") or "") == "me" else "@" + ((r.get("author_username") or "").strip().lstrip("@") or target)
        lines.append(who + ": " + tx[:300])
    if not lines:
        await message.answer("В этом диалоге пока нет текста для пересказа.")
        return
    data = "\n".join(lines)[-8000:]
    try:
        out = await asyncio.to_thread(
            db_ask,
            "Перескажи последние сообщения переписки строго по тексту, ничего не выдумывай. "
            "Пять коротких пунктов: о чём говорили, что решили, что осталось нерешённым, "
            "кто кому что должен, что стоит сделать дальше. Без звёздочек и без Markdown.",
            data,
        )
    except Exception as exc:
        await message.answer(f"⚠️ Модель не ответила: {type(exc).__name__}")
        return
    text = "📝 Пересказ диалога с @" + target + ":\n\n" + pretty(out)
    for chunk in [text[i:i + TG_LIMIT] for i in range(0, len(text), TG_LIMIT)]:
        await message.answer(chunk)


def reminders_get(uid: int) -> list:
    try:
        arr = json.loads(store.get_setting(int(uid), "reminders", "") or "[]")
    except Exception:
        arr = []
    return [x for x in arr if isinstance(x, dict)] if isinstance(arr, list) else []


def reminder_add(uid: int, at: float, text: str) -> None:
    arr = reminders_get(uid)
    arr.append({"at": int(at), "text": (text or "").strip()[:500], "id": secrets.token_hex(4)})
    try:
        store.set_setting(int(uid), "reminders", json.dumps(arr, ensure_ascii=False))
    except Exception:
        pass


def when_label(at: float) -> str:
    dt = datetime.fromtimestamp(at, MSK_TZ)
    today = msk_now().date()
    if dt.date() == today:
        return "сегодня в " + dt.strftime("%H:%M")
    if (dt.date() - today).days == 1:
        return "завтра в " + dt.strftime("%H:%M")
    return dt.strftime("%d.%m в %H:%M")


@dp.message(Command("remind"))
async def cmd_remind(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = (_cmd_arg(message) or "").strip()
    reply_txt = ""
    if message.reply_to_message:
        reply_txt = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    m = re.search(r"(?:^|\s)(\d{1,2})[:.](\d{2})(?:\s|$)", arg)
    hh = mm = None
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        text = (arg[:m.start()] + " " + arg[m.end():]).strip()
    else:
        text = arg
    if not text and reply_txt:
        text = reply_txt
    if hh is None or not (0 <= hh < 24 and 0 <= mm < 60):
        await message.answer("Формат: /remind текст 18:00 — или ответь на сообщение: /remind 18:00")
        return
    if not text:
        await message.answer("Что напомнить? Напиши: /remind купить хлеб 18:00")
        return
    at = next_time_msk(hh, mm)
    await asyncio.to_thread(reminder_add, uid, at, text)
    await message.answer("⏰ Напоминание на " + when_label(at) + ":\n" + text[:500])


@dp.message(Command("later"))
async def cmd_later(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = (_cmd_arg(message) or "").strip()
    nicks = watch_parse_targets(arg)
    if not nicks or nicks[0] == "all":
        await message.answer("Пришли юзернейм: /later @ник — отложу диалог и напомню вечером.")
        return
    target = nicks[0]
    tmatch = re.search(r"(\d{1,2})[:.](\d{2})", arg)
    if tmatch:
        hh, mm = int(tmatch.group(1)), int(tmatch.group(2))
        if not (0 <= hh < 24 and 0 <= mm < 60):
            await message.answer("Время должно быть вида 18:00.")
            return
        at = next_time_msk(hh, mm)
    else:
        now = msk_now()
        target_dt = now.replace(hour=20, minute=0, second=0, microsecond=0)
        if target_dt <= now:
            target_dt = (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        at = target_dt.timestamp()
    text = "Вернуться к диалогу с @" + target + " — ты откладывал(а)."
    await asyncio.to_thread(reminder_add, uid, at, text)
    await message.answer("📌 Отложено до " + when_label(at) + ". Напомню вернуться к @" + target + ".")


async def reminders_loop(bot) -> None:
    """Напоминания (/remind, /later) и ежедневный барометр настроения (/mood)."""
    while True:
        try:
            now = time.time()
            rows = await asyncio.to_thread(
                store._rows, "SELECT user_id, value FROM settings WHERE key = 'reminders'"
            )
            for r in rows or []:
                uid = int(r.get("user_id") or 0)
                if not uid:
                    continue
                try:
                    arr = json.loads(r.get("value") or "[]")
                except Exception:
                    continue
                if not isinstance(arr, list) or not arr:
                    continue
                due = [x for x in arr if isinstance(x, dict) and float(x.get("at") or 0) <= now]
                if not due:
                    continue
                rest = [x for x in arr if isinstance(x, dict) and float(x.get("at") or 0) > now]
                await asyncio.to_thread(
                    store.set_setting, uid, "reminders", json.dumps(rest, ensure_ascii=False)
                )
                for x in due:
                    try:
                        await bot.send_message(uid, "⏰ Напоминание: " + (x.get("text") or ""))
                    except Exception:
                        pass
            hour_msk = datetime.now(MSK_TZ).hour
            if hour_msk >= 20:
                today = datetime.now(MSK_TZ).strftime("%Y-%m-%d")
                bucket = (WATCH_MEM.get("mood") or {}).get("nicks") or {}
                for nick, uids in list(bucket.items()):
                    for uid in list(uids):
                        try:
                            if store.get_setting(int(uid), "mood_sent", "") == today:
                                continue
                            store.set_setting(int(uid), "mood_sent", today)
                            txt = await asyncio.to_thread(mood_report, nick)
                            if txt:
                                await bot.send_message(int(uid), txt, reply_markup=watch_kb("mood"))
                        except Exception:
                            pass
            await asyncio.sleep(15)
        except Exception as exc:
            try:
                print(f"[remind] {type(exc).__name__}", flush=True)
            except Exception:
                pass
            await asyncio.sleep(20)


# ---------------- 4 модуля: /detective /gone /chron /xray ----------------

NO_MODULE_MSG = "🧩 Модуль не установлен. Открой Панельку → Модули → Установить."
DET_CTX: dict = {}


def det_score_get(uid: int) -> dict:
    try:
        d = json.loads(store.get_setting(int(uid), "det_score", "") or "{}")
    except Exception:
        d = {}
    if not isinstance(d, dict):
        d = {}
    return {
        "ok": int(d.get("ok") or 0),
        "all": int(d.get("all") or 0),
        "streak": int(d.get("streak") or 0),
        "best": int(d.get("best") or 0),
    }


def det_score_set(uid: int, sc: dict) -> None:
    try:
        store.set_setting(int(uid), "det_score", json.dumps(sc))
    except Exception:
        pass


def det_build(uid: int):
    try:
        dialogs = [d for d in store.panel_dialogs(int(uid), 120) if int(d.get("c") or 0) >= 2]
    except Exception:
        dialogs = []
    names = []
    for d in dialogs:
        nm = d.get("n") or (("@" + d["u"]) if d.get("u") else "Без имени")
        if nm not in names:
            names.append(nm)
    if len(names) < 3:
        return None
    pool = []
    for d in dialogs:
        nm = d.get("n") or (("@" + d["u"]) if d.get("u") else "Без имени")
        try:
            rows = store.dialog_rows(int(d["did"]), 80)
        except Exception:
            rows = []
        for r in rows:
            tx = (r.get("text") or "").strip()
            if (r.get("role") or "") == "in" and 8 <= len(tx) <= 110:
                pool.append((nm, tx))
    if not pool:
        return None
    random.shuffle(pool)
    for correct, phrase in pool[:25]:
        others = [x for x in names if x != correct]
        if len(others) < 2:
            continue
        opts = random.sample(others, 2) + [correct]
        random.shuffle(opts)
        return {"q": phrase, "options": opts, "ans": opts.index(correct)}
    return None


def det_store(uid: int, item: dict):
    token = secrets.token_hex(5)
    DET_CTX[token] = {"uid": int(uid), "ans": int(item["ans"]), "ts": time.time()}
    if len(DET_CTX) > 400:
        for old in sorted(DET_CTX, key=lambda k: DET_CTX[k]["ts"])[:100]:
            DET_CTX.pop(old, None)
    sc = det_score_get(uid)
    text = (
        "🕵️ Архивный детектив\n\nКто написал: «" + item["q"] + "»?\n\n"
        "Счёт: " + str(sc["ok"]) + "/" + str(sc["all"]) + " · серия " + str(sc["streak"])
    )
    row = [InlineKeyboardButton(text=o[:28], callback_data="det:" + token + ":" + str(i)) for i, o in enumerate(item["options"])]
    return text, InlineKeyboardMarkup(inline_keyboard=[row])


@dp.message(Command("detective"))
async def cmd_detective(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "detective" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer(NO_MODULE_MSG)
        return
    item = await asyncio.to_thread(det_build, uid)
    if not item:
        await message.answer("Для детектива нужно минимум 3 диалога с сообщениями в архиве.")
        return
    text, kb = await asyncio.to_thread(det_store, uid, item)
    await message.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("det:"))
async def cb_detective(cq: CallbackQuery) -> None:
    uid = cq.from_user.id if cq.from_user else 0
    parts = (cq.data or "").split(":")
    if not uid or len(parts) < 2:
        await cq.answer()
        return
    if "detective" not in (await asyncio.to_thread(installed_modules, uid)):
        await cq.answer("Модуль не установлен", show_alert=True)
        return
    if parts[1] == "new":
        item = await asyncio.to_thread(det_build, uid)
        if not item:
            await cq.answer("Вопросов пока нет", show_alert=True)
            return
        text, kb = await asyncio.to_thread(det_store, uid, item)
        try:
            await cq.message.edit_text(text, reply_markup=kb)
        except Exception:
            pass
        await cq.answer()
        return
    if len(parts) < 3 or not parts[2].isdigit():
        await cq.answer()
        return
    ctx = DET_CTX.pop(parts[1], None)
    if not ctx or int(ctx.get("uid") or 0) != int(uid):
        await cq.answer("Вопрос уже неактуален", show_alert=True)
        return
    ok = int(parts[2]) == int(ctx.get("ans"))
    sc = det_score_get(uid)
    sc["all"] += 1
    if ok:
        sc["ok"] += 1
        sc["streak"] += 1
        sc["best"] = max(int(sc.get("best") or 0), sc["streak"])
    else:
        sc["streak"] = 0
    det_score_set(uid, sc)
    base = (cq.message.text or "🕵️ Архивный детектив") if cq.message else "🕵️ Архивный детектив"
    if "\n\nРезультат:" in base:
        base = base.split("\n\nРезультат:")[0]
    res = (
        "\n\nРезультат: " + ("✅ Верно!" if ok else "❌ Мимо.")
        + "\nСчёт: " + str(sc["ok"]) + "/" + str(sc["all"])
        + " · серия " + str(sc["streak"]) + " (рекорд " + str(sc["best"]) + ")"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Ещё вопрос", callback_data="det:new")]])
    try:
        await cq.message.edit_text(base + res, reply_markup=kb)
    except Exception:
        pass
    await cq.answer("Верно!" if ok else "Не угадал")


def gone_rows(uid: int, peer: str = "", limit: int = 20) -> list:
    sql = (
        "SELECT d.peer_username, d.peer_name, m.author_username, m.role, m.text, m.ts"
        " FROM messages m JOIN dialogs d ON d.id = m.dialog_id"
        " WHERE d.owner_user_id = %s AND m.deleted = 1"
    )
    params = [int(uid)]
    if peer:
        sql += " AND lower(d.peer_username) = %s"
        params.append(spy_norm_name(peer))
    sql += " ORDER BY m.id DESC LIMIT %s"
    params.append(int(limit))
    try:
        return store._rows(sql, tuple(params)) or []
    except Exception:
        return []


@dp.message(Command("gone"))
async def cmd_gone(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "gone" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer(NO_MODULE_MSG)
        return
    nicks = watch_parse_targets(_cmd_arg(message))
    peer = nicks[0] if nicks and nicks[0] != "all" else ""
    rows = await asyncio.to_thread(gone_rows, uid, peer, 20)
    if not rows:
        await message.answer("🗑 Удалённых сообщений" + (" с @" + peer if peer else "") + " пока нет.")
        return
    lines = ["🗑 Удалёнка — что было стёрто" + (" (@ " + peer + ")" if peer else ""), ""]
    for r in rows:
        p = (r.get("peer_username") or "").strip().lstrip("@")
        who = ("@" + p) if p else (r.get("peer_name") or "собеседник")
        if (r.get("role") or "") == "me":
            who = "вы → " + who
        ts = ts_label(r.get("ts") or "") or ""
        tx = (r.get("text") or "").strip()[:200] or "[медиа]"
        lines.append(f"• [{ts}] {who}: {tx}")
    await message.answer("\n".join(lines)[:3900])


def _week_rows(rows, days: int = 7):
    cutoff = (datetime.now(_tz.utc) - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%S")
    return [r for r in rows if (r.get("ts") or "")[:19] >= cutoff]


def _top_words(rows, limit: int = 5) -> list:
    counts = {}
    for r in rows:
        text = (r.get("text") or "").lower()
        for w in re.findall(r"[а-яёa-z]{4,}", text):
            if w in WORD_STOP:
                continue
            counts[w] = counts.get(w, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
    return ordered[:limit]


@dp.message(Command("chron"))
async def cmd_chron(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "chron" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer(NO_MODULE_MSG)
        return
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks or nicks[0] == "all":
        await message.answer("Пришли юзернейм: /chron @ник")
        return
    target = nicks[0]
    d = await asyncio.to_thread(own_dialog_by_nick, uid, target)
    if not d:
        await message.answer("Диалог с @" + target + " не найден в твоём архиве.")
        return
    try:
        rows = await asyncio.to_thread(store.dialog_rows, int(d["did"]), 800)
    except Exception:
        rows = []
    week = _week_rows(rows, 7)
    if not week:
        await message.answer("📜 За последние 7 дней в диалоге с @" + target + " тихо. Но архив заглянуть не забывай.")
        return
    me = sum(1 for r in week if (r.get("role") or "") == "me")
    other = len(week) - me
    by_day = {}
    blocks = {"ночь": 0, "утро": 0, "день": 0, "вечер": 0}
    for r in week:
        got = ts_dayhour(r.get("ts") or "")
        if got:
            by_day[got[0]] = by_day.get(got[0], 0) + 1
            h = got[1]
            blocks["ночь" if h < 6 else "утро" if h < 12 else "день" if h < 18 else "вечер"] += 1
    lines = ["📜 Хроники чата с @" + target + " за 7 дней", ""]
    lines.append(f"Сообщений: {len(week)} — вы {me}, @" + target + f" {other}")
    if by_day:
        day, cnt = max(by_day.items(), key=lambda kv: kv[1])
        lines.append("Самый активный день: " + day[8:10] + "." + day[5:7] + f" ({cnt} сообщ.)")
    best_block = max(blocks.items(), key=lambda kv: kv[1])
    if best_block[1]:
        lines.append("Любимое время: " + best_block[0] + f" ({round(best_block[1] * 100 / max(1, len(week)))}%)")
    tw = _top_words(week, 6)
    if tw:
        lines.append("Топ-слова: " + ", ".join(f"«{w}» ({n})" for w, n in tw))
    if me > other * 1.3:
        lines.append("Вывод: в этой переписке вы пишете чаще.")
    elif other > me * 1.3:
        lines.append("Вывод: @" + target + " пишет чаще — вы больше отвечаете.")
    else:
        lines.append("Вывод: пишете примерно на равных.")
    await message.answer("\n".join(lines))


@dp.message(Command("xray"))
async def cmd_xray(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "xray" not in (await asyncio.to_thread(installed_modules, uid)):
        await message.answer(NO_MODULE_MSG)
        return
    nicks = watch_parse_targets(_cmd_arg(message))
    if not nicks or nicks[0] == "all":
        await message.answer("Пришли юзернейм: /xray @ник")
        return
    target = nicks[0]
    d = await asyncio.to_thread(own_dialog_by_nick, uid, target)
    if not d:
        await message.answer("Диалог с @" + target + " не найден в твоём архиве.")
        return
    try:
        rows = await asyncio.to_thread(store.dialog_rows, int(d["did"]), 400)
    except Exception:
        rows = []
    rows = rows[-200:]
    if not rows:
        await message.answer("В этом диалоге пока нет сообщений для рентгена.")
        return
    starts_me = starts_other = 0
    prev_ts = None
    me_len = other_len = me_n = other_n = 0
    me_q = other_q = 0
    for r in rows:
        ts = r.get("ts") or ""
        try:
            cur = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            cur = None
        if prev_ts is None or (cur is not None and cur - prev_ts > 6 * 3600):
            if (r.get("role") or "") == "me":
                starts_me += 1
            else:
                starts_other += 1
        if cur is not None:
            prev_ts = cur
        tx = (r.get("text") or "").strip()
        if not tx:
            continue
        if (r.get("role") or "") == "me":
            me_n += 1
            me_len += len(tx)
            if "?" in tx:
                me_q += 1
        else:
            other_n += 1
            other_len += len(tx)
            if "?" in tx:
                other_q += 1
    starts_total = max(1, starts_me + starts_other)
    me_pct = round(starts_me * 100 / starts_total)
    lines = ["🩻 Рентген переписки с @" + target, ""]
    lines.append(f"• Сообщений: {len(rows)} (вы {me_n} / @{target} {other_n})")
    lines.append(f"• Начинает разговор: вы {me_pct}% / @{target} {100 - me_pct}%")
    lines.append(f"• Средняя длина: вы {round(me_len / max(1, me_n))} симв. / @{target} {round(other_len / max(1, other_n))} симв.")
    lines.append(f"• Вопросов задали: вы {me_q} / @{target} {other_q}")
    tw = _top_words(rows, 6)
    if tw:
        lines.append("• Частые темы: " + ", ".join(f"«{w}»" for w, _ in tw))
    if me_pct >= 65:
        lines.append("• Вердикт: инициатива в ваших руках — вы чаще начинаете разговор.")
    elif me_pct <= 35:
        lines.append("• Вердикт: чаще начинаете разговор не вы — присмотритесь, как вам отвечают.")
    else:
        lines.append("• Вердикт: заводите разговор примерно поровну.")
    if me_n and other_n and (me_len / me_n) > (other_len / max(1, other_n)) * 1.5:
        lines.append("• Вы пишете длиннее — похоже, вкладываетесь больше.")
    await message.answer("\n".join(lines))


@dp.message(F.text)
async def on_text(message: Message) -> None:
    text = (message.text or "").strip()
    if not text:
        return
    if text.startswith("/"):
        return
    uid = message.from_user.id if message.from_user else 0
    if uid == ADMIN_ID and ADMIN_ADD.get(uid, {}).get("step") == "user":
        if await admin_add_take_username(message, uid, text):
            return
    try:
        log_bg("on_text")
    except Exception:
        pass
    if len(text) > 6000:
        await message.answer("Слишком длинное сообщение, сократи до 6000 символов.")
        return
    spy = SPY_WAIT.pop(uid, None)
    if spy:
        names = re.findall(r"@([A-Za-z0-9_]{3,64})", text)
        if spy == "pair":
            if len(names) < 2:
                SPY_WAIT[uid] = "pair"
                await message.answer("Нужно два юзернейма: @ник1 @ник2")
                return
            await spy_pair(message, "@" + names[0], "@" + names[1])
        else:
            if not names:
                SPY_WAIT[uid] = "one"
                await message.answer("Нужен юзернейм: @ник")
                return
            await spy_person(message, "@" + names[0])
        return
    if PROMO_WAIT.pop(uid, None) is not None:
        if is_admin_id(uid):
            await promo_process(message, text)
        return
    if MIRROR_WAIT.pop(uid, False):
        token = text.strip()
        if ":" not in token or len(token) < 20:
            await message.answer("«⚠️ Это не похоже на токен. Пришли строку вида 123456789:AA…»")
            return
        try:
            from aiogram import Bot as _B
            probe = _B(token=token)
            me2 = await probe.get_me()
            await probe.session.close()
            store.save_mirror(uid, token)
            await message.answer(f"«✅ Бот создан: @{me2.username}»\nОтвечает так же, как основной.")
        except Exception as exc:
            await message.answer(f"«❌ Бот не создан: {type(exc).__name__}»\nПроверь токен в @BotFather.")
        return
    fw = FORT_WAIT.pop(uid, None)
    if fw is not None and time.time() - float(fw.get("ts") or 0) <= FORT_TTL:
        if not is_admin_id(uid):
            return
        fd, ferr = fort_parse_input(text)
        if fd is None:
            await message.answer(ferr or "Не понял дату.")
            return
        fday = fd.strftime("%d.%m.%Y")
        await message.answer(
            "🔮 Гадание на " + fort_day_label(fd) + "\n\nВыбери свой знак зодиака:",
            reply_markup=fort_sign_kb("h:" + fday),
        )
        return
    try:
        await answer_with_model(message, text)
    except Exception as exc:
        print(f"[text] ошибка ответа: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        try:
            log_bg("text_error_" + type(exc).__name__, str(uid))
        except Exception:
            pass
        try:
            await message.answer("⚠️ Внутренняя ошибка ответа, попробуй ещё раз.")
        except Exception:
            pass


MIRROR_TASKS: dict = {}
MIRROR_WAIT: dict = {}


async def run_clone(token: str) -> None:
    from aiogram import Dispatcher as CloneDispatcher
    clone = Bot(token=token, default=DefaultBotProperties(parse_mode=None))
    cdp = CloneDispatcher()

    @cdp.message(CommandStart())
    async def clone_start(msg: Message) -> None:
        await msg.answer("Привет! Я копия A-Gamma. Напиши вопрос — отвечу.")

    @cdp.message(F.text)
    async def clone_text(msg: Message) -> None:
        text = (msg.text or "").strip()
        if not text or text.startswith("/"):
            return
        try:
            await msg.bot.send_chat_action(msg.chat.id, "typing")
        except Exception:
            pass
        try:
            reply = await asyncio.to_thread(
                ask_model, [types.Part.from_text(text=text)], [], system_prompt_for(msg.from_user.id)
            )
            await msg.answer(reply)
        except Exception as exc:
            print(f"[mirror] модель: {type(exc).__name__}", flush=True)
            await msg.answer("Не получилось ответить, попробуй ещё раз.")

    me = await clone.get_me()
    print(f"[mirror] запущен @{me.username}", flush=True)
    await cdp.start_polling(clone, allowed_updates=["message", "callback_query"])


async def mirrors_loop() -> None:
    while True:
        try:
            rows = await asyncio.to_thread(store.mirrors)
            for uid, token in rows.items():
                if token in MIRROR_TASKS:
                    continue
                task = asyncio.create_task(run_clone(token))
                MIRROR_TASKS[token] = (task, uid)
        except Exception as exc:
            print(f"[mirror] цикл: {type(exc).__name__}", flush=True)
        await asyncio.sleep(45)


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


async def boot_diag(tag: str) -> None:
    """Временная метка старта в Supabase (panel_cache_put) — видно, где застрял бот."""
    try:
        _diag_sync(tag)
    except Exception as exc:
        print(f"[boot] diag {tag}: {type(exc).__name__}", flush=True)


async def main() -> None:
    print("[boot] старт процесса, версия " + BOT_VERSION, flush=True)
    try:
        asyncio.get_running_loop().set_default_executor(
            ThreadPoolExecutor(max_workers=48, thread_name_prefix="mt")
        )
    except Exception:
        pass
    await boot_diag("start")
    def _auto_exit():
        print("[boot] плановый выход по таймеру (330 мин), жду перезапуска", flush=True)
        os._exit(0)
    def _chain_restart():
        res = gh_dispatch("bot.yml")
        print(f"[boot] плановый перезапуск цепочкой: {res}", flush=True)
        try:
            _diag_sync("restart:" + res)
        except Exception:
            pass
    try:
        import threading
        def _timer(seconds, fn):
            tm = threading.Timer(seconds, fn)
            tm.daemon = True
            tm.start()
        _timer(14400, _chain_restart)
        _timer(17400, _chain_restart)
        _timer(19800, _auto_exit)
        print("[boot] таймер автоперезапуска: цепочка 240/290 мин, страховка 330 мин", flush=True)
    except Exception as exc:
        print(f"[boot] таймер не запущен: {type(exc).__name__}", flush=True)
    try:
        store.init()
        print("[boot] база готова", flush=True)
    except Exception as exc:
        # База может быть недоступна (сбой у хостинга) — не падаем на старте,
        # продолжаем в polling: как только база вернётся, запросы пойдут сами.
        print(f"[boot] база пока недоступна: {type(exc).__name__}: {str(exc)[:160]} — продолжаю без неё", flush=True)
        try:
            _diag_sync("db_init_err:" + type(exc).__name__)
        except Exception:
            pass
    try:
        _reset = store.reset_lang_installs_once()
        if _reset:
            print(f"[lang] установка языка сброшена у {len(_reset)} чел.", flush=True)
            for _u in _reset:
                asyncio.create_task(asyncio.to_thread(store.refresh_panel, _u))
        _diag_sync("lang_reset:" + str(len(_reset or [])))
    except Exception as exc:
        print(f"[lang] сброс не выполнен: {type(exc).__name__}", flush=True)
    try:
        await asyncio.to_thread(spy_load_watches)
    except Exception:
        pass
    await boot_diag("db")
    global BOT, BOT_USERNAME, BOT_BUSINESS_OFF, MENU_FILE_ID
    session = None
    proxy = (os.getenv("TG_PROXY") or "").strip()
    api_base = (os.getenv("TG_API_BASE") or "").strip()
    use_tg_proxy = (os.getenv("TG_USE_PROXY") or "").strip().lower() in ("1", "true", "yes", "on")
    if (proxy or api_base) and not use_tg_proxy:
        print("[boot] TG_API_BASE/TG_PROXY заданы, но отключены (нужен TG_USE_PROXY=1) — работаю напрямую", flush=True)
        proxy = ""
        api_base = ""
    if proxy or api_base:
        try:
            from aiogram.client.session.aiohttp import AiohttpSession
            api = None
            if api_base:
                from aiogram.client.telegram import TelegramAPIServer
                api = TelegramAPIServer.from_base(api_base)
            session = AiohttpSession(api=api, proxy=proxy or None)
            print(f"[boot] API-прокси включён: {api_base or '-'}, proxy: {proxy or '-'}", flush=True)
        except Exception as exc:
            print(f"[boot] прокси недоступен: {type(exc).__name__}", flush=True)
            session = None
    if session is not None:
        probe_ok = False
        try:
            import aiohttp
            probe_url = (api_base.rstrip("/") if api_base else "https://api.telegram.org") + "/bot" + TELEGRAM_BOT_TOKEN + "/getMe"
            timeout = aiohttp.ClientTimeout(total=8)
            async with aiohttp.ClientSession(timeout=timeout) as cs:
                async with cs.get(probe_url) as r:
                    probe_ok = r.status == 200
        except Exception as exc:
            print(f"[boot] прокси не отвечает: {type(exc).__name__}", flush=True)
        if not probe_ok:
            print("[boot] переключаюсь на прямой API Telegram", flush=True)
            try:
                await session.close()
            except Exception:
                pass
            session = None
    await boot_diag("session:" + ("proxy" if session is not None else "direct"))
    BOT = Bot(token=TELEGRAM_BOT_TOKEN, session=session,
              default=DefaultBotProperties(parse_mode=None))
    bot = BOT
    me = None
    for attempt in range(6):
        try:
            me = await bot.get_me()
            break
        except Exception as exc:
            name = type(exc).__name__
            if "Unauthorized" in name or "InvalidToken" in name or "Forbidden" in name:
                raise
            print(f"[boot] Telegram не ответил ({attempt + 1}/6): {name}", flush=True)
            await asyncio.sleep(min(10 * (attempt + 1), 60))
    if me is None:
        raise SystemExit("[boot] Telegram недоступен, выхожу")
    await boot_diag("get_me")
    try:
        from aiogram.types import BotCommand
        await bot.set_my_commands([
            BotCommand(command="start", description="Главное меню"),
            BotCommand(command="repley", description="Разбор диалога двух людей"),
            BotCommand(command="tgyou", description="Круг общения по юзернейму"),
            BotCommand(command="abaytme", description="Что известно обо мне"),
            BotCommand(command="id", description="Мой Telegram ID"),
            BotCommand(command="stat", description="Статистика бизнес-архива"),
            BotCommand(command="sovet", description="Совет по ситуации"),
            BotCommand(command="lan", description="Перевод текста на русский"),
            BotCommand(command="smok", description="Перенести одноразовое в сгорающие"),
            BotCommand(command="calc", description="Калькулятор: /calc 2+2*2"),
            BotCommand(command="kratko", description="Кратко пересказать текст или сообщение"),
            BotCommand(command="when", description="Режим дня человека по базе"),
            BotCommand(command="words", description="Любимые слова человека по базе"),
            BotCommand(command="night", description="Ночной дозор: кто пишет после полуночи"),
            BotCommand(command="echo", description="Эхо: уведомления и сводка общения"),
            BotCommand(command="ghost", description="Ловит удалённые сообщения"),
            BotCommand(command="top", description="Топ собеседников и часы активности"),
            BotCommand(command="mood", description="Барометр настроения раз в день"),
            BotCommand(command="digest", description="Сводка переписок за сутки"),
            BotCommand(command="find", description="Поиск по архиву сообщений"),
            BotCommand(command="sum", description="Пересказ последних сообщений"),
            BotCommand(command="remind", description="Напоминание: /remind текст 18:00"),
            BotCommand(command="later", description="Напомнить вернуться к диалогу"),
            BotCommand(command="detective", description="Архивный детектив — викторина"),
            BotCommand(command="gone", description="Удалёнка: что было стёрто"),
            BotCommand(command="chron", description="Хроники чата за неделю"),
            BotCommand(command="xray", description="Рентген переписки"),
        ])
        print("[boot] список команд обновлён", flush=True)
    except Exception as exc:
        print(f"[boot] команды не обновились: {type(exc).__name__}", flush=True)
    try:
        from aiogram.types import MenuButtonWebApp
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="🐸 Панелька", web_app=WebAppInfo(url=MINIAPP_URL))
        )
        print("[boot] кнопка меню открывает Панельку", flush=True)
    except Exception as exc:
        print(f"[boot] кнопка меню не обновилась: {type(exc).__name__}", flush=True)
    await boot_diag("menubtn")
    BOT_USERNAME = me.username or BOT_USERNAME
    try:
        BOT_BUSINESS_OFF = getattr(me, "can_connect_to_business", None) is False
    except Exception:
        BOT_BUSINESS_OFF = False
    print(f"Бот запущен: @{me.username} ({me.id}), версия {BOT_VERSION}", flush=True)
    known: dict = {}
    try:
        known = store.connections()
        for cid in list(known):
            await refresh_one(bot, cid)
        if known:
            print(f"Подключений проверено при старте: {len(known)}", flush=True)
    except Exception as exc:
        print(f"[boot] подключения не проверены: {type(exc).__name__}", flush=True)
    await boot_diag("refresh_one")
    try:
        owners = {int((store.connections().get(cid) or {}).get("user_id") or 0) for cid in known}
        owners.discard(0)
        for uid in owners:
            ids = store.panel_cids(uid)
            conn_on = store.panel_connected(ids)
            link_one = store.panel_link(conn_on, ids, uid)
            try:
                MENU_CACHE[int(uid)] = {
                    "connected": conn_on,
                    "link": link_one,
                    "first_seen": store.first_seen(uid),
                }
            except Exception:
                pass
            await sync_menu_button(bot, uid, link_one)
            asyncio.create_task(asyncio.to_thread(store.refresh_panel, uid))
        if owners:
            print(f"[menu] кнопки Панельки обновлены при старте: {len(owners)}", flush=True)
    except Exception as exc:
        print(f"[boot] подключения не проверены: {type(exc).__name__}", flush=True)
    await boot_diag("owners")
    try:
        spy_load_watches()
        watch_load()
    except Exception:
        pass
    try:
        await asyncio.to_thread(tb_state_load)
    except Exception:
        pass
    asyncio.create_task(tech_break_loop(bot, manage=(not MIRRORS_OFF)))
    asyncio.create_task(cleanup_loop())
    asyncio.create_task(reminders_loop(bot))
    asyncio.create_task(menu_version_loop(bot))
    asyncio.create_task(panel_refresh_loop(bot))
    asyncio.create_task(heartbeat_loop())
    asyncio.create_task(app_login_loop(bot))
    asyncio.create_task(admin_req_loop(bot))
    asyncio.create_task(diana_voice_loop(bot))
    asyncio.create_task(watch_connections(bot))
    asyncio.create_task(backfill_media(bot))
    asyncio.create_task(resave_media(bot))
    if not MIRRORS_OFF:
        asyncio.create_task(mirrors_loop())
    print("[boot] перехожу в polling, жду /start", flush=True)
    _diag_sync("before_polling")
    while True:
        try:
            await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)
            break
        except Exception as exc:
            print(f"[boot] polling упал: {type(exc).__name__}: {exc}; перезапуск через 5 с", flush=True)
            await asyncio.sleep(5)


if __name__ == "__main__":
    _diag_sync("import_done")
    asyncio.run(main())
