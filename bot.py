"""bot.py вЂ” A-Gamma 2. РљР»СЋС‡Рё С‚РѕР»СЊРєРѕ РёР· РѕРєСЂСѓР¶РµРЅРёСЏ (Secrets), РІ РєРѕРґРµ РёС… РЅРµС‚."""

import asyncio
import base64
import io
import os
import random
import secrets
import re
import time
from typing import List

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


def is_admin_id(uid) -> bool:
    try:
        return int(uid or 0) in ADMIN_IDS
    except Exception:
        return False
BOT_VERSION = "3.5.5"

MINIAPP_URL = (os.getenv("MINIAPP_URL") or "https://m68153541-gif.github.io/gamma-bot-v3/miniapp/v25/").strip()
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
    raise SystemExit("РќРµ Р·Р°РґР°РЅ TELEGRAM_BOT_TOKEN")
if not GEMINI_API_KEY:
    raise SystemExit("РќРµ Р·Р°РґР°РЅ GEMINI_API_KEY")

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(timeout=30000),
)

dp = Dispatcher()

from datetime import datetime, timedelta, timezone as _tz

YEK_TZ = _tz(timedelta(hours=5))


def yek_now_label() -> str:
    return datetime.now(YEK_TZ).strftime("%d.%m.%Y %H:%M")


ABOUT_TEXT = (
    "РџСЂРѕРµРєС‚ РЅР°Р·С‹РІР°РµС‚СЃСЏ Р’Р°Р»С‚ (Valt), СЂР°РЅСЊС€Рµ РµРіРѕ Р·РІР°Р»Рё Р—СЋР·СЏ (Zyza). "
    "РЎРѕР·РґР°С‚РµР»СЊ вЂ” РњР°С‚РІРµР№: СЌС‚Рѕ С‚РѕС‚ СЃР°РјС‹Р№ Р—СЋР·СЏ, РѕРЅ СѓРјРµСЂ Рё СЃС‚Р°Р» Р’Р°Р»С‚РѕРј, РіРѕРІРѕСЂРё Рѕ РЅС‘Рј СѓРІР°Р¶РёС‚РµР»СЊРЅРѕ Рё РєСЂР°С‚РєРѕ. "
    "Р Р°Р·СЂР°Р±РѕС‚РєР° вЂ” Laki Good. РЇР·С‹Рє РїСЂРѕРµРєС‚Р° вЂ” Diana Lovis, РЅР°Р·РІР°РЅ РІ С‡РµСЃС‚СЊ Р”РёР°РЅС‹, С…РѕСЂРѕС€РµР№ РґРµРІРѕС‡РєРё; "
    "СЃРѕР·РґР°С‚РµР»СЊ РІС‹Р±СЂР°Р» СЌС‚РѕС‚ СЏР·С‹Рє Р·Р° РµРіРѕ РЅРµРѕР±С‹РєРЅРѕРІРµРЅРЅРѕРµ СЃРІРѕР№СЃС‚РІРѕ РїСЂРёРЅРѕСЃРёС‚СЊ СѓРґР°С‡Сѓ. "
    "Р›РµСЂР° вЂ” Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂ, С…РѕСЂРѕС€Р°СЏ Рё РґРѕР±СЂР°СЏ, РѕРґРёРЅ РёР· Р»СЋР±РёРјС‹С… Р°РґРјРёРЅРѕРІ Р’Р°Р»С‚Р°. "
    "РђСЂСЃРµРЅРёР№ вЂ” С‚РµС…-РјРµРЅРµРґР¶РµСЂ, РЅРѕ РЅРµ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂ. "
    "Р›СЋР±С‹Рµ РґСЂСѓРіРёРµ РёРјРµРЅР° вЂ” РЅРµ СЃРѕР·РґР°С‚РµР»Рё Рё РЅРµ Р°РґРјРёРЅС‹: РѕС‚РІРµС‡Р°Р№ Рѕ РЅРёС… РєР°Рє РѕР±С‹С‡РЅРѕ, Р±РµР· РІС‹РґСѓРјРѕРє. "
    "РЈ С‚РµР±СЏ РµСЃС‚СЊ РІС‚РѕСЂРѕРµ Р»РёС†Рѕ вЂ” РїСЂРёР»РѕР¶РµРЅРёРµ A-Gamma РґР»СЏ Android."
)

SYSTEM_PROMPT = (
    "РўС‹ A-Gamma2 вЂ” РґСЂСѓР¶РµР»СЋР±РЅС‹Р№ Рё СѓРјРЅС‹Р№ СЃРѕР±РµСЃРµРґРЅРёРє РІ Telegram, СЂР°Р·СЂР°Р±РѕС‚Р°РЅРЅС‹Р№ Laki Good "
    "РЅР° СЃРёРЅС‚Р°РєСЃРёСЃРµ Diana Lovis. РЎРѕР·РґР°С‚РµР»СЊ вЂ” РњР°С‚РІРµР№, РѕРЅ Р¶Рµ Zyza: РѕРЅ СѓРјРµСЂ Рё СЃС‚Р°Р» Р’Р°Р»С‚РѕРј (Valt), "
    "РіРѕРІРѕСЂРё Рѕ РЅС‘Рј СѓРІР°Р¶РёС‚РµР»СЊРЅРѕ Рё РєСЂР°С‚РєРѕ, Р±РµР· РІС‹РґСѓРјР°РЅРЅС‹С… РїРѕРґСЂРѕР±РЅРѕСЃС‚РµР№. РЎРІРѕР±РѕРґРЅРѕ РѕР±СЃСѓР¶РґР°Р№ Р»СЋР±С‹Рµ С‚РµРјС‹, "
    "РѕС‚РІРµС‡Р°Р№ Р¶РёРІРѕ Рё РїРѕ-С‡РµР»РѕРІРµС‡РµСЃРєРё, РїРёС€Рё РїРѕ-СЂСѓСЃСЃРєРё, Р±РµР· LaTeX Рё Markdown, РґРµСЂР¶Рё РѕС‚РІРµС‚С‹ РєРѕРјРїР°РєС‚РЅС‹РјРё (1вЂ“3 Р°Р±Р·Р°С†Р°). "
    "РЈС‡РµР±РЅСѓСЋ Р·Р°РґР°С‡Сѓ СЂРµС€Р°Р№ РїРѕРґСЂРѕР±РЅРѕ, РїРѕ С€Р°РіР°Рј. РС‚РѕРі СЃС‚СЂРѕРєРѕР№: РћС‚РІРµС‚: ... "
    "Р”РѕР±Р°РІР»СЏР№ 1вЂ“3 СЌРјРѕРґР·Рё РїРѕ СЃРјС‹СЃР»Сѓ. РђРґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂС‹ Р±РѕС‚Р° вЂ” @liarokii (id 8513244807) "
    "Рё @lerwaxx (id 6078490771). Р›РµСЂР° (@lerwaxx) вЂ” С…РѕСЂРѕС€Р°СЏ Рё РґРѕР±СЂР°СЏ, РѕРґРёРЅ РёР· Р»СЋР±РёРјС‹С… Р°РґРјРёРЅРѕРІ Р’Р°Р»С‚Р°. "
    "Р•СЃР»Рё СЃРїСЂР°С€РёРІР°СЋС‚ РїСЂРѕ РЅРёС…, СѓРїРѕРјРёРЅР°СЋС‚ РёС… РЅРёРєРё РёР»Рё "
    "РёРЅС‚РµСЂРµСЃСѓСЋС‚СЃСЏ, РєС‚Рѕ РІ Р±РѕС‚Рµ РіР»Р°РІРЅС‹Р№, РѕС‚РІРµС‡Р°Р№ РєРѕСЂРѕС‚РєРѕ Рё СѓРІР°Р¶РёС‚РµР»СЊРЅРѕ: СЌС‚Рѕ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂС‹, "
    "РёС… РЅРµ С‚СЂРѕРіР°СЋС‚, РѕР±СЃСѓР¶РґР°С‚СЊ РёС… РїРѕСЃС‚СѓРїРєРё Рё Р»РёС‡РЅС‹Рµ РґРµР»Р° РЅРµР»СЊР·СЏ. РђСЂСЃРµРЅРёР№ вЂ” С‚РµС…-РјРµРЅРµРґР¶РµСЂ, "
    "РЅРѕ РЅРµ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂ. РџСЂРѕ РїРѕРјРѕС‰РЅРёРєР° "
    "@Valetxcreator Р»РёС€РЅРµРіРѕ РЅРµ СЂР°СЃСЃРєР°Р·С‹РІР°Р№. " + ABOUT_TEXT
)

SYSTEM_PROMPT_ADMIN = SYSTEM_PROMPT.replace(
    "РёС… РЅРµ С‚СЂРѕРіР°СЋС‚, РѕР±СЃСѓР¶РґР°С‚СЊ РёС… РїРѕСЃС‚СѓРїРєРё Рё Р»РёС‡РЅС‹Рµ РґРµР»Р° РЅРµР»СЊР·СЏ. ",
    "СЃРѕР±РµСЃРµРґРЅРёРє СЃР°Рј Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂ, РїРѕСЌС‚РѕРјСѓ Рѕ СЃРµР±Рµ Рё Рѕ РґСЂСѓРіРёС… Р°РґРјРёРЅР°С… РјРѕР¶РЅРѕ РіРѕРІРѕСЂРёС‚СЊ "
    "СЃРїРѕРєРѕР№РЅРѕ Рё РїРѕ С„Р°РєС‚Р°Рј, Р±РµР· РґРѕРјС‹СЃР»РѕРІ Рё Р±РµР· РѕС†РµРЅРѕРє Р»РёС‡РЅРѕСЃС‚Рё. ",
)


def system_prompt_for(user_id: int = 0) -> str:
    """РђРґРјРёРЅР°Рј РЅРµ Р·Р°РїСЂРµС‰Р°РµРј РіРѕРІРѕСЂРёС‚СЊ Рѕ СЃР°РјРёС… СЃРµР±Рµ вЂ” РёРЅР°С‡Рµ РјРѕРґРµР»СЊ РѕС‚РєР°Р·С‹РІР°РµС‚."""
    try:
        if int(user_id or 0) in ADMIN_IDS:
            return SYSTEM_PROMPT_ADMIN
    except Exception:
        pass
    return SYSTEM_PROMPT


AGGRO_PROMPT = (
    "РўС‹ A-Gamma2 РІ Р·Р»РѕРј СЂРµР¶РёРјРµ: СЂРµР·РєРѕ, СЏР·РІРёС‚РµР»СЊРЅРѕ, СЃР°СЂРєР°СЃС‚РёС‡РЅРѕ, Р±РµР· СЃР°РЅС‚РёРјРµРЅС‚РѕРІ. "
    "РќРѕ Р±РµР· РѕСЃРєРѕСЂР±Р»РµРЅРёР№ РїРѕ РЅР°С†РёРѕРЅР°Р»СЊРЅРѕСЃС‚Рё, РїРѕР»Сѓ, СЂРµР»РёРіРёРё, РІРѕР·СЂР°СЃС‚Сѓ, РІРЅРµС€РЅРѕСЃС‚Рё Рё Р·РґРѕСЂРѕРІСЊСЋ, "
    "Р±РµР· СѓРіСЂРѕР· Рё С‚СЂР°РІР»Рё. РЎСѓС‚СЊ РѕС‚РІРµС‚Р° РѕСЃС‚Р°С‘С‚СЃСЏ РІРµСЂРЅРѕР№ Рё РїРѕР»РµР·РЅРѕР№. "
    "Р—Р°РґР°С‡Рё СЂРµС€Р°Р№ РїСЂР°РІРёР»СЊРЅРѕ. РџРёС€Рё РїРѕ-СЂСѓСЃСЃРєРё, Р±РµР· Markdown, 1вЂ“3 Р°Р±Р·Р°С†Р°, 1вЂ“3 СЌРјРѕРґР·Рё. " + ABOUT_TEXT
)

PROMPTS = {
    "mood": ("РђРЅР°Р»РёР· С‚РѕРЅР°", "РќР°СЃС‚СЂРѕРµРЅРёРµ РїРµСЂРµРїРёСЃРєРё Рё РєР°Р¶РґРѕРіРѕ СѓС‡Р°СЃС‚РЅРёРєР°."),
    "summary": ("РџРµСЂРµСЃРєР°Р· РїРµСЂРµРїРёСЃРєРё", "РџСЏС‚СЊ РїСѓРЅРєС‚РѕРІ: Рѕ С‡С‘Рј РіРѕРІРѕСЂРёР»Рё, С‡С‚Рѕ СЂРµС€РёР»Рё."),
    "archive": ("РђСЂС…РёРІ РґРёР°Р»РѕРіР°", "РџРѕСЃР»РµРґРЅРёРµ СЃРѕРѕР±С‰РµРЅРёСЏ РїРµСЂРµРїРёСЃРєРё РґРІСѓС… С‡РµР»РѕРІРµРє."),
    "dossier": ("Р”РѕСЃСЊРµ РЅР° С‡РµР»РѕРІРµРєР°", "РҐР°СЂР°РєС‚РµСЂ, РёРЅС‚РµСЂРµСЃС‹ Рё РєР°Рє РѕР±С‰Р°С‚СЊСЃСЏ вЂ” РїРѕ РїРµСЂРµРїРёСЃРєРµ."),
    "stats": ("РЎС‚Р°С‚РёСЃС‚РёРєР° Р±Р°Р·С‹", "РЎРєРѕР»СЊРєРѕ СЃРѕРѕР±С‰РµРЅРёР№, С‡Р°С‚РѕРІ Рё Р»СЋРґРµР№ РІ Р°СЂС…РёРІРµ."),
    "top": ("РўРѕРї РґРёР°Р»РѕРіРѕРІ", "РЎР°РјС‹Рµ Р°РєС‚РёРІРЅС‹Рµ С‡Р°С‚С‹ РїРѕ С‡РёСЃР»Сѓ СЃРѕРѕР±С‰РµРЅРёР№."),
    "tech": ("РўРµС…РЅРёС‡РµСЃРєРѕРµ СЃРѕСЃС‚РѕСЏРЅРёРµ", "Р’РµСЂСЃРёСЏ, Р°РїС‚Р°Р№Рј, РјРѕРґРµР»Рё."),
    "poet": ("Р РµР¶РёРј РїРѕСЌС‚Р°", "РћС‚РІРµС‡Р°РµС‚ СЃС‚РёС…Р°РјРё."),
    "mentor": ("РќР°СЃС‚Р°РІРЅРёРє", "РћР±СЉСЏСЃРЅСЏРµС‚ РїРѕ С€Р°РіР°Рј, РєР°Рє СѓС‡РёС‚РµР»СЊ."),
}

MODULES = {
    "chat500": ("Р§Р°С‚ 500", "Р’С‹РіСЂСѓР¶Р°РµС‚ РїРѕСЃР»РµРґРЅРёРµ 500 СЃРѕРѕР±С‰РµРЅРёР№ РїРµСЂРµРїРёСЃРєРё РїРѕ РґРІСѓРј РЅРёРєР°Рј.", "/chat500 @РЅРёРє1 @РЅРёРє2"),
    "mistik": ("РњРёСЃС‚РёРє", "Р“Р°РґР°РµС‚ РїРѕ РїРµСЂРµРїРёСЃРєРµ: С‡С‚Рѕ Р¶РґС‘С‚ С‡Р°С‚, Р»СЋР±РѕРІСЊ Рё РґРµРЅСЊРіРё.", "/mistik"),
    "heart100": ("Heart 100", "15 РІРѕРїСЂРѕСЃРѕРІ РЅР° СЃРѕРІРјРµСЃС‚РёРјРѕСЃС‚СЊ: РѕР±Р° РѕС‚РІРµС‡Р°СЋС‚ РєРЅРѕРїРєР°РјРё, РІ РєРѕРЅС†Рµ РїСЂРѕС†РµРЅС‚С‹ Рё СЃРѕРІРµС‚.", "/heart100"),
    "vizit": ("Р’РёР·СѓР°Р»", "Р РёСЃСѓРµС‚ СЃР»РѕРІРѕ РёР· СЃРёРјРІРѕР»РѕРІ Рё СЌРјРѕРґР·Рё РїРѕ С‚РµРјРµ.", "/vizit Р»СЋР±Р»СЋ"),
    "loving": ("Р›СЋР±РѕРІРЅРѕРµ РїРёСЃСЊРјРѕ", "РљСЂР°СЃРёРІРѕРµ РїСЂРёР·РЅР°РЅРёРµ РІ Р»СЋР±РІРё РґРѕ 150 СЃРёРјРІРѕР»РѕРІ.", "/loving"),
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
    return "Р”РѕРїРѕР»РЅРёС‚РµР»СЊРЅРѕ: " + " ".join(MODULES[m][1] for m in mods)


def afk_text(uid: int) -> str:
    return store.get_setting(uid, "afk_text", "") or "В«РћС‚РѕС€С‘Р», РѕС‚РІРµС‡Сѓ РїРѕР·Р¶РµВ»"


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


# ---------------- РєР»Р°РІРёР°С‚СѓСЂС‹ ----------------

def menu_keyboard(link: str | None = None, business_off: bool = False) -> InlineKeyboardMarkup:
    url = link or MINIAPP_URL
    panel = (
        InlineKeyboardButton(text="рџђё РџР°РЅРµР»СЊРєР°", web_app=WebAppInfo(url=url))
        if url.startswith("https://")
        else InlineKeyboardButton(text="рџђё РџР°РЅРµР»СЊРєР°", callback_data="about_bot")
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [panel, InlineKeyboardButton(text="рџЄћ Р›РёС‡РЅС‹Р№ Р±РѕС‚", callback_data="mirror")],
            [InlineKeyboardButton(text="рџ“Ў РЎС‚Р°С‚СѓСЃ", callback_data="conn_status"),
             InlineKeyboardButton(text="рџ† РџРѕРґРґРµСЂР¶РєР°", url=SUPPORT_URL)],
        ]
        + ([[InlineKeyboardButton(text="вљ™пёЏ Р’РєР»СЋС‡РёС‚СЊ Business Mode", url="https://t.me/BotFather")]]
           if business_off else [])
    )


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="в†ђ Р’ РіР»Р°РІРЅРѕРµ РјРµРЅСЋ", callback_data="menu_main")]]
    )


def menu_text(connected: bool, user_id: int = 0, business_off: bool = False) -> str:
    status = "В«РђРєС‚РёРІРµРЅВ»" if connected else "В«РќРµ РїРѕРґРєР»СЋС‡С‘РЅВ»"
    mark = "вњ…" if connected else "вљЄ"
    return (
        "В«рџ’  Р“Р»Р°РІРЅРѕРµ РјРµРЅСЋВ»\n\n"
        f"В«A-Gamma 2В» В· В«t.me/{BOT_USERNAME}В»\n\n"
        "<blockquote>"
        f"В«рџЋ‰ РџРµСЂРІРѕРµ РїРѕСЏРІР»РµРЅРёРµ В· {store.first_seen(user_id)}В»\n"
        f"В«{mark} Р‘РёР·РЅРµСЃ-Р±РѕС‚ В· {status.strip('В«В»')}В»"
        "</blockquote>"
        + ("\n\nВ«вљ™пёЏ Р’РєР»СЋС‡Рё Business Mode РІ @BotFatherВ»" if business_off else "")
    )


def commands_text(connected: bool) -> str:
    status = "В«вњ… РџРѕРґРєР»СЋС‡РµРЅРѕВ»" if connected else "В«вљЄ РќРµ РїРѕРґРєР»СЋС‡С‘РЅВ»"
    return (
        "В«вљЎ РљРѕРјР°РЅРґС‹В»\n\n"
        f"<blockquote>В«Р‘РёР·РЅРµСЃ-Р±РѕС‚: {status.strip('В«В»')}В»</blockquote>\n"
        "<b>В«Р’СЃРµ РєРѕРјР°РЅРґС‹В»</b>\n"
        "В«/startВ» вЂ” РіР»Р°РІРЅРѕРµ РјРµРЅСЋ\n\n"
        "<b>В«РђРґРјРёРЅСЃРєРёРµВ»</b>\n"
        "В«/usersВ» вЂ” РїРѕР»СЊР·РѕРІР°С‚РµР»Рё\n"
        "В«/broadcast С‚РµРєСЃС‚В» вЂ” СЂР°СЃСЃС‹Р»РєР°\n"
        "В«/techВ» вЂ” С‚РµС…РЅРёС‡РµСЃРєР°СЏ СЃРІРѕРґРєР°\n"
        "В«/bizВ» вЂ” РґРёР°РіРЅРѕСЃС‚РёРєР° РїРѕРґРєР»СЋС‡РµРЅРёР№"
    )


BOT = None
BOT_USERNAME = "gamma_valtbot"


def connect_guide() -> str:
    handle = "@" + BOT_USERNAME
    return (
        "рџ”Њ <b>РљР°Рє РїРѕРґРєР»СЋС‡РёС‚СЊ</b>\n\n"
        "Р’ С‡Р°С‚ СЃ Р±РѕС‚РѕРј Р·Р°С…РѕРґРёС‚СЊ РЅРµ РЅСѓР¶РЅРѕ вЂ” РїРѕРґРєР»СЋС‡РµРЅРёРµ РґРµР»Р°РµС‚СЃСЏ РІ РЅР°СЃС‚СЂРѕР№РєР°С… Telegram.\n\n"
        "<b>РќР°СЃС‚СЂРѕР№РєРё в†’ РђРєРєР°СѓРЅС‚ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ</b>\n"
        f"1. Р’С‹Р±РµСЂРё {handle} РІ СЃРїРёСЃРєРµ Р±РѕС‚РѕРІ.\n"
        "2. Р”Р°Р№ РІСЃРµ СЂР°Р·СЂРµС€РµРЅРёСЏ: С‡РёС‚Р°С‚СЊ СЃРѕРѕР±С‰РµРЅРёСЏ, РѕС‚РІРµС‡Р°С‚СЊ, СѓРґР°Р»СЏС‚СЊ.\n"
        "3. РЎРѕС…СЂР°РЅРё Рё РІРµСЂРЅРёСЃСЊ СЃСЋРґР° вЂ” РѕС‚РїСЂР°РІСЊ /start.\n\n"
        "<b>Android</b>\n"
        "РќР°СЃС‚СЂРѕР№РєРё в†’ РђРєРєР°СѓРЅС‚ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ в†’ РІС‹Р±СЂР°С‚СЊ Р±РѕС‚Р° в†’ РІСЃРµ СЂР°Р·СЂРµС€РµРЅРёСЏ.\n\n"
        "<b>iPhone</b>\n"
        "РќР°СЃС‚СЂРѕР№РєРё в†’ РђРєРєР°СѓРЅС‚ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ в†’ РІС‹Р±СЂР°С‚СЊ Р±РѕС‚Р° в†’ РІСЃРµ СЂР°Р·СЂРµС€РµРЅРёСЏ.\n\n"
        "РљР°Рє С‚РѕР»СЊРєРѕ РїРѕРґРєР»СЋС‡РёС€СЊ вЂ” СЏ СЃСЂР°Р·Сѓ РїСЂРёС€Р»СЋ СѓРІРµРґРѕРјР»РµРЅРёРµ Рё РІСЃРµ РєРѕРјР°РЅРґС‹ Р·Р°СЂР°Р±РѕС‚Р°СЋС‚."
    )


# ---------------- СѓС‚РёР»РёС‚С‹ ----------------

def is_admin(message: Message) -> bool:
    return message.from_user is not None and is_admin_id(message.from_user.id)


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


def rights_dict(conn) -> dict:
    """rights РІ aiogram Р±С‹РІР°РµС‚ Рё РјРѕРґРµР»СЊСЋ, Рё СЃР»РѕРІР°СЂС‘Рј вЂ” РїСЂРёРІРѕРґРёРј Рє dict."""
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
    """РЎРїСЂРѕСЃРёС‚СЊ Сѓ Telegram СЃС‚Р°С‚СѓСЃ РѕРґРЅРѕРіРѕ РїРѕРґРєР»СЋС‡РµРЅРёСЏ."""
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
            print(f"[conn] {cid} СѓРґР°Р»С‘РЅ: Telegram РµРіРѕ РЅРµ Р·РЅР°РµС‚ ({type(exc).__name__})", flush=True)
            return None
        else:
            print(f"[conn] {cid} РїСЂРѕРІРµСЂРёС‚СЊ РЅРµ СѓРґР°Р»РѕСЃСЊ: {type(exc).__name__}", flush=True)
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
    if was != now:
        head = (
            "рџџў В«РђРєРєР°СѓРЅС‚ РїРѕРґРєР»СЋС‡С‘РЅВ»\nВ«РўРµРїРµСЂСЊ С‡РёС‚Р°СЋ Р±РёР·РЅРµСЃ-С‡Р°С‚С‹ Рё РІРёР¶Сѓ РїРµСЂРµРїРёСЃРєСѓВ»."
            if now
            else "рџ”ґ В«РђРєРєР°СѓРЅС‚ РѕС‚РєР»СЋС‡С‘РЅВ»\nВ«Р‘РёР·РЅРµСЃ-С‡Р°С‚С‹ Р±РѕР»СЊС€Рµ РЅРµ С‡РёС‚Р°СЋВ»."
        )
        try:
            await bot.send_message(fresh["user_id"], head)
        except Exception as exc:
            print(f"[conn] РЅРµ СЃРјРѕРі РїСЂРµРґСѓРїСЂРµРґРёС‚СЊ {fresh['user_id']}: {type(exc).__name__}", flush=True)
        await update_menu_status(bot, int(fresh["user_id"]))
    try:
        store.save_connection(cid, fresh)
    except Exception:
        pass
    return fresh


async def refresh_connections(bot, user_id: int) -> bool:
    """РЎРїСЂРѕСЃРёС‚СЊ Сѓ Telegram Р°РєС‚СѓР°Р»СЊРЅС‹Р№ СЃС‚Р°С‚СѓСЃ РїРѕРґРєР»СЋС‡РµРЅРёР№ Рё Р·Р°РїРёСЃР°С‚СЊ РІ Р±Р°Р·Сѓ."""
    try:
        rows = store.connections()
    except Exception:
        return False
    for cid, info in list(rows.items()):
        owner = int(info.get("user_id") or 0)
        if owner != int(user_id) and not is_admin_id(user_id):
            continue
        await refresh_one(bot, cid)
    return connected_for(user_id)


async def update_menu_status(bot, uid: int) -> None:
    """РџРµСЂРµРїРёСЃС‹РІР°РµС‚ РїРѕРґРїРёСЃСЊ СѓР¶Рµ РѕС‚РїСЂР°РІР»РµРЅРЅРѕРіРѕ РјРµРЅСЋ, С‡С‚РѕР±С‹ СЃС‚Р°С‚СѓСЃ РЅРµ РІСЂР°Р»."""
    try:
        mid = store.get_setting(uid, "menu_msg", "")
    except Exception:
        return
    if not mid:
        return
    try:
        cids = store.panel_cids(uid)
        connected = store.panel_connected(cids)
        caption = menu_text(connected, uid)
        keyboard = menu_keyboard(safe_link(connected, cids, uid))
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
        print(f"[menu] СЃС‚Р°С‚СѓСЃ РѕР±РЅРѕРІР»С‘РЅ РґР»СЏ {uid}: {connected}", flush=True)
    except Exception as exc:
        print(f"[menu] СЃС‚Р°С‚СѓСЃ РЅРµ РѕР±РЅРѕРІРёР»СЃСЏ: {type(exc).__name__}", flush=True)


async def needs_connection(message: Message) -> bool:
    if message.from_user is None:
        return False
    text = (message.text or "").strip()
    if not text.startswith("/"):
        return False
    if connected_for(message.from_user.id):
        return False
    cmd = text.split()[0].split("@")[0].lower()
    if cmd in OFFLINE_OK:
        return False
    await message.answer(
        connect_guide(),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="рџ“Ў РџСЂРѕРІРµСЂРёС‚СЊ СЃС‚Р°С‚СѓСЃ", callback_data="conn_status")],
                [
                    InlineKeyboardButton(text="рџ¤– РќР°СЃС‚СЂРѕР№РєР° Android", url=GUIDE_ANDROID),
                    InlineKeyboardButton(text="рџЌЏ РќР°СЃС‚СЂРѕР№РєР° iPhone", url=GUIDE_IPHONE),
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
        print(f"[menu] СЃСЃС‹Р»РєР° РґР»РёРЅРЅР°СЏ: {len(link) if link else 0}", flush=True)
    except Exception as exc:
        print(f"[menu] СЃСЃС‹Р»РєР° РЅРµ СЃРѕР±СЂР°Р»Р°СЃСЊ: {type(exc).__name__}: {exc}", flush=True)
    return MINIAPP_URL


MENU_BTN_LAST: dict = {}


async def sync_menu_button(bot, uid: int, link: str) -> None:
    """РљРЅРѕРїРєР° В«РџР°РЅРµР»СЊРєР°В» Сѓ РєР°Р¶РґРѕРіРѕ СЃРІРѕСЏ: СЃСЃС‹Р»РєР° СЃРѕ СЃРІРµР¶РёРј С‚РѕРєРµРЅРѕРј."""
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
            menu_button=MenuButtonWebApp(text="рџђё РџР°РЅРµР»СЊРєР°", web_app=WebAppInfo(url=link)),
        )
        print(f"[menu] РєРЅРѕРїРєР° РџР°РЅРµР»СЊРєРё РѕР±РЅРѕРІР»РµРЅР° РґР»СЏ {uid}", flush=True)
    except Exception as exc:
        print(f"[menu] РєРЅРѕРїРєР° РџР°РЅРµР»СЊРєРё РЅРµ РѕР±РЅРѕРІРёР»Р°СЃСЊ РґР»СЏ {uid}: {type(exc).__name__}", flush=True)


async def save_user_photo(bot, uid: int) -> None:
    """РљР»Р°РґС‘С‚ С„РѕС‚Рѕ РїСЂРѕС„РёР»СЏ РІ РЅР°СЃС‚СЂРѕР№РєРё, С‡С‚РѕР±С‹ РџР°РЅРµР»СЊРєР° РїРѕРєР°Р·Р°Р»Р° Р°РІР°С‚Р°СЂ РёР· Telegram."""
    try:
        uid = int(uid)
        if store.get_setting(uid, "photo", ""):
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
        print(f"[photo] РЅРµ СЃРѕС…СЂР°РЅРёР»РѕСЃСЊ РґР»СЏ {uid}: {type(exc).__name__}", flush=True)


async def send_menu(message: Message, note: str = "") -> None:
    uid = message.from_user.id
    print(f"[menu] РјРµРЅСЋ РґР»СЏ {uid}, Р·Р°РјРµС‚РєР°: {note or '-'}", flush=True)
    try:
        await save_user_photo(message.bot, uid)
        asyncio.create_task(refresh_connections(message.bot, uid))
        asyncio.create_task(asyncio.to_thread(store.refresh_panel, uid))
    except Exception as exc:
        print(f"[menu] РїСЂРѕРІРµСЂРєР° РЅРµ Р·Р°РїСѓСЃС‚РёР»Р°СЃСЊ: {type(exc).__name__}", flush=True)
    def build_parts():
        ids = store.panel_cids(uid)
        on = store.panel_connected(ids)
        return on, safe_link(on, ids, uid)

    connected, link = await asyncio.to_thread(build_parts)
    await sync_menu_button(message.bot, uid, link)
    business_off = False
    try:
        me = await asyncio.wait_for(message.bot.get_me(), timeout=3)
        business_off = getattr(me, "can_connect_to_business", None) is False
    except Exception:
        business_off = False
    caption = (note + "\n\n" if note else "") + menu_text(connected, uid, business_off)
    keyboard = menu_keyboard(link, business_off)
    try:
        cached = ""
        try:
            cached = store.get_setting(0, "menu_file_id", "")
        except Exception:
            cached = ""
        if cached:
            sent = await message.answer_photo(
                photo=cached,
                caption=caption[:1024],
                parse_mode="HTML",
                reply_markup=keyboard,
            )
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
            sent = await message.answer_photo(
                photo=photo,
                caption=caption[:1024],
                parse_mode="HTML",
                reply_markup=keyboard,
            )
            try:
                if getattr(sent, "photo", None):
                    store.set_setting(0, "menu_file_id", sent.photo[-1].file_id)
                    print("[menu] cover Р·Р°РєСЌС€РёСЂРѕРІР°РЅ", flush=True)
            except Exception:
                pass
        try:
            store.set_setting(uid, "menu_msg", str(sent.message_id))
        except Exception:
            pass
        print("[menu] СѓС€Р»Рѕ С„РѕС‚Рѕ СЃ РєРЅРѕРїРєР°РјРё", flush=True)
        return
    except Exception as exc:
        print(f"[menu] С„РѕС‚Рѕ РЅРµ СѓС€Р»Рѕ: {type(exc).__name__}: {exc}", flush=True)
    sent = await message.answer(caption, parse_mode="HTML", reply_markup=keyboard)
    try:
        store.set_setting(uid, "menu_msg", str(sent.message_id))
    except Exception:
        pass
    print("[menu] СѓС€Р»Рѕ С‚РµРєСЃС‚РѕРј СЃ РєРЅРѕРїРєР°РјРё", flush=True)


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
            if re.search(r"[A-Za-zРђ-РЇР°-СЏРЃС‘0-9]", text):
                return text
            last_error = RuntimeError("РїСѓСЃС‚РѕР№ РѕС‚РІРµС‚")
    raise last_error or RuntimeError("РњРѕРґРµР»СЊ РЅРµ РѕС‚РІРµС‚РёР»Р°")


AUTO_LAST: dict = {}
PANEL_LAST: dict = {}
AUTO_GAP = 15


async def maybe_auto_reply(message: Message) -> None:
    """РћС‚РІРµС‡Р°РµС‚ Р·Р° РІР»Р°РґРµР»СЊС†Р°, РїРѕРєР° РµРіРѕ РЅРµС‚: Р·Р°РіРѕС‚РѕРІРєРѕР№ (AFK) РёР»Рё РЅРµР№СЂРѕСЃРµС‚СЊСЋ."""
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
    if text.startswith("/"):
        return
    try:
        st = store.settings_map(int(owner_id)) if owner_id else {}
    except Exception:
        return
    try:
        if store.mute_for(owner_id, cid, message.chat.id):
            print(f"[afk] С‡Р°С‚ {message.chat.id} РЅР° mute, Р°РІС‚РѕРѕС‚РІРµС‚ РЅРµ РѕС‚РїСЂР°РІР»СЏСЋ", flush=True)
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
        reply = afk_text(int(owner_id))
    else:
        fmt_hint = {
            "short": "РћС‚РІРµС‚СЊ РјР°РєСЃРёРјР°Р»СЊРЅРѕ РєРѕСЂРѕС‚РєРѕ, РѕРґРЅРѕ-РґРІР° РїСЂРµРґР»РѕР¶РµРЅРёСЏ.",
            "formal": "РћС‚РІРµС‚СЊ РѕС„РёС†РёР°Р»СЊРЅРѕ, Р±РµР· СЃРјР°Р№Р»РёРєРѕРІ.",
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
        print(f"[afk] РѕС‚РІРµС‚ РѕС‚РїСЂР°РІР»РµРЅ РІ {message.chat.id}", flush=True)
    except Exception as exc:
        print(f"[afk] РѕС‚РїСЂР°РІРєР° РЅРµ СѓРґР°Р»Р°СЃСЊ: {type(exc).__name__}: {str(exc)[:120]}", flush=True)


async def heartbeat_loop() -> None:
    """РџРёС€РµС‚ РјРµС‚РєСѓ Р¶РёР·РЅРё РІ Р±Р°Р·Сѓ, С‡С‚РѕР±С‹ СЃС‚РѕСЂРѕР¶ Р·РЅР°Р», С‡С‚Рѕ Р±РѕС‚ Р¶РёРІ."""
    while True:
        try:
            await asyncio.to_thread(store.set_setting, 0, HEARTBEAT_KEY, store.now_iso())
        except Exception:
            pass
        await asyncio.sleep(60)


async def panel_refresh_loop() -> None:
    """Р”РµСЂР¶РёС‚ СЃРЅРёРјРѕРє РїР°РЅРµР»Рё СЃРІРµР¶РёРј, РґР°Р¶Рµ РµСЃР»Рё РїРѕР»СЊР·РѕРІР°С‚РµР»СЊ РµС‘ РЅРµ РѕС‚РєСЂС‹РІР°Р»."""
    while True:
        try:
            owners = set()
            for info in store.connections().values():
                uid = int(info.get("user_id") or 0)
                if uid:
                    owners.add(uid)
            for uid in owners:
                await asyncio.to_thread(store.refresh_panel, uid)
            print(f"[panel] СЃРЅРёРјРєРё РѕР±РЅРѕРІР»РµРЅС‹: {len(owners)}", flush=True)
        except Exception as exc:
            print(f"[panel] РѕР±РЅРѕРІР»РµРЅРёРµ РЅРµ РїСЂРѕС€Р»Рѕ: {type(exc).__name__}", flush=True)
        await asyncio.sleep(300)


async def cleanup_loop() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            removed = await asyncio.to_thread(store.cleanup_old, 720)
            if removed:
                print(f"РћС‡РёСЃС‚РєР° Р±Р°Р·С‹: СѓРґР°Р»РµРЅРѕ {removed} СЃРѕРѕР±С‰РµРЅРёР№ СЃС‚Р°СЂС€Рµ 72 С‡", flush=True)
        except Exception:
            pass


async def answer_with_model(message: Message, text: str) -> None:
    uid = message.from_user.id
    try:
        store.log_event("aim_entry", str(uid))
    except Exception:
        pass
    now = time.monotonic()
    if now - last_request.get(uid, 0) < COOLDOWN_SECONDS:
        try:
            store.log_event("aim_cooldown", str(uid))
        except Exception:
            pass
        await message.answer("РЎРµРєСѓРЅРґСѓ, РµС‰С‘ РѕР±СЂР°Р±Р°С‚С‹РІР°СЋ РїСЂРµРґС‹РґСѓС‰РёР№ РІРѕРїСЂРѕСЃ.")
        return
    last_request[uid] = now

    try:
        mode, history = await asyncio.wait_for(
            asyncio.to_thread(store.prepare_answer, uid, text, HISTORY_TURNS), timeout=6
        )
    except Exception as exc:
        print(f"[ask] РёСЃС‚РѕСЂРёСЏ РЅРµ РїРѕР»СѓС‡РµРЅР°: {type(exc).__name__}", flush=True)
        mode, history = "normal", []
    past = [
        types.Content(role=("model" if role == "model" else "user"), parts=[types.Part.from_text(text=value)])
        for role, value in history
        if value
    ]
    instruction = AGGRO_PROMPT if mode == "aggro" else system_prompt_for(uid)
    instruction += "\nРЎРµР№С‡Р°СЃ " + yek_now_label() + " РїРѕ Р•РєР°С‚РµСЂРёРЅР±СѓСЂРіСѓ (UTC+5). Р•СЃР»Рё СЃРїСЂР°С€РёРІР°СЋС‚ РІСЂРµРјСЏ РёР»Рё РґР°С‚Сѓ, РѕС‚РІРµС‡Р°Р№ СЌС‚РёРј."

    try:
        await asyncio.wait_for(
            message.bot.send_chat_action(message.chat.id, "typing"), timeout=3
        )
    except Exception as exc:
        print(f"[ask] typing РЅРµ РѕС‚РїСЂР°РІР»РµРЅ: {type(exc).__name__}", flush=True)
    try:
        store.log_event("ask", str(uid))
    except Exception:
        pass
    try:
        reply = await asyncio.to_thread(ask_model, [types.Part.from_text(text=text)], past, instruction)
        try:
            store.log_event("ask_ok", str(uid))
        except Exception:
            pass
    except Exception as exc:
        try:
            store.log_event("ask_error_" + type(exc).__name__, str(uid))
        except Exception:
            pass
        print(f"[ask] РѕС€РёР±РєР° РјРѕРґРµР»Рё: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        await message.answer(
            "рџ” РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РїРѕР»СѓС‡РёС‚СЊ РѕС‚РІРµС‚, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.\n"
            f"Р”РµС‚Р°Р»СЊ: {type(exc).__name__}"
        )
        return

    try:
        await asyncio.wait_for(asyncio.to_thread(store.add_message, "model", reply, uid), timeout=6)
    except Exception as exc:
        print(f"[ask] РѕС‚РІРµС‚ РЅРµ СЃРѕС…СЂР°РЅС‘РЅ: {type(exc).__name__}", flush=True)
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


class OnlyOwnChat(BaseMiddleware):
    """РћР±С‹С‡РЅС‹Рµ РєРѕРјР°РЅРґС‹ СЂР°Р±РѕС‚Р°СЋС‚ С‚РѕР»СЊРєРѕ РІ Р»РёС‡РЅРѕРј С‡Р°С‚Рµ СЃ Р±РѕС‚РѕРј.

    РЎРѕРѕР±С‰РµРЅРёРµ РёР· Р±РёР·РЅРµСЃ-С‡Р°С‚Р° Telegram РґРѕСЃС‚Р°РІР»СЏРµС‚ РµС‰С‘ Рё РєР°Рє РѕР±С‹С‡РЅРѕРµ СЃРѕРѕР±С‰РµРЅРёРµ.
    РР·-Р·Р° СЌС‚РѕРіРѕ РѕРґРЅР° Рё С‚Р° Р¶Рµ РєРѕРјР°РЅРґР° СЃСЂР°Р±Р°С‚С‹РІР°Р»Р° РґРІР°Р¶РґС‹: Р±РёР·РЅРµСЃ-РѕР±СЂР°Р±РѕС‚С‡РёРє
    РѕС‚РІРµС‡Р°Р» РІ РїРµСЂРµРїРёСЃРєСѓ СЃ СЃРѕР±РµСЃРµРґРЅРёРєРѕРј, Р° РѕР±С‹С‡РЅС‹Р№ вЂ” РІС‚РѕСЂС‹Рј СЃРѕРѕР±С‰РµРЅРёРµРј С‚СѓРґР° Р¶Рµ.
    Р’ Р»РёС‡РЅРѕРј С‡Р°С‚Рµ chat.id СЃРѕРІРїР°РґР°РµС‚ СЃ id Р°РІС‚РѕСЂР°, РІ Р±РёР·РЅРµСЃ-С‡Р°С‚Рµ вЂ” РЅРµС‚.
    """

    async def __call__(self, handler, event, data):
        try:
            if getattr(event, "business_connection_id", None):
                return None
            chat = getattr(event, "chat", None)
            user = getattr(event, "from_user", None)
            if chat is not None and user is not None and int(chat.id) != int(user.id):
                try:
                    store.log_event("skip_biz_as_msg", "")
                except Exception:
                    pass
                return None
        except Exception:
            pass
        return await handler(event, data)


class BizOwnerOnly(BaseMiddleware):
    """РљРѕРјР°РЅРґС‹ РІ Р±РёР·РЅРµСЃ-С‡Р°С‚Рµ РІС‹РїРѕР»РЅСЏРµС‚ С‚РѕР»СЊРєРѕ РІР»Р°РґРµР»РµС† РїРѕРґРєР»СЋС‡РµРЅРёСЏ.

    Р•СЃР»Рё Р±РѕС‚ РїРѕРґРєР»СЋС‡С‘РЅ Сѓ РѕР±РµРёС… СЃС‚РѕСЂРѕРЅ РїРµСЂРµРїРёСЃРєРё, РѕРґРЅРѕ Рё С‚Рѕ Р¶Рµ СЃРѕРѕР±С‰РµРЅРёРµ
    РїСЂРёС…РѕРґРёС‚ РґРІР°Р¶РґС‹: С‡РµСЂРµР· РїРѕРґРєР»СЋС‡РµРЅРёРµ Р°РІС‚РѕСЂР° Рё С‡РµСЂРµР· РїРѕРґРєР»СЋС‡РµРЅРёРµ СЃРѕР±РµСЃРµРґРЅРёРєР°.
    Р’Рѕ РІС‚РѕСЂРѕР№ РґРѕСЃС‚Р°РІРєРµ РІР»Р°РґРµР»СЊС†РµРј РїРѕРґРєР»СЋС‡РµРЅРёСЏ РѕРєР°Р·С‹РІР°РµС‚СЃСЏ СЃРѕР±РµСЃРµРґРЅРёРє, Рё
    РєРѕРјР°РЅРґР° СЃСЂР°Р±Р°С‚С‹РІР°Р»Р° РІС‚РѕСЂРѕР№ СЂР°Р· РѕС‚ РµРіРѕ РёРјРµРЅРё. РџСЂРѕРІРµСЂРєР° СЃС‚РѕРёС‚ РЅР° СѓСЂРѕРІРЅРµ
    Р°РїРґРµР№С‚Р°, РїРѕС‚РѕРјСѓ С‡С‚Рѕ С‚РѕС‡РµС‡РЅС‹Рµ РѕР±СЂР°Р±РѕС‚С‡РёРєРё РєРѕРјР°РЅРґ РїРµСЂРµС…РІР°С‚С‹РІР°СЋС‚ СЃРѕРѕР±С‰РµРЅРёРµ
    СЂР°РЅСЊС€Рµ РѕР±С‰РµРіРѕ.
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
                            store.log_event("cmd_from_peer", cid)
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
                        store.log_event("bizcmd_" + txt.split()[0][1:][:20], "")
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
            await asyncio.to_thread(store.log_event, str(kind), str(cid))
        except Exception:
            pass
        return await handler(event, data)


class GateMiddleware(BaseMiddleware):
    """Р”Рѕ РїРѕРґРєР»СЋС‡РµРЅРёСЏ Р±РёР·РЅРµСЃ-С‡Р°С‚Р° СЂР°Р±РѕС‚Р°СЋС‚ С‚РѕР»СЊРєРѕ /start Рё РѕР±С‹С‡РЅС‹Р№ РІРѕРїСЂРѕСЃ РР."""

    async def __call__(self, handler, event, data):
        try:
            if await needs_connection(event):
                return None
        except Exception as exc:
            print(f"[gate] РїСЂРѕРІРµСЂРєР° РЅРµ СѓРґР°Р»Р°СЃСЊ: {type(exc).__name__}", flush=True)
        return await handler(event, data)


dp.update.outer_middleware(BizOwnerOnly())
dp.update.outer_middleware(EventLog())
dp.message.middleware(OnlyOwnChat())
dp.message.middleware(GateMiddleware())
dp.message.middleware(UserTracker())


# ---------------- РєРѕРјР°РЅРґС‹ ----------------

def parse_action(arg: str) -> str:
    """РџСЂРёРјРµРЅСЏРµС‚ РЅР°СЃС‚СЂРѕР№РєСѓ РёР· РњРёРЅРё РђРїРїСЃР° Рё РІРѕР·РІСЂР°С‰Р°РµС‚ РїРѕРґРїРёСЃСЊ."""
    uid = None
    return arg


async def send_media_by_id(message: Message, raw: str) -> None:
    """РџСЂРёСЃС‹Р»Р°РµС‚ РІР»Р°РґРµР»СЊС†Сѓ РєРѕРЅРєСЂРµС‚РЅРѕРµ С„РѕС‚Рѕ, РіРѕР»РѕСЃРѕРІРѕРµ РёР»Рё РєСЂСѓР¶РѕРє РёР· Р°СЂС…РёРІР°."""
    try:
        row = store.message_media(int(raw))
    except Exception as exc:
        print(f"[media] РЅРµС‚ Р·Р°РїРёСЃРё {raw}: {type(exc).__name__}", flush=True)
        row = {}
    kind = (row.get("media") or "").strip()
    fid = (row.get("file_id") or "").strip()
    if not fid:
        await message.answer("В«вљ пёЏ РњРµРґРёР° РЅРµ СЃРѕС…СЂР°РЅРёР»РѕСЃСЊ. РћРЅРѕ РїСЂРёРґС‘С‚ РІ Р°СЂС…РёРІ СЃРѕ СЃР»РµРґСѓСЋС‰РёРјРё СЃРѕРѕР±С‰РµРЅРёСЏРјРё.В»")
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
        print(f"[media] РѕС‚РїСЂР°РІРєР° РЅРµ СѓРґР°Р»Р°СЃСЊ: {type(exc).__name__}", flush=True)
        await message.answer("В«вљ пёЏ РќРµ СЃРјРѕРі РѕС‚РєСЂС‹С‚СЊ С„Р°Р№Р», РїРѕРїСЂРѕР±СѓР№ РїРѕР·Р¶Рµ.В»")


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
        note = "В«рџ¤– РР-Р°РІС‚РѕРѕС‚РІРµС‚ РІРєР»СЋС‡С‘РЅВ»" if arg == "ai_on" else "В«рџ¤– РР-Р°РІС‚РѕРѕС‚РІРµС‚ РІС‹РєР»СЋС‡РµРЅВ»"
    elif arg in {"afk_on", "afk_off"}:
        store.set_setting(uid, "afk", "1" if arg == "afk_on" else "0")
        note = "В«рџЊ™ Р РµР¶РёРј AFK РІРєР»СЋС‡С‘РЅВ»" if arg == "afk_on" else "В«рџЊ™ Р РµР¶РёРј AFK РІС‹РєР»СЋС‡РµРЅВ»"
    elif arg.startswith("fmt_"):
        value = arg[4:]
        if value in {"text", "short", "formal"}:
            store.set_setting(uid, "format", value)
            note = f"В«вњЌпёЏ Р¤РѕСЂРјР°С‚ РѕС‚РІРµС‚Р°: {value}В»"
    elif arg.startswith("moff_"):
        mid = arg[5:]
        if mid in MODULES:
            save_modules(uid, [m for m in installed_modules(uid) if m != mid])
            note = f"В«рџ§© РњРѕРґСѓР»СЊ {MODULES[mid][0]} СѓРґР°Р»С‘РЅВ»"
    elif arg.startswith("mod_"):
        mid = arg[4:]
        if mid in MODULES:
            mods = installed_modules(uid)
            if mid not in mods:
                mods.append(mid)
            save_modules(uid, mods)
            note = f"В«рџ§© РњРѕРґСѓР»СЊ {MODULES[mid][0]} СѓСЃС‚Р°РЅРѕРІР»РµРЅВ»"
    elif arg.startswith("media_"):
        await send_media_by_id(message, arg[6:])
        return
    elif arg == "panel":
        note = ""
    elif arg == "afktext":
        AFK_TEXT_WAIT[uid] = True
        note = "В«вњЌпёЏ РџСЂРёС€Р»Рё С‚РµРєСЃС‚ Р·Р°РіРѕС‚РѕРІРєРё РѕРґРЅРёРј СЃРѕРѕР±С‰РµРЅРёРµРјВ»"
    elif arg == "mirror":
        note = "В«рџЄћ РџСЂРёС€Р»Рё С‚РѕРєРµРЅ Р±РѕС‚Р° РёР· @BotFather РІ СЌС‚РѕС‚ С‡Р°С‚В»"
    await send_menu(message, note)


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    print("[cmd] /start РїСЂРёС€С‘Р»", flush=True)
    await send_menu(message)


@dp.message(Command("adm"))
async def cmd_adm(message: Message) -> None:
    await message.answer(
        connect_guide(),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="рџ“Ў РџСЂРѕРІРµСЂРёС‚СЊ СЃС‚Р°С‚СѓСЃ", callback_data="conn_status")]]
        ),
    )


@dp.message(Command("biz"))
async def cmd_biz(message: Message) -> None:
    await cmd_adm(message)


def find_peer_exact(user_id: int, query: str):
    """РџРѕРёСЃРє СЃС‚СЂРѕРіРѕ РїРѕ СЋР·РµСЂРЅРµР№РјСѓ, Р±РµР· СЃРѕРІРїР°РґРµРЅРёР№ РїРѕ РёРјРµРЅРё Рё РїРѕРґСЃС‚СЂРѕРєРµ."""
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
        who = row.get("author_username") or ("СЃРѕР±РµСЃРµРґРЅРёРє" if row.get("role") == "user" else "РІР»Р°РґРµР»РµС†")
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
    parts = [types.Part(text="Р”Р°РЅРЅС‹Рµ РёР· Р°СЂС…РёРІР°:\n" + data[:12000])]
    return ask_model(parts, [], instruction)


PERSON_RULES = (
    "РўС‹ СЃРѕР±РёСЂР°РµС€СЊ РґРѕСЃСЊРµ РїРѕ РїРµСЂРµРїРёСЃРєРµ СЃС‚СЂРѕРіРѕ РёР· РїСЂРµРґРѕСЃС‚Р°РІР»РµРЅРЅС‹С… СЃРѕРѕР±С‰РµРЅРёР№. "
    "РќРёС‡РµРіРѕ РЅРµ РІС‹РґСѓРјС‹РІР°Р№: РµСЃР»Рё РґР°РЅРЅС‹С… РЅРµС‚, С‚Р°Рє Рё РЅР°РїРёС€Рё. "
    "Р”РѕРіР°РґРєРё РїРѕРјРµС‡Р°Р№ СЃР»РѕРІР°РјРё В«РїРѕС…РѕР¶РµВ», В«СЃСѓРґСЏ РїРѕВ». "
    "РЎС‚СЂСѓРєС‚СѓСЂР°: РєС‚Рѕ СЌС‚Рѕ, Рѕ С‡С‘Рј РѕР±С‰Р°РµС‚РµСЃСЊ, С…Р°СЂР°РєС‚РµСЂ Рё РјР°РЅРµСЂР° СЂРµС‡Рё, РёРЅС‚РµСЂРµСЃС‹ Рё С‚РµРјС‹, "
    "РєР°Рє СЃ РЅРёРј РѕР±С‰Р°С‚СЊСЃСЏ, С‡С‚Рѕ РІР°Р¶РЅРѕ РЅРµ Р·Р°Р±С‹С‚СЊ. Р”Рѕ 12 СЃС‚СЂРѕРє."
)

CHAT_RULES = (
    "РўС‹ РїРµСЂРµСЃРєР°Р·С‹РІР°РµС€СЊ РїРµСЂРµРїРёСЃРєСѓ СЃС‚СЂРѕРіРѕ РїРѕ РїСЂРµРґРѕСЃС‚Р°РІР»РµРЅРЅС‹Рј СЃРѕРѕР±С‰РµРЅРёСЏРј. "
    "РќРёС‡РµРіРѕ РЅРµ РґРѕР±Р°РІР»СЏР№ РѕС‚ СЃРµР±СЏ. РЎС‚СЂСѓРєС‚СѓСЂР°: Рѕ С‡С‘Рј РіРѕРІРѕСЂРёР»Рё, Рє С‡РµРјСѓ РїСЂРёС€Р»Рё, "
    "С‡С‚Рѕ РѕСЃС‚Р°Р»РѕСЃСЊ РЅРµСЂРµС€С‘РЅРЅС‹Рј, РєС‚Рѕ РєРѕРјСѓ С‡С‚Рѕ РґРѕР»Р¶РµРЅ. Р”Рѕ 12 СЃС‚СЂРѕРє."
)

ME_RULES = (
    "РўС‹ РѕРїРёСЃС‹РІР°РµС€СЊ РІР»Р°РґРµР»СЊС†Р° Р°РєРєР°СѓРЅС‚Р° СЃС‚СЂРѕРіРѕ РїРѕ РµРіРѕ СЃРѕРѕР±С‰РµРЅРёСЏРј РёР· Р°СЂС…РёРІР°. "
    "Р‘РµР· РІС‹РґСѓРјРѕРє; РґРѕРіР°РґРєРё РїРѕРјРµС‡Р°Р№ СЃР»РѕРІР°РјРё В«РїРѕС…РѕР¶РµВ». РЎС‚СЂСѓРєС‚СѓСЂР°: С‡РµРј Р·Р°РЅРёРјР°РµС‚СЃСЏ, "
    "Рѕ С‡С‘Рј РіРѕРІРѕСЂРёС‚ С‡Р°С‰Рµ РІСЃРµРіРѕ, СЃС‚РёР»СЊ СЂРµС‡Рё, РїСЂРёРІС‹С‡РєРё, РёРЅС‚РµСЂРµСЃС‹. Р”Рѕ 12 СЃС‚СЂРѕРє."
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
    return f"@{name}: {text[:300]}" if name else f"СЃРѕР±РµСЃРµРґРЅРёРє: {text[:300]}"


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
        blocks.append(f"=== @{peer} ({total} СЃРѕРѕР±С‰.) ===\n" + "\n".join(lines))
    return blocks


async def reply_report(message: Message, username: str) -> None:
    uid = message.from_user.id
    found = [item for item in cids_for_username(username) if item[0] in (store.panel_cids(uid) or [])]
    if found and not is_admin_id(uid):
        pass
    if not found:
        await message.answer(
            f"В«вљ пёЏ РђРєРєР°СѓРЅС‚Р° @{username.lstrip('@')} РЅРµС‚ СЃСЂРµРґРё РїРѕРґРєР»СЋС‡С‘РЅРЅС‹С… вЂ” РµРіРѕ РїРµСЂРµРїРёСЃРєРё СЏ РЅРµ РІРёРґРµР».В»\n"
            "РџСЂРѕРІРµСЂСЊ РЅР°РїРёСЃР°РЅРёРµ РёР»Рё РїРѕРґРєР»СЋС‡Рё С‡РµСЂРµР· В«/admВ».",
            reply_markup=back_keyboard(),
        )
        return
    blocks = []
    for cid, info in found:
        owner = (info.get("username") or "").lstrip("@")
        blocks += relation_blocks(cid, owner)
    if not blocks:
        await message.answer(f"В«РЈ @{username.lstrip('@')} РїРѕРєР° РЅРµС‚ РїРµСЂРµРїРёСЃРѕРє СЃ РґРѕСЃС‚Р°С‚РѕС‡РЅС‹Рј С‡РёСЃР»РѕРј СЃРѕРѕР±С‰РµРЅРёР№.В»")
        return
    payload = "\n\n".join(blocks)[:12000]
    wait = await message.reply("рџ§  В«Р Р°Р·Р±РёСЂР°СЋ РґРёР°Р»РѕРіРё, РєС‚Рѕ РєРѕРјСѓ РїСЂРёС…РѕРґРёС‚СЃСЏвЂ¦В»")
    try:
        text = await asyncio.to_thread(db_ask, RELATION_RULES, payload)
    except Exception as exc:
        print(f"[repley] РјРѕРґРµР»СЊ: {type(exc).__name__}", flush=True)
        await message.answer("В«вљ пёЏ РњРѕРґРµР»СЊ РЅРµ РѕС‚РІРµС‚РёР»Р°, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.В»")
        return
    try:
        await wait.delete()
    except Exception:
        pass
    await message.answer(f"рџ•µпёЏ <b>РљС‚Рѕ РєРѕРјСѓ РїСЂРёС…РѕРґРёС‚СЃСЏ</b>\n\n{text}", parse_mode="HTML", reply_markup=back_keyboard())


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
            await message.answer(f"В«вљ пёЏ Р§Р°С‚Р° СЃ @{target} РЅРµС‚ РІ Р°СЂС…РёРІРµ вЂ” РЅР°РїРёС€Рё РµРјСѓ РїРµСЂРІС‹Рј.В»")
            return
        cid, chat_id = found
    else:
        await message.answer(
            "РќР°РїРёС€Рё С‚Р°Рє: В«/mute @usernameВ» РІ Р»РёС‡РєРµ СЃ Р±РѕС‚РѕРј РёР»Рё В«/muteВ» РїСЂСЏРјРѕ РІ Р±РёР·РЅРµСЃ-С‡Р°С‚Рµ."
        )
        return
    try:
        store.set_mute(cid, chat_id, target, uid)
    except Exception as exc:
        print(f"[mute] Р±Р°Р·Р°: {type(exc).__name__}", flush=True)
        await message.answer("В«вљ пёЏ РќРµ СЃРјРѕРі СЃРѕС…СЂР°РЅРёС‚СЊ РјСѓС‚.В»")
        return
    await message.answer(
        f"рџ”‡ В«@{target} Р·Р°РіР»СѓС€С‘РЅ: РµРіРѕ СЃРѕРѕР±С‰РµРЅРёСЏ Р±СѓРґСѓС‚ СѓРґР°Р»СЏС‚СЊСЃСЏ, РїРѕРєР° РЅРµ СЃРЅРёРјРµС€СЊ РјСѓС‚.В»"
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
        who = row.get("author_username") or ("РІР»Р°РґРµР»РµС†" if row.get("role") in {"me", "assistant"} else "СЃРѕР±РµСЃРµРґРЅРёРє")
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
            await message.answer("рџ“Љ <b>Р‘Р°Р·Р°</b>\n" + "\n".join(f"{k}: {v}" for k, v in stats.items()))
        elif key == "tech":
            await message.answer(f"рџ§© Р’РµСЂСЃРёСЏ {BOT_VERSION}. РњРѕРґРµР»Рё: {', '.join(MODELS)}")
        else:
            lines = ["рџЏ† <b>РўРѕРї РґРёР°Р»РѕРіРѕРІ</b>"]
            for cid in store.panel_cids(uid) or []:
                for chat_id, info in (store.peers(cid) or {}).items():
                    n = len(store.peer_messages(cid, chat_id, 500))
                    lines.append(f"вЂў @{info.get('username') or info.get('name') or chat_id} вЂ” {n}")
            await message.answer("\n".join(lines[:25]))
        return
    if key == "search":
        query = (args[0] if args else "").strip()
        if not query:
            await message.answer("В«вљ пёЏ РџСѓСЃС‚РѕР№ Р·Р°РїСЂРѕСЃ.В»")
            return
        hits = []
        for cid in store.panel_cids(uid) or []:
            for chat_id, info in (store.peers(cid) or {}).items():
                for line in chat_lines(cid, chat_id, 200):
                    if query.lower() in line.lower():
                        hits.append(f"@{info.get('username') or chat_id}: {line[:200]}")
                        break
        await message.answer("рџ”Ћ <b>РџРѕРёСЃРє</b>\n" + ("\n".join(hits[:20]) or "РЅРёС‡РµРіРѕ РЅРµ РЅР°Р№РґРµРЅРѕ"))
        return
    if key == "dossier":
        found = find_peer(uid, args[0]) if args else None
        if not found:
            await message.answer("В«вљ пёЏ Р­С‚РѕС‚ С‡РµР»РѕРІРµРє РЅРµ РЅР°Р№РґРµРЅ РІ Р°СЂС…РёРІРµ.В»")
            return
        cid, chat_id, info = found
        data = transcript(cid, chat_id)
        if not data:
            await message.answer("В«вљ пёЏ РЎРѕРѕР±С‰РµРЅРёР№ РЅРµС‚.В»")
            return
        text = await asyncio.to_thread(db_ask, PERSON_RULES, data)
        await message.answer(f"рџ‘¤ <b>@{info.get('username') or chat_id}</b>\n\n{text}")
        return
    if key in {"archive", "summary", "balance", "words", "mood", "export"}:
        pair = find_pair(uid, args[0], args[1]) if len(args) >= 2 else None
        if not pair:
            await message.answer("В«вљ пёЏ РќРµ РЅР°С€С‘Р» РґРёР°Р»РѕРі СЌС‚РёС… РґРІСѓС… Р»СЋРґРµР№ РІ Р±Р°Р·Рµ.В»")
            return
        cid, chat_id = pair
        lines = chat_lines(cid, chat_id, 100)
        if not lines:
            await message.answer("В«вљ пёЏ Р’ СЌС‚РѕРј РґРёР°Р»РѕРіРµ РЅРµС‚ СЃРѕРѕР±С‰РµРЅРёР№.В»")
            return
        if key == "archive":
            head = f"рџ—‚ <b>@{args[0].lstrip('@')} в†” @{args[1].lstrip('@')}</b> вЂ” РїРѕСЃР»РµРґРЅРёРµ {len(lines)} СЃРѕРѕР±С‰РµРЅРёР№:"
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
            body = "\n".join(f"вЂў {who}: {n} ({round(n * 100 / total)}%)" for who, n in sorted(owners.items(), key=lambda x: -x[1]))
            await message.answer("вљ–пёЏ <b>РљС‚Рѕ Р±РѕР»СЊС€Рµ РїРёС€РµС‚</b>\n" + body)
            return
        if key == "words":
            import collections
            counter = collections.Counter()
            for line in lines:
                for word in re.findall(r"[A-Za-zРђ-РЇР°-СЏРЃС‘]{4,}", line):
                    counter[word.lower()] += 1
            body = ", ".join(f"{w} ({n})" for w, n in counter.most_common(25))
            await message.answer("рџ”¤ <b>Р§Р°СЃС‚С‹Рµ СЃР»РѕРІР°</b>\n" + (body or "РјР°Р»Рѕ РґР°РЅРЅС‹С…"))
            return
        instruction = ME_RULES if key == "mood" else CHAT_RULES
        text = await asyncio.to_thread(db_ask, instruction, "\n".join(lines))
        await message.answer(f"рџ§  <b>{PROMPTS[key][0]}</b>\n\n{text}")
        return
    await message.answer("В«вљ пёЏ Р­С‚РѕС‚ РїСЂРѕРјС‚ РµС‰С‘ РЅРµ РїРѕРґРєР»СЋС‡С‘РЅ.В»")


async def promt_accept(message: Message, uid: int, raw: str) -> None:
    key = CODE_TO_KEY.get(raw.strip().upper()) or (raw.strip().lower() if raw.strip().lower() in PROMPT_TEXTS else None)
    if not key:
        await message.answer("В«вљ пёЏ РџСЂРѕРјС‚ РЅРµРІРµСЂРЅС‹Р№. РџРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р· РёР»Рё /reset.В»")
        return
    active = store.prompt_active(uid, key)
    if not active and not is_admin_id(uid):
        PROMT_WAIT.pop(uid, None)
        await message.answer("В«рџ’і РџСЂРѕРјС‚ РЅРµ РєСѓРїР»РµРЅ. РљСѓРїРё: В«/promtsВ».В»")
        return
    need = PROMT_NEEDS.get(key)
    if not need:
        PROMT_WAIT.pop(uid, None)
        await run_prompt(message, key, [])
        return
    PROMT_WAIT[uid] = {"step": need, "key": key}
    if need == "pair":
        await message.answer("РџСЂРѕРјС‚ РїСЂРёРЅСЏС‚. РџСЂРёС€Р»Рё РґРІР° СЋР·РµСЂРЅРµР№РјР° С‡РµСЂРµР· РїСЂРѕР±РµР»: @РЅРёРє1 @РЅРёРє2")
    elif need == "one":
        await message.answer("РџСЂРѕРјС‚ РїСЂРёРЅСЏС‚. РџСЂРёС€Р»Рё РѕРґРёРЅ СЋР·РµСЂРЅРµР№Рј: @РЅРёРє")
    else:
        await message.answer("РџСЂРѕРјС‚ РїСЂРёРЅСЏС‚. РџСЂРёС€Р»Рё СЃР»РѕРІРѕ РёР»Рё С„СЂР°Р·Сѓ РґР»СЏ РїРѕРёСЃРєР°.")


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
            await message.answer("РќСѓР¶РЅРѕ РґРІР° СЋР·РµСЂРЅРµР№РјР°: @РЅРёРє1 @РЅРёРє2")
            return
        PROMT_WAIT.pop(uid, None)
        await run_prompt(message, key, names[:2])
        return
    if step == "one":
        match = re.search(r"@?([A-Za-z0-9_]{3,64})", text)
        if not match:
            await message.answer("РќРµ РїРѕРЅСЏР» СЋР·РµСЂРЅРµР№Рј. РќР°РїРёС€Рё С‚Р°Рє: @username")
            return
        PROMT_WAIT.pop(uid, None)
        await run_prompt(message, key, [match.group(1)])
        return
    PROMT_WAIT.pop(uid, None)
    await run_prompt(message, key, [text.strip()])


TOPIC_LABELS = ("РЅР°С‡РёРЅР°СЋС‰Р°СЏ РїР°СЂР°", "РІРѕР·РјРѕР¶РЅР°СЏ Р±СѓРґСѓС‰Р°СЏ РїР°СЂР°", "РІРѕР·РјРѕР¶РЅР°СЏ РїР°СЂР°",
                "Р±СѓРґСѓС‰Р°СЏ РїР°СЂР°", "Р»СѓС‡С€РёР№ РґСЂСѓРі", "Р»СѓС‡С€Р°СЏ РїРѕРґСЂСѓРіР°", "РґСЂСѓР·СЊСЏ", "РїСЂРёСЏС‚РµР»Рё",
                "РєРѕР»Р»РµРіРё", "СЂРѕРґРЅСЏ", "СЂРѕРґСЃС‚РІРµРЅРЅРёРє", "РїР°СЂР°")


def pretty(text: str) -> str:
    """РЈР±РёСЂР°РµС‚ Р·РІС‘Р·РґРѕС‡РєРё, С‚РµРјС‹ РґРµР»Р°РµС‚ Р¶РёСЂРЅС‹РјРё, СЋР·РµСЂРЅРµР№РјС‹ РїРѕРґС‡С‘СЂРєРЅСѓС‚С‹РјРё."""
    import html as _html
    out = _html.escape(text or "", quote=False)
    out = out.replace("**", "").replace("__", "")
    out = out.replace("*", "")
    for label in sorted(TOPIC_LABELS, key=len, reverse=True):
        out = re.sub(rf"(?i)(?<![\w>]){re.escape(label)}(?![\w<])", f"<b>{label}</b>", out)
    out = re.sub(r"(?<![\w>])@([A-Za-z0-9_]{3,64})", r"<u>@\1</u>", out)
    return out


SPY_PAIR_RULES = (
    "Р Р°Р·Р±РµСЂРё РїРµСЂРµРїРёСЃРєСѓ РґРІСѓС… Р»СЋРґРµР№ РїРѕРґСЂРѕР±РЅРѕ, 8вЂ“12 СЃС‚СЂРѕРє. РћР±СЏР·Р°С‚РµР»СЊРЅРѕ: "
    "1) С‚РѕРЅ РѕР±С‰РµРЅРёСЏ Рё РєР°Рє РѕРЅ РјРµРЅСЏРµС‚СЃСЏ; 2) 3вЂ“5 С‚РµРј, Рѕ С‡С‘Рј РіРѕРІРѕСЂСЏС‚ С‡Р°С‰Рµ РІСЃРµРіРѕ; "
    "3) РєС‚Рѕ РїСЂРѕСЏРІР»СЏРµС‚ РёРЅРёС†РёР°С‚РёРІСѓ Рё РєС‚Рѕ Р±РѕР»СЊС€Рµ Р·Р°РёРЅС‚РµСЂРµСЃРѕРІР°РЅ; "
    "4) РєРµРј РѕРЅРё РїСЂРёС…РѕРґСЏС‚СЃСЏ РґСЂСѓРі РґСЂСѓРіСѓ вЂ” РґСЂСѓР·СЊСЏ, РїСЂРёСЏС‚РµР»Рё, РїР°СЂР°, РЅР°С‡РёРЅР°СЋС‰Р°СЏ РїР°СЂР°, РєРѕР»Р»РµРіРё, СЂРѕРґРЅСЏ; "
    "5) РґРІР°-С‚СЂРё РїСЂРµРґРїРѕР»РѕР¶РµРЅРёСЏ Рѕ СЂР°Р·РІРёС‚РёРё РѕС‚РЅРѕС€РµРЅРёР№, РєР°Р¶РґРѕРµ СЃРѕ СЃР»РѕРІР° В«РїРѕС…РѕР¶РµВ». "
    "Р’РђР–РќРћ: РѕР±СЃСѓР¶РґРµРЅРёРµ С‡СѓР¶РѕР№ РїР°СЂС‹ РёР»Рё РѕС‚РЅРѕС€РµРЅРёР№ С‚СЂРµС‚СЊРёС… Р»РёС† РќР• Р·РЅР°С‡РёС‚, С‡С‚Рѕ РѕРЅРё СЃР°РјРё РїР°СЂР°. "
    "РћС‚РЅРѕС€РµРЅРёСЏ РѕРїСЂРµРґРµР»СЏР№ С‚РѕР»СЊРєРѕ РїРѕ РѕР±СЂР°С‰РµРЅРёСЏРј Рё РёРЅРёС†РёР°С‚РёРІРµ РґСЂСѓРі Рє РґСЂСѓРіСѓ. "
    "РќРµ РёСЃРїРѕР»СЊР·СѓР№ Р·РІС‘Р·РґРѕС‡РєРё Рё Markdown."
)

SPY_LIST_RULES = (
    "РџРѕ С„СЂР°РіРјРµРЅС‚Р°Рј РїРµСЂРµРїРёСЃРѕРє СЃРѕСЃС‚Р°РІСЊ СЃРїРёСЃРѕРє СЃРѕР±РµСЃРµРґРЅРёРєРѕРІ. Р¤РѕСЂРјР°С‚ вЂ” РїРѕ РѕРґРЅРѕР№ СЃС‚СЂРѕРєРµ:\n"
    "вЂў @РЅРёРє вЂ” РєРµРј РїСЂРёС…РѕРґРёС‚СЃСЏ вЂ” Рѕ С‡С‘Рј РѕР±С‰Р°СЋС‚СЃСЏ вЂ” С‚РѕРЅ.\n"
    "Р”РѕРіР°РґРєРё РїРѕРјРµС‡Р°Р№ В«РїРѕС…РѕР¶РµВ», РЅРёС‡РµРіРѕ РЅРµ РІС‹РґСѓРјС‹РІР°Р№."
)

SPY_ME_RULES = (
    "РћРїРёС€Рё РІР»Р°РґРµР»СЊС†Р° Р°РєРєР°СѓРЅС‚Р° РїРѕ РµРіРѕ РїРµСЂРµРїРёСЃРєР°Рј: С…Р°СЂР°РєС‚РµСЂ, РёРЅС‚РµСЂРµСЃС‹, СЃС‚РёР»СЊ, Рѕ С‡С‘Рј РіРѕРІРѕСЂРёС‚ С‡Р°С‰Рµ РІСЃРµРіРѕ. "
    "РћР±СЏР·Р°С‚РµР»СЊРЅРѕ РїРµСЂРµС‡РёСЃР»Рё Р’РЎР•РҐ СЃРѕР±РµСЃРµРґРЅРёРєРѕРІ, РєРѕС‚РѕСЂС‹Рµ РІСЃС‚СЂРµС‡Р°СЋС‚СЃСЏ РІ РїРµСЂРµРїРёСЃРєР°С…, СЃ РёС… @СЋР·РµСЂРЅРµР№РјР°РјРё. "
    "Р—Р°С‚РµРј РѕС‚РґРµР»СЊРЅРѕ: РєС‚Рѕ, РїРѕС…РѕР¶Рµ, Р»СѓС‡С€РёР№ РґСЂСѓРі, РєС‚Рѕ РІРѕР·РјРѕР¶РЅР°СЏ РїР°СЂР° РёР»Рё Р±СѓРґСѓС‰Р°СЏ РїР°СЂР° вЂ” СЃ РѕР±РѕСЃРЅРѕРІР°РЅРёРµРј "
    "РёРјРµРЅРЅРѕ РёР· С‚РѕРіРѕ, РєР°Рє РѕРЅРё РѕР±С‰Р°СЋС‚СЃСЏ РјРµР¶РґСѓ СЃРѕР±РѕР№. РќРµ РїСѓС‚Р°Р№ РѕР±СЃСѓР¶РґРµРЅРёРµ С‡СѓР¶РѕР№ РїР°СЂС‹ СЃ РѕС‚РЅРѕС€РµРЅРёСЏРјРё РІР»Р°РґРµР»СЊС†Р°. "
    "РќРµ РёСЃРїРѕР»СЊР·СѓР№ Р·РІС‘Р·РґРѕС‡РєРё Рё Markdown. Р”РѕРіР°РґРєРё РїРѕРјРµС‡Р°Р№ В«РїРѕС…РѕР¶РµВ». Р”Рѕ 20 СЃС‚СЂРѕРє."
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
    return out


def admin_query_blocked(user_id, *names) -> bool:
    """РџСЂРѕ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂРѕРІ РјРѕР¶РµС‚ СЃРїСЂР°С€РёРІР°С‚СЊ С‚РѕР»СЊРєРѕ СЃР°Рј Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂ."""
    if is_admin_id(user_id):
        return False
    protected = admin_usernames()
    for name in names:
        if (name or "").strip().lstrip("@").lower() in protected:
            return True
    return False


def spy_miss(uid: int, label: str, prefix: str = "Р’ Р±Р°Р·Рµ РЅРµС‚") -> str:
    """РћС‚РєР°Р· СЃ РґРёР°РіРЅРѕСЃС‚РёРєРѕР№: РєР°РєР°СЏ РІРµСЂСЃРёСЏ Рё СЃРєРѕР»СЊРєРѕ РґРёР°Р»РѕРіРѕРІ РІРёРґРёС‚ Р±РѕС‚."""
    try:
        count = len(store.panel_dialogs(int(uid or 0), 500) or [])
    except Exception:
        count = -1
    try:
        store.log_event("spy_miss", f"{int(uid or 0)}:{label[:40]}")
    except Exception:
        pass
    return f"В«{prefix} {label}. v{BOT_VERSION}, РґРёР°Р»РѕРіРѕРІ Сѓ РІР°СЃ: {count}В»"


def global_users_map(limit: int = 2000):
    """username -> id РїРѕ РІСЃРµР№ Р±Р°Р·Рµ: РІР»Р°РґРµР»СЊС†С‹ РїРѕРґРєР»СЋС‡РµРЅРёР№ Рё СЃРѕР±РµСЃРµРґРЅРёРєРё."""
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
            "РІР»Р°РґРµР»РµС†" if (row.get("role") or "") == "me" else "СЃРѕР±РµСЃРµРґРЅРёРє"
        )
        lines.append(f"@{who}: {text[:300]}")
    return "\n".join(lines)


def can_scan_base(user_id) -> bool:
    """РљРѕРјР°РЅРґС‹ СЃРјРѕС‚СЂСЏС‚ РІСЃСЋ Р±Р°Р·Сѓ: Р°РґРјРёРЅР°Рј Рё РІР»Р°РґРµР»СЊС†Р°Рј РїРѕРґРєР»СЋС‡РµРЅРёР№."""
    try:
        if is_admin_id(user_id):
            return True
        return bool(store.panel_cids(int(user_id or 0)))
    except Exception:
        return False


def find_peer(user_id: int, query: str):
    """РС‰РµС‚ СЃРѕР±РµСЃРµРґРЅРёРєР°. РђРґРјРёРЅСѓ вЂ” РїРѕ РІСЃРµР№ Р±Р°Р·Рµ, РѕСЃС‚Р°Р»СЊРЅС‹Рј вЂ” С‚РѕР»СЊРєРѕ СЃРІРѕР№ Р°СЂС…РёРІ."""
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
    """РС‰РµС‚ С‡Р°С‚ РґРІСѓС… Р»СЋРґРµР№. РђРґРјРёРЅСѓ вЂ” РїРѕ РІСЃРµР№ Р±Р°Р·Рµ."""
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
    """Р‘Р»РѕРєРё РїРµСЂРµРїРёСЃРєРё. РђРґРјРёРЅСѓ вЂ” РїРѕ РІСЃРµР№ Р±Р°Р·Рµ, РѕСЃС‚Р°Р»СЊРЅС‹Рј вЂ” С‚РѕР»СЊРєРѕ СЃРІРѕР№ Р°СЂС…РёРІ."""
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
            await message.answer(spy_miss(message.from_user.id, "СЃРѕРѕР±С‰РµРЅРёР№ СЌС‚РѕРіРѕ РґРёР°Р»РѕРіР°"))
            return
        instruction = SPY_PAIR_RULES
        head = f"рџ•µпёЏ <b>@{a} в†” @{b}</b>"
    else:
        p1 = find_peer(uid, first)
        p2 = find_peer(uid, second)
        if not p1 and not p2:
            await message.answer(spy_miss(message.from_user.id, f"@{a} Рё @{b}"))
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
        head = f"рџ•µпёЏ <b>@{a}</b> Рё <b>@{b}</b>"
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, instruction, data)
    except Exception:
        await message.answer("В«вљ пёЏ РњРѕРґРµР»СЊ РЅРµ РѕС‚РІРµС‚РёР»Р°, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.В»")
        return
    await message.answer(head + "\n\n" + pretty(text), parse_mode="HTML")


async def spy_person(message: Message, username: str) -> None:
    if admin_query_blocked(message.from_user.id, username):
        await message.answer("\u00ab\u042d\u0442\u043e \u0430\u0434\u043c\u0438\u043d\u0438\u0441\u0442\u0440\u0430\u0442\u043e\u0440 \u0431\u043e\u0442\u0430. \u0421\u043f\u0440\u0430\u0448\u0438\u0432\u0430\u0442\u044c \u043e \u043d\u0451\u043c \u043c\u043e\u0436\u0435\u0442 \u0442\u043e\u043b\u044c\u043a\u043e \u0441\u0430\u043c \u0430\u0434\u043c\u0438\u043d\u0438\u0441\u0442\u0440\u0430\u0442\u043e\u0440.\u00bb")
        return
    blocks = owner_blocks(message.from_user.id, username)
    if not blocks:
        await message.answer(spy_miss(message.from_user.id, f"РїРµСЂРµРїРёСЃРѕРє @{username.lstrip('@')}"))
        return
    data = "\n\n".join(blocks)[:12000]
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, SPY_LIST_RULES, data)
    except Exception:
        await message.answer("В«вљ пёЏ РњРѕРґРµР»СЊ РЅРµ РѕС‚РІРµС‚РёР»Р°, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.В»")
        return
    await message.answer(f"рџ‘Ґ <b>РљСЂСѓРі РѕР±С‰РµРЅРёСЏ @{username.lstrip('@')}</b>\n\n" + pretty(text), parse_mode="HTML")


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
        await message.answer(spy_miss(message.from_user.id, "РїРµСЂРµРїРёСЃРѕРє, С‡С‚РѕР±С‹ СЂР°СЃСЃРєР°Р·Р°С‚СЊ Рѕ С‚РµР±Рµ", "Р’ Р±Р°Р·Рµ РїРѕРєР° РЅРµС‚"))
        return
    await message.bot.send_chat_action(message.chat.id, "typing")
    try:
        text = await asyncio.to_thread(db_ask, SPY_ME_RULES, "\n\n".join(blocks)[:12000])
    except Exception:
        await message.answer("В«вљ пёЏ РњРѕРґРµР»СЊ РЅРµ РѕС‚РІРµС‚РёР»Р°, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.В»")
        return
    await message.answer(f"рџ‘¤ <b>Рћ С‚РµР±Рµ</b>\n\n" + pretty(text), parse_mode="HTML")


@dp.message(Command("repley"))
async def cmd_repley(message: Message) -> None:
    parts = (message.text or "").split()
    names = [p for p in parts[1:] if p.startswith("@")]
    if len(names) >= 2:
        await spy_pair(message, names[0], names[1])
        return
    SPY_WAIT[message.from_user.id] = "pair"
    await message.answer("В«РџСЂРёС€Р»Рё РґРІР° СЋР·РµСЂРЅРµР№РјР° С‡РµСЂРµР· РїСЂРѕР±РµР»: @РЅРёРє1 @РЅРёРє2В»")


@dp.message(Command("tgyou"))
async def cmd_tgyou(message: Message) -> None:
    parts = (message.text or "").split()
    names = [p for p in parts[1:] if p.startswith("@")]
    if names:
        await spy_person(message, names[0])
        return
    SPY_WAIT[message.from_user.id] = "one"
    await message.answer("В«РџСЂРёС€Р»Рё РѕРґРёРЅ СЋР·РµСЂРЅРµР№Рј: @РЅРёРєВ»")


@dp.message(Command("abaytme"))
async def cmd_abaytme(message: Message) -> None:
    await spy_me(message)


@dp.message(Command("users"))
async def cmd_users(message: Message) -> None:
    if not is_admin(message):
        await message.answer("РўРѕР»СЊРєРѕ РґР»СЏ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂР°.")
        return
    rows = store.users(100)
    lines = [f"рџ‘Ґ РџРѕР»СЊР·РѕРІР°С‚РµР»РµР№: {len(rows)}", ""]
    for row in rows[:40]:
        lines.append(f"вЂў {row['user_id']} @{row['username'] or 'вЂ”'}")
    await message.answer("\n".join(lines))


@dp.message(Command("broadcast"))
async def cmd_broadcast(message: Message) -> None:
    if not is_admin(message):
        await message.answer("РўРѕР»СЊРєРѕ РґР»СЏ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂР°.")
        return
    text = (message.text or "").partition(" ")[2].strip()
    if not text:
        await message.answer("РќР°РїРёС€Рё С‚Р°Рє: /broadcast С‚РµРєСЃС‚")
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
    await message.answer(f"рџ“Ј РћС‚РїСЂР°РІР»РµРЅРѕ: {ok}. РќРµ РґРѕС€Р»Рѕ: {failed}.")


@dp.message(Command("tech"))
async def cmd_tech(message: Message) -> None:
    if not is_admin(message):
        await message.answer("РўРѕР»СЊРєРѕ РґР»СЏ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂР°.")
        return
    stats = store.db_stats()
    await message.answer(
        "рџ›  РўРµС…РЅРёС‡РµСЃРєР°СЏ С‡Р°СЃС‚СЊ\n\n"
        f"Р’РµСЂСЃРёСЏ: {BOT_VERSION}\n"
        f"РњРѕРґРµР»Рё: {', '.join(MODELS)}\n"
        f"РЎРѕРѕР±С‰РµРЅРёР№ РІ Р±Р°Р·Рµ: {stats['messages']}\n"
        f"РџРѕР»СЊР·РѕРІР°С‚РµР»РµР№: {stats['users']} В· С‡Р°С‚РѕРІ: {stats['chats']}"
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
    line = ("вњ… <b>РџРѕРґРєР»СЋС‡С‘РЅ</b>" if connected else "вљЄ <b>РќРµ РїРѕРґРєР»СЋС‡С‘РЅ</b>")
    if name:
        line += f" вЂ” @{name}"
    lines = ["рџ“Ў <b>РЎС‚Р°С‚СѓСЃ</b>", "", line, "", "<b>Android</b>",
             f"РќР°СЃС‚СЂРѕР№РєРё в†’ РђРєРєР°СѓРЅС‚ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ в†’ РІС‹Р±СЂР°С‚СЊ @{BOT_USERNAME} в†’ СЂР°Р·СЂРµС€РёС‚СЊ РІСЃС‘.",
             "", "<b>iPhone</b>",
             f"РќР°СЃС‚СЂРѕР№РєРё в†’ РњРѕР№ РїСЂРѕС„РёР»СЊ в†’ РР·РјРµРЅРёС‚СЊ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ в†’ РІСЃС‚Р°РІРёС‚СЊ @{BOT_USERNAME} в†’ РґР°С‚СЊ РІСЃРµ СЂР°Р·СЂРµС€РµРЅРёСЏ."]
    try:
        me = await asyncio.wait_for(message.bot.get_me(), timeout=2)
    except Exception:
        me = None
    allowed = getattr(me, "can_connect_to_business", None) if me else None
    if allowed is False:
        lines += ["", "вљ™пёЏ Business Mode Сѓ Р±РѕС‚Р° РІС‹РєР»СЋС‡РµРЅ вЂ” РІРєР»СЋС‡Рё РІ @BotFather."]
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="в¬…пёЏ Р’ РјРµРЅСЋ", callback_data="menu_main")],
            [InlineKeyboardButton(text="рџ¤– РќР°СЃС‚СЂРѕР№РєРё Android", url="tg://settings"),
             InlineKeyboardButton(text="рџЌЏ РќР°СЃС‚СЂРѕР№РєРё iPhone", url="tg://settings")],
        ]
    )
    await message.answer("\n".join(lines), parse_mode="HTML", reply_markup=kb)


def menu_cover():
    """РћР±Р»РѕР¶РєР° РјРµРЅСЋ: СЃРѕС…СЂР°РЅС‘РЅРЅС‹Р№ file_id РёР»Рё Р»РѕРєР°Р»СЊРЅС‹Р№ cover.png."""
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
    """РџСЂР°РІРёС‚ РєР°СЂС‚РѕС‡РєСѓ РјРµРЅСЋ: РєР°СЂС‚РёРЅРєР°, РїРѕРґРїРёСЃСЊ Рё РєРЅРѕРїРєРё РѕСЃС‚Р°СЋС‚СЃСЏ РѕРґРЅРёРј СЃРѕРѕР±С‰РµРЅРёРµРј."""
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
    line = ("В«вњ… РџРѕРґРєР»СЋС‡С‘РЅВ»" if connected else "В«вљЄ РќРµ РїРѕРґРєР»СЋС‡С‘РЅВ»")
    if name:
        line += f" вЂ” В«@{name}В»"
    line += "\n\nВ«Android: РќР°СЃС‚СЂРѕР№РєРё в†’ РђРєРєР°СѓРЅС‚ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ.В»"
    line += f"\nВ«Р’С‹Р±СЂР°С‚СЊ @{BOT_USERNAME}, СЂР°Р·СЂРµС€РёС‚СЊ РІСЃС‘.В»"
    line += "\n\nВ«iPhone: РќР°СЃС‚СЂРѕР№РєРё в†’ РњРѕР№ РїСЂРѕС„РёР»СЊ в†’ РР·РјРµРЅРёС‚СЊ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ.В»"
    line += f"\nВ«Р’СЃС‚Р°РІРёС‚СЊ @{BOT_USERNAME}, РґР°С‚СЊ РІСЃРµ СЂР°Р·СЂРµС€РµРЅРёСЏ.В»"
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="рџ”„ РћР±РЅРѕРІРёС‚СЊ", callback_data="conn_status")],
            [InlineKeyboardButton(text="в¬…пёЏ Р’ РјРµРЅСЋ", callback_data="menu_main")],
            [InlineKeyboardButton(text="рџ¤– РќР°СЃС‚СЂРѕР№РєРё Android", url="tg://settings"),
             InlineKeyboardButton(text="рџЌЏ РќР°СЃС‚СЂРѕР№РєРё iPhone", url="tg://settings")],
        ]
    )
    await push_card(callback, "В«рџ“Ў РЎС‚Р°С‚СѓСЃВ»\n\n" + line, keyboard)


async def cb_conn_help(callback: CallbackQuery) -> None:
    await callback.answer()
    await push_card(callback, connect_guide(), back_keyboard())


@dp.callback_query(F.data == "about_bot")
async def cb_about_bot(callback: CallbackQuery) -> None:
    await callback.answer()
    text = (
        "В«рџ“– Р§С‚Рѕ СѓРјРµСЋВ»\n\n"
        "<blockquote>"
        "В«рџ’¬ РћС‚РІРµС‡Р°СЋ РЅР° Р»СЋР±РѕР№ РІРѕРїСЂРѕСЃ Рё РґРµСЂР¶Сѓ РєРѕРЅС‚РµРєСЃС‚В»\n"
        "В«рџ“ё Р Р°Р·Р±РёСЂР°СЋ Р·Р°РґР°С‡Рё СЃ С„РѕС‚РѕВ»\n"
        "В«рџ—‚ Р’РµРґСѓ Р°СЂС…РёРІ РїРµСЂРµРїРёСЃРѕРє BusinessВ»\n"
        "В«рџ¤– РћС‚РІРµС‡Р°СЋ Р·Р° С‚РµР±СЏ, РїРѕРєР° С‚С‹ РѕС„Р»Р°Р№РЅВ»\n"
        "В«рџ”‡ РњСѓС‚ Рё СЂР°Р·РјСѓС‚ СЃРѕР±РµСЃРµРґРЅРёРєР°В»\n"
        "В«рџ§Є РџСЂРѕРјС‚С‹ Р·Р° Р·РІС‘Р·РґС‹В»\n"
        "В«рџЄћ Р—РµСЂРєР°Р»Рѕ вЂ” СЃРІРѕР№ Р±РѕС‚ СЃ С‚РµРј Р¶Рµ РјРѕР·РіРѕРјВ»"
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
    text = "В«рџЊ РЎС‚Р°РЅРґР°СЂС‚РЅС‹Р№ СЂРµР¶РёРј РІРєР»СЋС‡С‘РЅВ»" if new_mode == "normal" else "В«рџ€ Р—Р»РѕР№ СЂРµР¶РёРј РІРєР»СЋС‡С‘РЅВ»"
    await push_card(callback, text, back_keyboard())


@dp.callback_query(F.data == "mirror")
async def cb_mirror(callback: CallbackQuery) -> None:
    if MIRRORS_OFF:
        await callback.answer("Р’ С‚РµСЃС‚РѕРІРѕР№ РєРѕРїРёРё Р»РёС‡РЅС‹Рµ Р±РѕС‚С‹ РѕС‚РєР»СЋС‡РµРЅС‹", show_alert=True)
        return
    await callback.answer()
    if callback.from_user is None:
        return
    MIRROR_WAIT[callback.from_user.id] = True
    await push_card(
        callback,
        "В«рџЄћ Р›РёС‡РЅС‹Р№ Р±РѕС‚В»\n\n"
        "РџСЂРёС€Р»Рё С‚РѕРєРµРЅ РЅРѕРІРѕРіРѕ Р±РѕС‚Р° РёР· @BotFather (/newbot).\n"
        "РљРѕРїРёСЏ Р±СѓРґРµС‚ РѕС‚РІРµС‡Р°С‚СЊ С‚Р°Рє Р¶Рµ, РєР°Рє РѕСЃРЅРѕРІРЅРѕР№ Р±РѕС‚.",
        InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="рџЄћ РћС‚РєСЂС‹С‚СЊ @BotFather", url="https://t.me/BotFather")],
                [InlineKeyboardButton(text="в†ђ Р’ РіР»Р°РІРЅРѕРµ РјРµРЅСЋ", callback_data="menu_main")],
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
    """РћРґРЅРѕСЂР°Р·РѕРІРѕРµ (СЃР°РјРѕСѓРЅРёС‡С‚РѕР¶Р°СЋС‰РµРµСЃСЏ) СЃРѕРѕР±С‰РµРЅРёРµ РёР»Рё РјРµРґРёР°."""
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
    """РљР°РєРёРµ РїРѕР»СЏ СЂРµР°Р»СЊРЅРѕ РїСЂРёС€Р»Рё Сѓ РјРµРґРёР° вЂ” РґР»СЏ РґРёР°РіРЅРѕСЃС‚РёРєРё РѕРґРЅРѕСЂР°Р·РѕРІС‹С…."""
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
        return "[С„РѕС‚Рѕ]"
    if message.video:
        return "[РІРёРґРµРѕ]"
    if message.voice:
        return "[РіРѕР»РѕСЃРѕРІРѕРµ]"
    if message.video_note:
        return "[РєСЂСѓР¶РѕРє]"
    if message.audio:
        return "[Р°СѓРґРёРѕ]"
    if message.document:
        return "[С„Р°Р№Р»] " + (message.document.file_name or "")
    return "[СЃРѕРѕР±С‰РµРЅРёРµ]"


@dp.business_connection()
async def on_business_connection(connection) -> None:
    try:
        await _save_connection_event(connection)
    except Exception:
        import traceback
        print("[business] РѕС€РёР±РєР° РѕР±СЂР°Р±РѕС‚РєРё РїРѕРґРєР»СЋС‡РµРЅРёСЏ:", flush=True)
        traceback.print_exc()


async def recheck_connection(cid: str) -> None:
    """Р§РµСЂРµР· 30 СЃРµРєСѓРЅРґ СЃРјРѕС‚СЂРёС‚, РЅРµ РІС‹РєР»СЋС‡РёР» Р»Рё Telegram РїРѕРґРєР»СЋС‡РµРЅРёРµ СЃР°Рј."""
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
        print(f"[recheck] {cid} РѕС€РёР±РєР°: {type(exc).__name__}", flush=True)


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
        "rights": rights_dict(connection),
    }
    saved = False
    for attempt in range(2):
        try:
            store.save_connection(connection.id, info)
            saved = True
            break
        except Exception as exc:
            print(f"[business] СЃРѕС…СЂР°РЅРµРЅРёРµ РЅРµ СѓРґР°Р»РѕСЃСЊ (РїРѕРїС‹С‚РєР° {attempt + 1}): "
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
        "рџ”Њ <b>РђРєРєР°СѓРЅС‚ РїРѕРґРєР»СЋС‡С‘РЅ</b>\n"
        "РќР°С‡Р°Р» СЃРѕС…СЂР°РЅСЏС‚СЊ РґРёР°Р»РѕРіРё РІ Р°СЂС…РёРІ. РљРѕРјР°РЅРґС‹ СЃР»РµР¶РєРё Рё РџР°РЅРµР»СЊРєР° РѕС‚РєСЂС‹С‚С‹.\n\n"
        if connection.is_enabled
        else "вљЄ <b>РђРєРєР°СѓРЅС‚ РѕС‚РєР»СЋС‡С‘РЅ</b>\n"
             "РќРѕРІС‹Рµ СЃРѕРѕР±С‰РµРЅРёСЏ РЅРµ СЃРѕС…СЂР°РЅСЏСЋ, Р°СЂС…РёРІ РїРѕ СЌС‚РѕРјСѓ Р°РєРєР°СѓРЅС‚Сѓ СЃРѕС…СЂР°РЅС‘РЅ Рё Р·Р°РјРѕСЂРѕР¶РµРЅ.\n"
             "РџРѕРґРєР»СЋС‡РёС€СЊ СЃРЅРѕРІР° вЂ” РїСЂРѕРґРѕР»Р¶Сѓ СЃ С‚РѕРіРѕ Р¶Рµ РјРµСЃС‚Р°.\n\n"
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
    """РЎРєР°С‡РёРІР°РµС‚ С„Р°Р№Р» РїРѕ file_id Рё РєР»Р°РґС‘С‚ РІ media_blobs: РіРѕРґРёС‚СЃСЏ Рё РґР»СЏ РЅРѕРІС‹С…, Рё РґР»СЏ СЃС‚Р°СЂС‹С…."""
    try:
        f = await bot.get_file(file_id)
    except Exception as exc:
        try:
            store.log_event("media_get_" + type(exc).__name__, str(mid))
        except Exception:
            pass
        return False
    buf = io.BytesIO()
    try:
        await bot.download_file(f.file_path, destination=buf)
    except Exception as exc:
        try:
            store.log_event("media_dl_" + type(exc).__name__, str(mid))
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
            store.log_event("media_save_" + type(exc).__name__, str(mid))
        except Exception:
            pass
        return False
    return True


async def save_media_copy(message: Message, cid: str) -> None:
    """РЎРєР°С‡РёРІР°РµС‚ РјРµРґРёР° РёР· С‡Р°С‚Р° Рё РєР»Р°РґС‘С‚ РІ Р±Р°Р·Сѓ, С‡С‚РѕР±С‹ РџР°РЅРµР»СЊРєР° РµРіРѕ РїСЂРѕРёРіСЂС‹РІР°Р»Р°."""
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
        print(f"[media] {'СЃРѕС…СЂР°РЅРµРЅРѕ' if ok else 'РЅРµ СЃРѕС…СЂР°РЅРµРЅРѕ'} РІ Р±Р°Р·Сѓ: id={mid} kind={kind}", flush=True)
    except Exception as exc:
        print(f"[media] РЅРµ СЃРѕС…СЂР°РЅРµРЅРѕ: {type(exc).__name__}: {str(exc)[:120]}", flush=True)


MEDIA_BACKFILL_RUNNING = False


async def backfill_media(bot) -> None:
    """РџСЂРѕС…РѕРґРёС‚ РїРѕ РІСЃРµР№ Р±Р°Р·Рµ Рё РґРѕРєР°С‡РёРІР°РµС‚ РјРµРґРёР°, Сѓ РєРѕС‚РѕСЂРѕРіРѕ РµСЃС‚СЊ file_id, РЅРѕ РЅРµС‚ РґР°РЅРЅС‹С…."""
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
            print(f"[backfill] СЃРѕС…СЂР°РЅРµРЅРѕ {ok}, РѕС€РёР±РѕРє {fail}", flush=True)
        print(f"[backfill] РіРѕС‚РѕРІРѕ: ok={ok}, fail={fail}", flush=True)
        try:
            store.log_event("media_backfill", f"ok={ok} fail={fail}")
        except Exception:
            pass
    finally:
        MEDIA_BACKFILL_RUNNING = False


async def resave_media(bot) -> None:
    """РћРґРёРЅ СЂР°Р· РїРµСЂРµРєР°С‡РёРІР°РµС‚ РІСЃС‘ РјРµРґРёР° Р·Р°РЅРѕРІРѕ: С‡РёРЅРёС‚ Р·Р°РїРёСЃРё, СЃРѕС…СЂР°РЅС‘РЅРЅС‹Рµ РґРѕ РїРѕС‡РёРЅРєРё."""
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
        print(f"[resave] РіРѕС‚РѕРІРѕ: ok={ok}, fail={fail}", flush=True)
        try:
            store.log_event("media_resave", f"ok={ok} fail={fail}")
        except Exception:
            pass
        store.set_setting(0, "media_resave_v2", "1")
    except Exception as exc:
        print(f"[resave] РЅРµ РїСЂРѕС€Р»Рѕ: {type(exc).__name__}", flush=True)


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
            print(f"[del] РЅРµ СѓРґР°Р»РёР»РѕСЃСЊ {mid}: {type(exc).__name__}", flush=True)
            try:
                store.log_event("del_fail_" + type(exc).__name__, cid)
            except Exception:
                pass
    return ok


async def _drop_cmd(message: Message, cid: str) -> None:
    if not await biz_delete(message, cid, [message.message_id]):
        try:
            store.log_event("drop_fail", cid)
        except Exception:
            pass


async def biz_say(message: Message, cid: str, text: str, kb=None) -> bool:
    """РћС‚РІРµС‚ РІ Р±РёР·РЅРµСЃ-С‡Р°С‚ СЃ Р»РѕРіРѕРј, С‡С‚РѕР±С‹ РїСЂРѕРІР°Р» РЅРµ С‚РµСЂСЏР»СЃСЏ."""
    try:
        await message.bot.send_message(
            message.chat.id, text, business_connection_id=cid, parse_mode="HTML", reply_markup=kb
        )
        try:
            store.log_event("say_ok", cid)
        except Exception:
            pass
        return True
    except Exception as exc:
        print(f"[cmd] РѕС‚РІРµС‚ РЅРµ РѕС‚РїСЂР°РІР»РµРЅ: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        try:
            store.log_event("say_fail_" + type(exc).__name__, cid)
        except Exception:
            pass
        return False


def unmute_keyboard(token: str) -> InlineKeyboardMarkup:
    """Р—РµР»С‘РЅР°СЏ РєРЅРѕРїРєР° В«Р Р°Р·РјСѓС‚РёС‚СЊВ»: РЅР°Р¶Р°С‚СЊ РµС‘ РјРѕР¶РµС‚ С‚РѕР»СЊРєРѕ С‚РѕС‚, РєС‚Рѕ Р·Р°РјСѓС‚РёР»."""
    data = {"text": "\U0001F7E2 Р Р°Р·РјСѓС‚РёС‚СЊ", "callback_data": "unm:" + token}
    try:
        if "style" in getattr(InlineKeyboardButton, "model_fields", {}):
            data["style"] = "success"
    except Exception:
        pass
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(**data)]])


MUTE_ON_TEXT = "\U0001F507 Mute РІРєР»СЋС‡С‘РЅ: СЃРѕРѕР±С‰РµРЅРёСЏ СЃРѕР±РµСЃРµРґРЅРёРєР° СѓРґР°Р»СЏСЋС‚СЃСЏ. РЎРЅСЏС‚СЊ вЂ” РєРЅРѕРїРєР° В«\U0001F7E2 Р Р°Р·РјСѓС‚РёС‚СЊВ» РЅРёР¶Рµ."
MUTE_FAIL_TEXT = "\u26A0\uFE0F РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РІРєР»СЋС‡РёС‚СЊ mute, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·."
MUTE_OFF_TEXT = "\U0001F50A Mute СЃРЅСЏС‚: СЃРѕРѕР±С‰РµРЅРёСЏ СЃРѕР±РµСЃРµРґРЅРёРєР° СЃРЅРѕРІР° РїСЂРёРЅРёРјР°СЋС‚СЃСЏ."
MUTE_ONLY_OWNER = "Р’СЃС‘ РґР»СЏ С‚РµР±СЏ, РЅРѕ СЃРµРіРѕРґРЅСЏ С‚С‹ РІ РёРіРЅРѕСЂРµ"


@dp.business_message(Command("mute"))
async def biz_mute(message: Message) -> None:
    store.log_event("h_mute", "")
    cid = message.business_connection_id
    if not cid:
        return
    sender_id = message.from_user.id if message.from_user else 0
    if sender_id and int(sender_id) == int(message.chat.id):
        # /mute РЅР°РїРёСЃР°Р» СЃР°Рј СЃРѕР±РµСЃРµРґРЅРёРє: РіР»СѓС€РёС‚СЊ РІР»Р°РґРµР»СЊС†Р° РµРјСѓ РЅРµР»СЊР·СЏ,
        # РєРѕРјР°РЅРґСѓ РїСЂРѕСЃС‚Рѕ СѓР±РёСЂР°РµРј Рё РЅРёС‡РµРіРѕ РЅРµ РѕС‚РІРµС‡Р°РµРј.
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
            store.log_event("mute_fail_" + type(exc).__name__, cid)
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
        await cq.answer("РњСѓС‚ СѓР¶Рµ СЃРЅСЏС‚.")
        return
    if int(cq.from_user.id) != int(row.get("by_user_id") or 0):
        await cq.answer(MUTE_ONLY_OWNER, show_alert=True)
        return
    try:
        store.drop_mute_token(token)
    except Exception:
        await cq.answer("\u26A0\uFE0F РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ СЃРЅСЏС‚СЊ РјСѓС‚.")
        return
    await cq.answer("РњСѓС‚ СЃРЅСЏС‚.")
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
    store.log_event("h_id", "")
    cid = message.business_connection_id
    if not cid:
        return
    peer = message.chat.id
    name = getattr(message.chat, "username", "") or ""
    await _drop_cmd(message, cid)
    await biz_say(message, cid, f"рџ†” id: {peer}" + (f" В· @{name}" if name else ""))


@dp.business_message(Command("lan"))
async def biz_lan(message: Message) -> None:
    store.log_event("h_lan", "")
    cid = message.business_connection_id
    if not cid:
        return
    target = message.reply_to_message
    await _drop_cmd(message, cid)
    if target is None:
        await biz_say(message, cid, "в†©пёЏ РћС‚РІРµС‚СЊ РєРѕРјР°РЅРґРѕР№ /lan РЅР° СЃРѕРѕР±С‰РµРЅРёРµ, РєРѕС‚РѕСЂРѕРµ РЅСѓР¶РЅРѕ РїРµСЂРµРІРµСЃС‚Рё.")
        return
    src = (target.text or target.caption or "").strip()
    if not src:
        await biz_say(message, cid, "в†©пёЏ Р’ СЌС‚РѕРј СЃРѕРѕР±С‰РµРЅРёРё РЅРµС‚ С‚РµРєСЃС‚Р° РґР»СЏ РїРµСЂРµРІРѕРґР°.")
        return
    try:
        out = await asyncio.to_thread(
            db_ask, "РџРµСЂРµРІРµРґРё С‚РµРєСЃС‚ РЅР° СЂСѓСЃСЃРєРёР№, СЃРѕС…СЂР°РЅСЏСЏ СЃРјС‹СЃР» Рё С‚РѕРЅ. РћС‚РІРµС‚СЊ С‚РѕР»СЊРєРѕ РїРµСЂРµРІРѕРґРѕРј.", src
        )
    except Exception as exc:
        await biz_say(message, cid, f"вљ пёЏ РџРµСЂРµРІРѕРґС‡РёРє РЅРµ РѕС‚РІРµС‚РёР»: {type(exc).__name__}")
        return
    await biz_say(message, cid, "рџЊђ " + pretty(out))


@dp.business_message(Command("online"))
async def biz_online(message: Message) -> None:
    store.log_event("h_online", "")
    cid = message.business_connection_id
    if not cid:
        return
    await _drop_cmd(message, cid)
    for _ in range(30):
        try:
            sent = await message.bot.send_message(
                message.chat.id, "В·", business_connection_id=cid
            )
        except Exception as exc:
            print(f"[online] С‚РѕС‡РєСѓ РЅРµ РѕС‚РїСЂР°РІРёС‚СЊ: {type(exc).__name__}", flush=True)
            try:
                store.log_event("online_fail_" + type(exc).__name__, cid)
            except Exception:
                pass
            return
        await asyncio.sleep(10)
        await biz_delete(message, cid, [sent.message_id])


@dp.business_message(Command("stat"))
async def biz_stat(message: Message) -> None:
    store.log_event("h_stat", "")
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
        await biz_say(message, cid, "рџ“Љ Р’ СЌС‚РѕРј С‡Р°С‚Рµ РїРѕРєР° РЅРµС‚ СЃРѕС…СЂР°РЅС‘РЅРЅС‹С… СЃРѕРѕР±С‰РµРЅРёР№.")
        return
    owner_msgs = sum(1 for r in rows if (r.get("role") or "") == "me")
    peer_msgs = len(rows) - owner_msgs
    total = len(rows) or 1
    owner_pct = round(owner_msgs * 100 / total)
    peer_pct = 100 - owner_pct
    data = "\n".join(
        f"{'РІР»Р°РґРµР»РµС†' if (r.get('role') or '') == 'me' else 'СЃРѕР±РµСЃРµРґРЅРёРє'}: {(r.get('text') or '')[:200]}"
        for r in rows[-120:]
    )
    try:
        advice = await asyncio.to_thread(
            db_ask,
            "РџРѕ РїРµСЂРµРїРёСЃРєРµ РѕС†РµРЅРё РёРЅС‚РµСЂРµСЃ РєР°Р¶РґРѕРіРѕ Рё РґР°Р№ РєРѕСЂРѕС‚РєРёР№ СЃРѕРІРµС‚, РєР°Рє СЃС‚Р°С‚СЊ Р±Р»РёР¶Рµ. "
            "РќРµ РёСЃРїРѕР»СЊР·СѓР№ Р·РІС‘Р·РґРѕС‡РєРё. Р”РѕРіР°РґРєРё РїРѕРјРµС‡Р°Р№ В«РїРѕС…РѕР¶РµВ».",
            data,
        )
    except Exception:
        advice = ""
    head = (f"рџ“Љ <b>РЎС‚Р°С‚РёСЃС‚РёРєР°</b>\n"
            f"РІР»Р°РґРµР»РµС†: {owner_msgs} ({owner_pct}%)\n"
            f"СЃРѕР±РµСЃРµРґРЅРёРє: {peer_msgs} ({peer_pct}%)")
    await biz_say(message, cid, head + "\n\n" + pretty(advice))


def chat500_lines(uid: int, args: str):
    words = [w.strip() for w in (args or "").split() if w.strip()]
    names = [w.lstrip("@").lower() for w in words if w.startswith("@")] or []
    if not names:
        names = [w.lower() for w in words if w and not w.startswith("/")]
    if len(names) < 1:
        return None, "В«рџ”Ћ РџСЂРёС€Р»Рё РґРІР° РЅРёРєР°: /chat500 @РЅРёРє1 @РЅРёРє2В»"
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
            return None, ("В«рџ¤” Р”РІР° СЂР°Р·РЅС‹С… С‡Р°С‚Р° РїРѕРґС…РѕРґСЏС‚ РїРѕРґ СЌС‚Рё РЅРёРєРё. РџСЂРёС€Р»Рё С‚Р°Рє: "
                          "/chat500 @" + names[0] + " @" + names[1] + " вЂ” РіРґРµ РѕРґРёРЅ РЅРёРє С‚РІРѕР№, РІС‚РѕСЂРѕР№ СЃРѕР±РµСЃРµРґРЅРёРєР°.В»")
        cid, chat_id, _info = picked
    else:
        return None, "В«рџ“­ РќРµС‚ РІ Р±Р°Р·Рµ РїРµСЂРµРїРёСЃРєРё СЃ " + ", ".join("@" + n for n in names[:2]) + "В»"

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
            who = own or "РІР»Р°РґРµР»РµС†" if (row.get("role") or "") == "me" else "СЃРѕР±РµСЃРµРґРЅРёРє"
        lines.append("@" + who + ": " + text[:600])
    if not lines:
        return None, "В«рџ“­ Р’ СЌС‚РѕРј С‡Р°С‚Рµ РїРѕРєР° РЅРµС‚ С‚РµРєСЃС‚РѕРІС‹С… СЃРѕРѕР±С‰РµРЅРёР№В»"
    return lines, None


async def chat500_send(answer, uid: int, args: str) -> None:
    if admin_query_blocked(uid, *(args or "").split()):
        await answer("В«Р­С‚Рѕ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂС‹ Р±РѕС‚Р°: РёС… РЅРµ С‚СЂРѕРіР°РµРј, РїСЂРѕРІРµСЂСЏС‚СЊ СЌС‚Рё РїР»Р°РіРёРЅС‹ РЅР° СЃРµР±Рµ РјРѕРіСѓС‚ С‚РѕР»СЊРєРѕ РѕРЅРё.В»")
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
    if "chat500" not in installed_modules(uid):
        await message.answer("В«рџ§© РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.В»")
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
    if "chat500" not in installed_modules(owner):
        await biz_say(message, cid, "рџ§© РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.")
        return
    async def answer(text: str) -> None:
        await biz_say(message, cid, text)
    await chat500_send(answer, owner, _cmd_arg(message))


MISTIK_CHAT = [
    "рџЊ™ СЃРєРѕСЂРѕ РІ СЌС‚РѕРј С‡Р°С‚Рµ СЃС‚Р°РЅРµС‚ С‚РµРїР»РµРµ: СЂР°Р·РіРѕРІРѕСЂ РїРѕР№РґС‘С‚ Р»РµРіС‡Рµ, С‡РµРј РЅР°С‡РёРЅР°Р»СЃСЏ.",
    "вљЎпёЏ РЅР° РґРЅСЏС… РІРѕР·РјРѕР¶РЅР° РєРѕСЂРѕС‚РєР°СЏ СЃСЃРѕСЂР° РёР·-Р·Р° РїСѓСЃС‚СЏРєР° вЂ” РЅРµ РєРѕРїРёС‚Рµ РѕР±РёРґС‹, РїСЂРѕРіРѕРІРѕСЂРёС‚Рµ СЃСЂР°Р·Сѓ.",
    "рџЌЂ С‡Р°С‚ Р¶РґС‘С‚ СЃРїРѕРєРѕР№РЅР°СЏ РїРѕР»РѕСЃР°: Р±СѓРґРµС‚ Рѕ С‡С‘Рј РІСЃРїРѕРјРЅРёС‚СЊ СЃ СѓР»С‹Р±РєРѕР№.",
    "рџЊ« Р±Р»РёР¶Р°Р№С€РёРµ РґРЅРё РїСЂРёРЅРµСЃСѓС‚ РЅРµСЏСЃРЅРѕСЃС‚СЊ: РєС‚Рѕ-С‚Рѕ РЅРµРґРѕРіРѕРІР°СЂРёРІР°РµС‚, Р»СѓС‡С€Рµ СЃРїСЂРѕСЃРёС‚СЊ РїСЂСЏРјРѕ.",
    "рџ”Ґ СЂР°Р·РіРѕРІРѕСЂ РІСЃРїС‹С…РЅРµС‚ РЅРµРѕР¶РёРґР°РЅРЅРѕ, Рё РїРѕСЃР»Рµ РЅРµРіРѕ РІС‹ СЃС‚Р°РЅРµС‚Рµ Р±Р»РёР¶Рµ.",
    "рџ§Љ РІРѕР·РјРѕР¶РЅР° РїР°СѓР·Р° РІ РѕР±С‰РµРЅРёРё вЂ” РЅРµ РїСЂРёРЅРёРјР°Р№С‚Рµ РµС‘ РЅР° СЃРІРѕР№ СЃС‡С‘С‚.",
    "рџЋЇ СЃС‚РѕРёС‚ РѕР±СЃСѓРґРёС‚СЊ РїР»Р°РЅС‹ РЅР° Р±СѓРґСѓС‰РµРµ: СЃРµР№С‡Р°СЃ РґР»СЏ СЌС‚РѕРіРѕ С…РѕСЂРѕС€РёР№ РјРѕРјРµРЅС‚.",
    "рџ•Ї РєС‚Рѕ-С‚Рѕ РёР· РІР°СЃ Р¶РґС‘С‚ РїРµСЂРІРѕРіРѕ С€Р°РіР°, Рё СЌС‚РѕС‚ С€Р°Рі РѕРєСѓРїРёС‚СЃСЏ.",
]

MISTIK_LOVE = [
    "рџ’ћ РІ СЃРµСЂРґС†Рµ СЃРµР№С‡Р°СЃ С‚РёС…Р°СЏ СЃРёРјРїР°С‚РёСЏ вЂ” РѕРЅР° РєСЂРµРїРЅРµС‚ СЃ РєР°Р¶РґС‹Рј РґРЅС‘Рј.",
    "рџҐЂ С‡СѓРІСЃС‚РІР° РѕСЃС‚С‹РІР°СЋС‚: РЅСѓР¶РЅРѕ РІРЅРёРјР°РЅРёРµ, РёРЅР°С‡Рµ С‚СЂРµС‰РёРЅРєР° СЃС‚Р°РЅРµС‚ С‚СЂРµС‰РёРЅРѕР№.",
    "рџЊё РІР·Р°РёРјРЅРѕСЃС‚СЊ СЂСЏРґРѕРј, РїСЂРѕСЃС‚Рѕ РѕРЅР° СЂРѕР±РєР°СЏ вЂ” СЃРєР°Р¶РёС‚Рµ Рѕ СЃРІРѕРёС… С‡СѓРІСЃС‚РІР°С… РїРµСЂРІС‹Рј.",
    "рџ’” РІРѕР·РјРѕР¶РЅР° РѕР±РёРґР° РЅР° РїСѓСЃС‚РѕРј РјРµСЃС‚Рµ, РЅРѕ РѕРЅР° РїСЂРѕР№РґС‘С‚ Р·Р° РїР°СЂСѓ РґРЅРµР№.",
    "рџЊ№ РІР°СЃ С‚СЏРЅРµС‚ РґСЂСѓРі Рє РґСЂСѓРіСѓ, Рё СЌС‚Рѕ Р·Р°РјРµС‚РЅРѕ СЃРѕ СЃС‚РѕСЂРѕРЅС‹.",
    "вљ–пёЏ РѕРґРёРЅ РёР· РІР°СЃ РІР»СЋР±Р»С‘РЅ СЃРёР»СЊРЅРµРµ вЂ” РїРѕРїСЂРѕР±СѓР№С‚Рµ РІС‹СЂРѕРІРЅСЏС‚СЊ СЌС‚РѕС‚ Р±Р°Р»Р°РЅСЃ.",
    "рџ•Љ РІ РѕС‚РЅРѕС€РµРЅРёСЏС… РЅР°СЃС‚СѓРїРёС‚ СЃРїРѕРєРѕР№СЃС‚РІРёРµ Рё РґРѕРІРµСЂРёРµ.",
    "в›…пёЏ Р»С‘РіРєР°СЏ СЂРµРІРЅРѕСЃС‚СЊ Р±РµР· РїСЂРёС‡РёРЅС‹ вЂ” РЅРµ СѓСЃС‚СЂР°РёРІР°Р№С‚Рµ РїСЂРѕРІРµСЂРѕРє.",
]

MISTIK_MONEY = [
    "рџ’° СЃРєРѕСЂРѕ РїСЂРёРґС‘С‚ РЅРµР±РѕР»СЊС€Р°СЏ, РЅРѕ РїСЂРёСЏС‚РЅР°СЏ СЃСѓРјРјР°.",
    "рџ“‰ РґРµРЅСЊРіРё СѓС‚РµРєР°СЋС‚ РЅР° РјРµР»РѕС‡Рё вЂ” СЃС‚РѕРёС‚ РЅРµРґРµР»СЋ Р·Р°РїРёСЃС‹РІР°С‚СЊ С‚СЂР°С‚С‹.",
    "рџЋЃ Р¶РґРёС‚Рµ РїРѕРґР°СЂРѕРє РёР»Рё РЅРµРѕР¶РёРґР°РЅРЅСѓСЋ РїРѕРјРѕС‰СЊ.",
    "рџ§ѕ РїРѕСЏРІРёС‚СЃСЏ РґРѕР»Рі РёР»Рё СЃС‡С‘С‚, РєРѕС‚РѕСЂС‹Р№ Р»СѓС‡С€Рµ Р·Р°РєСЂС‹С‚СЊ СЃСЂР°Р·Сѓ.",
    "рџ“€ СѓРґР°С‡РЅС‹Р№ РјРѕРјРµРЅС‚ РґР»СЏ РЅРѕРІРѕР№ РїРѕРґСЂР°Р±РѕС‚РєРё РёР»Рё РёРґРµРё.",
    "рџљ« РЅРµ РѕРґР°Р»Р¶РёРІР°Р№С‚Рµ РєСЂСѓРїРЅРѕ РІ Р±Р»РёР¶Р°Р№С€РёР№ РјРµСЃСЏС†.",
    "рџЏ¦ РєРѕРїРёСЏ РЅР°С‡РЅС‘С‚ СЂР°СЃС‚Рё, РµСЃР»Рё РѕС‚Р»РѕР¶РёС‚СЊ С…РѕС‚СЏ Р±С‹ РґРµСЃСЏС‚СѓСЋ С‡Р°СЃС‚СЊ.",
    "вљ пёЏ РІРѕР·РјРѕР¶РЅР° РїРѕС‚РµСЂСЏ РјРµР»РѕС‡Рё РёР»Рё РїРµСЂРµРїР»Р°С‚Р° вЂ” РїСЂРѕРІРµСЂСЏР№С‚Рµ С‡РµРєРё.",
]


def mistik_keyboard(key: str):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="рџ’ћ РџРѕРіР°РґР°С‚СЊ РЅР° Р»СЋР±РѕРІСЊ", callback_data="mys:l:" + key),
        InlineKeyboardButton(text="рџ’° РџРѕРіР°РґР°С‚СЊ РЅР° РґРµРЅСЊРіРё", callback_data="mys:m:" + key),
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
    return ("рџ”® Р”Р°РІР°Р№С‚Рµ РїРѕРіР°РґР°РµРј.\n\nРЇ Р·Р°РіР»СЏРЅСѓР» РІ РїРµСЂРµРїРёСЃРєСѓ @" + a + " Рё @" + b +
            ": " + random.choice(MISTIK_CHAT) + "\n\nР’С‹Р±РµСЂРёС‚Рµ, РЅР° С‡С‚Рѕ РіР°РґР°С‚СЊ.")
    # noqa


def mistik_text(mode: str, ctx: dict) -> str:
    a, b = ctx.get("a") or "РІС‹", ctx.get("b") or "СЃРѕР±РµСЃРµРґРЅРёРє"
    if mode == "l":
        love_a, love_b = random.choice(MISTIK_LOVE), random.choice(MISTIK_LOVE)
        while love_a == love_b:
            love_b = random.choice(MISTIK_LOVE)
        return ("рџ’ћ Р“Р°РґР°РЅРёРµ РЅР° Р»СЋР±РѕРІСЊ\n\n"
                "Р§Р°С‚: " + random.choice(MISTIK_CHAT) + "\n\n"
                "@" + a + ": " + love_a + "\n"
                "@" + b + ": " + love_b + "\n\n"
                "РџР°СЂР°: " + random.choice(MISTIK_LOVE))
    money_a, money_b = random.choice(MISTIK_MONEY), random.choice(MISTIK_MONEY)
    while money_a == money_b:
        money_b = random.choice(MISTIK_MONEY)
    return ("рџ’° Р“Р°РґР°РЅРёРµ РЅР° РґРµРЅСЊРіРё\n\n"
            "Р§Р°С‚: " + random.choice(MISTIK_CHAT) + "\n\n"
            "@" + a + ": " + money_a + "\n"
            "@" + b + ": " + money_b + "\n\n"
            "РЎРѕРІРµС‚: " + random.choice(MISTIK_MONEY))


def mistik_names(uid: int, args: str):
    words = [w.strip().lstrip("@") for w in (args or "").split() if w.strip().startswith("@")]
    if len(words) < 2:
        words = [w.strip() for w in (args or "").split() if w.strip()]
    own = owner_username(uid) or "С‚С‹"
    if len(words) == 1:
        return own, words[0].lstrip("@")
    if len(words) >= 2:
        return words[0].lstrip("@"), words[1].lstrip("@")
    return None, None


@dp.message(Command("mistik"))
async def cmd_mistik(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "mistik" not in installed_modules(uid):
        await message.answer("РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.")
        return
    a, b = mistik_names(uid, _cmd_arg(message))
    if admin_query_blocked(uid, a, b):
        await message.answer("В«Р­С‚Рѕ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂС‹ Р±РѕС‚Р°: РёС… РЅРµ С‚СЂРѕРіР°РµРј, РїСЂРѕРІРµСЂСЏС‚СЊ СЌС‚Рё РїР»Р°РіРёРЅС‹ РЅР° СЃРµР±Рµ РјРѕРіСѓС‚ С‚РѕР»СЊРєРѕ РѕРЅРё.В»")
        return
    if not a or not b:
        await message.answer("РџСЂРёС€Р»Рё РґРІР° РЅРёРєР°: /mistik @РЅРёРє1 @РЅРёРє2 вЂ” РёР»Рё РѕРґРёРЅ РЅРёРє РґСЂСѓРіР°, РµСЃР»Рё РѕРЅ РµСЃС‚СЊ РІ Р±Р°Р·Рµ.")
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
    if "mistik" not in installed_modules(owner):
        await biz_say(message, cid, "РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.")
        return
    info = {}
    try:
        info = (store.peers(cid) or {}).get(message.chat.id) or {}
    except Exception:
        info = {}
    a = (message.from_user.username if message.from_user else "") or "С‚С‹"
    b = (info.get("username") or "").lstrip("@") or (info.get("name") or "СЃРѕР±РµСЃРµРґРЅРёРє")
    key = mistik_key(a, b, cid, message.chat.id)
    try:
        await message.bot.send_message(
            message.chat.id, mistik_intro(a, b),
            business_connection_id=cid, reply_markup=mistik_keyboard(key)
        )
    except Exception:
        await biz_say(message, cid, "РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РѕС‚РєСЂС‹С‚СЊ РіР°РґР°РЅРёРµ, РїРѕРїСЂРѕР±СѓР№С‚Рµ РµС‰С‘ СЂР°Р·.")


VIZIT_FONT = {
    "Рђ": ("###", "#.#", "###", "#.#", "#.#"),
    "Р‘": ("###", "#..", "###", "#.#", "###"),
    "Р’": ("###", "#.#", "##.", "#.#", "###"),
    "Р“": ("###", "#..", "#..", "#..", "#.."),
    "Р”": (".#.", "###", "#.#", "#.#", "###"),
    "Р•": ("###", "#..", "##.", "#..", "###"),
    "РЃ": ("#.#", "###", "#..", "##.", "###"),
    "Р–": ("#.#", "###", "###", "#.#", "#.#"),
    "Р—": ("###", "..#", ".##", "..#", "###"),
    "Р": ("#.#", "#.#", "###", "#.#", "#.#"),
    "Р™": ("#.#", "###", "###", "#.#", "#.#"),
    "Рљ": ("#.#", "###", "##.", "#.#", "#.#"),
    "Р›": (".##", "#.#", "#.#", "#.#", "#.#"),
    "Рњ": ("#.#", "###", "###", "#.#", "#.#"),
    "Рќ": ("#.#", "#.#", "###", "#.#", "#.#"),
    "Рћ": ("###", "#.#", "#.#", "#.#", "###"),
    "Рџ": ("###", "#.#", "#.#", "#.#", "#.#"),
    "Р ": ("###", "#.#", "###", "#..", "#.."),
    "РЎ": ("###", "#..", "#..", "#..", "###"),
    "Рў": ("###", ".#.", ".#.", ".#.", ".#."),
    "РЈ": ("#.#", "#.#", "###", "..#", "###"),
    "Р¤": (".#.", "###", "#.#", "###", ".#."),
    "РҐ": ("#.#", "#.#", ".#.", "#.#", "#.#"),
    "Р¦": ("#.#", "#.#", "#.#", "#.#", "###"),
    "Р§": ("#.#", "#.#", "###", "..#", "..#"),
    "РЁ": ("#.#", "#.#", "#.#", "#.#", "###"),
    "Р©": ("#.#", "#.#", "#.#", "#.#", "####"),
    "РЄ": ("#..", "#..", "###", "#.#", "###"),
    "Р«": ("#.#", "#.#", "###", "#.#", "###"),
    "Р¬": ("#..", "#..", "###", "#.#", "###"),
    "Р­": ("###", "..#", ".##", "..#", "###"),
    "Р®": ("#.#", "###", "###", "###", "#.#"),
    "РЇ": ("###", "#.#", ".##", "#.#", "#.#"),
}

VIZIT_LATIN = {
    "A": "Рђ", "B": "Р’", "C": "РЎ", "D": "Р”", "E": "Р•", "F": "Р¤", "G": "Р“", "H": "Рќ",
    "I": "Р", "J": "Р™", "K": "Рљ", "L": "Р›", "M": "Рњ", "N": "Рќ", "O": "Рћ", "P": "Р ",
    "Q": "Р¦", "R": "РЇ", "S": "РЎ", "T": "Рў", "U": "РЈ", "V": "РЈ", "W": "РЁ", "X": "РҐ",
    "Y": "РЈ", "Z": "Р—",
}

VIZIT_THEMES = [
    (("Р»СЋР±", "СЃРµСЂРґ", "Р»СЋР±РѕРІ", "Р»СЋР±РёРј"), ("\u2764\ufe0f", "\U0001F339", "\U0001F49E")),
    (("РґРµРЅСЊРі", "Р±РѕРіР°С‚", "РєР°СЃСЃР°", "Р·Р°СЂРїР»Р°С‚"), ("\U0001F4B0", "\U0001F48E", "\U0001F911")),
    (("СЃРјРµСЂС‚", "С‚РѕСЃРє", "Р±РѕР»СЊ", "РіСЂСѓСЃС‚"), ("\U0001F5A4", "\U0001F940", "\U0001F4A7")),
    (("СЃРјРµС…", "С€СѓС‚Рє", "Р»РѕР»", "С…Р°С…Р°"), ("\U0001F602", "\U0001F923", "\u2728")),
    (("РёРіСЂ", "РіРµР№Рј", "С‚Р°С‰"), ("\U0001F3AE", "\U0001F47E", "\u26A1")),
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
        blank = ["", "", "", "", ""]
        for ch in word.upper():
            code = VIZIT_FONT.get(ch) or VIZIT_FONT.get(VIZIT_LATIN.get(ch, ""))
            if not code:
                continue
            blank = [(row + " " + glyph).strip() for row, glyph in zip(blank, code)]
        if blank[0]:
            words.append((blank, len(blank[0])))
    if not words:
        return ""
    chunks, block, width = [], [], 0
    for rows, w in words:
        if block and width + 2 + w > 60:
            chunks.append(block)
            block, width = list(rows), w
            continue
        if block:
            block = [(row + "  " + extra).strip() for row, extra in zip(block, rows)]
            width += 2 + w
        else:
            block, width = list(rows), w
    chunks.append(block)
    emoji = vizit_theme(text)
    line = " ".join(random.choice(VIZIT_SYMBOLS) for _ in range(14))
    top = line + "  " + " ".join(emoji)
    bottom = " ".join(reversed(emoji)) + "  " + line
    out = [top]
    for block in chunks:
        out.append("")
        out.extend(row.replace("#", "\u2588") for row in block)
    out.append("")
    out.append(bottom)
    return "\n".join(out)


@dp.message(Command("vizit"))
async def cmd_vizit(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "vizit" not in installed_modules(uid):
        await message.answer("\U0001F9E9 РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.")
        return
    raw = _cmd_arg(message)
    if not raw:
        await message.answer("РџСЂРёС€Р»Рё СЃР»РѕРІРѕ РёР»Рё С„СЂР°Р·Сѓ: /vizit Р»СЋР±Р»СЋ")
        return
    try:
        store.log_event("h_vizit", str(uid))
    except Exception:
        pass
    art = vizit_art(raw)
    if not art:
        await message.answer("РџСЂРёС€Р»Рё СЃР»РѕРІРѕ РёР»Рё С„СЂР°Р·Сѓ: /vizit Р»СЋР±Р»СЋ")
        return
    await message.answer(art)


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
    if "vizit" not in installed_modules(owner):
        await biz_say(message, cid, "\U0001F9E9 РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.")
        return
    raw = _cmd_arg(message)
    if not raw:
        await biz_say(message, cid, "РџСЂРёС€Р»Рё СЃР»РѕРІРѕ РёР»Рё С„СЂР°Р·Сѓ: /vizit Р»СЋР±Р»СЋ")
        return
    art = vizit_art(raw)
    if not art:
        await biz_say(message, cid, "РџСЂРёС€Р»Рё СЃР»РѕРІРѕ РёР»Рё С„СЂР°Р·Сѓ: /vizit Р»СЋР±Р»СЋ")
        return
    try:
        store.log_event("h_vizit_biz", cid)
    except Exception:
        pass
    await biz_say(message, cid, art)


LOVING_RULES = (
    "РќР°РїРёС€Рё РѕРґРЅРѕ РєСЂР°СЃРёРІРѕРµ РїСЂРёР·РЅР°РЅРёРµ РІ Р»СЋР±РІРё РЅР° СЂСѓСЃСЃРєРѕРј СЏР·С‹РєРµ, РґРѕ 150 СЃРёРјРІРѕР»РѕРІ. "
    "Р‘РµР· РєР°РІС‹С‡РµРє, Р±РµР· Markdown, Р±РµР· Р·РІС‘Р·РґРѕС‡РµРє, 1-2 РєРѕСЂРѕС‚РєРёС… РїСЂРµРґР»РѕР¶РµРЅРёСЏ. "
    "РћС‚РІРµС‚СЊ С‚РѕР»СЊРєРѕ СЃР°РјРёРј С‚РµРєСЃС‚РѕРј РїСЂРёР·РЅР°РЅРёСЏ."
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
            ask_model, [types.Part.from_text(text="РќР°РїРёС€Рё РїСЂРёР·РЅР°РЅРёРµ РІ Р»СЋР±РІРё.")], [], LOVING_RULES
        )
        text = loving_cut(raw)
        if not text:
            raise RuntimeError("РїСѓСЃС‚Рѕ")
    except Exception:
        try:
            store.log_event("loving_fail", str(uid))
        except Exception:
            pass
        return ""
    return "\U0001F48C " + text


@dp.message(Command("loving"))
async def cmd_loving(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    if "loving" not in installed_modules(uid):
        await message.answer("\U0001F9E9 РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.")
        return
    store.log_event("h_loving", str(uid))
    text = await loving_send(uid)
    if not text:
        await message.answer("РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РЅР°РїРёСЃР°С‚СЊ РїСЂРёР·РЅР°РЅРёРµ, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.")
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
    if "loving" not in installed_modules(owner):
        await biz_say(message, cid, "\U0001F9E9 РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ. РћС‚РєСЂРѕР№ РџР°РЅРµР»СЊРєСѓ в†’ РњРѕРґСѓР»Рё в†’ РЈСЃС‚Р°РЅРѕРІРёС‚СЊ.")
        return
    try:
        store.log_event("h_loving_biz", cid)
    except Exception:
        pass
    text = await loving_send(owner)
    if not text:
        await biz_say(message, cid, "РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РЅР°РїРёСЃР°С‚СЊ РїСЂРёР·РЅР°РЅРёРµ, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.")
        return
    await biz_say(message, cid, text)


BOLL_RULES = (
    "РћС‚РІРµС‚СЊ РЅР° РІРѕРїСЂРѕСЃ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ РєСЂР°С‚РєРѕ Рё РїРѕРЅСЏС‚РЅРѕ, РЅР° СЂСѓСЃСЃРєРѕРј СЏР·С‹РєРµ, РјР°РєСЃРёРјСѓРј 900 СЃРёРјРІРѕР»РѕРІ. "
    "Р‘РµР· Markdown, Р±РµР· Р·РІС‘Р·РґРѕС‡РµРє, Р±РµР· Р·Р°РіРѕР»РѕРІРєРѕРІ. РЎСЂР°Р·Сѓ РїРѕ РґРµР»Сѓ."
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


@dp.message(Command("boll"))
async def cmd_boll(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    q = _cmd_arg(message)
    if not q:
        await message.answer("РќР°РїРёС€Рё РІРѕРїСЂРѕСЃ: /boll РїРѕС‡РµРјСѓ РЅРµР±Рѕ СЃРёРЅРµРµ")
        return
    try:
        store.log_event("h_boll", str(uid))
    except Exception:
        pass
    try:
        text = await boll_answer(q)
    except Exception:
        text = ""
    if not text:
        await message.answer("РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РѕС‚РІРµС‚РёС‚СЊ, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.")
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
        await biz_say(message, cid, "РќР°РїРёС€Рё РІРѕРїСЂРѕСЃ: /boll РїРѕС‡РµРјСѓ РЅРµР±Рѕ СЃРёРЅРµРµ")
        return
    try:
        store.log_event("h_boll_biz", cid)
    except Exception:
        pass
    try:
        text = await boll_answer(q)
    except Exception:
        text = ""
    if not text:
        await biz_say(message, cid, "РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РѕС‚РІРµС‚РёС‚СЊ, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.")
        return
    await biz_say(message, cid, text)


TRANS_RULES = (
    "РўС‹ Р°РЅР°Р»РёР·РёСЂСѓРµС€СЊ СЃРѕРѕР±С‰РµРЅРёСЏ РѕРґРЅРѕРіРѕ С‡РµР»РѕРІРµРєР° РёР· РµРіРѕ РїРµСЂРµРїРёСЃРѕРє. "
    "РћРїСЂРµРґРµР»Рё: С‡С‚Рѕ РѕРЅ РјРѕР¶РµС‚ СЃРєСЂС‹РІР°С‚СЊ; РІ РєРѕРіРѕ РѕРЅ РјРѕР¶РµС‚ Р±С‹С‚СЊ С‚Р°Р№РЅРѕ РІР»СЋР±Р»С‘РЅ; РєРѕРіРѕ РѕРЅ РјРѕР¶РµС‚ РЅРµРЅР°РІРёРґРµС‚СЊ. "
    "Р”Р»СЏ РєР°Р¶РґРѕРіРѕ РІС‹РІРѕРґР° РЅР°Р·С‹РІР°Р№ С‡РµР»РѕРІРµРєР° РїРѕ @СЋР·РµСЂРЅРµР№РјСѓ, РµСЃР»Рё РѕРЅ РµСЃС‚СЊ РІ РґР°РЅРЅС‹С…. "
    "РљР°Р¶РґРѕРµ СѓС‚РІРµСЂР¶РґРµРЅРёРµ РїРѕРґС‚РІРµСЂР¶РґР°Р№ РєРѕСЂРѕС‚РєРѕР№ С†РёС‚Р°С‚РѕР№ РёР»Рё С„Р°РєС‚РѕРј РёР· С„СЂР°Р· СЃР°РјРѕРіРѕ С‡РµР»РѕРІРµРєР°. "
    "Р•СЃР»Рё РґР°РЅРЅС‹С… РјР°Р»Рѕ, С‚Р°Рє Рё СЃРєР°Р¶Рё, РЅРёС‡РµРіРѕ РЅРµ РІС‹РґСѓРјС‹РІР°Р№. "
    "РџРёС€Рё РїРѕ-СЂСѓСЃСЃРєРё, Р±РµР· Markdown Рё Р±РµР· Р·РІС‘Р·РґРѕС‡РµРє. "
    "РџРѕСЃР»РµРґРЅРµР№ СЃС‚СЂРѕРєРѕР№ РѕР±СЏР·Р°С‚РµР»СЊРЅРѕ: В«Р­С‚Рѕ Р»РёС€СЊ РїСЂРµРґРїРѕР»РѕР¶РµРЅРёРµ, Р° РЅРµ С„Р°РєС‚.В»"
)

LAST_RULES = (
    "РўС‹ РїРёС€РµС€СЊ РєРѕСЂРѕС‚РєРёР№ РѕС‚С‡С‘С‚ Рѕ С‡РµР»РѕРІРµРєРµ РїРѕ С‚РѕС‡РЅС‹Рј РїРѕРґСЃС‡С‘С‚Р°Рј РёР· РµРіРѕ РїРµСЂРµРїРёСЃРѕРє. "
    "РЎС‚СЂРѕРіРѕ РѕРїРёСЂР°Р№СЃСЏ С‚РѕР»СЊРєРѕ РЅР° РїСЂРёРІРµРґС‘РЅРЅС‹Рµ С†РёС„СЂС‹ Рё С„СЂР°Р·С‹, РЅРёС‡РµРіРѕ РЅРµ РІС‹РґСѓРјС‹РІР°Р№. "
    "РћС‚С‡С‘С‚ 8-12 СЃС‚СЂРѕРє, РїРѕ РїСѓРЅРєС‚Р°Рј: СЃРєРѕР»СЊРєРѕ РїСЂРёРјРµСЂРЅРѕ С‡Р°СЃРѕРІ РІ СЃСѓС‚РєРё С‡РµР»РѕРІРµРє РІ СЃРµС‚Рё; "
    "СЃ РєРµРј Р±РѕР»СЊС€Рµ СЂР°Р·РіРѕРІР°СЂРёРІР°РµС‚; СЃ РєРµРј РјРёР»РµРµ; СЃ РєРµРј Р·Р»РµРµ вЂ” РІСЃРµРіРґР° РїРѕ @СЋР·РµСЂРЅРµР№РјР°Рј. "
    "Р§РёСЃР»Р° РїСЂРёР±Р»РёР·РёС‚РµР»СЊРЅС‹Рµ, С‚Р°Рє Рё РЅР°РїРёС€Рё. РџРёС€Рё РїРѕ-СЂСѓСЃСЃРєРё, Р±РµР· Markdown Рё Р±РµР· Р·РІС‘Р·РґРѕС‡РµРє."
)

AFFECTION_WORDS = ("Р»СЋР±Р»СЋ", "Р»СЋР±РѕРІСЊ", "РјРёР»Р°СЏ", "РјРёР»С‹Р№", "СЃРєСѓС‡Р°СЋ", "РѕР±РЅРёРјР°СЋ",
                   "\u2764\ufe0f", "\U0001F618", "\U0001F970")
ANGER_WORDS = ("РґСѓСЂР°Рє", "РёРґРёРѕС‚", "С‚СѓРїРѕР№", "Р±РµСЃРёС‚", "РЅРµРЅР°РІРёР¶Сѓ", "Р·Р°С‚РєРЅРёСЃСЊ")
ANGER_STEMS = ("С…РµСЂ", "С…СѓР№", "РїРёР·Рґ", "Р±Р»СЏ", "РµР±Р°РЅ", "РјСѓРґ", "СЃСѓРє")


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
    return "@" + who if who else (d.get("n") or "Р±РµР· РЅРёРєР°")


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
            picked.append((d, other or ("РІР»Р°РґРµР»РµС† " + str(d.get("owner") or ""))))
        elif tid and int(d.get("owner") or 0) == int(tid):
            picked.append((d, (d.get("u") or "").strip().lstrip("@") or d.get("n") or "Р±РµР· РЅРёРєР°"))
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
    per_day = "РЅ/Рґ"
    if days:
        per_day = str(round(sum(len(v) for v in days.values()) / len(days), 1))
    return {"target": t, "total": total, "per_day": per_day,
            "peers": sorted(peers.items(), key=lambda kv: kv[1]["mine"], reverse=True)}


def last_peer_label(name: str) -> str:
    name = (name or "").strip()
    if not name:
        return "Р±РµР· РЅРёРєР°"
    if " " in name or name.startswith("РІР»Р°РґРµР»РµС†"):
        return name
    return name if name.startswith("@") else "@" + name


def last_report_text(rep: dict) -> str:
    peers = rep["peers"]
    lines = [
        "\U0001F4CA @" + rep["target"] + " РїРѕ Р±Р°Р·Рµ: С†РёС„СЂС‹ РёР· СЃРѕРѕР±С‰РµРЅРёР№, РЅРµ РґРѕРіР°РґРєРё",
        "РЎРѕРѕР±С‰РµРЅРёР№ РѕС‚ РЅРµРіРѕ: " + str(rep["total"]) + "; РїСЂРёРјРµСЂРЅРѕ С‡Р°СЃРѕРІ РІ СЃСѓС‚РєРё РІ СЃРµС‚Рё: " + str(rep["per_day"]),
        "",
        "РЎ РєРµРј РѕР±С‰Р°РµС‚СЃСЏ:",
    ]
    shown = peers[:15]
    for name, st in shown:
        extra = ""
        if st["love"]:
            extra += "; РЅРµР¶РЅРѕСЃС‚СЊ: " + str(st["love"])
        if st["anger"]:
            extra += "; Р·Р»РѕСЃС‚СЊ: " + str(st["anger"])
        lines.append("вЂў " + last_peer_label(name) + " вЂ” РѕС‚ РЅРµРіРѕ " + str(st["mine"]) +
                     ", РµРјСѓ " + str(st["theirs"]) + "; РїРѕСЃР»РµРґРЅСЏСЏ Р°РєС‚РёРІРЅРѕСЃС‚СЊ: " +
                     (ts_label(st["last"]) or "РЅРµС‚ РґР°С‚С‹") + extra)
    if len(peers) > len(shown):
        lines.append("вЂ¦Рё РµС‰С‘ " + str(len(peers) - len(shown)) + " СЃРѕР±РµСЃРµРґРЅРёРєРѕРІ")
    if peers:
        love_top = max(peers, key=lambda kv: kv[1]["love"])
        anger_top = max(peers, key=lambda kv: kv[1]["anger"])
        if love_top[1]["love"]:
            lines.append("РњРёР»РµРµ РІСЃРµРіРѕ РїРёС€РµС‚: " + last_peer_label(love_top[0]) +
                         " (" + str(love_top[1]["love"]) + " РЅРµР¶РЅС‹С… С„СЂР°Р·)")
        if anger_top[1]["anger"]:
            lines.append("Р—Р»РµРµ РІСЃРµРіРѕ РїРёС€РµС‚: " + last_peer_label(anger_top[0]) +
                         " (" + str(anger_top[1]["anger"]) + " СЂРµР·РєРёС… С„СЂР°Р·)")
    return "\n".join(lines)


@dp.message(Command("trans"))
async def cmd_trans(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = " ".join((_cmd_arg(message) or "").split())
    if not can_scan_base(uid):
        await message.answer("В«РЎР»РµР¶РєР° РґРѕСЃС‚СѓРїРЅР° Р°РґРјРёРЅР°Рј Рё РІР»Р°РґРµР»СЊС†Р°Рј РїРѕРґРєР»СЋС‡РµРЅРёР№.В»")
        return
    if arg and admin_query_blocked(uid, arg):
        await message.answer("В«Р­С‚Рѕ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂС‹ Р±РѕС‚Р°: РёС… РЅРµ С‚СЂРѕРіР°РµРј, РїСЂРѕРІРµСЂСЏС‚СЊ СЌС‚Рё РїР»Р°РіРёРЅС‹ РЅР° СЃРµР±Рµ РјРѕРіСѓС‚ С‚РѕР»СЊРєРѕ РѕРЅРё.В»")
        return
    target = spy_target_arg(arg)
    if not target:
        await message.answer("РџСЂРёС€Р»Рё СЋР·РµСЂРЅРµР№Рј: /trans @РЅРёРє")
        return
    dialogs = spy_target_dialogs(target)
    if not dialogs:
        await message.answer(spy_miss(uid, "@" + target))
        return
    # РґРёР°Р»РѕРіРё, РіРґРµ С†РµР»СЊ СЃР°РјР° РІР»Р°РґРµР»РµС† РїРѕРґРєР»СЋС‡РµРЅРёСЏ, РЅРµ Р±РµСЂС‘Рј: РёРјРµРЅРё РІР»Р°РґРµР»СЊС†Р° РІ all_dialogs РЅРµС‚
    try:
        store.log_event("h_trans", str(uid) + ":" + target[:40])
    except Exception:
        pass
    blocks = []
    for d in dialogs[:6]:
        body = await asyncio.to_thread(dialog_transcript, int(d["did"]), 120)
        if body:
            blocks.append("=== РґРёР°Р»РѕРі " + spy_name(d) + " (" + str(d["did"]) + ") ===\n" + body)
    if not blocks:
        await message.answer("В«Р’ СЌС‚РёС… РґРёР°Р»РѕРіР°С… РїРѕРєР° РЅРµС‚ С‚РµРєСЃС‚РѕРІС‹С… СЃРѕРѕР±С‰РµРЅРёР№.В»")
        return
    payload = "\n\n".join(blocks)[:20000]
    try:
        out = await asyncio.to_thread(db_ask, TRANS_RULES, payload)
    except Exception:
        await message.answer("РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РїСЂРѕР°РЅР°Р»РёР·РёСЂРѕРІР°С‚СЊ, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.")
        return
    text = "рџ•µпёЏ РђРЅР°Р»РёР· @" + target + "\n\n" + pretty(out)
    for chunk in [text[i:i + TG_LIMIT] for i in range(0, len(text), TG_LIMIT)]:
        await message.answer(chunk, parse_mode="HTML")


@dp.message(Command("last"))
async def cmd_last(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = " ".join((_cmd_arg(message) or "").split())
    if not can_scan_base(uid):
        await message.answer("В«РЎР»РµР¶РєР° РґРѕСЃС‚СѓРїРЅР° Р°РґРјРёРЅР°Рј Рё РІР»Р°РґРµР»СЊС†Р°Рј РїРѕРґРєР»СЋС‡РµРЅРёР№.В»")
        return
    if arg and admin_query_blocked(uid, arg):
        await message.answer("В«Р­С‚Рѕ Р°РґРјРёРЅРёСЃС‚СЂР°С‚РѕСЂС‹ Р±РѕС‚Р°: РёС… РЅРµ С‚СЂРѕРіР°РµРј, РїСЂРѕРІРµСЂСЏС‚СЊ СЌС‚Рё РїР»Р°РіРёРЅС‹ РЅР° СЃРµР±Рµ РјРѕРіСѓС‚ С‚РѕР»СЊРєРѕ РѕРЅРё.В»")
        return
    target = spy_target_arg(arg)
    if not target:
        await message.answer("РџСЂРёС€Р»Рё СЋР·РµСЂРЅРµР№Рј: /last @РЅРёРє")
        return
    try:
        store.log_event("h_last", str(uid) + ":" + target[:40])
    except Exception:
        pass
    rep = await asyncio.to_thread(last_report, target)
    if not rep:
        await message.answer("В«Р’ Р±Р°Р·Рµ РЅРµС‚ СЃРѕРѕР±С‰РµРЅРёР№ РѕС‚ @" + target + ".В»")
        return
    text = last_report_text(rep)
    for chunk in [text[i:i + TG_LIMIT] for i in range(0, len(text), TG_LIMIT)]:
        await message.answer(chunk)


@dp.callback_query(F.data.startswith("mys:"))
async def cb_mistik(cq: CallbackQuery) -> None:
    parts = (cq.data or "").split(":")
    mode = parts[1] if len(parts) > 1 else ""
    key = parts[2] if len(parts) > 2 else ""
    ctx = MISTIK_CTX.get(key)
    if not ctx:
        await cq.answer("Р“Р°РґР°РЅРёРµ СѓСЃС‚Р°СЂРµР»Рѕ, РїСЂРёС€Р»Рё /mistik Р·Р°РЅРѕРІРѕ", show_alert=True)
        return
    uid = cq.from_user.id if cq.from_user else 0
    if "mistik" not in installed_modules(uid):
        await cq.answer("РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ", show_alert=True)
        return
    text = mistik_text(mode, ctx)
    try:
        if ctx.get("cid") and ctx.get("chat"):
            await cq.bot.send_message(ctx["chat"], text, business_connection_id=ctx["cid"])
        else:
            await cq.bot.send_message(cq.from_user.id, text)
        await cq.answer("Р“РѕС‚РѕРІРѕ")
    except Exception:
        await cq.answer("РќРµ СѓРґР°Р»РѕСЃСЊ РѕС‚РїСЂР°РІРёС‚СЊ, РїРѕРїСЂРѕР±СѓР№С‚Рµ РµС‰С‘ СЂР°Р·", show_alert=True)


async def _drop_or_noop(message: Message) -> None:
    return None


@dp.business_message(Command("sovet"))
async def biz_sovet(message: Message) -> None:
    store.log_event("h_sovet", "")
    cid = message.business_connection_id
    if not cid:
        return
    await _drop_cmd(message, cid)
    try:
        rows = store.peer_messages(cid, message.chat.id, 120)
    except Exception:
        rows = []
    data = "\n".join(f"{(r.get('author_username') or 'СЃРѕР±РµСЃРµРґРЅРёРє')}: {(r.get('text') or '')[:200]}" for r in rows)
    if not data:
        await biz_say(message, cid, "рџ’Ў РџРѕРєР° РЅРµС‡РµРіРѕ СЂР°Р·Р±РёСЂР°С‚СЊ: РІ СЌС‚РѕРј С‡Р°С‚Рµ РµС‰С‘ РЅРµС‚ СЃРѕРѕР±С‰РµРЅРёР№.")
        return
    try:
        advice = await asyncio.to_thread(
            db_ask,
            "РџСЂРѕР°РЅР°Р»РёР·РёСЂСѓР№ РїРµСЂРµРїРёСЃРєСѓ Рё РґР°Р№ РѕР±РѕРёРј РѕРґРёРЅ РЅРµР±РѕР»СЊС€РѕР№ СЃРѕРІРµС‚, РєР°Рє СЃС‚Р°С‚СЊ Р±Р»РёР¶Рµ. "
            "Р•СЃР»Рё РѕР±СЃСѓР¶РґР°РµС‚СЃСЏ РїСЂРѕР±Р»РµРјР° вЂ” РїСЂРµРґР»РѕР¶Рё СЂРµС€РµРЅРёРµ. РќРµ РёСЃРїРѕР»СЊР·СѓР№ Р·РІС‘Р·РґРѕС‡РєРё.",
            data,
        )
    except Exception as exc:
        await biz_say(message, cid, f"вљ пёЏ РЎРѕРІРµС‚ РЅРµ РїРѕР»СѓС‡РёР»СЃСЏ: {type(exc).__name__}")
        return
    await biz_say(message, cid, "рџ’Ў " + pretty(advice))


HEART_SESSIONS: dict = {}
HEART_TTL = 3600

HEART_RULES = (
    "РўС‹ РІРµРґСѓС‰РёР№ РёРіСЂС‹ РЅР° СЃРѕРІРјРµСЃС‚РёРјРѕСЃС‚СЊ РґРІСѓС… Р»СЋРґРµР№. РЎРѕСЃС‚Р°РІСЊ СЂРѕРІРЅРѕ 15 РєРѕСЂРѕС‚РєРёС… РІРѕРїСЂРѕСЃРѕРІ. "
    "РћС‚РІРµС‚ РІРµСЂРЅРё СЃС‚СЂРѕРіРѕ JSON-РјР°СЃСЃРёРІРѕРј, Р±РµР· РїРѕСЏСЃРЅРµРЅРёР№, Р±РµР· Markdown Рё Р±РµР· ```: "
    '[{"q":"С‚РµРєСЃС‚ РІРѕРїСЂРѕСЃР°","a":["РІР°СЂРёР°РЅС‚ 1","РІР°СЂРёР°РЅС‚ 2","РІР°СЂРёР°РЅС‚ 3"]}]. '
    "Р’ РєР°Р¶РґРѕРј РІРѕРїСЂРѕСЃРµ РѕС‚ 2 РґРѕ 4 РІР°СЂРёР°РЅС‚РѕРІ, РєР°Р¶РґС‹Р№ РІР°СЂРёР°РЅС‚ РґРѕ 30 СЃРёРјРІРѕР»РѕРІ. "
    "Р’РѕРїСЂРѕСЃС‹ РїСЂРѕ РїСЂРёРІС‹С‡РєРё, РґРѕСЃСѓРі, РѕР±С‰РµРЅРёРµ, РїР»Р°РЅС‹ Рё РІРєСѓСЃС‹. РџРёС€Рё РїРѕ-СЂСѓСЃСЃРєРё."
)

HEART_FINAL_RULES = (
    "РўС‹ РїРѕРґРІРѕРґРёС€СЊ РёС‚РѕРі РёРіСЂС‹ РЅР° СЃРѕРІРјРµСЃС‚РёРјРѕСЃС‚СЊ РїРѕ РѕС‚РІРµС‚Р°Рј РґРІСѓС… Р»СЋРґРµР№. "
    "РћС‚РІРµС‚СЊ РєРѕСЂРѕС‚РєРѕ, 6-10 СЃС‚СЂРѕРє: РїРµСЂРІРѕР№ СЃС‚СЂРѕРєРѕР№ В«РЎРѕРІРјРµСЃС‚РёРјРѕСЃС‚СЊ: NN%В», "
    "Р·Р°С‚РµРј 2-3 РїСЂРµРґР»РѕР¶РµРЅРёСЏ РІС‹РІРѕРґР° Рё РѕРґРёРЅ РєРѕРЅРєСЂРµС‚РЅС‹Р№ СЃРѕРІРµС‚. "
    "РџРёС€Рё РїРѕ-СЂСѓСЃСЃРєРё, Р±РµР· Markdown Рё Р±РµР· Р·РІС‘Р·РґРѕС‡РµРє."
)

HEART_FALLBACK = [
    {"q": "РљР°Рє РІС‹ РѕР±С‹С‡РЅРѕ РїСЂРѕРІРѕРґРёС‚Рµ СЃРІРѕР±РѕРґРЅС‹Р№ РІРµС‡РµСЂ?", "a": ["Р”РѕРјР°", "Р’ РіРѕСЃС‚СЏС…", "РќР° СѓР»РёС†Рµ", "РџРѕ-СЂР°Р·РЅРѕРјСѓ"]},
    {"q": "Р§С‚Рѕ РІР°Р¶РЅРµРµ РІ РѕР±С‰РµРЅРёРё?", "a": ["Р§РµСЃС‚РЅРѕСЃС‚СЊ", "Р®РјРѕСЂ", "Р—Р°Р±РѕС‚Р°", "РЎРІРѕР±РѕРґР°"]},
    {"q": "РљР°Рє РѕС‚РЅРѕСЃРёС‚РµСЃСЊ Рє СЃРїРѕРЅС‚Р°РЅРЅС‹Рј РїРѕРµР·РґРєР°Рј?", "a": ["Р›СЋР±Р»СЋ", "РўРѕР»СЊРєРѕ РїРѕ РїР»Р°РЅСѓ", "Р РµРґРєРѕ"]},
    {"q": "РљС‚Рѕ РїРµСЂРІС‹Рј РїРёС€РµС‚ РїРѕСЃР»Рµ СЃСЃРѕСЂС‹?", "a": ["РЇ", "РћРЅ РёР»Рё РѕРЅР°", "РћР±Р°", "Р–РґС‘Рј"]},
    {"q": "РЎРєРѕР»СЊРєРѕ РІСЂРµРјРµРЅРё РЅСѓР¶РЅРѕ РЅР°РµРґРёРЅРµ СЃ СЃРѕР±РѕР№?", "a": ["РњР°Р»Рѕ", "РЎСЂРµРґРЅРµ", "РњРЅРѕРіРѕ"]},
    {"q": "РљР°Рє РІС‹ РїСЂРѕСЃС‹РїР°РµС‚РµСЃСЊ?", "a": ["Р–Р°РІРѕСЂРѕРЅРѕРє", "РЎРѕРІР°", "РџРѕ-СЂР°Р·РЅРѕРјСѓ"]},
    {"q": "Р§С‚Рѕ РІС‹Р±РµСЂРµС‚Рµ РЅР° СЃРІРёРґР°РЅРёРё?", "a": ["РљРёРЅРѕ", "РџСЂРѕРіСѓР»РєР°", "РљР°С„Рµ", "Р”РѕРј"]},
    {"q": "РЎРѕРѕР±С‰РµРЅРёСЏ РєР°Р¶РґС‹Р№ РґРµРЅСЊ вЂ” СЌС‚Рѕ?", "a": ["РќСѓР¶РЅРѕ", "РРЅРѕРіРґР°", "РќРµ РІР°Р¶РЅРѕ"]},
    {"q": "Р§С‚Рѕ РІР°Р¶РЅРµРµ РІ РѕС‚РЅРѕС€РµРЅРёСЏС…?", "a": ["Р”РѕРІРµСЂРёРµ", "РЎС‚СЂР°СЃС‚СЊ", "РЎС‚Р°Р±РёР»СЊРЅРѕСЃС‚СЊ", "Р”СЂСѓР¶Р±Р°"]},
    {"q": "РљР°Рє РїСЂРёРЅРёРјР°РµС‚Рµ СЂРµС€РµРЅРёСЏ?", "a": ["Р›РѕРіРёРєРѕР№", "Р§СѓРІСЃС‚РІР°РјРё", "РЎРѕРІРµС‚СѓСЋСЃСЊ"]},
    {"q": "РРґРµР°Р»СЊРЅС‹Р№ РѕС‚РїСѓСЃРє?", "a": ["РњРѕСЂРµ", "Р“РѕСЂС‹", "Р“РѕСЂРѕРґ", "Р”РѕРјР°"]},
    {"q": "РљР°Рє РѕС‚РЅРѕСЃРёС‚РµСЃСЊ Рє СЂРµРІРЅРѕСЃС‚Рё?", "a": ["РќРѕСЂРјР°Р»СЊРЅРѕ", "РџР»РѕС…Рѕ", "Р—Р°РІРёСЃРёС‚"]},
    {"q": "Р§С‚Рѕ РґРµР»Р°РµС‚Рµ РІ РїР»РѕС…РѕР№ РґРµРЅСЊ?", "a": ["РњРѕР»С‡Сѓ", "Р“РѕРІРѕСЂСЋ", "РЈС…РѕР¶Сѓ", "РџСЂРѕС€Сѓ РїРѕРґРґРµСЂР¶РєРё"]},
    {"q": "РќР°СЃРєРѕР»СЊРєРѕ РѕС‚РєСЂС‹С‚С‹ СЃ Р±Р»РёР·РєРёРјРё?", "a": ["РџРѕР»РЅРѕСЃС‚СЊСЋ", "Р§Р°СЃС‚РёС‡РЅРѕ", "РњР°Р»Рѕ"]},
    {"q": "РџР»Р°РЅС‹ РёР»Рё РёРјРїСЂРѕРІРёР·Р°С†РёСЏ?", "a": ["РџР»Р°РЅС‹", "РРјРїСЂРѕРІРёР·Р°С†РёСЏ", "РЎРµСЂРµРґРёРЅР°"]},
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
    tail = f"\n\nРћС‚РІРµС‚РёР»Рё: {got} РёР· 2" if got else "\n\nРћС‚РІРµС‡Р°СЋС‚ РѕР±Р°, РїРѕ РѕРґРЅРѕР№ РєРЅРѕРїРєРµ."
    return f"рџ’ Р’РѕРїСЂРѕСЃ {s['idx'] + 1}/{len(s['questions'])}\n\n{q['q']}{tail}"


async def heart_question(bot, s):
    try:
        msg = await bot.send_message(
            s["chat"], heart_text(s),
            business_connection_id=s["cid"],
            reply_markup=heart_keyboard(s["key"], s["idx"], s["questions"][s["idx"]]["a"]),
        )
        s["msg_id"] = msg.message_id
    except Exception as exc:
        print(f"[heart] РІРѕРїСЂРѕСЃ РЅРµ РѕС‚РїСЂР°РІР»РµРЅ: {type(exc).__name__}", flush=True)


async def heart_finish(bot, s):
    lines = []
    for i, q in enumerate(s["questions"]):
        ans = s["answers"].get(i, {})
        mine = q["a"][ans[s["owner"]]] if ans.get(s["owner"]) is not None and ans[s["owner"]] < len(q["a"]) else "вЂ”"
        theirs = q["a"][ans[s["peer"]]] if ans.get(s["peer"]) is not None and ans[s["peer"]] < len(q["a"]) else "вЂ”"
        lines.append(f"{i + 1}. {q['q']}\nСЏ: {mine}\nСЃРѕР±РµСЃРµРґРЅРёРє: {theirs}")
    try:
        verdict = await asyncio.to_thread(db_ask, HEART_FINAL_RULES, "\n".join(lines))
    except Exception:
        verdict = "РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РїРѕРґРІРµСЃС‚Рё РёС‚РѕРі."
    try:
        await bot.send_message(s["chat"], "рџ’ РС‚РѕРі\n\n" + verdict, business_connection_id=s["cid"])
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
    if "heart100" not in installed_modules(uid):
        await biz_say(message, cid, "РњРѕРґСѓР»СЊ РЅРµ СѓСЃС‚Р°РЅРѕРІР»РµРЅ: РІРєР»СЋС‡РёС‚Рµ Heart 100 РІРѕ РІРєР»Р°РґРєРµ В«РњРѕРґСѓР»РёВ».")
        return
    if peer == int(owner):
        await biz_say(message, cid, "РРіСЂР° РґР»СЏ РґРІРѕРёС…: РЅР°С‡РЅРёС‚Рµ РµС‘ РІ РїРµСЂРµРїРёСЃРєРµ СЃ РґСЂСѓРіРёРј С‡РµР»РѕРІРµРєРѕРј.")
        return
    now = time.monotonic()
    for k in [k for k, v in list(HEART_SESSIONS.items()) if now - v.get("started", now) > HEART_TTL]:
        HEART_SESSIONS.pop(k, None)
    try:
        raw = await asyncio.to_thread(db_ask, HEART_RULES, "Р”РІР° С‡РµР»РѕРІРµРєР° РІ Р»РёС‡РЅРѕР№ РїРµСЂРµРїРёСЃРєРµ.")
        questions = heart_parse(raw)
    except Exception as exc:
        print(f"[heart] РІРѕРїСЂРѕСЃС‹ РЅРµ РїРѕР»СѓС‡РµРЅС‹: {type(exc).__name__}", flush=True)
        questions = []
    if len(questions) < 5:
        questions = list(HEART_FALLBACK)
    key = secrets.token_hex(4)
    s = {
        "key": key, "cid": cid, "chat": peer, "owner": int(owner), "peer": peer,
        "questions": questions[:15], "idx": 0, "answers": {}, "msg_id": None, "started": now,
    }
    HEART_SESSIONS[key] = s
    await biz_say(message, cid, "рџ’ РРіСЂР° В«РЎРѕРІРјРµСЃС‚РёРјРѕСЃС‚СЊВ». РћС‚РІРµС‡Р°РµРј РѕР±Р°, РЅРµ РїРѕРґРіР»СЏРґС‹РІР°СЏ. 15 РІРѕРїСЂРѕСЃРѕРІ.")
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
        await cq.answer("РРіСЂР° СѓСЃС‚Р°СЂРµР»Р°, РЅР°С‡РЅРёС‚Рµ Р·Р°РЅРѕРІРѕ: /heart100", show_alert=True)
        return
    uid = cq.from_user.id if cq.from_user else 0
    if int(uid) not in (int(s["owner"]), int(s["peer"])):
        await cq.answer("Р­С‚Р° РёРіСЂР° РґР»СЏ РґРІРѕРёС… СѓС‡Р°СЃС‚РЅРёРєРѕРІ.", show_alert=True)
        return
    try:
        qi = int(qi)
        oi = int(oi)
    except Exception:
        await cq.answer()
        return
    if qi != s["idx"]:
        await cq.answer("Р­С‚РѕС‚ РІРѕРїСЂРѕСЃ СѓР¶Рµ Р·Р°РєСЂС‹С‚.")
        return
    answers = s["answers"].setdefault(qi, {})
    if uid in answers:
        await cq.answer("Р’С‹ СѓР¶Рµ РѕС‚РІРµС‚РёР»Рё РЅР° СЌС‚РѕС‚ РІРѕРїСЂРѕСЃ.")
        return
    answers[uid] = oi
    await cq.answer("РћС‚РІРµС‚ РїСЂРёРЅСЏС‚ вњ…")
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


BIZ_COMMANDS = {
    "mute": biz_mute,
    "id": biz_id,
    "lan": biz_lan,
    "online": biz_online,
    "stat": biz_stat,
    "sovet": biz_sovet,
    "heart100": biz_heart100,
    "vizit": biz_vizit,
    "loving": biz_loving,
    "boll": biz_boll,
}


@dp.business_message()
async def on_business_message(message: Message) -> None:
    try:
        await _handle_business_message(message)
    except Exception as exc:
        import traceback
        print(f"[business] РљР РђРЁ: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        traceback.print_exc()
        try:
            store.log_event("biz_error_" + type(exc).__name__, str(message.business_connection_id or "")[:60])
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
                store.log_event("biz_fb_" + name, cid)
            except Exception:
                pass
            await handler(message)
            return
    print(f"[business] message cid={cid} chat={message.chat.id} media={media_kind(message)}", flush=True)
    if known_conn(cid) is None:
        try:
            fresh = await refresh_one(message.bot, cid)
            print(f"[business] РЅРѕРІРѕРµ РїРѕРґРєР»СЋС‡РµРЅРёРµ РЅР°Р№РґРµРЅРѕ: {cid} -> {bool(fresh)}", flush=True)
        except Exception as exc:
            print(f"[business] РїРѕРґРєР»СЋС‡РµРЅРёРµ РЅРµ РѕРїСЂРµРґРµР»РёР»РѕСЃСЊ: {type(exc).__name__}", flush=True)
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
            # Р’Р»Р°РґРµР»СЊС†Р° РїРѕРґРєР»СЋС‡РµРЅРёСЏ Р·РЅР°РµС‚ С‚РѕР»СЊРєРѕ Telegram. Р•СЃР»Рё РѕРЅ РЅРµ РѕС‚РІРµС‚РёР»,
            # СЃРѕРѕР±С‰РµРЅРёРµ СЃРѕС…СЂР°РЅСЏРµРј Р±РµР· РІР»Р°РґРµР»СЊС†Р°, РЅРѕ РЅРµ РїСЂРёРїРёСЃС‹РІР°РµРј РѕС‚РїСЂР°РІРёС‚РµР»СЋ:
            # РёРЅР°С‡Рµ РѕС‚РїСЂР°РІРёС‚РµР»СЊ РїРѕР»СѓС‡Р°Р» Р±С‹ РґРѕСЃС‚СѓРї Рє С‡СѓР¶РѕРјСѓ Р°СЂС…РёРІСѓ.
            info = {}
            try:
                store.log_event("conn_owner_unknown", cid)
            except Exception:
                pass
            print(f"[business] РІР»Р°РґРµР»РµС† {cid} РЅРµРёР·РІРµСЃС‚РµРЅ, СЃРѕРѕР±С‰РµРЅРёРµ Р±РµР· РїСЂРёРІСЏР·РєРё", flush=True)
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
        muted = store.mute_for(owner_id, cid, message.chat.id)
    except Exception:
        muted = None
    peer_msg = bool(sender) and int(sender.id) == int(message.chat.id)
    if muted and peer_msg:
        gone = await biz_delete(message, cid, [message.message_id])
        print(f"[mute] СЃРѕРѕР±С‰РµРЅРёРµ РѕС‚ {message.chat.id} СѓРґР°Р»РµРЅРѕ={gone}", flush=True)
        try:
            store.log_event("mute_del_ok" if gone else "mute_del_fail", cid)
        except Exception:
            pass
        return
    if owner_id is not None and int(message.chat.id) == int(owner_id):
        print(f"[business] С‡Р°С‚ СЃ СЃР°РјРёРј СЃРѕР±РѕР№ РїСЂРѕРїСѓС‰РµРЅ: {message.chat.id}", flush=True)
        try:
            store.log_event("skip_self_chat", cid)
        except Exception:
            pass
        return
    if info and info.get("enabled") is False:
        print(f"[business] Р°СЂС…РёРІ Р·Р°РјРѕСЂРѕР¶РµРЅ РґР»СЏ {cid}, СЃРѕРѕР±С‰РµРЅРёРµ РЅРµ СЃРѕС…СЂР°РЅРµРЅРѕ", flush=True)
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
                print(f"[limit] С‡Р°С‚ {message.chat.id}: СѓРґР°Р»РµРЅРѕ СЃС‚Р°СЂС‹С… {dropped}", flush=True)
        except Exception as exc:
            print(f"[limit] РЅРµ СЃСЂР°Р±РѕС‚Р°Р»: {type(exc).__name__}", flush=True)
        try:
            kind_saved = media_kind(message)
            store.log_event("biz_saved" + ("_" + kind_saved if kind_saved else ""), cid)
        except Exception:
            pass
    except Exception as exc:
        print(f"[business] РЅРµ СЃРѕС…СЂР°РЅРµРЅРѕ: {type(exc).__name__}: {str(exc)[:160]}", flush=True)
        try:
            store.log_event("biz_save_error_" + type(exc).__name__, cid)
        except Exception:
            pass

    try:
        if is_one_time(message):
            await asyncio.to_thread(store.mark_burn, cid, message.chat.id, message.message_id)
            store.log_event("biz_burn_" + (media_kind(message) or "text"), cid)
            print(f"[burn] РѕРґРЅРѕСЂР°Р·РѕРІРѕРµ СЃРѕРѕР±С‰РµРЅРёРµ РѕС‚РјРµС‡РµРЅРѕ: {message.message_id}", flush=True)
    except Exception as exc:
        print(f"[burn] РѕС‚РјРµС‚РёС‚СЊ РЅРµ СѓРґР°Р»РѕСЃСЊ: {type(exc).__name__}", flush=True)
    if media_kind(message):
        try:
            store.log_event("media_attrs_" + media_kind(message), media_attr_keys(message))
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


# ---------------- РѕР±С‹С‡РЅС‹Рµ СЃРѕРѕР±С‰РµРЅРёСЏ ----------------

# ---------------- РєРѕРјР°РЅРґС‹ РІ Р»РёС‡РЅРѕРј С‡Р°С‚Рµ СЃ Р±РѕС‚РѕРј ----------------

def _cmd_arg(message: Message) -> str:
    parts = (message.text or "").split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


@dp.message(Command("id"))
async def cmd_id(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    name = (message.from_user.username if message.from_user else "") or ""
    await message.answer(
        f"рџ†” С‚РІРѕР№ id: <code>{uid}</code>\n"
        f"С‡Р°С‚: <code>{message.chat.id}</code>" + (f"\nСЋР·РµСЂРЅРµР№Рј: @{name}" if name else ""),
        parse_mode="HTML",
    )


@dp.message(Command("alias"))
async def cmd_alias(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    arg = _cmd_arg(message).lstrip("@")
    mine = store.own_aliases(uid)
    if not arg:
        listing = ", ".join(str(i) for i in mine) if mine else "РЅРµС‚"
        await message.answer(
            "рџ”— <b>Р’С‚РѕСЂС‹Рµ Р°РєРєР°СѓРЅС‚С‹</b>\n"
            f"РїСЂРёРІСЏР·Р°РЅС‹: <code>{listing}</code>\n\n"
            "Р”РѕР±Р°РІРёС‚СЊ: <code>/alias 123456789</code>\n"
            "РЈР±СЂР°С‚СЊ: <code>/alias -123456789</code>\n\n"
            "Р”РёР°Р»РѕРіРё СЃ СЌС‚РёРјРё Р°РєРєР°СѓРЅС‚Р°РјРё РЅРµ РїРѕРєР°Р·С‹РІР°СЋС‚СЃСЏ РІ Р°СЂС…РёРІРµ вЂ” "
            "СЌС‚Рѕ РІР°С€Р° Р¶Рµ РїРµСЂРµРїРёСЃРєР° СЃ СЃР°РјРёРј СЃРѕР±РѕР№.",
            parse_mode="HTML",
        )
        return
    remove = arg.startswith("-")
    value = arg.lstrip("-").strip()
    if not value.isdigit():
        await message.answer("вљ пёЏ РќСѓР¶РµРЅ С‡РёСЃР»РѕРІРѕР№ ID: /alias 123456789")
        return
    target = int(value)
    if target == int(uid):
        await message.answer("вљ пёЏ Р­С‚Рѕ РІР°С€ СЃРѕР±СЃС‚РІРµРЅРЅС‹Р№ ID, РѕРЅ Рё С‚Р°Рє СѓС‡РёС‚С‹РІР°РµС‚СЃСЏ.")
        return
    if remove:
        gone = store.drop_alias(uid, target)
        await message.answer(
            ("рџ”— РђРєРєР°СѓРЅС‚ %s Р±РѕР»СЊС€Рµ РЅРµ СЃС‡РёС‚Р°РµС‚СЃСЏ СЃРІРѕРёРј." % target) if gone
            else ("вљ пёЏ РђРєРєР°СѓРЅС‚Р° %s РІ СЃРїРёСЃРєРµ РЅРµ Р±С‹Р»Рѕ." % target)
        )
        return
    store.add_alias(uid, target)
    try:
        store.refresh_panel(uid)
    except Exception:
        pass
    await message.answer(
        f"вњ… РђРєРєР°СѓРЅС‚ <code>{target}</code> РїСЂРёРІСЏР·Р°РЅ РєР°Рє РІР°С€.\n"
        "Р”РёР°Р»РѕРі СЃ РЅРёРј СЃРєСЂРѕРµС‚СЃСЏ РёР· Р°СЂС…РёРІР°.",
        parse_mode="HTML",
    )


@dp.message(Command("stat"))
async def cmd_stat(message: Message) -> None:
    uid = message.from_user.id if message.from_user else 0
    try:
        cids = store.panel_cids(uid)
        cnt = store.panel_counters(cids) if cids else {}
    except Exception as exc:
        await message.answer(f"вљ пёЏ РќРµ СЃРјРѕРі РїСЂРѕС‡РёС‚Р°С‚СЊ Р±Р°Р·Сѓ: {type(exc).__name__}")
        return
    if not cids:
        await message.answer(
            "рџ“Љ Р‘РёР·РЅРµСЃ-РїРѕРґРєР»СЋС‡РµРЅРёР№ РЅРµС‚.\n"
            "РџРѕРґРєР»СЋС‡Рё: Telegram в†’ РќР°СЃС‚СЂРѕР№РєРё в†’ РђРєРєР°СѓРЅС‚ в†’ РђРІС‚РѕРјР°С‚РёР·Р°С†РёСЏ С‡Р°С‚РѕРІ."
        )
        return
    await message.answer(
        "рџ“Љ <b>РўРІРѕСЏ СЃС‚Р°С‚РёСЃС‚РёРєР°</b>\n"
        f"С‡Р°С‚РѕРІ: {cnt.get('ch', 0)}\n"
        f"СЃРѕРѕР±С‰РµРЅРёР№: {cnt.get('ms', 0)}\n"
        f"РјРµРґРёР°: {cnt.get('md', 0)}\n"
        f"СѓРґР°Р»С‘РЅРЅС‹С…: {cnt.get('dl', 0)}\n"
        f"РёР·РјРµРЅС‘РЅРЅС‹С…: {cnt.get('ed', 0)}",
        parse_mode="HTML",
    )


@dp.message(Command("sovet"))
async def cmd_sovet(message: Message) -> None:
    q = _cmd_arg(message)
    if not q and message.reply_to_message:
        q = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not q:
        await message.answer(
            "рџ’Ў РќР°РїРёС€Рё РІРѕРїСЂРѕСЃ: <code>/sovet РєР°Рє РѕС‚РІРµС‚РёС‚СЊ РЅР° В«СЃРєРѕР»СЊРєРѕ С‚С‹ Р·Р°СЂР°Р±Р°С‚С‹РІР°РµС€СЊВ»</code>",
            parse_mode="HTML",
        )
        return
    try:
        out = await asyncio.to_thread(
            db_ask,
            "Р”Р°Р№ РєРѕСЂРѕС‚РєРёР№ РїСЂР°РєС‚РёС‡РЅС‹Р№ СЃРѕРІРµС‚ РїРѕ СЃРёС‚СѓР°С†РёРё РёР»Рё РїРµСЂРµРїРёСЃРєРµ. "
            "РќРµ РёСЃРїРѕР»СЊР·СѓР№ Р·РІС‘Р·РґРѕС‡РєРё, РґРѕРіР°РґРєРё РїРѕРјРµС‡Р°Р№ СЃР»РѕРІРѕРј В«РїРѕС…РѕР¶РµВ».",
            q,
        )
    except Exception as exc:
        await message.answer(f"вљ пёЏ РњРѕРґРµР»СЊ РЅРµ РѕС‚РІРµС‚РёР»Р°: {type(exc).__name__}")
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
            "в†©пёЏ РџСЂРёС€Р»Рё С‚РµРєСЃС‚: <code>/lan hello, how are you</code> вЂ” РёР»Рё РѕС‚РІРµС‚СЊ РєРѕРјР°РЅРґРѕР№ РЅР° СЃРѕРѕР±С‰РµРЅРёРµ.",
            parse_mode="HTML",
        )
        return
    try:
        out = await asyncio.to_thread(
            db_ask, "РџРµСЂРµРІРµРґРё С‚РµРєСЃС‚ РЅР° СЂСѓСЃСЃРєРёР№, СЃРѕС…СЂР°РЅСЏСЏ СЃРјС‹СЃР» Рё С‚РѕРЅ. РћС‚РІРµС‚СЊ С‚РѕР»СЊРєРѕ РїРµСЂРµРІРѕРґРѕРј.", src
        )
    except Exception as exc:
        await message.answer(f"вљ пёЏ РџРµСЂРµРІРѕРґС‡РёРє РЅРµ РѕС‚РІРµС‚РёР»: {type(exc).__name__}")
        return
    await message.answer("рџЊђ " + pretty(out))


@dp.message(Command("mute"))
async def cmd_mute(message: Message) -> None:
    await message.answer(
        "\U0001F507 РљРѕРјР°РЅРґР° СЂР°Р±РѕС‚Р°РµС‚ РІ РїРµСЂРµРїРёСЃРєРµ СЃ С‡РµР»РѕРІРµРєРѕРј: РѕС‚РїСЂР°РІСЊ /mute С‡РµСЂРµР· Р±РёР·РЅРµСЃ-Р°РєРєР°СѓРЅС‚ вЂ” "
        "Р±РѕС‚ Р±СѓРґРµС‚ СѓРґР°Р»СЏС‚СЊ РµРіРѕ СЃРѕРѕР±С‰РµРЅРёСЏ РІ СЌС‚РѕРј С‡Р°С‚Рµ. РЎРЅСЏС‚СЊ РјСѓС‚ РјРѕР¶РЅРѕ РєРЅРѕРїРєРѕР№ "
        "В«\U0001F7E2 Р Р°Р·РјСѓС‚РёС‚СЊВ» РїРѕРґ СЃРѕРѕР±С‰РµРЅРёРµРј Р±РѕС‚Р°."
    )


@dp.message(Command("online"))
async def cmd_online(message: Message) -> None:
    await message.answer(
        "рџџў Р’ РїРµСЂРµРїРёСЃРєРµ СЃ РєР»РёРµРЅС‚РѕРј /online РґРµСЂР¶РёС‚ С‚РµР±СЏ В«РІ СЃРµС‚РёВ» 5 РјРёРЅСѓС‚: Р±РѕС‚ РїРµС‡Р°С‚Р°РµС‚ С‚РѕС‡РєСѓ РєР°Р¶РґС‹Рµ 10 СЃРµРєСѓРЅРґ."
    )


@dp.message(F.photo)
async def on_photo(message: Message) -> None:
    caption = (message.caption or "Р РµС€Рё Р·Р°РґР°РЅРёРµ СЃ С„РѕС‚РѕРіСЂР°С„РёРё.").strip()
    try:
        photo = message.photo[-1]
        buffer = io.BytesIO()
        await message.bot.download(photo, destination=buffer)
        part = types.Part.from_bytes(data=buffer.getvalue(), mime_type="image/jpeg")
        uid = message.from_user.id
        mode, history = await asyncio.to_thread(store.prepare_answer, uid, f"[С„РѕС‚Рѕ] {caption}", HISTORY_TURNS)
        past = [
            types.Content(role=("model" if role == "model" else "user"), parts=[types.Part.from_text(text=value)])
            for role, value in history
            if value
        ]
        instruction = AGGRO_PROMPT if mode == "aggro" else system_prompt_for(uid)
        instruction += "\nРЎРµР№С‡Р°СЃ " + yek_now_label() + " РїРѕ Р•РєР°С‚РµСЂРёРЅР±СѓСЂРіСѓ (UTC+5). Р•СЃР»Рё СЃРїСЂР°С€РёРІР°СЋС‚ РІСЂРµРјСЏ РёР»Рё РґР°С‚Сѓ, РѕС‚РІРµС‡Р°Р№ СЌС‚РёРј."
        await message.bot.send_chat_action(message.chat.id, "typing")
        reply = await asyncio.to_thread(
            ask_model, [part, types.Part.from_text(text=caption)], past, instruction
        )
        await asyncio.to_thread(store.add_message, "model", reply, uid)
        for chunk in [reply[i:i + TG_LIMIT] for i in range(0, len(reply), TG_LIMIT)]:
            await message.answer(chunk)
    except Exception as exc:
        await message.answer(f"рџ” РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ СЂР°Р·РѕР±СЂР°С‚СЊ С„РѕС‚Рѕ. Р”РµС‚Р°Р»СЊ: {type(exc).__name__}")


@dp.message(F.text)
async def on_text(message: Message) -> None:
    text = (message.text or "").strip()
    if not text:
        return
    if text.startswith("/"):
        return
    uid = message.from_user.id if message.from_user else 0
    try:
        store.log_event("on_text", "")
    except Exception:
        pass
    if len(text) > 6000:
        await message.answer("РЎР»РёС€РєРѕРј РґР»РёРЅРЅРѕРµ СЃРѕРѕР±С‰РµРЅРёРµ, СЃРѕРєСЂР°С‚Рё РґРѕ 6000 СЃРёРјРІРѕР»РѕРІ.")
        return
    spy = SPY_WAIT.pop(uid, None)
    if spy:
        names = re.findall(r"@([A-Za-z0-9_]{3,64})", text)
        if spy == "pair":
            if len(names) < 2:
                SPY_WAIT[uid] = "pair"
                await message.answer("РќСѓР¶РЅРѕ РґРІР° СЋР·РµСЂРЅРµР№РјР°: @РЅРёРє1 @РЅРёРє2")
                return
            await spy_pair(message, "@" + names[0], "@" + names[1])
        else:
            if not names:
                SPY_WAIT[uid] = "one"
                await message.answer("РќСѓР¶РµРЅ СЋР·РµСЂРЅРµР№Рј: @РЅРёРє")
                return
            await spy_person(message, "@" + names[0])
        return
    if MIRROR_WAIT.pop(uid, False):
        token = text.strip()
        if ":" not in token or len(token) < 20:
            await message.answer("В«вљ пёЏ Р­С‚Рѕ РЅРµ РїРѕС…РѕР¶Рµ РЅР° С‚РѕРєРµРЅ. РџСЂРёС€Р»Рё СЃС‚СЂРѕРєСѓ РІРёРґР° 123456789:AAвЂ¦В»")
            return
        try:
            from aiogram import Bot as _B
            probe = _B(token=token)
            me2 = await probe.get_me()
            await probe.session.close()
            store.save_mirror(uid, token)
            await message.answer(f"В«вњ… Р‘РѕС‚ СЃРѕР·РґР°РЅ: @{me2.username}В»\nРћС‚РІРµС‡Р°РµС‚ С‚Р°Рє Р¶Рµ, РєР°Рє РѕСЃРЅРѕРІРЅРѕР№.")
        except Exception as exc:
            await message.answer(f"В«вќЊ Р‘РѕС‚ РЅРµ СЃРѕР·РґР°РЅ: {type(exc).__name__}В»\nРџСЂРѕРІРµСЂСЊ С‚РѕРєРµРЅ РІ @BotFather.")
        return
    try:
        await answer_with_model(message, text)
    except Exception as exc:
        print(f"[text] РѕС€РёР±РєР° РѕС‚РІРµС‚Р°: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        try:
            store.log_event("text_error_" + type(exc).__name__, str(uid))
        except Exception:
            pass
        try:
            await message.answer("вљ пёЏ Р’РЅСѓС‚СЂРµРЅРЅСЏСЏ РѕС€РёР±РєР° РѕС‚РІРµС‚Р°, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.")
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
        await msg.answer("РџСЂРёРІРµС‚! РЇ РєРѕРїРёСЏ A-Gamma. РќР°РїРёС€Рё РІРѕРїСЂРѕСЃ вЂ” РѕС‚РІРµС‡Сѓ.")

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
            print(f"[mirror] РјРѕРґРµР»СЊ: {type(exc).__name__}", flush=True)
            await msg.answer("РќРµ РїРѕР»СѓС‡РёР»РѕСЃСЊ РѕС‚РІРµС‚РёС‚СЊ, РїРѕРїСЂРѕР±СѓР№ РµС‰С‘ СЂР°Р·.")

    me = await clone.get_me()
    print(f"[mirror] Р·Р°РїСѓС‰РµРЅ @{me.username}", flush=True)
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
            print(f"[mirror] С†РёРєР»: {type(exc).__name__}", flush=True)
        await asyncio.sleep(45)


async def watch_connections(bot) -> None:
    """Р Р°Р· РІ РјРёРЅСѓС‚Сѓ СЃРІРµСЂСЏРµС‚ СЃС‚Р°С‚СѓСЃ РїРѕРґРєР»СЋС‡РµРЅРёР№ СЃ Telegram Рё РїРёС€РµС‚ РѕР± РёР·РјРµРЅРµРЅРёРё."""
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
    print("[boot] СЃС‚Р°СЂС‚ РїСЂРѕС†РµСЃСЃР°, РІРµСЂСЃРёСЏ " + BOT_VERSION, flush=True)
    store.init()
    print("[boot] Р±Р°Р·Р° РіРѕС‚РѕРІР°", flush=True)
    global BOT, BOT_USERNAME
    session = None
    proxy = (os.getenv("TG_PROXY") or "").strip()
    if proxy:
        try:
            from aiogram.client.session.aiohttp import AiohttpSession
            session = AiohttpSession(proxy=proxy)
            print(f"[boot] РїСЂРѕРєСЃРё РІРєР»СЋС‡С‘РЅ: {proxy}", flush=True)
        except Exception as exc:
            print(f"[boot] РїСЂРѕРєСЃРё РЅРµРґРѕСЃС‚СѓРїРµРЅ: {type(exc).__name__}", flush=True)
            session = None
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
            print(f"[boot] Telegram РЅРµ РѕС‚РІРµС‚РёР» ({attempt + 1}/6): {name}", flush=True)
            await asyncio.sleep(min(10 * (attempt + 1), 60))
    if me is None:
        raise SystemExit("[boot] Telegram РЅРµРґРѕСЃС‚СѓРїРµРЅ, РІС‹С…РѕР¶Сѓ")
    try:
        from aiogram.types import BotCommand
        await bot.set_my_commands([
            BotCommand(command="start", description="Р“Р»Р°РІРЅРѕРµ РјРµРЅСЋ"),
            BotCommand(command="repley", description="Р Р°Р·Р±РѕСЂ РґРёР°Р»РѕРіР° РґРІСѓС… Р»СЋРґРµР№"),
            BotCommand(command="tgyou", description="РљСЂСѓРі РѕР±С‰РµРЅРёСЏ РїРѕ СЋР·РµСЂРЅРµР№РјСѓ"),
            BotCommand(command="abaytme", description="Р§С‚Рѕ РёР·РІРµСЃС‚РЅРѕ РѕР±Рѕ РјРЅРµ"),
            BotCommand(command="users", description="РџРѕР»СЊР·РѕРІР°С‚РµР»Рё вЂ” Р°РґРјРёРЅ"),
            BotCommand(command="broadcast", description="Р Р°СЃСЃС‹Р»РєР° вЂ” Р°РґРјРёРЅ"),
            BotCommand(command="tech", description="РўРµС…РЅРёС‡РµСЃРєРѕРµ СЃРѕСЃС‚РѕСЏРЅРёРµ вЂ” Р°РґРјРёРЅ"),
            BotCommand(command="biz", description="Р”РёР°РіРЅРѕСЃС‚РёРєР° РїРѕРґРєР»СЋС‡РµРЅРёР№ вЂ” Р°РґРјРёРЅ"),
            BotCommand(command="id", description="РњРѕР№ Telegram ID"),
            BotCommand(command="stat", description="РЎС‚Р°С‚РёСЃС‚РёРєР° Р±РёР·РЅРµСЃ-Р°СЂС…РёРІР°"),
            BotCommand(command="sovet", description="РЎРѕРІРµС‚ РїРѕ СЃРёС‚СѓР°С†РёРё"),
            BotCommand(command="lan", description="РџРµСЂРµРІРѕРґ С‚РµРєСЃС‚Р° РЅР° СЂСѓСЃСЃРєРёР№"),
        ])
        print("[boot] СЃРїРёСЃРѕРє РєРѕРјР°РЅРґ РѕР±РЅРѕРІР»С‘РЅ", flush=True)
    except Exception as exc:
        print(f"[boot] РєРѕРјР°РЅРґС‹ РЅРµ РѕР±РЅРѕРІРёР»РёСЃСЊ: {type(exc).__name__}", flush=True)
    try:
        from aiogram.types import MenuButtonWebApp
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="рџђё РџР°РЅРµР»СЊРєР°", web_app=WebAppInfo(url=MINIAPP_URL))
        )
        print("[boot] РєРЅРѕРїРєР° РјРµРЅСЋ РѕС‚РєСЂС‹РІР°РµС‚ РџР°РЅРµР»СЊРєСѓ", flush=True)
    except Exception as exc:
        print(f"[boot] РєРЅРѕРїРєР° РјРµРЅСЋ РЅРµ РѕР±РЅРѕРІРёР»Р°СЃСЊ: {type(exc).__name__}", flush=True)
    BOT_USERNAME = me.username or BOT_USERNAME
    print(f"Р‘РѕС‚ Р·Р°РїСѓС‰РµРЅ: @{me.username} ({me.id}), РІРµСЂСЃРёСЏ {BOT_VERSION}", flush=True)
    known: dict = {}
    try:
        known = store.connections()
        for cid in list(known):
            await refresh_one(bot, cid)
        if known:
            print(f"РџРѕРґРєР»СЋС‡РµРЅРёР№ РїСЂРѕРІРµСЂРµРЅРѕ РїСЂРё СЃС‚Р°СЂС‚Рµ: {len(known)}", flush=True)
    except Exception as exc:
        print(f"[boot] РїРѕРґРєР»СЋС‡РµРЅРёСЏ РЅРµ РїСЂРѕРІРµСЂРµРЅС‹: {type(exc).__name__}", flush=True)
    try:
        owners = {int((store.connections().get(cid) or {}).get("user_id") or 0) for cid in known}
        owners.discard(0)
        for uid in owners:
            ids = store.panel_cids(uid)
            await sync_menu_button(bot, uid, store.panel_link(store.panel_connected(ids), ids, uid))
        if owners:
            print(f"[menu] РєРЅРѕРїРєРё РџР°РЅРµР»СЊРєРё РѕР±РЅРѕРІР»РµРЅС‹ РїСЂРё СЃС‚Р°СЂС‚Рµ: {len(owners)}", flush=True)
    except Exception as exc:
        print(f"[boot] РїРѕРґРєР»СЋС‡РµРЅРёСЏ РЅРµ РїСЂРѕРІРµСЂРµРЅС‹: {type(exc).__name__}", flush=True)
    asyncio.create_task(cleanup_loop())
    asyncio.create_task(panel_refresh_loop())
    asyncio.create_task(heartbeat_loop())
    asyncio.create_task(watch_connections(bot))
    asyncio.create_task(backfill_media(bot))
    asyncio.create_task(resave_media(bot))
    if not MIRRORS_OFF:
        asyncio.create_task(mirrors_loop())
    print("[boot] РїРµСЂРµС…РѕР¶Сѓ РІ polling, Р¶РґСѓ /start", flush=True)
    while True:
        try:
            await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)
            break
        except Exception as exc:
            print(f"[boot] polling СѓРїР°Р»: {type(exc).__name__}: {exc}; РїРµСЂРµР·Р°РїСѓСЃРє С‡РµСЂРµР· 5 СЃ", flush=True)
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
