import os
import base64
import json
import html
import random
import re
import unicodedata
import asyncio
import urllib.request
import urllib.error
import socket
import shutil
import sys
import time
from functools import wraps

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, MessageHandler, CommandHandler,
    filters, ContextTypes, CallbackQueryHandler
)

BOT_TOKEN = os.environ.get("TELEGRAM_TOKEN")
MAIN_OWNER_ID = 8462425432

DB_FILE = "/app/data/tournaments.json"

DICE_WORDS = [
    "کنترل", "شوت", "پاس", "درگ", "مچ", "دریبل", "دفاع",
    "سیو", "پانچ", "قطع", "فیک", "پرس", "بلاک"
]

DART_WORD = "تکل"


async def topic_reply(message, text, **kwargs):
    """Send a reply in the same Telegram forum topic as the source message."""
    kwargs.setdefault("message_thread_id", getattr(message, "message_thread_id", None))
    return await message.reply_text(text, **kwargs)

PRICES = {
    "1v1": {
        "GOAL": 10000, "SUPER GOAL": 17000, "LEGEND GOAL": 25000,
        "MATCH UP": 3000, "DRAG": 3000, "TACKLE": 10000,
        "BLOCK": 5000, "SUPER BLOCK": 10000, "LEGEND BLOCK": 17000,
        "FAKE SHOT": 4000
    },
    "2v2": {
        "GOAL": 20000, "SUPER GOAL": 30000, "LEGEND GOAL": 40000,
        "ASSIST": 25000, "SUPER ASSIST": 35000, "LEGEND ASSIST": 45000,
        "MATCH UP": 5000, "DRAG": 5000, "TACKLE": 25000,
        "FAKE SHOT": 10000, "BLOCK": 22000, "SUPER BLOCK": 32000,
        "LEGEND BLOCK": 42000, "CUT": 15000
    },
    "3v3": {
        "GOAL": 35000, "SUPER GOAL": 50000, "LEGEND GOAL": 60000,
        "ASSIST": 30000, "SUPER ASSIST": 45000, "LEGEND ASSIST": 60000,
        "MATCH UP": 8000, "DRAG": 8000, "TACKLE": 40000,
        "FAKE SHOT": 15000, "BLOCK": 25000, "SUPER BLOCK": 40000,
        "LEGEND BLOCK": 55000, "CUT": 20000
    },
    "4v4": {
        "GOAL": 45000, "SUPER GOAL": 70000, "LEGEND GOAL": 80000,
        "ASSIST": 40000, "SUPER ASSIST": 65000, "LEGEND ASSIST": 80000,
        "MATCH UP": 10000, "DRAG": 10000, "TACKLE": 60000,
        "FAKE SHOT": 20000, "BLOCK": 35000, "SUPER BLOCK": 60000,
        "LEGEND BLOCK": 75000, "CUT": 30000
    },
    "5v5": {
        "GOAL": 60000, "SUPER GOAL": 80000, "LEGEND GOAL": 100000,
        "ASSIST": 55000, "SUPER ASSIST": 75000, "LEGEND ASSIST": 95000,
        "MATCH UP": 15000, "DRAG": 15000, "TACKLE": 70000,
        "FAKE SHOT": 30000, "BLOCK": 50000, "SUPER BLOCK": 70000,
        "LEGEND BLOCK": 90000, "CUT": 45000
    }
}

MOVE_KEYWORDS = [
    "GOAL",
    "ASSIST",
    "MATCH UP",
    "DRAG",
    "TACKLE",
    "DEFENCE",
    "DRIBBLE",
    "BLOCK",
    "CUT",
    "FAKE SHOT",
    "PUNCH",
    "SAVE",
    "PERSS"
]


def clean_text(text):
    text = unicodedata.normalize("NFKC", str(text))
    text = text.upper()
    text = text.replace("PRESS", "PERSS")
    return text


def load_db():
    os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)

    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("tournaments", {})
                data.setdefault("admins", [MAIN_OWNER_ID])
                data.setdefault("owners", [MAIN_OWNER_ID])
                data.setdefault("admin_permissions", {})
                if MAIN_OWNER_ID not in data["owners"]:
                    data["owners"].append(MAIN_OWNER_ID)
                # مدیران قدیمی تا زمان تنظیم دستی، دسترسی‌های قبلی‌شان را حفظ می‌کنند.
                for admin_id in data.get("admins", []):
                    data["admin_permissions"].setdefault(str(admin_id), list(ADMIN_PERMISSION_LABELS.keys()))
                data.setdefault("help_msg", None)
                data.setdefault("players", {})
                data.setdefault("nicknames", {})
                data.setdefault("learnings", {})
                data.setdefault("group_users", {})
                data.setdefault("dice_success", {})
                data.setdefault("titles", {})
                data.setdefault("social_cooldowns", {})
                data.setdefault("bot_bans", {})
                data.setdefault("bot_mutes", {})
                data.setdefault("command_access", {})
                data.setdefault("ai_history", {})
                data.setdefault("ai_cache", {})
                data.setdefault("processed_banners", {})
                data.setdefault("social_profiles", {})
                data.setdefault("social_likes", {})
                data.setdefault("social_friends", {})
                data.setdefault("achievements", {})
                data.setdefault("achievement_dates", {})
                data.setdefault("activity", {})
                data.setdefault("daily_activity", {})
                data.setdefault("group_timers", {})
                data.setdefault("tictactoe", {})
                data.setdefault("group_roles", {})
                return data
        except Exception:
            pass

    return {
        "tournaments": {}, "admins": [MAIN_OWNER_ID], "owners": [MAIN_OWNER_ID], "admin_permissions": {},
        "help_msg": None, "players": {}, "nicknames": {},
        "learnings": {}, "group_users": {}, "dice_success": {},
        "titles": {}, "social_cooldowns": {}, "bot_bans": {}, "bot_mutes": {},
        "command_access": {}, "ai_history": {}, "ai_cache": {}, "processed_banners": {},
        "social_profiles": {}, "social_likes": {}, "social_friends": {},
        "achievements": {}, "achievement_dates": {}, "activity": {}, "daily_activity": {},
        "group_timers": {}, "tictactoe": {}, "group_roles": {}
    }


def save_db(db):
    os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)

    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)


ADMIN_PERMISSION_LABELS = {
    "group": "مدیریت گروه (بن و سکوت)",
    "tournament": "مدیریت تورنمنت",
    "players": "مدیریت بازیکنان و ترکیب",
    "economy": "محاسبه و اقتصاد",
    "stats": "مشاهده آمار",
    "learning": "یادگیری و پاسخ‌ها",
    "help": "تغییر راهنما",
    "spam": "ارسال پیام گروهی"
}


def is_owner(user_id, db):
    return user_id == MAIN_OWNER_ID or user_id in db.get("owners", [MAIN_OWNER_ID])


def is_admin(user_id, db):
    return is_owner(user_id, db) or user_id in db.get("admins", [MAIN_OWNER_ID])


def has_permission(user_id, db, permission):
    if is_owner(user_id, db):
        return True
    if not is_admin(user_id, db):
        return False
    return permission in db.get("admin_permissions", {}).get(str(user_id), [])


def admin_only(permission="general"):
    def decorator(func):
        @wraps(func)
        async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
            db = load_db()
            uid = update.effective_user.id if update.effective_user else None
            blocked = bool(uid and (str(uid) in db.get("bot_bans", {}) or str(uid) in db.get("bot_mutes", {})))
            override = bool(db.get("command_access", {}).get(func.__name__, False))
            allowed = bool(uid and not blocked and (override or (is_admin(uid, db) if permission == "general" else has_permission(uid, db, permission))))
            if not allowed:
                if update.message:
                    await topic_reply(update.message, "⛔ دسترسی لازم برای این دستور رو نداری.")
                return
            return await func(update, context)
        return wrapper
    return decorator


def get_team_players(header, db):
    header = header.split("|", 1)[1] if "|" in header else header

    header = re.sub(r"[^A-Z0-9 ]", " ", clean_text(header))
    header_words = set(header.split())

    result = {}

    for player in db.get("players", {}):
        player_clean = clean_text(player)

        player_words = [
            x for x in re.sub(
                r"[^A-Z0-9 ]", " ", player_clean
            ).split()
            if len(x) >= 3
        ]

        for word in player_words:
            if word in header_words:
                code = word[0]

                if code in result and result[code] != player:
                    result[code] = None
                else:
                    result[code] = player

    return result


def extract_player_counts(text, team_players):
    counts = {}

    patterns = [
        r"(?<![A-Z0-9])([A-Z])\s*(\d+)(?![A-Z0-9])",
        r"(?<![A-Z0-9])(\d+)\s*([A-Z])(?![A-Z0-9])"
    ]

    for pattern in patterns:
        for match in re.finditer(pattern, text):
            if pattern == patterns[0]:
                code = match.group(1)
                number = int(match.group(2))
            else:
                number = int(match.group(1))
                code = match.group(2)

            player = team_players.get(code)

            if player:
                counts[player] = counts.get(player, 0) + number

    return counts


def find_move(line):
    normalized = clean_text(line)

    for move in sorted(MOVE_KEYWORDS, key=len, reverse=True):
        if re.search(
            rf"(?<![A-Z]){re.escape(move)}(?![A-Z])",
            normalized
        ):
            return move

    return None


def get_bonus(line):
    match = re.search(
        r"\(\s*([+-]?\d+)\s*\)",
        clean_text(line)
    )

    if match:
        return int(match.group(1))

    return None


pending_hcalc = {}


TITLE_POOL = [
    "سلطان تاس 👑", "شکارچی گل ⚽", "جادوگر زمین ✨", "ستاره بی‌رقیب 🌟",
    "فرمانروای میدان 🏆", "گرگ تنها 🐺", "استاد دریبل 🌀", "مغز متفکر 🧠",
    "قهرمان خاموش 🦁", "ماشین شانس 🍀", "افسانه زنده 🔥", "شاهزاده فوتبال 🤴",
    "هیولای زمین 👹", "استراتژیست 🎯", "تیر خلاص 🎯", "سلطان پاس 🎩",
    "دیوار دفاعی 🧱", "فرمانده ⚔️", "ابرستاره 💫", "پدیده نوظهور 🚀",
    "جادوگر توپ 🪄", "شکارچی فرصت 🦅", "مرد لحظه‌ها ⏳", "قلب تیم ❤️",
    "اسطوره 🐐", "یاغی زمین 😈", "قهرمان comeback 🔁", "موتور بی‌وقفه ⚡",
    "نابغه تاکتیکی ♟️", "سلطان شوت 🚀", "هنرمند فوتبال 🎨", "روح جنگجو 🛡️",
    "کابوس حریف 👻", "فرشته نجات 🪽", "پادشاه نبرد 👑", "مهره طلایی 🥇",
    "ستاره خوش‌شانس 🍀", "شبح سرعت 🏃", "مرد آهنی 🤖", "بازیکن مرموز 🌑",
    "توفان آبی 🌪️", "شعله آتشین 🔥", "صاعقه ⚡", "چشم عقاب 🦅",
    "پادشاه کنترل 🎮", "فرمانده حمله 🚩", "قفل دفاع 🔒", "افسانه آبی 💙",
    "قهرمان روز 🏅", "سلطان استادیوم 🏟️"
]

TRUTH_QUESTIONS = [
    "آخرین باری که از ته دل خندیدی کی بود؟ 😂",
    "بزرگ‌ترین سوتی‌ای که توی جمع دادی چی بوده؟ 😅",
    "تا حالا شده از کسی خوشت بیاد ولی بهش نگی؟ 👀",
    "بیشتر از همه به کدوم عضو گروه اعتماد داری؟ 🤝",
    "اگه می‌تونستی یک روز جای یکی از اعضای گروه باشی، کی رو انتخاب می‌کردی؟",
    "بزرگ‌ترین ترست چیه؟ 🌙",
    "کدوم عادت خودت رو دوست نداری؟",
    "تا حالا پیامی فرستادی و سریع پشیمون شده باشی؟ 📱",
    "آخرین دروغ کوچیکی که گفتی چی بود؟ 😄",
    "اگه قرار باشه با یکی از گروه هم‌تیمی بشی، کی رو انتخاب می‌کنی؟ ⚽",
    "کدوم خاطره‌ات رو هیچ‌وقت فراموش نمی‌کنی؟",
    "اگه همین الان می‌تونستی به یک نفر تشکر کنی، به کی بود؟ ❤️",
    "بیشتر اهل ریسک کردنی یا احتیاط؟",
    "کدوم عضو گروه از همه بامزه‌تره؟ 😂",
    "یه چیزی که بقیه درباره‌ات نمی‌دونن چیه؟"
]


def get_known_members(db, chat_id, exclude_id=None):
    members = db.get("group_users", {}).get(str(chat_id), {})
    result = []
    for uid, info in members.items():
        if exclude_id is not None and str(uid) == str(exclude_id):
            continue
        if info.get("first_name"):
            result.append((str(uid), info))
    return result


def mention_member(uid, info):
    name = info.get("first_name") or info.get("username") or "کاربر"
    return f'<a href="tg://user?id={uid}">{html.escape(name)}</a>'


def social_cooldown_key(chat_id, user_id, feature):
    return f"{chat_id}:{user_id}:{feature}"



async def render_main_menu_image():
    from PIL import Image, ImageDraw
    from io import BytesIO
    img = Image.new("RGB", (1100, 1100), (4, 12, 31))
    d = ImageDraw.Draw(img)
    for y in range(1100):
        c = 8 + int(y * 0.035)
        d.line((0, y, 1100, y), fill=(4, c, min(80, c + 32)))
    d.rounded_rectangle((25, 25, 1075, 1075), radius=42, outline=(25, 130, 255), width=6)
    d.text((550, 170), "BLUE LOCK", font=_font(88, True), fill=(75, 165, 255), anchor="mm")
    d.text((550, 270), "MAIN MENU", font=_font(48, True), fill=(235, 245, 255), anchor="mm")
    items = ["PROFILE", "FRIENDS", "DICE & MOVES",
             "TOURNAMENT", "GROUP MANAGEMENT", "HELP", "OWNER PANEL"]
    y = 365
    for i, item in enumerate(items):
        x1 = 110 if i % 2 == 0 else 565
        y1 = y + (i // 2) * 145
        d.rounded_rectangle((x1, y1, x1 + 425, y1 + 100), radius=22,
                            fill=(7, 27, 65), outline=(30, 115, 230), width=4)
        d.text((x1 + 212, y1 + 50), item, font=_font(28, True),
               fill=(230, 242, 255), anchor="mm")
    d.text((550, 1010), "EGO • STRATEGY • VICTORY", font=_font(27, True),
           fill=(65, 145, 235), anchor="mm")
    out = BytesIO()
    img.save(out, format="PNG")
    out.seek(0)
    out.name = "blue_menu.png"
    return out


async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🏷 بلو لقب", callback_data="blue:title")],
        [InlineKeyboardButton("🔍 بلو کیه؟", callback_data="blue:who"), InlineKeyboardButton("📣 بلو تشویق", callback_data="blue:cheer")],
        [InlineKeyboardButton("💬 بلو حقیقت", callback_data="blue:truth"), InlineKeyboardButton("💞 بلو زوج", callback_data="blue:pair")],
        [InlineKeyboardButton("🎲 تاس و حرکات", callback_data="blue:dice"), InlineKeyboardButton("🏆 تورنمنت", callback_data="blue:tournament")],
        [InlineKeyboardButton("👑 مدیریت", callback_data="blue:manage"), InlineKeyboardButton("📖 راهنما", callback_data="blue:help")]
    ]
    markup = InlineKeyboardMarkup(keyboard)
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="🎮 منوی اصلی بلو\nیکی از بخش‌های زیر رو انتخاب کن:",
        reply_markup=markup,
        message_thread_id=getattr(update.effective_message, "message_thread_id", None)
    )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    action = q.data.split(":", 1)[1]
    if action == "menu":
        await show_main_menu(update, context)
        return
    if action == "profile":
        await send_social_profile(update, context, q.from_user.id)
        return
    if action == "achievements":
        await send_achievement_page(update, context, q.from_user.id, 0, "earned")
        return
    if action == "friends":
        await send_friends_list(update, context, q.from_user.id)
        return
    descriptions = {
        "dice": "🎲 تاس و حرکات\nمثال: بلو شوت +3 یا بلو دریبل",
        "tournament": "🏆 تورنمنت\nبلو ساخت تورنمنت حذفی 10\nبلو ساخت تورنمنت لیگی 16\nثبت نام [اسم]",
        "manage": "👑 مدیریت گروه\nبلو مدیریت",
        "help": "📖 راهنما\nبرای دیدن دستورها: بلو هلپ"
    }
    if action in descriptions:
        await q.edit_message_text(descriptions[action], reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ منوی اصلی", callback_data="blue:menu")]]))
        return
    # اجرای قابلیت‌های تعاملی با همان پیام منو
    chat_id = q.message.chat_id
    db = load_db()
    if action == "title":
        title = db.get("titles", {}).get(str(q.from_user.id), {}).get("title")
        msg = f"🏷 لقب فعلی تو: {title}" if title else "هنوز لقبی نگرفتی! با اولین تاس مثبت لقب اولت رو می‌گیری."
        await q.edit_message_text(msg, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ منوی اصلی", callback_data="blue:menu")]]))
        return
    members = get_known_members(db, chat_id, None if action in ("pair", "enemy") else q.from_user.id)
    if not members:
        await q.edit_message_text("هنوز اعضای کافی از گروه شناسایی نشدن. اعضا باید حداقل یک پیام در گروه بفرستن.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ منوی اصلی", callback_data="blue:menu")]]))
        return
    import time
    if action in ("who", "truth", "cheer", "pair", "enemy"):
        if action in ("pair", "enemy"):
            hours = 8 if action == "pair" else 5
            key = social_cooldown_key(chat_id, q.from_user.id, action)
            last = db.setdefault("social_cooldowns", {}).get(key, 0)
            remaining = hours * 3600 - (time.time() - last)
            if remaining > 0:
                mins = int(remaining // 60) + 1
                await q.edit_message_text(f"⏳ این دستور هنوز آماده نیست. حدود {mins} دقیقه دیگه امتحان کن.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ منوی اصلی", callback_data="blue:menu")]]))
                return
            db["social_cooldowns"][key] = time.time()
            save_db(db)
        chosen = random.choice(members)
        uid, info = chosen
        tag = mention_member(uid, info)
        if action == "who":
            result = f"🔍 بلو کیه؟\nبه نظرتون {tag} کدوم ویژگی رو بیشتر داره؟ 😎"
        elif action == "truth":
            result = f"💬 نوبت حقیقت!\n{tag} جواب بده:\n\n{random.choice(TRUTH_QUESTIONS)}"
        elif action == "cheer":
            result = f"📣 تشویق ویژه برای {tag}!\nتو می‌تونی بدرخشی؛ ادامه بده، گروه پشتته! 🌟👏"
        elif action == "pair":
            second = random.choice([m for m in members if m[0] != uid]) if len(members) > 1 else None
            if second:
                result = f"💞 زوج تصادفی امروز:\n{tag} + {mention_member(second[0], second[1])} ✨"
            else:
                result = "برای انتخاب زوج، حداقل دو عضو دیگه باید شناسایی شده باشن."
        else:
            second = random.choice([m for m in members if m[0] != uid]) if len(members) > 1 else None
            if second:
                result = f"⚔️ دشمن‌های تصادفی:\n{tag} VS {mention_member(second[0], second[1])} 🔥"
            else:
                result = "برای انتخاب دشمن، حداقل دو عضو دیگه باید شناسایی شده باشن."
        current_thread = getattr(q.message, "message_thread_id", None)
        saved_thread = info.get("message_thread_id")
        reply_id = info.get("message_id") if info.get("message_id") and saved_thread == current_thread else q.message.message_id
        await context.bot.send_message(chat_id=chat_id, text=result, parse_mode="HTML", reply_to_message_id=reply_id, message_thread_id=current_thread)
        return


async def ask_gemini(prompt, history):
    """Generate a Gemini reply with a 60-second request timeout and one transient retry."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    contents = []
    for item in history[-8:]:
        role = item.get("role", "user")
        role = "model" if role in ("assistant", "model") else "user"
        content = str(item.get("content", "")).strip()
        if content:
            contents.append({"role": role, "parts": [{"text": content}]})
    contents.append({"role": "user", "parts": [{"text": str(prompt)}]})

    payload = {
        "systemInstruction": {
            "parts": [{"text": "تو دستیار فارسی‌زبان خودمانی و محترم ربات بلو هستی. پاسخ‌ها مناسب نوجوانان باشند؛ محتوای جنسی صریح، خشونت‌آمیز یا خطرناک تولید نکن. پاسخ را مختصر و مفید بده."}]
        },
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 900}
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    timeout_seconds = 60

    def _send():
        last_error = None
        for attempt in range(2):
            request = urllib.request.Request(
                url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key, "User-Agent": "BlueBot/1.0"},
                method="POST"
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                    data = json.loads(response.read().decode("utf-8"))
                candidates = data.get("candidates") or []
                if not candidates:
                    raise RuntimeError("Gemini returned no candidate")
                parts = candidates[0].get("content", {}).get("parts", [])
                answer = "".join(str(part.get("text", "")) for part in parts if part.get("text"))
                if not answer.strip():
                    raise RuntimeError("Gemini returned an empty response")
                return answer.strip()
            except urllib.error.HTTPError as exc:
                try:
                    detail = json.loads(exc.read().decode("utf-8"))
                    message = detail.get("error", {}).get("message", "")
                except Exception:
                    message = ""
                # Retry only temporary server/rate-limit responses, not configuration errors.
                if attempt == 0 and exc.code in (429, 500, 502, 503, 504):
                    last_error = RuntimeError(f"Gemini API HTTP {exc.code}: {message[:300]}")
                    time.sleep(2)
                    continue
                raise RuntimeError(f"Gemini API HTTP {exc.code}: {message[:300]}") from None
            except (TimeoutError, socket.timeout) as exc:
                last_error = RuntimeError(f"Gemini read timed out after {timeout_seconds} seconds")
                if attempt == 0:
                    time.sleep(2)
                    continue
                raise last_error from exc
            except urllib.error.URLError as exc:
                reason = getattr(exc, "reason", None)
                if isinstance(reason, (TimeoutError, socket.timeout)):
                    last_error = RuntimeError(f"Gemini connection/read timed out after {timeout_seconds} seconds")
                    if attempt == 0:
                        time.sleep(2)
                        continue
                    raise last_error from exc
                raise RuntimeError(f"Gemini connection error: {str(reason)[:250]}") from None
        raise last_error or RuntimeError("Gemini request failed")

    return await asyncio.to_thread(_send)


async def _group_timer_worker(application, chat_id, timer_key, deadline, thread_id=None):
    """Wait for one user's timer in one group only."""
    delay = max(0, deadline - time.time())
    await asyncio.sleep(delay)
    db = load_db()
    current = db.setdefault("group_timers", {}).get(timer_key)
    if not current or int(current.get("deadline", 0)) != int(deadline):
        return
    db["group_timers"].pop(timer_key, None)
    save_db(db)
    try:
        await application.bot.send_message(
            chat_id=chat_id,
            text="⚠️: بلو پلیر عزیز تایم شما به پایان رسید",
            message_thread_id=thread_id
        )
    except Exception as exc:
        print(f"[GROUP_TIMER_ERROR] {chat_id}: {exc!r}", file=sys.stderr)


def _ttt_board_text(game):
    """Build the current board safely for both human and bot matches."""
    symbols = {"X": "❌", "O": "⭕", "": "▫️"}
    board = game.get("board", [""] * 9)
    rows = []
    for r in range(3):
        rows.append("  ".join(symbols.get(board[r * 3 + c], "▫️") for c in range(3)))
    if game.get("winner"):
        status = "🏆 برنده: " + str(game.get("winner_name") or "بازیکن")
    elif game.get("draw"):
        status = "🤝 بازی مساوی شد."
    else:
        turn_id = str(game.get("turn"))
        status = "نوبت: " + str(game.get("names", {}).get(turn_id, "بازیکن"))
    return "⭕ بازی دوز بلو لاک\n\n" + "\n".join(rows) + "\n\n" + status


def _ttt_keyboard(game_id, game):
    rows = []
    for r in range(3):
        row = []
        for c in range(3):
            idx = r*3+c
            val = game["board"][idx]
            label = "❌" if val == "X" else ("⭕" if val == "O" else "▫️")
            row.append(InlineKeyboardButton(label, callback_data=f"ttt:{game_id}:{idx}"))
        rows.append(row)
    if game.get("winner") or game.get("draw"):
        rows.append([InlineKeyboardButton("بازی جدید", callback_data="ttt:new:" + game_id)])
    return InlineKeyboardMarkup(rows)


def _ttt_result(board):
    lines = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
    for a,b,c in lines:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    return "draw" if all(board) else None


async def ttt_callback(update, context):
    q = update.callback_query
    try:
        parts = q.data.split(":")
        if len(parts) < 3:
            await q.answer("درخواست بازی نامعتبره.", show_alert=True)
            return
        if parts[1] == "new":
            game_id = ":".join(parts[2:])
        else:
            game_id = ":".join(parts[1:-1])
        db = load_db()
        game = db.setdefault("tictactoe", {}).get(game_id)
        if not game:
            await q.answer("این بازی دیگه فعال نیست.", show_alert=True)
            return
        player_id = q.from_user.id
        if parts[1] == "new":
            if player_id not in (int(game["p1"]), int(game["p2"])):
                await q.answer("فقط بازیکن‌های همین بازی می‌تونن بازی جدید شروع کنن.", show_alert=True)
                return
            game.update(board=[""] * 9, turn=int(game["p1"]), winner=None, winner_name=None, draw=False)
            save_db(db)
            await q.answer("بازی جدید شروع شد.")
            await q.message.edit_text(_ttt_board_text(game), reply_markup=_ttt_keyboard(game_id, game))
            return
        try:
            idx = int(parts[-1])
        except (ValueError, IndexError):
            await q.answer("خانه انتخاب‌شده معتبر نیست.", show_alert=True)
            return
        if not 0 <= idx < 9:
            await q.answer("خانه انتخاب‌شده معتبر نیست.", show_alert=True)
            return
        if game.get("winner") or game.get("draw"):
            await q.answer("این بازی تموم شده؛ بازی جدید رو بزن.", show_alert=True)
            return
        if player_id != int(game["turn"]):
            await q.answer("الان نوبت تو نیست!", show_alert=True)
            return
        if game["board"][idx]:
            await q.answer("این خونه قبلاً انتخاب شده.", show_alert=True)
            return
        mark = "X" if player_id == int(game["p1"]) else "O"
        game["board"][idx] = mark
        result = _ttt_result(game["board"])
        if result == mark:
            game["winner"] = mark
            game["winner_name"] = game.get("names", {}).get(str(player_id), "بازیکن")
        elif result == "draw":
            game["draw"] = True
        else:
            game["turn"] = int(game["p2"] if player_id == int(game["p1"]) else game["p1"])
            # In bot mode, the bot makes its move before the board is refreshed.
            if game.get("mode") == "bot" and int(game["turn"]) == int(context.bot.id):
                empty = [i for i, value in enumerate(game["board"]) if not value]
                if empty:
                    choice = None
                    for mark_try in ("O", "X"):
                        for i in empty:
                            temp = game["board"][:]
                            temp[i] = mark_try
                            if _ttt_result(temp) == mark_try:
                                choice = i
                                break
                        if choice is not None:
                            break
                    if choice is None:
                        choice = random.choice(empty)
                    game["board"][choice] = "O"
                    bot_result = _ttt_result(game["board"])
                    if bot_result == "O":
                        game["winner"] = "O"
                        game["winner_name"] = "بلو"
                    elif bot_result == "draw":
                        game["draw"] = True
                    else:
                        game["turn"] = int(game["p1"])
        save_db(db)
        await q.answer()
        await q.message.edit_text(_ttt_board_text(game), reply_markup=_ttt_keyboard(game_id, game))
    except Exception as exc:
        print(f"[TTT_CALLBACK_ERROR] {exc!r}", file=sys.stderr)
        try:
            await q.answer("یه خطا در بازی پیش اومد؛ دوباره امتحان کن.", show_alert=True)
        except Exception:
            pass


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    if context.chat_data.get(
        "last_processed_banner_id"
    ) == update.message.message_id:
        return

    text = update.message.text.strip()
    chat_id = update.effective_chat.id
    if text in ("بلو منو", "بلو منو اصلی", "بلو"):
        if text != "بلو":
            await show_main_menu(update, context)
            return
    db = load_db()
    chat_str = str(chat_id)
    uid = update.effective_user.id if update.effective_user else None
    if uid and (str(uid) in db.get("bot_bans", {}) or str(uid) in db.get("bot_mutes", {})):
        return
    if uid:
        track_social_activity(db, uid, update.effective_user, chat_id)
        await refresh_user_achievements(db, uid)
        save_db(db)

    # شیر یا خط؛ در همان گروه و تاپیک پاسخ داده می‌شود.
    if text in ("سکه", "بلو سکه", "شیر یا خط", "بلو شیر یا خط"):
        result = random.choice(("شیر", "خط"))
        emoji = "🦁" if result == "شیر" else "🪙"
        await topic_reply(update.message, f"{emoji} نتیجه سکه: {result}")
        return

    # تایمر شخصی و مستقل برای همین گروه/تاپیک (حداکثر ۶۰ دقیقه)
    if text.startswith("بلو تایم"):
        if not uid:
            return
        timer_key = f"{chat_id}:{uid}"
        timers = db.setdefault("group_timers", {})
        if text in ("بلو تایم باقی مونده", "بلو تایم باقی‌مانده", "بلو تایم مانده"):
            item = timers.get(timer_key)
            if not item:
                await topic_reply(update.message, "⏱️ برای تو در این گروه تایم فعالی ثبت نشده.")
            else:
                remaining = max(0, int(item["deadline"] - time.time()))
                await topic_reply(update.message, f"⏳ زمان باقی‌مانده: {remaining//60} دقیقه و {remaining%60} ثانیه")
            return
        match_timer = re.fullmatch(r"بلو تایم\s+(\d+)\s*(دقیقه|دقیقه‌ای|min|m)?", text)
        if not match_timer:
            await topic_reply(update.message, "فرمت: بلو تایم 10 دقیقه\nبرای دیدن زمان: بلو تایم باقی مونده")
            return
        minutes = int(match_timer.group(1))
        if not 1 <= minutes <= 60:
            await topic_reply(update.message, "⛔ تایمر باید بین ۱ تا ۶۰ دقیقه باشه.")
            return
        deadline = time.time() + minutes * 60
        thread_id = getattr(update.message, "message_thread_id", None)
        timers[timer_key] = {"deadline": deadline, "thread_id": thread_id, "user_id": uid}
        save_db(db)
        context.application.create_task(_group_timer_worker(context.application, chat_id, timer_key, deadline, thread_id))
        await topic_reply(update.message, f"⏱️ تایمر {minutes} دقیقه‌ای برای خودت در همین گروه تنظیم شد.")
        return

    # شروع دوز با ربات
    if text == "بلو دوز بازی":
        game_id = f"{chat_id}_{update.message.message_id}"
        game = {
            "p1": uid, "p2": context.bot.id, "turn": uid, "mode": "bot",
            "board": [""]*9, "winner": None, "winner_name": None, "draw": False,
            "names": {str(uid): update.effective_user.first_name or "بازیکن", str(context.bot.id): "بلو"}
        }
        db.setdefault("tictactoe", {})[game_id] = game
        save_db(db)
        await topic_reply(update.message, _ttt_board_text(game), reply_markup=_ttt_keyboard(game_id, game))
        return

    # شروع دوز دونفره با ریپلای روی بازیکن حریف
    if text == "بلو دوز پلیر":
        replied = update.message.reply_to_message
        opponent = replied.from_user if replied and replied.from_user else None
        if not opponent or opponent.is_bot or opponent.id == uid:
            await topic_reply(update.message, "برای شروع، روی پیام یک بازیکن واقعی ریپلای کن.")
            return
        game_id = f"{chat_id}_{update.message.message_id}"
        game = {
            "p1": uid, "p2": opponent.id, "turn": uid, "mode": "player",
            "board": [""]*9, "winner": None, "winner_name": None, "draw": False,
            "names": {str(uid): update.effective_user.first_name or "بازیکن", str(opponent.id): opponent.first_name or "بازیکن"}
        }
        db.setdefault("tictactoe", {})[game_id] = game
        save_db(db)
        await topic_reply(update.message, f"🎮 بازی دوز بین {game['names'][str(uid)]} ❌ و {game['names'][str(opponent.id)]} ⭕ شروع شد.\\n{_ttt_board_text(game)}", reply_markup=_ttt_keyboard(game_id, game))
        return

    # دستور پنالت: انیمیشن رسمی توپ فوتبال تلگرام
    if text in ("پنالت", "بلو پنالت"):
        await context.bot.send_dice(chat_id=chat_id, emoji="⚽", message_thread_id=getattr(update.message, "message_thread_id", None))
        return

    if text == "بلو ریستارت":
        if uid and is_owner(uid, db):
            await topic_reply(update.message, "♻️ ربات در حال راه‌اندازی مجدده...")
            await asyncio.sleep(1)
            os.execv(sys.executable, [sys.executable] + sys.argv)
        else:
            await topic_reply(update.message, "⛔ فقط مالک ربات اجازه ریستارت داره.")
        return

    # دستورهای مالک برای محدودکردن دسترسی خودِ ربات (نه بن گروه)
    if text.startswith("بلو بات ") and uid and is_owner(uid, db):
        parts = text.split()
        action = parts[2] if len(parts) > 2 else ""
        target = update.message.reply_to_message.from_user if update.message.reply_to_message and update.message.reply_to_message.from_user else None
        if not target:
            await topic_reply(update.message, "برای این دستور روی پیام کاربر ریپلای کن.")
            return
        if target.id == MAIN_OWNER_ID or target.id == context.bot.id:
            await topic_reply(update.message, "نمی‌تونی مالک اصلی یا خود ربات رو محدود کنی.")
            return
        key = str(target.id)
        if action == "بن":
            db.setdefault("bot_bans", {})[key] = {"by": uid, "at": int(time.time())}
            db.setdefault("bot_mutes", {}).pop(key, None)
            reply = "🚫 این کاربر از استفاده از ربات محروم شد."
        elif action == "سکوت":
            db.setdefault("bot_mutes", {})[key] = {"by": uid, "at": int(time.time())}
            reply = "🔇 این کاربر فعلاً اجازه استفاده از ربات رو نداره."
        elif action == "انبن":
            existed = db.setdefault("bot_bans", {}).pop(key, None)
            reply = "✅ محرومیت رباتی برداشته شد." if existed else "این کاربر بن رباتی نبود."
        elif action == "رفع" and len(parts) > 3 and parts[3] == "سکوت":
            existed = db.setdefault("bot_mutes", {}).pop(key, None)
            reply = "✅ سکوت رباتی برداشته شد." if existed else "این کاربر سکوت رباتی نداشت."
        else:
            await topic_reply(update.message, "فرمت: بلو بات بن / سکوت / انبن / رفع سکوت (با ریپلای)")
            return
        save_db(db)
        await topic_reply(update.message, reply)
        return

    # اسپم گروهی کنترل‌شده؛ فقط مالک یا ادمین دارای دسترسی spam
    spam_match = re.fullmatch(r"بلو\s+اسپم\s+(\d+)\s+(.+)", text, re.S)
    if spam_match:
        if not uid or not has_permission(uid, db, "spam"):
            await topic_reply(update.message, "⛔ دسترسی ارسال پیام گروهی رو نداری.")
            return
        count = int(spam_match.group(1))
        payload = spam_match.group(2).strip()
        if not 1 <= count <= 20 or not payload:
            await topic_reply(update.message, "تعداد باید بین ۱ تا ۲۰ باشه.")
            return
        for _ in range(count):
            await topic_reply(update.message, payload)
            await asyncio.sleep(0.25)
        return

    # گفت‌وگوی هوش مصنوعی؛ حافظه جدا برای هر کاربر در هر چت
    if text.startswith("بلو هوش "):
        prompt = text[len("بلو هوش "):].strip()
        if not prompt:
            await topic_reply(update.message, "مثال: بلو هوش درباره بلو لاک توضیح بده")
            return
        history_key = f"{chat_id}:{uid}"
        history = db.setdefault("ai_history", {}).get(history_key, [])
        history = history[-8:]
        try:
            answer = await ask_gemini(prompt, history)
            history.extend([{"role": "user", "content": prompt}, {"role": "assistant", "content": answer}])
            db["ai_history"][history_key] = history[-16:]
            cache_key = re.sub(r"\s+", " ", prompt.casefold()).strip()[:500]
            db.setdefault("ai_cache", {})[cache_key] = {"answer": answer[:4000], "saved_at": int(time.time())}
            save_db(db)
            await topic_reply(update.message, answer[:4000])
        except Exception as exc:
            # Keep diagnostics useful without ever logging API credentials.
            print(f"[GEMINI_ERROR] {type(exc).__name__}: {str(exc)[:400]}", file=sys.stderr)
            cache_key = re.sub(r"\s+", " ", prompt.casefold()).strip()[:500]
            cached = db.get("ai_cache", {}).get(cache_key, {}).get("answer")
            if cached:
                await topic_reply(update.message, "⚠️ Gemini موقتاً در دسترس نیست؛ پاسخ ذخیره‌شده برای همین پرسش:\n\n" + str(cached)[:3800])
            else:
                err_text = str(exc)
                if "GEMINI_API_KEY is not configured" in err_text:
                    hint = "متغیر GEMINI_API_KEY در Railway تنظیم نشده یا خالی است."
                elif "HTTP 400" in err_text:
                    hint = "درخواست یا نام مدل نامعتبر است؛ مقدار GEMINI_MODEL را بررسی کن."
                elif "HTTP 401" in err_text or "HTTP 403" in err_text:
                    hint = "کلید API نامعتبر است یا دسترسی پروژه به Gemini فعال نیست."
                elif "HTTP 404" in err_text:
                    hint = "مدل انتخاب‌شده پیدا نشد؛ GEMINI_MODEL را روی gemini-3.8-flash بگذار."
                elif "HTTP 429" in err_text:
                    hint = "محدودیت درخواست یا سهمیه API پر شده؛ بعداً دوباره امتحان کن."
                elif "timed out" in err_text.lower() or "timeout" in err_text.lower():
                    hint = "اتصال به سرویس زمان‌بر شد؛ شبکه یا وضعیت سرویس را بررسی کن."
                else:
                    hint = "اتصال، مجوز API، سهمیه و مقدار GEMINI_MODEL را بررسی کن."
                safe_detail = err_text[:180].replace("\n", " ")
                await topic_reply(update.message, f"⚠️ Gemini پاسخ نداد.\n{hint}\nجزئیات خطا: {safe_detail}")
        return

    # مالک می‌تواند دسترسی یک دستور مدیریتی را برای همه باز یا بسته کند.
    access_match = re.fullmatch(r"بلو\\s+دسترسی\\s+دستور\\s+([/\\w]+)\\s+(روشن|خاموش)", text)
    if access_match:
        if not uid or not is_owner(uid, db):
            await topic_reply(update.message, "⛔ فقط مالک ربات می‌تونه دسترسی دستورها رو تغییر بده.")
            return
        command_name = access_match.group(1).lstrip("/")
        command_map = {"hcalc":"cmd_hcalc", "stats":"cmd_stats", "setroster":"cmd_setroster", "delplayer":"cmd_delplayer", "newtournament":"t_new", "result":"t_result", "table":"t_table", "status":"t_status", "delete":"t_delete", "sethelp":"cmd_sethelp", "tournament":"tournament_text_handler"}
        if command_name not in command_map:
            await topic_reply(update.message, "این دستور در فهرست دستورات قابل واگذاری نیست.")
            return
        db.setdefault("command_access", {})[command_map[command_name]] = access_match.group(2) == "روشن"
        save_db(db)
        await topic_reply(update.message, f"✅ دسترسی عمومی دستور /{command_name} {access_match.group(2)} شد.")
        return

    if re.search(r"TEAM\s*\d+\s*\|", clean_text(text)):
        return

    if chat_str in db.get("tournaments", {}):
        tournament = db["tournaments"][chat_str]

        if tournament.get("stage") == "collecting_teams":
            if (
                text not in DICE_WORDS
                and text != DART_WORD
                and not text.startswith("/")
                and not text.isdigit()
            ):
                tournament["teams"].append(text)
                save_db(db)

                await topic_reply(update.message, 
                    f"➕ {text} اضافه شد. "
                    f"(تعداد: {len(tournament['teams'])})"
                )
                return

    # نگهداری نام کاربری اعضای گروه برای دستورات مدیریتی با @username
    if update.effective_user and update.effective_chat.type in ("group", "supergroup"):
        db.setdefault("group_users", {}).setdefault(chat_str, {})[str(update.effective_user.id)] = {
            "username": update.effective_user.username,
            "first_name": update.effective_user.first_name or "کاربر",
            "message_id": update.message.message_id,
            "message_thread_id": getattr(update.message, "message_thread_id", None)
        }
        save_db(db)

    # پاسخ به عبارت‌های آموزش‌داده‌شده
    learned = db.get("learnings", {})
    if text in learned:
        await topic_reply(update.message, learned[text])
        return

    # دستورهای شخصی‌سازی و صدا زدن ربات
    if text == "بلو":
        replies = [
            "جانم {name} 😂", "بله قربان {name}!", "امر بفرما {name}",
            "چیه باز {name}؟ 😂", "گوشم با توئه {name}",
            "بگو ببینم {name} چی می‌خوای؟", "در خدمتم {name}",
            "هااا {name}؟", "جان دلم، بگو {name}", "حاضرَم {name}، چی شده؟"
        ]
        uid = str(update.effective_user.id)
        name = db.get("nicknames", {}).get(uid) or update.effective_user.first_name or "رفیق"
        await topic_reply(update.message, random.choice(replies).format(name=name))
        return

    if text == "بلو هلپ":
        await cmd_help(update, context)
        return

    if text == "بلو منو":
        await show_main_menu(update, context)
        return

    if text == "بلو لقب":
        title_data = db.get("titles", {}).get(str(update.effective_user.id), {})
        title = title_data.get("title")
        count = db.get("dice_success", {}).get(str(update.effective_user.id), 0)
        if title:
            await topic_reply(update.message, f"🏷 لقب فعلی تو: {title}\nتاس موفق تا لقب بعدی: {30 - (count % 30)}")
        else:
            await topic_reply(update.message, "هنوز لقبی نداری؛ با اولین تاس مثبت لقب اولت رو می‌گیری! 🎲")
        return

    # پرسش دلخواه «بلو کی ...»؛ متن سؤال را کاربر می‌نویسد و ربات یک عضو را تصادفی تگ می‌کند.
    who_match = re.match(r"^بلو\s+کی(?:ه)?\s+(.+?)\s*[؟?]*$", text)
    if who_match:
        question = who_match.group(1).strip().rstrip("؟?").strip()
        if not question:
            await topic_reply(update.message, "مثال: بلو کی از همه بامزه‌تره؟ 😎")
            return
        # از نسبت‌دادن برچسب‌های سلامت روان به اعضا جلوگیری می‌کنیم.
        if any(term in question for term in ("روانی", "بیمار روانی", "دیوانه روانی")):
            await topic_reply(update.message, "برای شوخی از ویژگی‌های غیرتوهین‌آمیز استفاده کن؛ مثلاً: بلو کی از همه شیطون‌تره؟ 🙂")
            return
        members = get_known_members(db, chat_id, update.effective_user.id if update.effective_user else None)
        if not members:
            await topic_reply(update.message, "هنوز عضو دیگه‌ای شناسایی نشده؛ اعضا باید حداقل یک پیام در گروه بفرستن.")
            return
        chosen = random.choice(members)
        tag = mention_member(chosen[0], chosen[1])
        result_text = f"🔍 {tag}\nبه نظرتون این توصیف بهش می‌خوره؟\n❓ {html.escape(question)}؟ 😎"
        current_thread = getattr(update.message, "message_thread_id", None)
        saved_thread = chosen[1].get("message_thread_id")
        reply_id = chosen[1].get("message_id") if chosen[1].get("message_id") and saved_thread == current_thread else update.message.message_id
        await context.bot.send_message(chat_id=chat_id, text=result_text, parse_mode="HTML", reply_to_message_id=reply_id, message_thread_id=current_thread)
        return

    social_actions = {"بلو تشویق": "cheer", "بلو حقیقت": "truth", "بلو زوج": "pair", "بلو دشمن": "enemy"}
    if text in social_actions:
        action = social_actions[text]
        members = get_known_members(db, chat_id, None if action in ("pair", "enemy") else (update.effective_user.id if update.effective_user else None))
        if not members:
            await topic_reply(update.message, "هنوز اعضای کافی شناسایی نشدن؛ اعضا باید حداقل یک پیام در گروه بفرستن.")
            return
        if action in ("pair", "enemy"):
            hours = 8 if action == "pair" else 5
            key = social_cooldown_key(chat_id, update.effective_user.id, action)
            last = db.setdefault("social_cooldowns", {}).get(key, 0)
            remaining = hours * 3600 - (time.time() - last)
            if remaining > 0:
                await topic_reply(update.message, f"⏳ حدود {int(remaining // 60) + 1} دقیقه دیگه می‌تونی دوباره استفاده کنی.")
                return
            db["social_cooldowns"][key] = time.time()
            save_db(db)
        chosen = random.choice(members)
        tag = mention_member(chosen[0], chosen[1])
        if action == "who":
            result_text = f"🔍 بلو کیه؟\nبه نظرتون {tag} کدوم ویژگی رو بیشتر داره؟ 😎"
        elif action == "truth":
            result_text = f"💬 نوبت حقیقت!\n{tag} جواب بده:\n\n{random.choice(TRUTH_QUESTIONS)}"
        elif action == "cheer":
            result_text = f"📣 تشویق ویژه برای {tag}!\nتو می‌تونی بدرخشی؛ ادامه بده، گروه پشتته! 🌟👏"
        elif action == "pair":
            second = random.choice([m for m in members if m[0] != chosen[0]]) if len(members) > 1 else None
            result_text = f"💞 زوج تصادفی:\n{tag} + {mention_member(second[0], second[1])} ✨" if second else "برای زوج حداقل دو نفر لازمه."
        else:
            second = random.choice([m for m in members if m[0] != chosen[0]]) if len(members) > 1 else None
            result_text = f"⚔️ دشمن‌های تصادفی:\n{tag} VS {mention_member(second[0], second[1])} 🔥" if second else "برای انتخاب دشمن حداقل دو نفر لازمه."
        current_thread = getattr(update.message, "message_thread_id", None)
        saved_thread = chosen[1].get("message_thread_id")
        reply_id = chosen[1].get("message_id") if chosen[1].get("message_id") and saved_thread == current_thread else update.message.message_id
        await context.bot.send_message(chat_id=chat_id, text=result_text, parse_mode="HTML", reply_to_message_id=reply_id, message_thread_id=current_thread)
        return

    if text == "بلو مدیریت":
        await topic_reply(update.message, 
            "👑 مدیریت گروه\n\n"
            "بلو ادمین  (با ریپلای یا @username)\n"
            "بلو بن  (با ریپلای یا @username)\n"
            "بلو آنبن  (با ریپلای یا @username)\n"
            "بلو سکوت  (با ریپلای یا @username)\n"
            "بلو سکوت 10m / 2h / 1d\n"
            "بلو رفع سکوت  (با ریپلای یا @username)"
        )
        return

    if text.startswith("بلو اسم "):
        nickname = text[len("بلو اسم "):].strip()
        if nickname:
            db.setdefault("nicknames", {})[str(update.effective_user.id)] = nickname[:40]
            save_db(db)
            await topic_reply(update.message, f"باشه {nickname}، از این به بعد همین صدات می‌کنم 😂")
        return

    if text == "بلو حذف اسم":
        db.setdefault("nicknames", {}).pop(str(update.effective_user.id), None)
        save_db(db)
        await topic_reply(update.message, "باشه، از این به بعد با اسم تلگرامت صدات می‌کنم.")
        return

    if text.startswith("بلو یادبگیر "):
        if not update.effective_user or not has_permission(update.effective_user.id, db, "learning"):
            await topic_reply(update.message, "این دستور فقط برای ادمین دارای دسترسی یادگیریه.")
            return
        payload = text[len("بلو یادبگیر "):]
        if "|" not in payload:
            await topic_reply(update.message, "فرمت: بلو یادبگیر عبارت | جواب")
            return
        trigger, answer = [x.strip() for x in payload.split("|", 1)]
        if not trigger or not answer:
            await topic_reply(update.message, "عبارت و جواب خالی نباشن.")
            return
        db.setdefault("learnings", {})[trigger] = answer
        save_db(db)
        await topic_reply(update.message, "حله، یاد گرفتم 😂")
        return

    if text.startswith("بلو حذف یادگیری "):
        if not update.effective_user or not has_permission(update.effective_user.id, db, "learning"):
            await topic_reply(update.message, "این دستور فقط برای ادمین دارای دسترسی یادگیریه.")
            return
        trigger = text[len("بلو حذف یادگیری "):].strip()
        existed = db.setdefault("learnings", {}).pop(trigger, None)
        save_db(db)
        await topic_reply(update.message, "پاکش کردم." if existed else "این عبارت رو یادم نیست.")
        return

    # پروفایل اجتماعی و تالار افتخارات
    if text == "بلو پروفایل":
        target_user = update.effective_user
        replied = update.message.reply_to_message
        if replied and replied.from_user:
            target_user = replied.from_user
        if replied and target_user and uid == target_user.id:
            photo_file_id = None
            if replied.photo:
                photo_file_id = replied.photo[-1].file_id
            elif replied.document and (replied.document.mime_type or "").startswith("image/"):
                photo_file_id = replied.document.file_id
            if photo_file_id:
                profile = db.setdefault("social_profiles", {}).setdefault(str(uid), {})
                profile["photo_file_id"] = photo_file_id
                profile["first_name"] = update.effective_user.first_name or "بازیکن"
                profile["username"] = update.effective_user.username
                profile["updated_at"] = int(time.time())
                save_db(db)
                await topic_reply(update.message, "🖼 عکس پروفایلت ذخیره شد. حالا دوباره «بلو پروفایل» رو بفرست تا کارتت ساخته بشه.")
                return
        try:
            await send_social_profile(update, context, target_user.id if target_user else uid)
        except Exception as exc:
            print(f"[SOCIAL_PROFILE_ERROR] user={uid}: {exc!r}", file=sys.stderr)
            await topic_reply(update.message, "⚠️ ساخت پروفایل با خطا روبه‌رو شد. لطفاً چند لحظه بعد دوباره امتحان کن؛ جزئیات خطا در Railway Logs ثبت شد.")
        return
    if text == "بلو حذف عکس":
        db.setdefault("social_profiles", {}).setdefault(str(uid), {}).pop("photo_file_id", None)
        save_db(db)
        await topic_reply(update.message, "✅ عکس پروفایلت حذف شد.")
        return
    if text.startswith("بلو بیو "):
        bio_text = text[len("بلو بیو "):].strip()
        if not bio_text:
            await topic_reply(update.message, "مثال: بلو بیو مهاجم تیم آبی")
            return
        db.setdefault("social_profiles", {}).setdefault(str(uid), {})["bio"] = bio_text[:180]
        save_db(db)
        await refresh_user_achievements(db, uid)
        save_db(db)
        await topic_reply(update.message, "✅ بیوگرافی ذخیره شد.")
        return
    if text == "بلو افتخارات":
        target_id = update.effective_user.id
        if update.message.reply_to_message and update.message.reply_to_message.from_user:
            target_id = update.message.reply_to_message.from_user.id
        await send_achievement_page(update, context, target_id, 0, "earned")
        return
    if text == "بلو نشان منتخب":
        await send_badge_picker(update, context, uid)
        return
    if text == "بلو دوستان":
        await send_friends_list(update, context, uid)
        return
    if text in ("بلو افزودن دوست", "بلو حذف دوست"):
        target = update.message.reply_to_message.from_user if update.message.reply_to_message and update.message.reply_to_message.from_user else None
        if not target:
            await topic_reply(update.message, "برای این دستور باید روی پیام شخص موردنظر ریپلای کنی.")
            return
        if target.id == uid:
            await topic_reply(update.message, "نمی‌تونی خودت رو دوست خودت کنی.")
            return
        await change_friendship(update, db, uid, target.id, text == "بلو افزودن دوست")
        return

    # تشخیص دستور تاس: بلو شوت +3 یا خودِ کلمه حرکت
    parts = text.split()
    if not parts:
        return
    if parts[0] == "بلو":
        parts = parts[1:]
    if not parts:
        return
    word = parts[0]
    mod = None
    if len(parts) > 1:
        if len(parts) != 2 or not re.fullmatch(r"[+-]?\d+", parts[1]):
            return
        mod = int(parts[1])
    if word in DICE_WORDS:
        msg1 = await context.bot.send_dice(chat_id=chat_id, emoji="🎲", message_thread_id=getattr(update.message, "message_thread_id", None))
        d1 = msg1.dice.value
        msg2 = await context.bot.send_dice(chat_id=chat_id, emoji="🎲", message_thread_id=getattr(update.message, "message_thread_id", None))
        d2 = msg2.dice.value
        base = d2 - d1
        result = base + (mod if mod is not None else 0)
        reply = f"تاس اول: {d1}\nتاس دوم: {d2}\n"
        if mod is not None:
            reply += f"مود: {mod:+d}\n"
        reply += f"نتیجه: {result:+d}\n"
        positive = ["داااش ترکوندی 😂", "عجب خفنی مادر!", "به‌به، چه کردی لعنتی!", "دمت گرم، ناموساً!", "چه تاسی زدی پدرسگ 😂", "امروز شانس باهاته!", "ایول، حال کردیما!", "حریفو به خاک سیاه نشوندی!", "عجب شانسی داری تو!", "بترکون همین‌جوری!"]
        negative = ["خاک تو سرت با این شانست 😂", "داااش چه گندی زدی!", "تاس هم از دستت خسته شد!", "بدبخت امروز روز تو نیست 😂", "این یکی رو خراب کردی!", "شانس نداری که نداری!", "آبرومونو بردی 😂", "این دیگه چه کوفتی بود؟", "برو یه دور دیگه امتحان کن!", "رسماً گند زدی بهش 😂"]
        reply += random.choice(positive if result > 0 else negative)
        await topic_reply(update.message, reply)
        if result > 0 and update.effective_user:
            uid = str(update.effective_user.id)
            counts = db.setdefault("dice_success", {})
            counts[uid] = counts.get(uid, 0) + 1
            await refresh_user_achievements(db, int(uid))
            update_auto_title(db, int(uid))
            title_data = db.setdefault("titles", {}).get(uid)
            if title_data is None or counts[uid] - title_data.get("success_count", 0) >= 30:
                old_title = title_data.get("title") if title_data else None
                choices = [t for t in TITLE_POOL if t != old_title]
                new_title = random.choice(choices)
                db["titles"][uid] = {"title": new_title, "success_count": counts[uid]}
                save_db(db)
                name_tag = mention_member(uid, {"first_name": update.effective_user.first_name or "بازیکن"})
                announce = f"🏷 تبریک به {name_tag}!\nلقب جدیدت شد: {new_title} 🎉"
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=announce,
                    parse_mode="HTML",
                    message_thread_id=getattr(update.message, "message_thread_id", None)
                )
            else:
                save_db(db)
        return
    if word == DART_WORD:
        if len(parts) > 1:
            return
        msg = await context.bot.send_dice(chat_id=chat_id, emoji="🎯", message_thread_id=getattr(update.message, "message_thread_id", None))
        await topic_reply(update.message, f"دارت: {msg.dice.value}")
        return


@admin_only("players")
async def cmd_setroster(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()

    if "players" not in db:
        db["players"] = {}

    text = update.message.text.split(maxsplit=1)

    if len(text) < 2:
        await topic_reply(update.message, 
            "لیست رو بعد از دستور بفرست."
        )
        return

    lines = text[1].split("\n")
    added = 0

    for line in lines:
        clean_name = line.replace("·", "").strip()

        if not clean_name or clean_name.startswith("/"):
            continue

        if clean_name not in db["players"]:
            db["players"][clean_name] = {
                "stats": {},
                "money": 0
            }
            added += 1

    save_db(db)

    await topic_reply(update.message, 
        f"✅ تعداد {added} بازیکن جدید ثبت شد. "
        "حالا می‌تونی بنر بفرستی."
    )


@admin_only("players")
async def cmd_delplayer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await topic_reply(update.message, 
            "فرمت: /delplayer [اسم بازیکن]\n"
            "مثال: /delplayer Seishiro Nagi"
        )
        return

    name = " ".join(context.args)
    db = load_db()

    if name in db.get("players", {}):
        del db["players"][name]
        save_db(db)

        await topic_reply(update.message, 
            f"🗑 بازیکن {name} با موفقیت حذف شد."
        )
    else:
        await topic_reply(update.message, 
            f"⛔ بازیکنی با اسم {name} پیدا نشد."
        )


@admin_only("economy")
async def cmd_hcalc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await topic_reply(update.message, 
            "فرمت: /hcalc [نوع بازی]\n"
            "مثال: /hcalc 2v2"
        )
        return

    match_type = context.args[0].lower()

    if match_type not in PRICES:
        await topic_reply(update.message, 
            "نوع بازی نامعتبره. (1v1 تا 5v5)"
        )
        return

    pending_hcalc[update.effective_chat.id] = match_type

    await topic_reply(update.message, 
        "آماده‌ام. حالا کل متن بنر رو برام کپی کن "
        "و بفرست تا پول همه رو یکجا حساب کنم."
    )


async def process_full_banner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    chat_id = update.effective_chat.id
    if chat_id not in pending_hcalc:
        return

    raw_text = update.message.text
    normalized_text = clean_text(raw_text)
    if not re.search(r"TEAM\\s*\\d+\\s*\\|", normalized_text):
        return

    # هر پیام بنر فقط یک بار پردازش شود.
    banner_key = f"{chat_id}:{update.message.message_id}"
    db = load_db()
    if banner_key in db.setdefault("processed_banners", {}):
        return
    context.chat_data["last_processed_banner_id"] = update.message.message_id
    match_type = pending_hcalc[chat_id]
    lines = normalized_text.splitlines()

    # ابتدا کل بنر تجمیع می‌شود تا اگر حرکت یک بازیکن در چند خط تکرار شده
    # باشد، تعدادها جمع شوند و اختلاف فقط یک بار محاسبه شود.
    totals = {}
    current_team_players = {}
    bonuses = {}
    for line in lines:
        if re.search(r"TEAM\\s*\\d+\\s*\\|", line):
            current_team_players = get_team_players(line, db)
            continue
        move = find_move(line)
        if not move or not current_team_players:
            continue
        move_data = line.split("❯", 1)[1] if "❯" in line else line
        counts = extract_player_counts(move_data, current_team_players)
        bonus = get_bonus(line)
        for player, count in counts.items():
            key = (player, move)
            totals[key] = totals.get(key, 0) + count
            if bonus is not None:
                bonuses[key] = bonus

    changes = {}
    for (player, move), banner_total in totals.items():
        if player not in db.get("players", {}):
            continue
        pdata = db["players"][player]
        old_stats = pdata.setdefault("stats", {}).setdefault(match_type, {})
        old_count = int(old_stats.get(move, 0) or 0)
        # هر پیام بنرِ جدید یک مسابقه مستقل است؛ آمار قبلی فقط برای جمع کل نگه‌داری می‌شود.
        diff = banner_total
        if diff <= 0:
            continue
        bonus = bonuses.get((player, move))
        final_move = move
        if bonus is not None:
            if bonus >= 11:
                final_move = "LEGEND " + move
            elif bonus >= 7:
                final_move = "SUPER " + move
        price = PRICES[match_type].get(final_move, PRICES[match_type].get(move, 0))
        money = 0 if bonus is not None and bonus < 0 else diff * price
        entry = changes.setdefault(player, {"money": 0, "moves": [], "stats": {}})
        entry["money"] += money
        entry["moves"].append({"move": final_move, "diff": diff, "money": money, "bonus": bonus})
        entry["stats"][move] = old_count + banner_total

    if not changes:
        await topic_reply(update.message, "⛔ هیچ حرکت جدیدی پیدا نشد؛ یا این بنر قبلاً حساب شده یا شمارنده‌ها تغییر نکرده‌اند.")
        db["processed_banners"][banner_key] = int(time.time())
        save_db(db)
        pending_hcalc.pop(chat_id, None)
        return

    report = f"📊 فاکتور کل بنر ({match_type})\\n\\n"
    grand_total = 0
    for player, change in changes.items():
        pdata = db["players"][player]
        for move, count in change["stats"].items():
            pdata.setdefault("stats", {}).setdefault(match_type, {})[move] = count
        pdata["money"] = int(pdata.get("money", 0) or 0) + change["money"]
        grand_total += change["money"]
        report += f"👤 {player}\\n"
        for item in change["moves"]:
            bonus_text = f" (تاس {item['bonus']:+d})" if item["bonus"] is not None else ""
            report += f"  └ {item['diff']} تا {item['move']} جدید{bonus_text}: {item['money']:,} پول\\n"
        report += "\\n"
    db["processed_banners"][banner_key] = int(time.time())
    save_db(db)
    report += f"💵 مجموع کل واریزی: {grand_total:,}"
    await topic_reply(update.message, report)
    pending_hcalc.pop(chat_id, None)


@admin_only("stats")
async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await topic_reply(update.message, 
            "فرمت: /stats [اسم بازیکن]\n"
            "مثال: /stats Seishiro Nagi"
        )
        return

    player = " ".join(context.args)
    db = load_db()

    if player not in db.get("players", {}):
        await topic_reply(update.message, "بازیکن پیدا نشد.")
        return

    p = db["players"][player]

    report = f"📊 آمار {player}:\n\n"

    for mt, stats in p.get("stats", {}).items():
        report += f"بازی {mt}:\n"

        for move, count in stats.items():
            report += f"  {move}: {count}\n"

        report += "\n"

    report += f"💰 پول کل: {p.get('money', 0):,}"

    await topic_reply(update.message, report)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_txt = (
        "بلو راهنما:\n"
        "🎮 منوی گرافیکی: بلو منو\n"
        "👑 پنل مالک: بلو پنل مالک (فقط مالک‌ها)\n"
        "🔍 بلو کیه | 🏷 بلو لقب | 📣 بلو تشویق\n"
        "💬 بلو حقیقت | 💞 بلو زوج | ⚔️ بلو دشمن\n\n"
        "🎲 تاس:\n"
        "بلو شوت +3\nبلو پاس\nبلو دریبل\nبلو دفاع\nبلو بلاک\nبلو کنترل\nبلو درگ\nبلو مچ\nبلو سیو\nبلو پانچ\nبلو قطع\nبلو فیک\nبلو پرس\n\n"
        "🎯 دارت:\nبلو تکل\n\n"
        "👤 پروفایل اجتماعی:\nبلو پروفایل\nریپلای روی عکس + بلو پروفایل (ثبت عکس)\nبلو حذف عکس\nبلو بیو متن\nبلو دوستان\nبلو افزودن دوست / بلو حذف دوست (با ریپلای)\nبلو افتخارات\nبلو نشان منتخب\n\n"
        "👤 شخصی‌سازی:\nبلو اسم آقای ایکس\nبلو حذف اسم\n\n"
        "🧠 یاد دادن:\nبلو یادبگیر سلام | سلام رفیق\n\n"
        "🏆 تورنمنت:\nبلو ساخت تورنمنت حذفی 10\nبلو ساخت تورنمنت لیگی 16\nثبت نام [اسم]\n\n"
        "👑 مدیریت:\nبلو ادمین\nبلو بن\nبلو آنبن\nبلو سکوت\nبلو رفع سکوت\n"
        "بلو بات بن / سکوت / انبن / رفع سکوت (مالک، با ریپلای)\n"
        "بلو اسپم 10 سلام (ادمین دارای دسترسی)\n"
        "بلو پنالت (انیمیشن توپ)\nسکه / بلو سکه (شیر یا خط)\nبلو تایم 10 دقیقه | بلو تایم باقی مونده\nبلو دوز بازی | بلو دوز پلیر (با ریپلای)\nبلو هوش [متن]\nبلو ریستارت (مالک)\n"
        "بلو دسترسی دستور /hcalc روشن یا خاموش (مالک)\n"
        "BLUE LIFE: بلو وام ازدواج | بلو مهریه | بلو وکیل | بلو دادگاه | بلو قاضی | بلو طلاق\n\n"
        "اگه چیزی خواستی فقط بلو رو صدا کن"
    )
    await topic_reply(update.message, help_txt)


async def show_owner_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    uid = update.effective_user.id if update.effective_user else None
    if not uid or not is_owner(uid, db):
        await topic_reply(update.effective_message, "⛔ این پنل فقط برای مالک‌های رباته.")
        return
    keyboard = [
        [InlineKeyboardButton("👑 مالک کردن", callback_data="owner:make_owner"), InlineKeyboardButton("🛡 ادمین کردن", callback_data="owner:make_admin")],
        [InlineKeyboardButton("🚫 حذف ادمین", callback_data="owner:remove_admin"), InlineKeyboardButton("🔑 تنظیم دسترسی", callback_data="owner:permissions")],
        [InlineKeyboardButton("➖ حذف مالک", callback_data="owner:remove_owner"), InlineKeyboardButton("📋 لیست مدیران", callback_data="owner:list")],
        [InlineKeyboardButton("📊 آمار ربات", callback_data="owner:stats"), InlineKeyboardButton("💾 پشتیبان دیتابیس", callback_data="owner:backup")],
        [InlineKeyboardButton("👥 مدیریت نقش‌های گروه", callback_data="owner:group_roles"), InlineKeyboardButton("💵 آمار BLUE LIFE", callback_data="owner:life_stats")],
        [InlineKeyboardButton("⚖️ مدیریت قضایی", callback_data="owner:legal"), InlineKeyboardButton("👨‍⚖️ مدیریت قضات", callback_data="owner:judges")],
        [InlineKeyboardButton("📂 پرونده‌های دادگاه", callback_data="owner:cases"), InlineKeyboardButton("⚙️ تنظیمات قضایی", callback_data="owner:legal_settings")]
    ]
    await topic_reply(update.effective_message, "👑 پنل مالک ربات\nیکی از عملیات زیر رو انتخاب کن:", reply_markup=InlineKeyboardMarkup(keyboard))


async def owner_panel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    db = load_db()
    uid = q.from_user.id
    if not is_owner(uid, db):
        await q.answer("فقط مالک اجازه استفاده از این پنل رو داره.", show_alert=True)
        return
    await q.answer()
    action = q.data.split(":", 1)[1]
    if action == "life_stats":
        life = blue_life_load()
        players = list(life.get("players", {}).values())
        cash = sum(int(p.get("cash", 0)) for p in players)
        bank = sum(int(p.get("bank", 0)) for p in players)
        await topic_reply(q.message, f"💵 آمار BLUE LIFE\n👥 بازیکنان: {len(players)}\n💰 پول نقد کل: ${cash:,}\n🏦 سپرده کل: ${bank:,}\nبرای افزودن دلار: روی پیام کاربر ریپلای کن و بنویس بلو دلار مبلغ")
        return
    if action == "legal":
        life = blue_life_load()
        settings = life.setdefault("legal_settings", {"lawyer_fee": 500, "lawyer_case_limit": 3, "enabled": True})
        cases = life.get("court_cases", {})
        pending = sum(1 for c in cases.values() if c.get("status", "pending") == "pending")
        loans = sum(1 for x in life.get("marriage_loans", {}).values() if x.get("status") == "active")
        await topic_reply(q.message,
            "⚖️ مدیریت قضایی BLUE LIFE\n"
            f"وضعیت سیستم: {'فعال' if settings.get('enabled', True) else 'غیرفعال'}\n"
            f"پرونده‌های باز: {pending}\nوام‌های ازدواج فعال: {loans}\n"
            f"دستمزد وکیل برای هر پرونده: ${int(settings.get('lawyer_fee', 500)):,}\n"
            f"حداکثر پرونده فعال هر وکیل: {int(settings.get('lawyer_case_limit', 3))}\n\n"
            "تنظیم از طریق پنل: «تنظیمات قضایی» و مدیریت قضات از دکمه جداگانه.")
        return
    if action == "judges":
        context.user_data["owner_panel_action"] = "judges"
        await topic_reply(q.message, "👨‍⚖️ مدیریت قضات\nبرای افزودن: add USER_ID\nبرای حذف: remove USER_ID\nبرای خروج: لغو")
        return
    if action == "cases":
        life = blue_life_load()
        cases = life.get("court_cases", {})
        if not cases:
            await topic_reply(q.message, "📂 هنوز پرونده‌ای ثبت نشده است.")
            return
        lines = ["📂 پرونده‌های دادگاه (آخرین 20 مورد):"]
        for cid, case in list(cases.items())[-20:]:
            lines.append(f"#{cid} | {case.get('type','نامشخص')} | {case.get('status','pending')} | شاکی: {case.get('plaintiff')} | متهم: {case.get('defendant')}")
        await topic_reply(q.message, "\n".join(lines))
        return
    if action == "legal_settings":
        context.user_data["owner_panel_action"] = "legal_settings"
        await topic_reply(q.message, "⚙️ تنظیمات قضایی\nدستمزد وکیل: fee 500\nحد پرونده فعال: limit 3\nفعال/غیرفعال: enabled on یا enabled off\nبرای خروج: لغو")
        return
    if action == "group_roles":
        context.user_data["owner_panel_action"] = "group_roles"
        await topic_reply(q.message, "👥 مدیریت نقش گروه از پنل مالک\nبه این شکل بفرست:\n<code>GROUP_ID USER_ID ROLE</code>\nنقش‌ها: owner / promoted / special / remove\nمثال: <code>-1001234567890 123456789 promoted</code>\nبرای خروج از این حالت، «لغو» بفرست.", parse_mode="HTML")
        return
    if action in ("make_owner", "make_admin", "remove_admin", "remove_owner", "permissions"):
        context.user_data["owner_panel_action"] = action
        prompts = {
            "make_owner": "👑 روی پیام شخص موردنظر ریپلای کن یا @username / آیدی عددی‌ش رو بفرست تا مالک بشه.",
            "make_admin": "🛡 روی پیام شخص ریپلای کن یا @username / آیدی عددی‌ش رو بفرست تا ادمین بشه.",
            "remove_admin": "🚫 روی پیام ادمین ریپلای کن یا @username / آیدی عددی‌ش رو بفرست تا دسترسی ادمینش حذف بشه.",
            "remove_owner": "➖ روی پیام مالک ریپلای کن یا @username / آیدی عددی‌ش رو بفرست تا مالکیتش حذف بشه. مالک اصلی ربات قابل حذف نیست.",
            "permissions": "🔑 روی پیام ادمین ریپلای کن یا @username / آیدی عددی‌ش رو بفرست تا دسترسی‌هاش رو تنظیم کنی."
        }
        await topic_reply(q.message, prompts[action])
        return
    if action == "list":
        lines = ["👑 مالک‌ها:"]
        for x in db.get("owners", [MAIN_OWNER_ID]): lines.append(f"• <code>{x}</code>")
        lines.append("\n🛡 ادمین‌ها:")
        for x in db.get("admins", []):
            if is_owner(x, db): continue
            perms = db.get("admin_permissions", {}).get(str(x), [])
            names = "، ".join(ADMIN_PERMISSION_LABELS[p] for p in perms if p in ADMIN_PERMISSION_LABELS) or "بدون دسترسی"
            lines.append(f"• <code>{x}</code> — {html.escape(names)}")
        await topic_reply(q.message, "\n".join(lines), parse_mode="HTML")
        return
    if action == "stats":
        await topic_reply(q.message, 
            "📊 آمار ربات\n"
            f"👥 اعضای ثبت‌شده: {sum(len(v) for v in db.get('group_users', {}).values())}\n"
            f"💬 گروه‌های ثبت‌شده: {len(db.get('group_users', {}))}\n"
            f"🏆 تورنمنت‌ها: {len(db.get('tournaments', {}))}\n"
            f"🛡 ادمین‌ها: {len(db.get('admins', []))}\n"
            f"👑 مالک‌ها: {len(db.get('owners', [MAIN_OWNER_ID]))}"
        )
        return
    if action == "backup":
        import io
        payload = json.dumps(db, ensure_ascii=False, indent=2).encode("utf-8")
        bio = io.BytesIO(payload); bio.name = "blue_bot_backup.json"
        await q.message.reply_document(document=bio, caption="💾 پشتیبان دیتابیس ربات", message_thread_id=getattr(q.message, "message_thread_id", None))
        return
    if action.startswith("perm:"):
        _, target_id, permission = action.split(":", 2)
        target_id = int(target_id)
        if not is_admin(target_id, db) or is_owner(target_id, db):
            await q.answer("این کاربر ادمین عادی نیست.", show_alert=True); return
        perms = db.setdefault("admin_permissions", {}).setdefault(str(target_id), [])
        if permission in perms: perms.remove(permission)
        else: perms.append(permission)
        save_db(db)
        await q.edit_message_reply_markup(reply_markup=permission_keyboard(target_id, perms))
        await q.answer("دسترسی به‌روزرسانی شد.")
        return


def permission_keyboard(target_id, permissions):
    rows = []
    for key, label in ADMIN_PERMISSION_LABELS.items():
        mark = "✅" if key in permissions else "▫️"
        rows.append([InlineKeyboardButton(f"{mark} {label}", callback_data=f"owner:perm:{target_id}:{key}")])
    return InlineKeyboardMarkup(rows)


async def owner_panel_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text or not update.effective_user:
        return
    text = update.message.text.strip()
    if text == "بلو پنل مالک":
        await show_owner_panel(update, context)
        return
    action = context.user_data.get("owner_panel_action")
    if not action:
        return
    if text.casefold() in ("لغو", "کنسل", "cancel", "/cancel"):
        context.user_data.pop("owner_panel_action", None)
        await topic_reply(update.message, "✅ عملیات پنل مالک لغو شد. دیگه پیام‌هات برای این عملیات بررسی نمی‌شن.")
        return
    db = load_db()
    if not is_owner(update.effective_user.id, db):
        context.user_data.pop("owner_panel_action", None)
        return
    if action == "judges":
        parts = text.split()
        if len(parts) != 2 or parts[1] and not parts[1].isdigit() or parts[0].lower() not in ("add", "remove"):
            await topic_reply(update.message, "فرمت درست: add USER_ID یا remove USER_ID")
            return
        life = blue_life_load(); judges = life.setdefault("judges", [])
        target = int(parts[1])
        if target == MAIN_OWNER_ID and parts[0].lower() == "remove":
            await topic_reply(update.message, "مالک اصلی را نمی‌توان از نقش قضایی سیستمی حذف کرد.")
            return
        if parts[0].lower() == "add":
            if target not in judges: judges.append(target)
            result = f"✅ کاربر {target} به‌عنوان قاضی ثبت شد."
        else:
            life["judges"] = [x for x in judges if int(x) != target]
            result = f"➖ نقش قضایی کاربر {target} حذف شد."
        blue_life_save(life); context.user_data.pop("owner_panel_action", None)
        await topic_reply(update.message, result)
        return
    if action == "legal_settings":
        parts = text.split()
        life = blue_life_load(); settings = life.setdefault("legal_settings", {"lawyer_fee": 500, "lawyer_case_limit": 3, "enabled": True})
        if len(parts) != 2:
            await topic_reply(update.message, "فرمت‌ها: fee 500 | limit 3 | enabled on/off")
            return
        key, value = parts[0].lower(), parts[1].lower()
        if key == "fee" and value.isdigit() and 0 <= int(value) <= 1000000:
            settings["lawyer_fee"] = int(value); result = f"دستمزد هر پرونده وکیل: ${int(value):,}"
        elif key == "limit" and value.isdigit() and 1 <= int(value) <= 20:
            settings["lawyer_case_limit"] = int(value); result = f"حداکثر پرونده فعال هر وکیل: {value}"
        elif key == "enabled" and value in ("on", "off"):
            settings["enabled"] = value == "on"; result = "سیستم قضایی " + ("فعال شد." if value == "on" else "غیرفعال شد.")
        else:
            await topic_reply(update.message, "مقدار نامعتبره. فرمت‌ها: fee 500 | limit 3 | enabled on/off")
            return
        blue_life_save(life); context.user_data.pop("owner_panel_action", None)
        await topic_reply(update.message, "✅ " + result)
        return
    if action == "group_roles":
        parts = text.split()
        if len(parts) != 3 or not parts[0].lstrip("-").isdigit() or not parts[1].isdigit() or parts[2].lower() not in ("owner", "promoted", "special", "remove"):
            await topic_reply(update.message, "فرمت نامعتبره. نمونه: -1001234567890 123456789 promoted")
            return
        chat_id, target_id, role = int(parts[0]), parts[1], parts[2].lower()
        roles = _group_role_data(db, chat_id)
        roles.setdefault("owners", {}); roles.setdefault("promoted", []); roles.setdefault("special", [])
        if int(target_id) in (MAIN_OWNER_ID, getattr(context.bot, "id", None)):
            await topic_reply(update.message, "⛔ مالک اصلی بات و خود ربات قابل تغییر نیستن.")
            return
        if role == "owner":
            roles["owners"][target_id] = {"name": "کاربر", "full": False, "by": update.effective_user.id}
            roles["promoted"] = [x for x in roles["promoted"] if x != target_id]
        elif role == "promoted":
            if target_id not in roles["promoted"]: roles["promoted"].append(target_id)
            roles["owners"].pop(target_id, None)
        elif role == "special":
            if target_id not in roles["special"]: roles["special"].append(target_id)
        else:
            roles["owners"].pop(target_id, None)
            roles["promoted"] = [x for x in roles["promoted"] if x != target_id]
            roles["special"] = [x for x in roles["special"] if x != target_id]
        save_db(db)
        await topic_reply(update.message, f"✅ نقش {role} برای کاربر {target_id} در گروه {chat_id} ثبت شد.")
        context.user_data.pop("owner_panel_action", None)
        return
    target_id = None
    target_name = "کاربر"
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        target = update.message.reply_to_message.from_user
        target_id, target_name = target.id, target.first_name or target_name
    else:
        token = text.split()[0]
        if token.isdigit(): target_id = int(token)
        elif token.startswith("@"):
            wanted = token[1:].casefold()
            for group in db.get("group_users", {}).values():
                for tid, info in group.items():
                    if (info.get("username") or "").casefold() == wanted:
                        target_id, target_name = int(tid), info.get("first_name") or target_name
                        break
                if target_id: break
    if not target_id:
        await topic_reply(update.message, "❌ کاربر پیدا نشد. روی پیامش ریپلای کن، آیدی عددی بده یا @username ثبت‌شده در گروه رو بفرست.")
        return
    context.user_data.pop("owner_panel_action", None)
    if target_id == context.bot.id:
        await topic_reply(update.message, "نمی‌تونی خود ربات رو مدیر کنی."); return
    if action == "make_owner":
        db.setdefault("owners", [MAIN_OWNER_ID])
        if target_id not in db["owners"]: db["owners"].append(target_id)
        db.setdefault("admins", [MAIN_OWNER_ID])
        if target_id not in db["admins"]: db["admins"].append(target_id)
        db.setdefault("admin_permissions", {}).pop(str(target_id), None)
        save_db(db)
        await topic_reply(update.message, f"👑 {html.escape(target_name)} مالک ربات شد.", parse_mode="HTML")
    elif action == "make_admin":
        if is_owner(target_id, db):
            await topic_reply(update.message, "این کاربر از قبل مالک رباته."); return
        db.setdefault("admins", [MAIN_OWNER_ID])
        if target_id not in db["admins"]: db["admins"].append(target_id)
        db.setdefault("admin_permissions", {})[str(target_id)] = list(ADMIN_PERMISSION_LABELS.keys())
        save_db(db)
        await topic_reply(update.message, f"🛡 {html.escape(target_name)} ادمین شد. دسترسی اولیه: همه بخش‌ها.", parse_mode="HTML")
    elif action == "remove_admin":
        if is_owner(target_id, db):
            await topic_reply(update.message, "مالک رو نمی‌شه از بخش حذف ادمین برداشت؛ از گزینه حذف مالک استفاده کن."); return
        db["admins"] = [x for x in db.get("admins", []) if x != target_id]
        db.setdefault("admin_permissions", {}).pop(str(target_id), None)
        save_db(db)
        await topic_reply(update.message, f"🚫 دسترسی ادمین {html.escape(target_name)} حذف شد.", parse_mode="HTML")
    elif action == "remove_owner":
        if target_id == MAIN_OWNER_ID:
            await topic_reply(update.message, "⛔ مالک اصلی ربات قابل حذف نیست."); return
        db["owners"] = [x for x in db.get("owners", []) if x != target_id]
        # اگر کاربر قبلاً ادمین هم بوده، پس از حذف مالکیت ادمین عادی باقی نمی‌ماند.
        db["admins"] = [x for x in db.get("admins", []) if x != target_id]
        db.setdefault("admin_permissions", {}).pop(str(target_id), None)
        save_db(db)
        await topic_reply(update.message, f"➖ مالکیت {html.escape(target_name)} حذف شد.", parse_mode="HTML")
    elif action == "permissions":
        if not is_admin(target_id, db) or is_owner(target_id, db):
            await topic_reply(update.message, "این کاربر ادمین عادی نیست."); return
        perms = db.setdefault("admin_permissions", {}).setdefault(str(target_id), list(ADMIN_PERMISSION_LABELS.keys()))
        await topic_reply(update.message, f"🔑 دسترسی‌های {html.escape(target_name)} رو انتخاب کن:", parse_mode="HTML", reply_markup=permission_keyboard(target_id, perms))


async def cmd_addadmin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    if not update.effective_user or update.effective_user.id != MAIN_OWNER_ID:
        await topic_reply(update.message, "فقط مالک ربات می‌تونه ادمین اضافه کنه.")
        return
    target_id = None
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        target_id = update.message.reply_to_message.from_user.id
    elif context.args:
        arg = context.args[0]
        if arg.isdigit():
            target_id = int(arg)
        elif arg.startswith("@"):
            for users in db.get("group_users", {}).values():
                for uid, info in users.items():
                    if (info.get("username") or "").casefold() == arg[1:].casefold():
                        target_id = int(uid)
                        break
    if not target_id:
        await topic_reply(update.message, "برای ادمین کردن، روی پیام طرف ریپلای کن یا آیدی عددی بده. یوزرنیم فقط اگر قبلاً در گروه دیده شده باشه پیدا می‌شه.")
        return
    db.setdefault("admins", [MAIN_OWNER_ID])
    if target_id not in db["admins"]:
        db["admins"].append(target_id)
        save_db(db)
    await topic_reply(update.message, f"✅ {target_id} ادمین ربات شد.")


async def cmd_sethelp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()

    if not update.effective_user:
        return

    if not has_permission(update.effective_user.id, db, "help"):
        await topic_reply(update.message, "⛔ دسترسی تغییر راهنما رو نداری.")
        return

    parts = update.message.text.split(maxsplit=1)

    if len(parts) < 2:
        return

    text = parts[1]

    db["help_msg"] = text
    save_db(db)

    await topic_reply(update.message, 
        "✅ متن راهنما تغییر کرد."
    )
# =========================
# سیستم جدید تورنمنت
# =========================

def create_tournament(chat_id, mode, capacity):
    db = load_db()

    db["tournaments"][str(chat_id)] = {
        "mode": mode,
        "capacity": capacity,
        "participants": [],
        "teams": [],
        "team_size": None,
        "matches": [],
        "fixtures": [],
        "groups": [],
        "bracket": [],
        "stage": "registration",
        "registration_open": True
    }

    save_db(db)


def make_bracket(teams):
    bracket = []

    for i in range(0, len(teams), 2):
        pair = teams[i:i + 2]

        if len(pair) == 1:
            bracket.append(["🏅 " + pair[0]])
        else:
            bracket.append(pair)

    return bracket


def clean_winner(name):
    return name.replace("🏅 ", "", 1) if name.startswith("🏅 ") else name


def advance_knockout(t):
    while t["bracket"]:
        current_round = t["bracket"][-1]

        if not all(len(match) == 1 for match in current_round):
            return "waiting"

        winners = [
            clean_winner(match[0])
            for match in current_round
        ]

        if len(winners) == 1:
            t["stage"] = "done"
            return winners[0]

        next_round = make_bracket(winners)
        t["bracket"].append(next_round)


def create_league_fixtures(teams):
    fixtures = []

    for i in range(len(teams)):
        for j in range(i + 1, len(teams)):
            fixtures.append({
                "a": teams[i],
                "b": teams[j]
            })

    return fixtures


def make_team_names(participants, team_size):
    shuffled = participants[:]
    random.shuffle(shuffled)

    teams = []
    used_players = len(shuffled) // team_size * team_size

    for i in range(0, used_players, team_size):
        members = shuffled[i:i + team_size]

        names = [
            p["name"] for p in members
        ]

        team_name = (
            f"تیم {len(teams) + 1} "
            f"({' / '.join(names)})"
        )

        teams.append(team_name)

    reserves = shuffled[used_players:]

    return teams, reserves


def get_tournament(chat_id):
    db = load_db()
    return db, db.get("tournaments", {}).get(str(chat_id))


@admin_only("tournament")
async def t_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await topic_reply(update.message, 
            "فرمت:\n"
            "/newtournament حذفی 10\n"
            "یا:\n"
            "/newtournament لیگی 16"
        )
        return

    mode = context.args[0].strip()

    try:
        capacity = int(context.args[1])
    except ValueError:
        await topic_reply(update.message, 
            "⛔ ظرفیت باید عدد باشد."
        )
        return

    if mode not in ("حذفی", "لیگی") or not (2 <= capacity <= 100):
        await topic_reply(update.message, 
            "⛔ نوع تورنمنت یا ظرفیت نامعتبر است.\n"
            "ظرفیت باید بین ۲ تا ۱۰۰ باشد."
        )
        return

    create_tournament(
        update.effective_chat.id,
        mode,
        capacity
    )

    await topic_reply(update.message, 
        f"🏆 تورنمنت {mode} ساخته شد!\n\n"
        f"👥 ظرفیت ثبت‌نام: {capacity} نفر\n"
        f"📝 بازیکن‌ها برای ثبت‌نام بنویسند:\n"
        f"ثبت نام [اسم بازیکن]\n\n"
        f"مثال: ثبت نام Nagi"
    )


async def tournament_text_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()
    chat_id = update.effective_chat.id

    db = load_db()
    chat_key = str(chat_id)

    # تبدیل اعداد فارسی و عربی به انگلیسی
    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789"
    )

    normalized = text.translate(translation)
    if normalized.startswith("بلو "):
        normalized = normalized[4:].strip()

    # -------------------------
    # ساخت تورنمنت
    # -------------------------

    create_match = re.fullmatch(
        r"ساخت\s+تورمنت\s+(حذفی|لیگی)\s+(\d+)",
        normalized
    )

    if create_match:
        if not update.effective_user or not (is_admin(update.effective_user.id, db) or db.get("command_access", {}).get("tournament_text_handler", False)):
            await topic_reply(update.message, 
                "⛔ فقط مالک یا ادمین می‌تواند تورنمنت بسازد."
            )
            return

        mode = create_match.group(1)
        capacity = int(create_match.group(2))

        if not (2 <= capacity <= 100):
            await topic_reply(update.message, 
                "⛔ ظرفیت باید بین ۲ تا ۱۰۰ باشد."
            )
            return

        create_tournament(chat_id, mode, capacity)

        await topic_reply(update.message, 
            f"🏆 تورنمنت {mode} ساخته شد!\n\n"
            f"👥 ظرفیت: {capacity} نفر\n"
            f"برای ثبت‌نام بنویسید:\n"
            f"ثبت نام [اسم بازیکن]\n\n"
            f"مثال: ثبت نام Nagi"
        )
        return

    # -------------------------
    # ثبت‌نام بازیکن
    # -------------------------

    signup_match = re.fullmatch(
        r"ثبت[\s‌]+نام\s+(.+)",
        normalized
    )

    if signup_match:
        if chat_key not in db.get("tournaments", {}):
            await topic_reply(update.message, 
                "⛔ در این گروه تورنمنت فعالی وجود ندارد."
            )
            return

        t = db["tournaments"][chat_key]

        if t.get("stage") != "registration" or not t.get(
            "registration_open", False
        ):
            await topic_reply(update.message, 
                "🔒 ثبت‌نام این تورنمنت بسته شده است."
            )
            return

        if not update.effective_user:
            return

        user_id = update.effective_user.id
        player_name = signup_match.group(1).strip()

        if not player_name or len(player_name) > 40:
            await topic_reply(update.message, 
                "⛔ اسم بازیکن باید بین ۱ تا ۴۰ کاراکتر باشد."
            )
            return

        participants = t.setdefault("participants", [])

        if any(
            p.get("user_id") == user_id
            for p in participants
        ):
            await topic_reply(update.message, 
                "⚠️ تو قبلاً در این تورنمنت ثبت‌نام کردی."
            )
            return

        if any(
            p.get("name", "").casefold() == player_name.casefold()
            for p in participants
        ):
            await topic_reply(update.message, 
                "⚠️ این اسم قبلاً ثبت شده؛ یک اسم دیگر انتخاب کن."
            )
            return

        if len(participants) >= t["capacity"]:
            t["registration_open"] = False
            save_db(db)

            await topic_reply(update.message, 
                "🔒 ظرفیت تورنمنت تکمیل شده است."
            )
            return

        participants.append({
            "user_id": user_id,
            "name": player_name
        })

        if len(participants) >= t["capacity"]:
            t["registration_open"] = False

        save_db(db)

        count = len(participants)
        capacity = t["capacity"]

        report = (
            f"✅ {player_name} ثبت‌نام شد!\n\n"
            f"👥 شرکت‌کنندگان: {count}/{capacity}\n"
            f"🟢 جای خالی: {capacity - count}"
        )

        if count >= capacity:
            report += (
                "\n\n🔒 ظرفیت تکمیل شد و ثبت‌نام بسته شد.\n"
                "ادمین می‌تواند اندازه تیم‌ها را انتخاب کند."
            )

        await topic_reply(update.message, report)
        return

    # -------------------------
    # لغو ثبت‌نام
    # -------------------------

    if normalized in ("لغو ثبت نام", "لغو ثبت‌نام"):
        if chat_key not in db.get("tournaments", {}):
            return

        t = db["tournaments"][chat_key]

        if not t.get("registration_open", False):
            await topic_reply(update.message, 
                "⛔ ثبت‌نام بسته شده و امکان لغو وجود ندارد."
            )
            return

        if not update.effective_user:
            return

        user_id = update.effective_user.id
        participants = t.get("participants", [])

        new_participants = [
            p for p in participants
            if p.get("user_id") != user_id
        ]

        if len(new_participants) == len(participants):
            await topic_reply(update.message, 
                "⛔ ثبت‌نامی از تو پیدا نشد."
            )
            return

        t["participants"] = new_participants
        save_db(db)

        await topic_reply(update.message, 
            "✅ ثبت‌نامت لغو شد."
        )
        return

    # -------------------------
    # تیم‌بندی
    # -------------------------

    team_match = re.fullmatch(
        r"تیم\s*بندی\s*(\d+)\s*به\s*(\d+)",
        normalized
    )

    if team_match:
        if not update.effective_user or not (is_admin(update.effective_user.id, db) or db.get("command_access", {}).get("tournament_text_handler", False)):
            await topic_reply(update.message, 
                "⛔ فقط مالک یا ادمین می‌تواند تیم‌بندی کند."
            )
            return

        if chat_key not in db.get("tournaments", {}):
            await topic_reply(update.message, 
                "⛔ ابتدا یک تورنمنت بساز."
            )
            return

        t = db["tournaments"][chat_key]

        if t.get("stage") != "registration":
            await topic_reply(update.message, 
                "⛔ این تورنمنت قبلاً تیم‌بندی شده یا پایان یافته است."
            )
            return

        team_size_a = int(team_match.group(1))
        team_size_b = int(team_match.group(2))

        if (
            team_size_a != team_size_b
            or team_size_a < 1
            or team_size_a > 5
        ):
            await topic_reply(update.message, 
                "⛔ اندازه تیم معتبر نیست.\n"
                "مثال: تیم بندی 2 به 2"
            )
            return

        participants = t.get("participants", [])

        if len(participants) < t["capacity"] and t.get(
            "registration_open", False
        ):
            await topic_reply(update.message, 
                f"⛔ هنوز ظرفیت تکمیل نشده.\n"
                f"ثبت‌نام: {len(participants)}/{t['capacity']}\n"
                "برای بستن زودتر ثبت‌نام، /done را بزن."
            )
            return

        if len(participants) < team_size_a * 2:
            await topic_reply(update.message, 
                "⛔ تعداد بازیکن‌ها برای ساخت حداقل دو تیم کافی نیست."
            )
            return

        teams, reserves = make_team_names(
            participants,
            team_size_a
        )

        if len(teams) < 2:
            await topic_reply(update.message, 
                "⛔ حداقل دو تیم برای تورنمنت لازم است."
            )
            return

        t["teams"] = teams
        t["team_size"] = team_size_a
        t["stage"] = "running"
        t["registration_open"] = False

        if t["mode"] == "حذفی":
            t["bracket"] = [make_bracket(teams)]

        else:
            t["fixtures"] = create_league_fixtures(teams)

        save_db(db)

        report = (
            f"⚽ تیم‌بندی {team_size_a} به {team_size_a} انجام شد!\n\n"
        )

        for team in teams:
            report += f"👥 {team}\n"

        if reserves:
            report += "\n🪑 بازیکنان ذخیره:\n"

            for p in reserves:
                report += f"• {p['name']}\n"

        if t["mode"] == "حذفی":
            report += "\n🏆 جدول حذفی آماده شد."

            bracket = t["bracket"][0]

            report += "\n\n📋 مسابقات:\n"

            for i, match in enumerate(bracket, 1):
                if len(match) == 1:
                    report += (
                        f"بازی {i}: {match[0]} "
                        "(صعود مستقیم)\n"
                    )
                else:
                    report += (
                        f"بازی {i}: "
                        + " VS ".join(match)
                        + "\n"
                    )

        else:
            report += (
                "\n🏆 برنامه مسابقات لیگی ساخته شد.\n"
                "همه تیم‌ها با یکدیگر بازی خواهند کرد.\n"
                "برای ثبت نتیجه از /result استفاده کن."
            )

        await topic_reply(update.message, report)
        return


@admin_only("tournament")
async def t_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id not in db["tournaments"]:
        await topic_reply(update.message, 
            "⛔ تورنمنتی در این گروه وجود ندارد."
        )
        return

    t = db["tournaments"][chat_id]

    if t.get("stage") != "registration":
        await topic_reply(update.message, 
            "⛔ ثبت‌نام در مرحله فعلی قابل بستن نیست."
        )
        return

    if len(t.get("participants", [])) < 2:
        await topic_reply(update.message, 
            "⛔ حداقل دو بازیکن برای بستن ثبت‌نام لازم است."
        )
        return

    t["registration_open"] = False
    save_db(db)

    await topic_reply(update.message, 
        "🔒 ثبت‌نام بسته شد.\n"
        "حالا اندازه تیم‌ها را انتخاب کن.\n\n"
        "مثال: تیم بندی 2 به 2"
    )


def parse_result_args(args):
    score_index = None

    for i, arg in enumerate(args):
        if re.fullmatch(r"\d+\s*-\s*\d+", arg):
            score_index = i
            break

    if score_index is None:
        return None

    if score_index == 0 or score_index == len(args) - 1:
        return None

    team_a = " ".join(args[:score_index]).strip()
    score = args[score_index].replace(" ", "")
    team_b = " ".join(args[score_index + 1:]).strip()

    if not team_a or not team_b:
        return None

    try:
        sa, sb = map(int, score.split("-"))
    except ValueError:
        return None

    return team_a, sa, sb, team_b


@admin_only("tournament")
async def t_result(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id not in db["tournaments"]:
        await topic_reply(update.message, 
            "⛔ تورنمنتی پیدا نشد."
        )
        return

    t = db["tournaments"][chat_id]

    if t.get("stage") != "running":
        await topic_reply(update.message, 
            "⛔ این تورنمنت در حال اجرا نیست."
        )
        return

    parsed = parse_result_args(context.args)

    if not parsed:
        await topic_reply(update.message, 
            "فرمت درست:\n"
            "/result تیمA 3-2 تیمB"
        )
        return

    team_a, sa, sb, team_b = parsed

    if team_a == team_b:
        return

    if t["mode"] == "حذفی":

        if sa == sb:
            await topic_reply(update.message, 
                "⛔ در مسابقه حذفی نتیجه مساوی قابل قبول نیست."
            )
            return

        if not t.get("bracket"):
            await topic_reply(update.message, 
                "⛔ جدول حذفی پیدا نشد."
            )
            return

        current_round = t["bracket"][-1]
        target_match = None

        for match in current_round:
            if (
                len(match) == 2
                and team_a in match
                and team_b in match
            ):
                target_match = match
                break

        if target_match is None:
            await topic_reply(update.message, 
                "⛔ این دو تیم در یک مسابقه فعال قرار ندارند."
            )
            return

        winner = team_a if sa > sb else team_b

        target_match.clear()
        target_match.append("🏅 " + winner)

        t["matches"].append({
            "a": team_a,
            "b": team_b,
            "sa": sa,
            "sb": sb
        })

        result = advance_knockout(t)

        save_db(db)

        if result == "waiting":
            await topic_reply(update.message, 
                f"✅ برنده: {winner}\n"
                "نتیجه ثبت شد."
            )

        elif result:
            await topic_reply(update.message, 
                f"🏆 قهرمان تورنمنت: {result}"
            )

    else:
        fixtures = t.get("fixtures", [])

        fixture_exists = any(
            (
                f["a"] == team_a and f["b"] == team_b
            ) or (
                f["a"] == team_b and f["b"] == team_a
            )
            for f in fixtures
        )

        if fixtures and not fixture_exists:
            await topic_reply(update.message, 
                "⛔ این مسابقه در برنامه لیگ وجود ندارد."
            )
            return

        already_played = any(
            (
                m["a"] == team_a and m["b"] == team_b
            ) or (
                m["a"] == team_b and m["b"] == team_a
            )
            for m in t["matches"]
        )

        if already_played:
            await topic_reply(update.message, 
                "⚠️ نتیجه این مسابقه قبلاً ثبت شده است."
            )
            return

        t["matches"].append({
            "a": team_a,
            "b": team_b,
            "sa": sa,
            "sb": sb
        })

        save_db(db)

        await topic_reply(update.message, 
            f"✅ نتیجه ثبت شد:\n"
            f"{team_a} {sa}-{sb} {team_b}"
        )


@admin_only("tournament")
async def t_table(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id not in db["tournaments"]:
        return

    t = db["tournaments"][chat_id]

    teams = t.get("teams", [])

    stats = {
        tm: {
            "w": 0,
            "d": 0,
            "l": 0,
            "pts": 0
        }
        for tm in teams
    }

    for m in t.get("matches", []):
        a = m["a"]
        b = m["b"]
        sa = m["sa"]
        sb = m["sb"]

        if a not in stats or b not in stats:
            continue

        if sa > sb:
            stats[a]["w"] += 1
            stats[a]["pts"] += 3
            stats[b]["l"] += 1

        elif sb > sa:
            stats[b]["w"] += 1
            stats[b]["pts"] += 3
            stats[a]["l"] += 1

        else:
            stats[a]["d"] += 1
            stats[b]["d"] += 1
            stats[a]["pts"] += 1
            stats[b]["pts"] += 1

    sorted_teams = sorted(
        stats.items(),
        key=lambda x: (
            x[1]["pts"],
            x[1]["w"]
        ),
        reverse=True
    )

    txt = (
        "📊 جدول لیگ:\n"
        "تیم | برد | مساوی | باخت | امتیاز\n\n"
    )

    for tm, s in sorted_teams:
        txt += (
            f"{tm} | {s['w']} | {s['d']} | "
            f"{s['l']} | {s['pts']}\n"
        )

    await topic_reply(update.message, txt)


@admin_only("tournament")
async def t_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id not in db["tournaments"]:
        await topic_reply(update.message, 
            "⛔ تورنمنتی وجود ندارد."
        )
        return

    t = db["tournaments"][chat_id]

    participants = t.get("participants", [])
    capacity = t.get("capacity", 0)

    if t.get("stage") == "registration":
        stage_text = "در حال ثبت‌نام"
    elif t.get("stage") == "running":
        stage_text = "در حال اجرا"
    else:
        stage_text = "پایان‌یافته"

    team_size = t.get("team_size")

    if team_size:
        team_text = f"{team_size} به {team_size}"
    else:
        team_text = "هنوز انتخاب نشده"

    await topic_reply(update.message, 
        f"📊 وضعیت تورنمنت\n\n"
        f"🏆 نوع: {t['mode']}\n"
        f"👥 ثبت‌نام: {len(participants)}/{capacity}\n"
        f"⚽ اندازه تیم: {team_text}\n"
        f"📌 وضعیت: {stage_text}\n"
        f"🔒 ثبت‌نام: "
        f"{'باز' if t.get('registration_open') else 'بسته'}"
    )


@admin_only("tournament")
async def t_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id in db["tournaments"]:
        del db["tournaments"][chat_id]

        save_db(db)

        await topic_reply(update.message, 
            "🗑 تورنمنت حذف شد."
        )
    else:
        await topic_reply(update.message, 
            "⛔ تورنمنتی برای حذف وجود ندارد."
        )

# =========================
# مدیریت گروه با دستورهای فارسی
# =========================

def _group_role_data(db, chat_id):
    return db.setdefault("group_roles", {}).setdefault(str(chat_id), {"owners": {}, "promoted": [], "special": []})


def _is_group_owner(db, chat_id, user_id):
    return str(user_id) in _group_role_data(db, chat_id).get("owners", {})


def _is_group_promoted(db, chat_id, user_id):
    return str(user_id) in _group_role_data(db, chat_id).get("promoted", [])


async def group_role_callback(update, context):
    q = update.callback_query
    parts = q.data.split(":")
    if len(parts) != 3 or parts[1] != "full":
        await q.answer(); return
    chat_id, target_id = int(parts[2].split("_")[0]), int(parts[2].split("_")[1])
    db = load_db(); roles = _group_role_data(db, chat_id)
    actor = q.from_user.id
    if actor != MAIN_OWNER_ID and not is_owner(actor, db) and not _is_group_owner(db, chat_id, actor):
        await q.answer("فقط مالک بات یا مالک همین گروه می‌تونه این گزینه رو تغییر بده.", show_alert=True); return
    owner = roles.get("owners", {}).get(str(target_id))
    if not owner:
        await q.answer("مالک گروه پیدا نشد.", show_alert=True); return
    owner["full"] = not bool(owner.get("full"))
    save_db(db)
    label = "فعال" if owner["full"] else "غیرفعال"
    await q.answer("فول مدیریت " + label)
    await q.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(("☑️ " if owner["full"] else "⬜️ ")+"فول مدیریت", callback_data=f"grole:full:{chat_id}_{target_id}")]]))


async def group_management_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text or not update.effective_chat:
        return
    text = update.message.text.strip()
    if not text.startswith("بلو "):
        return
    db = load_db()
    if not update.effective_user:
        return
    chat = update.effective_chat
    # مدیر یا مالک خود گروه هم اجازه مدیریت اعضای همان گروه را دارد.
    try:
        actor_member = await context.bot.get_chat_member(chat.id, update.effective_user.id)
        is_chat_admin = actor_member.status in ("creator", "administrator")
    except Exception:
        is_chat_admin = False
    global_group_manager = update.effective_user.id == MAIN_OWNER_ID or is_owner(update.effective_user.id, db)
    if not global_group_manager and not is_chat_admin and not _is_group_owner(db, chat.id, update.effective_user.id) and not _is_group_promoted(db, chat.id, update.effective_user.id) and not has_permission(update.effective_user.id, db, "group"):
        return
    if chat.type not in ("group", "supergroup"):
        await topic_reply(update.message, "این دستورها فقط داخل گروه کار می‌کنن.")
        return
    roles = _group_role_data(db, chat.id)
    actor_id = update.effective_user.id
    try:
        actor_member = await context.bot.get_chat_member(chat.id, actor_id)
        telegram_admin = actor_member.status in ("creator", "administrator")
    except Exception:
        telegram_admin = False
    actor_owner = _is_group_owner(db, chat.id, actor_id)
    actor_promoted = _is_group_promoted(db, chat.id, actor_id)
    if text == "بلو لینک":
        # مالک اصلی ربات نیز مستقل از نقش تلگرامی خود در گروه مجاز است.
        if not (global_group_manager or telegram_admin or actor_owner or actor_promoted):
            await topic_reply(update.message, "⛔ فقط مالک اصلی بات، مالک، ادمین یا ترفیع همین گروه می‌تونه لینک بگیره."); return
        try:
            link = chat.invite_link or await context.bot.export_chat_invite_link(chat.id)
            await topic_reply(update.message, f"🔗 لینک گروه:\n{link}")
        except Exception:
            await topic_reply(update.message, "⛔ ربات باید دسترسی ساخت لینک دعوت داشته باشه.")
        return
    if text in ("بلو مالک", "بلو ترفیع", "بلو ویژه", "بلو عزل", "بلو حذف ویژه"):
        if not (telegram_admin or actor_owner or global_group_manager):
            await topic_reply(update.message, "⛔ فقط مالک بات، ادمین یا مالک همین گروه اجازه این کار رو داره."); return
        replied = update.message.reply_to_message
        target = replied.from_user if replied and replied.from_user else None
        if not target:
            await topic_reply(update.message, "روی پیام شخص موردنظر ریپلای کن."); return
        if target.id in (MAIN_OWNER_ID, context.bot.id):
            await topic_reply(update.message, "⛔ مالک اصلی بات و خود ربات قابل تغییر نیستن."); return
        tid = str(target.id)
        if text == "بلو مالک":
            if not (telegram_admin or actor_owner): return
            roles.setdefault("owners", {})[tid] = {"name": target.first_name or "کاربر", "full": False, "by": actor_id}
            save_db(db)
            await topic_reply(update.message, f"👑 {target.first_name} مالک این گروه شد.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬜️ فول مدیریت", callback_data=f"grole:full:{chat.id}_{target.id}")]])); return
        if text == "بلو ترفیع":
            if not (telegram_admin or actor_owner): return
            if tid not in roles.setdefault("promoted", []): roles["promoted"].append(tid)
            save_db(db); await topic_reply(update.message, f"⬆️ {target.first_name} ترفیع گرفت و می‌تونه از مدیریت گروه و لینک استفاده کنه."); return
        if text == "بلو ویژه":
            if not (telegram_admin or actor_owner): return
            if tid not in roles.setdefault("special", []): roles["special"].append(tid)
            save_db(db); await topic_reply(update.message, f"⭐ {target.first_name} ویژه شد؛ بات دیگه نمی‌تونه بنش کنه."); return
        if text == "بلو حذف ویژه":
            if not (telegram_admin or actor_owner): return
            roles["special"] = [x for x in roles.get("special", []) if x != tid]
            save_db(db); await topic_reply(update.message, f"ویژه بودن {target.first_name} برداشته شد."); return
        # عزل: ترفیع/ویژه را مالک یا ادمین می‌تواند بردارد؛ مالک دیگر فقط فول‌مدیر می‌تواند عزل کند.
        if tid in roles.get("owners", {}):
            if not actor_owner or not roles["owners"].get(str(actor_id), {}).get("full"):
                await topic_reply(update.message, "⛔ فقط مالک دارای فول مدیریت می‌تونه مالک دیگه‌ای رو عزل کنه."); return
            roles["owners"].pop(tid, None)
        elif tid in roles.get("promoted", []):
            roles["promoted"].remove(tid)
        elif tid in roles.get("special", []):
            roles["special"].remove(tid)
        else:
            await topic_reply(update.message, "این کاربر مالک، ترفیع یا ویژه نیست."); return
        save_db(db); await topic_reply(update.message, f"🔻 دسترسی مدیریتی {target.first_name} برداشته شد."); return
    if text.startswith("بلو حذف پیام"):
        if not (telegram_admin or actor_owner or actor_promoted):
            await topic_reply(update.message, "⛔ دسترسی حذف پیام نداری."); return
        count_match = re.fullmatch(r"بلو حذف پیام\s+(\d+)", text)
        if update.message.reply_to_message and not count_match:
            try:
                await context.bot.delete_message(chat.id, update.message.reply_to_message.message_id)
                await context.bot.delete_message(chat.id, update.message.message_id)
            except Exception:
                await topic_reply(update.message, "⛔ ربات اجازه حذف این پیام رو نداره.")
            return
        count = int(count_match.group(1)) if count_match else 1
        if not 1 <= count <= 100:
            await topic_reply(update.message, "تعداد باید بین ۱ تا ۱۰۰ باشه."); return
        start_id = update.message.reply_to_message.message_id if update.message.reply_to_message else update.message.message_id - 1
        deleted = 0
        for mid in range(start_id, max(0, start_id-count), -1):
            try:
                await context.bot.delete_message(chat.id, mid); deleted += 1
            except Exception: pass
        try: await context.bot.delete_message(chat.id, update.message.message_id)
        except Exception: pass
        if deleted == 0: await topic_reply(update.message, "هیچ پیامی حذف نشد؛ ممکنه پیام قدیمی یا غیرقابل حذف باشه.")
        return
    words = text.split()
    action = words[1] if len(words) > 1 else ""
    if action not in ("ادمین", "بن", "آنْبن", "آنبن", "سکوت", "رفع"):
        return
    target = None
    duration = None
    if update.message.reply_to_message and update.message.reply_to_message.from_user:
        target = update.message.reply_to_message.from_user
    else:
        username_token = words[3] if action == "رفع" and len(words) >= 4 and words[2] == "سکوت" else (words[2] if len(words) >= 3 else "")
        if username_token.startswith("@"):
            username = username_token[1:].casefold()
            for uid, info in db.get("group_users", {}).get(str(chat.id), {}).items():
                if (info.get("username") or "").casefold() == username:
                    try:
                        target_member = await context.bot.get_chat_member(chat.id, int(uid))
                        target = target_member.user
                    except Exception:
                        target = None
                    break
            if not target:
                await topic_reply(update.message, "این یوزرنیم رو توی این گروه پیدا نکردم؛ طرف باید قبلاً یه پیام داده باشه.")
                return
        else:
            await topic_reply(update.message, "روی پیام طرف ریپلای کن یا @username رو بنویس.")
            return
    if target.id == context.bot.id or target.id == MAIN_OWNER_ID:
        await topic_reply(update.message, "با این کاربر نمی‌تونی این کارو بکنی.")
        return
    try:
        member = await context.bot.get_chat_member(chat.id, target.id)
        if member.status in ("creator", "administrator"):
            await topic_reply(update.message, "نمی‌تونی روی ادمین یا مالک تلگرام این کارو انجام بدی.")
            return
        roledata = _group_role_data(db, chat.id)
        if action == "بن" and str(target.id) in roledata.get("special", []):
            await topic_reply(update.message, "⭐ این کاربر ویژه‌ست؛ اول با «بلو حذف ویژه» ویژه بودنش رو بردار.")
            return
        if action == "ادمین":
            db.setdefault("admins", [MAIN_OWNER_ID])
            if target.id not in db["admins"]:
                db["admins"].append(target.id)
                save_db(db)
            await topic_reply(update.message, f"{target.first_name} ادمین ربات شد.")
            return
        if action == "بن":
            if str(target.id) in _group_role_data(db, chat.id).get("special", []):
                await topic_reply(update.message, "⭐ این کاربر ویژه‌ست؛ اول با «بلو حذف ویژه» ویژه بودنش رو بردار.")
                return
            await context.bot.ban_chat_member(chat.id, target.id)
            await topic_reply(update.message, f"{target.first_name} بن شد.")
            return
        if action in ("آنْبن", "آنبن"):
            await context.bot.unban_chat_member(chat.id, target.id, only_if_banned=True)
            await topic_reply(update.message, f"{target.first_name} آنبن شد.")
            return
        if action == "سکوت":
            if len(words) >= 3 and words[2].startswith("@"):
                duration = words[3] if len(words) > 3 else None
            else:
                duration = words[2] if len(words) > 2 else None
            until = None
            if duration:
                m = re.fullmatch(r"(\d+)(m|h|d)", duration)
                if not m:
                    await topic_reply(update.message, "زمان رو مثل 10m یا 2h یا 1d بنویس.")
                    return
                from datetime import datetime, timedelta, timezone
                amount = int(m.group(1)); unit = m.group(2)
                delta = timedelta(minutes=amount) if unit == "m" else timedelta(hours=amount) if unit == "h" else timedelta(days=amount)
                until = datetime.now(timezone.utc) + delta
            await context.bot.restrict_chat_member(chat.id, target.id, permissions=__import__('telegram').ChatPermissions(can_send_messages=False), until_date=until)
            await topic_reply(update.message, f"{target.first_name} ساکت شد.")
            return
        if action == "رفع" and len(words) > 2 and words[2] == "سکوت":
            await context.bot.restrict_chat_member(chat.id, target.id, permissions=__import__('telegram').ChatPermissions(can_send_messages=True, can_send_audios=True, can_send_documents=True, can_send_photos=True, can_send_videos=True, can_send_video_notes=True, can_send_voice_notes=True, can_send_polls=True, can_send_other_messages=True, can_add_web_page_previews=True))
            await topic_reply(update.message, f"سکوت {target.first_name} برداشته شد.")
            return
    except Exception as e:
        await topic_reply(update.message, "انجام نشد؛ ربات باید ادمین گروه باشه و دسترسی بن و محدود کردن اعضا رو داشته باشه.")


# =========================
# اجرای ربات
# =========================


# =========================
# پروفایل اجتماعی، افتخارات و لقب‌های خودکار
# =========================

PROFILE_TEMPLATE_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAQDAwQDAwQEBAQFBQQFBwsHBwYGBw4KCggLEA4RERAOEA8SFBoWEhMYEw8QFh8XGBsb"
    "HR0dERYgIh8cIhocHRz/2wBDAQUFBQcGBw0HBw0cEhASHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwcHBwc"
    "HBwcHBwcHBz/wAARCATmBOYDASIAAhEBAxEB/8QAHQAAAAcBAQEAAAAAAAAAAAAAAQIDBAUGBwAICf/EAGgQAAECBAQDBQMHBAkP"
    "CgQBDQECAwAEBREGEiExB0FRCBMiYXEUMoEVI0JSkaHRFmKxwRckM3KSk5TS4Qk0Q0RFU1Rjc3SCg4SishglNUZVZJWzwvAmNnWj"
    "8VaF4idlpLTTGShHZsP/xAAbAQACAwEBAQAAAAAAAAAAAAACAwABBAUGB//EAEYRAAEDAgMEBwcCBAUDBAIDAQEAAgMEERIhMQUT"
    "QVEiYXGBkaHRFDJSscHh8AZCI1OS8RUzYnKiJEOCNLLS4lTCFiVEc//aAAwDAQACEQMRAD8A8t4QnXKbNNyheAUvxWSdEk8iY9oY"
    "QwK6OHZq89OqIW0p9LLgulKbHQmPDOHKiHZqXHdEpDibqJ3JO0fRPHk+xReCrinFFjJJtpSAbamwAj6zJWPFNBBCdXAdy8s+nBke"
    "940HmvIlZ4WzmI5WfrGGJiWn2UKUpdPS7aZRvsk+98IzXDM9WqNWlTSZt+VTIqu404SB+8Uk8usO5PGIpddmCXHmkhZKH2FWW2f1"
    "xd5qcZxfIrFaYClOizdWl02X5Z7b/GOsGsq5ccb74Tpp481nBfCzBKMjxWljh9gXjxhF2ewxUG6PjRlGZySWuyHlDkU9DyI+yPPF"
    "Lps5huanm5tpTFRl3wyttWhQoGGFQka3gWptzUtMKUhKrtTUuoj9Gxj0TgekU3j3hurVSdYXLVeisoVM1GWKe8eFibra+la246Rz"
    "Id1BVmWe4wnQ8L5ZHiOXEda0Pa7dYWHE0/mayPtB4klqtN0RhoftlmUT39vok8ow+PVUj2d5DitMTjtE4i0maq4OVEu+ktlYGgHr"
    "pGTcSeAmN+F0zkr1HcbllGyJtrxsr9FD9Bjzm3YJJqp27zA0HG3Yc/ALo7OkjZA1hOfHtWXQUws4yttRSpJB84RIjy72kGxXUBug"
    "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"
    "CB88rY4xdxNgvWSSNjYXvNgFqfCWj+y0d6fdSAqcX4CRrkTp95v9kXp1aScqTfkIZy3dSzLcuygIZbAQhI2AGgEMpuoCoy3cUx1P"
    "tLyyyHBs3Y+NXoB99o+zUlK2hpmQjPCPE8fNeAmkNVK6U8T4Dh5KiYyqfcYfWdnKtUVrHUst2SPgbCL9X6wby4dXklW0JbRbkpVr"
    "D47fCMXxzVkVeuLRLKJkpNAlmD1SndXxNzF5qsy5UMIMTjS860NNTAtzynxfYbx5/ZtfvKupLc8IFu69z4rrz0gEUOIWxE377W8g"
    "p57uqZR6i+rKZx5paAVEC6lC1h/75RnuPqNNqYpNU7hZLkq2zMBIvkcSLC/qLRYZqp0+bdo780y5NKdcW+yw2nMVC1ki3r+iLRSh"
    "Vn5hUzUHGmGFJyokWhcI81K5qjoV1NHtRrqe5tlYjO3G58bWWeKZ9HaU653vlfhYeHKyz3C3CmpVJSJqtJdpdNACruIs88DsEJPX"
    "6x0jS5KQkqTLGUpsqiWluaU6rX5qVuo/dEpOzT04Qt59x1YFrrUVG0MDdQN7gfWHKG7L2FT7Pbdou/mfpyWeqr5as9M5chp90ynp"
    "hbaUsSyFPzMzdttltVs/Uk/RQOZ57CM/xbVWcLU5eHaY6lc494qhMoFtT/Y09BFjxljlvDrbstJho1l9AQtaR+4oG1/Py+MYq46t"
    "5xTi1FS1ElSlG5J6x539R7XYxxghN36E/COI7Tx5BdXZNA5wEkgs3W3M8D2DhzOfJXPhglIxG48shKWZZa7nYRpmEUobw3IPnUzL"
    "jr3rdRJ+4RlWB3zKCvzN0BLVNc942uSQBbqdY0DEdWew7gGlMsJSl4yiGionVJWNSPO0F+n6lkFIHn9oeT3kehQ7VidLPgH7i0Du"
    "B9VR8WTCmsN0ZgqKjNPTE4ok9VZU/cIpF4dz1SmKgJdMw6VJl2w00nklI5QzjxG0qptTOXs0sAL9QA+a9DSwmKPCdbk+JunLSgG1"
    "AHfeAX3euYnbRIGt/OHNLkJiqPolJRrM6rxFRNgkDck8gOsI1SWElPvsCYame7VbvWjdK/MGAcC2EPtlomAjHhvmmZjgNY7eDqTl"
    "I6HY2teMIbfNNRRaxuPSOUvOSSAPSJebnFLw/TZX2ZltDbry++SPG6Tl949BbT1MQqjBzN3dhfgD4i6phxZo1z1gW5hxhxLjbikO"
    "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"
    "pRbcmOwWPZlZZA4HNKN6baEfpgQ8pRudfIQ1blFuBwodUAjcqOloSUxMJAOa4O1lbwJmc0e6isDxSlQOdtPXNEcYWUVgqSq4Ntbw"
    "nbSOfO7eOxWT2CwsgEGCYLaFEjSFAIiVP4MSo4glQlClmyvCPpabRCO6OuAj6atPiYl8LPdxWWVhRSQldiPSIhdytXUkn746L7ey"
    "sA5n6JA/zD2D6pOAgxEBaMNk1AQLCACR52g+XWOt5RWFS6Ty8+cdB7QFrnaKwq7ovIx2nT7YMR0gSnUafCBLVd0QpsggDQwQJHxh"
    "W0BlAtAlgUBRMsAUjmIPbpA5YmAKXSQFjr8IKRa4Nr9YWKYKBvoCOcBu+CK6S+FjAk+HKOep9YUUkFIFtucJnfKQIU6PDqrBuiWg"
    "FC9rbQopBO0cBrrCzGb2V3SSklFjfQwcXItc26QdwBStLAdOkBaw0ghHhJ5KXuiFJvBggqB0vBgNIOnw3tpFiIEqrpC2usdaFljN"
    "6wQpGtoAxEK7oloG2kGt9sdaJgUuiWttBo60dEw2UuutE9g1ikzGKaQzW0FVKdfS3MWUU2SdL3G1jEENYMNOWkRzbiyOKTdyNeRe"
    "x0K9l4i7PuHKjhWckKHISsjU1WWxNKKlHMNbFRJ8JjE6f2d8azNTRKzVPakpbNZyacfSpATfUi2qocYA7RWIMHyTFOn2G6vT2QEt"
    "h1ZS82nkAvmByv8AbF5nO1XIraKmcNTPfcguZSE/aNYzBszAQF7GSXYlc5s0h3ZGoAt8h8luU9WZHBGEHZiYeyyNKkwnMrdWVGVI"
    "9SQNPOPLnZ0xCyzxGmmZpaW3axLrQ3c2He5+8CfjqBFM4g8Wa9xCUhqdU3LU1tWZuSl75M31lE6qPr9kUdp9cu6h1pa23W1BSVoN"
    "lJI2IPIxcUBwm/FZNo7eY+silpx0Y/Pn5aL2zxs4WznECgyi6YpsVSnuKW226rKl5KhZSb8joCL9IxbA3Z6xVNYjknK1Iim02WeS"
    "66444kqWEm+VCQdSeuwh9hTtT1umSbUpXae1VsgyiZQvuniPztLKPnpE5N9q6VDSjKYZe763h72aSE387C8CGzMbhAW+efY9bMKu"
    "Z5DsrjPO3PI+RWtcXsQMYb4e4gmn1pCpiXXKsoJ99xwFIA62uT6Ax4KVoABrbSLjj3iVXOIs42/Vn0Bhm/cSrIytNX3IHM+ZimmN"
    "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"
    "2Q=="
)


RARITY = ["معمولی ⚪", "نادر 🔵", "حماسی 🟣", "افسانه‌ای 🟡", "سری 🔴"]

BADGE_GROUPS = [
    ("🎲 تاس‌های موفق", ["اولین شانس", "تاس‌باز", "خوش‌شانس", "دست گرم", "تاس‌کوب", "استاد تاس", "تاس‌شکن", "نابغه شانس", "سلطان تاس", "ماشین شانس", "افسانه تاس", "فرمانروای شانس", "تاس بی‌رقیب", "پدیده تاس", "اسطوره تاس"], "dice"),
    ("⭐ سطح فعالیت", ["تازه‌وارد", "عضو فعال", "همراه گروه", "بازیکن پرتلاش", "ستاره فعال", "چهره آشنا", "عضو ثابت", "انرژی بی‌پایان", "موتور گروه", "فعال حرفه‌ای", "ستون گروه", "افسانه فعالیت", "همیشه حاضر", "فرمانده فعالیت", "نماد پشتکار"], "activity"),
    ("❤️ محبوبیت و لایک", ["اولین لایک", "محبوب", "دوست‌داشتنی", "چهره محبوب", "ستاره گروه", "محبوب دل‌ها", "سوپراستار", "محبوب همگان", "اسطوره محبوبیت", "قلب آبی"], "likes"),
    ("👥 دوستان و روابط اجتماعی", ["اولین دوست", "اجتماعی", "رفیق‌یاب", "همراه خوب", "شبکه‌ساز", "دوست‌دار", "ستاره روابط", "یار وفادار", "اسطوره اجتماعی", "پیونددهنده"], "friends"),
    ("📅 حضور و فعالیت روزانه", ["روز اول", "سه روز همراه", "هفته‌نشین", "ده روز فعال", "دو هفته پایدار", "ماه‌رو", "حاضر همیشگی", "پیوسته", "وفادار", "افسانه حضور"], "days"),
    ("🏆 دستاوردهای ویژه", ["پروفایل‌دار", "بیو‌نویس", "چهره‌سازی", "نشان‌دار", "کلکسیونر", "دوست‌یاب حرفه‌ای", "محبوب ویژه", "بازیکن کامل", "قهرمان اجتماعی", "تمام‌عیار", "پروفایل درخشان", "کلکسیون کامل", "پیشگام", "قهرمان افتخارات", "اسطوره ویژه"], "special"),
    ("🕵️ افتخارات مخفی", ["سایه ناشناس", "رازدار", "شکارچی پنهان", "سایه‌رو", "معمای آبی", "ردپای نامرئی", "شب‌زنده‌دار", "رازگشا", "شبح گروه", "چشم پنهان", "افسانه مخفی", "سایه جاودان", "معمای حل‌نشده", "پادشاه ناشناخته", "فراتر از دید"], "hidden"),
    ("👑 نشان‌های افسانه‌ای", ["Shadow King", "The Emperor", "نامیرا", "سلطان آبی", "فرمانروای مطلق", "اسطوره جاودان", "پادشاه بی‌رقیب", "افسانه زنده", "اوج کمال", "Blue Lock Legend"], "legend"),
]

BADGE_DEFS = []
for group_name, names, metric in BADGE_GROUPS:
    for idx, name in enumerate(names, 1):
        BADGE_DEFS.append({
            "id": f"{metric}_{idx}", "name": name, "group": group_name,
            "metric": metric, "threshold": idx,
            "rarity": RARITY[0 if idx <= 3 else 1 if idx <= 6 else 2 if idx <= 10 else 3 if idx <= 13 else 4],
            "hidden": metric == "hidden"
        })
assert len(BADGE_DEFS) == 100

TITLE_GROUPS = [
    ("تاس", ["استاد تاس", "تاس‌شکن", "خوش‌شانس", "نابغه شانس", "ارباب تاس", "سلطان تاس", "جادوگر شانس", "فرمانروای تاس", "تاس بی‌رحم", "افسانه تاس", "شکارچی شانس", "مرد اعداد", "تاس طلایی", "توفان تاس", "اسطوره شانس"], "dice"),
    ("فعالیت", ["تازه‌وارد", "بازیکن فعال", "همیشه حاضر", "عضو وفادار", "موتور گروه", "ستاره فعال", "چهره آشنا", "پرتلاش", "قلب گروه", "نگهبان آبی", "فرمانده فعالیت", "افسانه ماندگار", "شعله خاموش‌نشدنی", "عضو افسانه‌ای", "نماد پشتکار"], "activity"),
    ("محبوبیت", ["محبوب", "ستاره گروه", "دوست‌داشتنی", "چهره مشهور", "محبوب دل‌ها", "سوپراستار", "قلب آبی", "ستاره جمع", "اسطوره اجتماعی", "محبوب بی‌رقیب"], "likes"),
    ("ارتباط", ["رفیق تازه", "دوست‌یاب", "یار وفادار", "همراه همیشگی", "شبکه‌ساز", "دوست‌دار", "پیونددهنده", "فرمانده رفاقت", "اسطوره دوستی", "ستون اتحاد"], "friends"),
    ("دستاورد ویژه", ["پروفایل‌ساز", "نویسنده بیو", "کلکسیونر", "نشان‌دار", "پیشگام", "بازیکن کامل", "چهره ماندگار", "قهرمان افتخارات", "تمام‌عیار", "استعداد ویژه", "فراتر از انتظار", "شخصیت برتر", "آیکون گروه", "نابغه اجتماعی", "قهرمان آبی"], "special"),
    ("کمیاب", ["شبح آبی", "سایه مرموز", "شکارچی شب", "روح آزاد", "افسانه کمیاب", "ستاره پنهان", "معمای آبی", "شبح بی‌صدا", "سایه جاودان", "پدیده نادر"], "rare"),
    ("مخفی", ["سایه ناشناس", "رازدار", "پادشاه ناشناخته", "ردپای نامرئی", "چشم پنهان", "شکارچی راز", "افسانه مخفی", "سایه‌رو", "معمای حل‌نشده", "فراتر از دید"], "hidden"),
    ("افسانه‌ای", ["Shadow King", "The Emperor", "نامیرا", "پادشاه آبی", "فرمانروای مطلق", "اسطوره جاودان", "Blue Lock Legend", "سلطان بی‌رقیب", "اوج کمال", "افسانه زنده", "پادشاه سایه‌ها", "فراتر از محدودیت", "امپراتور آبی", "قهرمان ابدی", "اسطوره نهایی"], "legend"),
]
TITLE_DEFS = []
for group, names, metric in TITLE_GROUPS:
    for i, name in enumerate(names, 1):
        TITLE_DEFS.append({"name": name, "metric": metric, "threshold": i * (2 if metric in ("dice", "activity") else 1), "group": group})
assert len(TITLE_DEFS) == 100


def _social_key(uid):
    return str(uid)


def _social_metrics(db, uid):
    key = _social_key(uid)
    prof = db.get("social_profiles", {}).get(key, {})
    activity = db.get("activity", {}).get(key, {})
    daily = db.get("daily_activity", {}).get(key, [])
    friends = db.get("social_friends", {}).get(key, [])
    likes = len(db.get("social_likes", {}).get(key, []))
    dice = int(db.get("dice_success", {}).get(key, 0) or 0)
    return {
        "dice": dice,
        "activity": int(activity.get("points", 0)),
        "likes": likes,
        "friends": len(friends),
        "days": len(set(daily)),
        "special": sum(bool(x) for x in [prof.get("photo_file_id"), prof.get("bio"), prof.get("featured_badge")]) + min(12, len(db.get("achievements", {}).get(key, []))),
        "hidden": int(activity.get("hidden_points", 0)),
        "legend": min(dice // 100, int(activity.get("points", 0)) // 100, len(set(daily)) // 10),
        "rare": min(10, dice // 15 + len(friends) // 3 + likes // 5),
    }


def track_social_activity(db, uid, user, chat_id):
    key = _social_key(uid)
    now = int(time.time())
    act = db.setdefault("activity", {}).setdefault(key, {"points": 0, "hidden_points": 0, "last_activity": 0})
    if now - int(act.get("last_activity", 0)) >= 60:
        act["points"] = int(act.get("points", 0)) + 1
        act["hidden_points"] = int(act.get("hidden_points", 0)) + (1 if now % 7 == 0 else 0)
        act["last_activity"] = now
    from datetime import datetime, timezone
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    days = db.setdefault("daily_activity", {}).setdefault(key, [])
    if day not in days:
        days.append(day)
        del days[:-400]
    prof = db.setdefault("social_profiles", {}).setdefault(key, {})
    prof["first_name"] = user.first_name or "بازیکن"
    prof["username"] = user.username
    prof["last_seen"] = now


async def refresh_user_achievements(db, uid):
    key = _social_key(uid)
    earned = db.setdefault("achievements", {}).setdefault(key, [])
    metrics = _social_metrics(db, uid)
    now = int(time.time())
    dates = db.setdefault("achievement_dates", {}).setdefault(key, {})
    for badge in BADGE_DEFS:
        if badge["id"] in earned:
            continue
        if metrics.get(badge["metric"], 0) >= badge["threshold"]:
            earned.append(badge["id"])
            dates[badge["id"]] = now
    db["achievements"][key] = earned
    # لقب‌ها خودکارند؛ آخرین سطح واجدشرایط جای لقب قبلی را می‌گیرد.
    update_auto_title(db, uid)


def update_auto_title(db, uid):
    metrics = _social_metrics(db, uid)
    eligible = [t for t in TITLE_DEFS if metrics.get(t["metric"], 0) >= t["threshold"]]
    if not eligible:
        return
    # انتخاب آخرین مرحله بازشده از گروه‌ها؛ تکرار عنوان قبلی مجاز نیست.
    selected = eligible[-1]["name"]
    data = db.setdefault("titles", {}).setdefault(str(uid), {})
    old = data.get("auto_title")
    if old != selected:
        history = data.setdefault("title_history", [])
        if old and old not in history:
            history.append(old)
        data["auto_title"] = selected
        data["title"] = selected


def _font(size, bold=False):
    """Load a bundled Persian font first, then use safe system fallbacks."""
    from PIL import ImageFont
    here = os.path.dirname(os.path.abspath(__file__))
    filename = "NotoNaskhArabic-Bold.ttf" if bold else "NotoNaskhArabic-Regular.ttf"
    paths = [
        os.path.join(here, filename),
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf" if bold else "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _rtl_text(draw, xy, text, font, fill, anchor="ra", **kwargs):
    """Render connected Persian RTL text without requiring Pillow/libraqm."""
    value = str(text)
    opts = dict(anchor=anchor)
    opts.update(kwargs)
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        value = get_display(arabic_reshaper.reshape(value))
    except Exception:
        # If optional shaping packages are unavailable, still avoid unsupported
        # direction/language arguments that crash Pillow builds without libraqm.
        pass
    draw.text(xy, value, font=font, fill=fill, **opts)


def _wrap_fa(text, max_chars=34, max_lines=3):
    words = str(text or "").split()
    lines, line = [], ""
    for word in words:
        candidate = (line + " " + word).strip()
        if len(candidate) > max_chars and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:max(1, max_chars - 1)] + "…"
    return lines


async def render_profile_card(context, user_id, db):
    """Render a fresh neon Blue Lock profile card with correctly shaped Persian text."""
    from PIL import Image, ImageDraw, ImageOps
    from io import BytesIO

    W, H = 1248, 1248
    base = Image.new("RGB", (W, H), (3, 8, 24))
    px = base.load()
    for y in range(H):
        for x in range(W):
            glow = max(0, 1 - abs(x - (W * 0.52)) / (W * 0.8))
            px[x, y] = (3, int(9 + 12 * glow), int(27 + 32 * glow))
    draw = ImageDraw.Draw(base)
    # Advanced angular neon frame and panels
    draw.rounded_rectangle((18, 18, W-18, H-18), 42, outline=(20, 118, 255), width=7)
    draw.polygon([(18, 520), (160, 470), (1080, 470), (1230, 520), (1230, 560), (18, 560)], fill=(5, 25, 62))
    draw.text((W//2, 515), "BLUE LOCK  •  PLAYER PROFILE", font=_font(48, True), fill=(220, 240, 255), anchor="mm")

    key = str(user_id)
    prof = db.get("social_profiles", {}).get(key, {})
    try:
        user = await context.bot.get_chat(user_id)
        name = user.first_name or prof.get("first_name") or "بازیکن"
        username = user.username
    except Exception:
        name = prof.get("first_name") or "بازیکن"
        username = prof.get("username")
    metrics = _social_metrics(db, user_id)
    title_data = db.get("titles", {}).get(key, {})
    title = title_data.get("auto_title") or title_data.get("title") or "بدون لقب"
    earned = db.get("achievements", {}).get(key, [])
    badge = next((b for b in BADGE_DEFS if b["id"] == prof.get("featured_badge")), None)
    badge_name = badge["name"] if badge else "انتخاب نشده"
    likes = len(db.get("social_likes", {}).get(key, []))
    friends = len(db.get("social_friends", {}).get(key, []))

    # Avatar
    draw.rounded_rectangle((300, 65, 948, 465), 34, fill=(5, 20, 48), outline=(25, 135, 255), width=8)
    avatar = None
    if prof.get("photo_file_id"):
        try:
            tgfile = await context.bot.get_file(prof["photo_file_id"])
            raw = BytesIO()
            await tgfile.download_to_memory(out=raw)
            raw.seek(0)
            avatar = Image.open(raw).convert("RGB")
        except Exception:
            avatar = None
    if avatar:
        avatar = ImageOps.fit(avatar, (624, 380), method=Image.Resampling.LANCZOS)
        base.paste(avatar, (312, 75))
        draw = ImageDraw.Draw(base)
    else:
        draw.ellipse((500, 130, 748, 378), fill=(7, 37, 88), outline=(30, 140, 255), width=9)
        draw.text((624, 255), "BL", font=_font(92, True), fill=(185, 220, 255), anchor="mm")

    # Main information panel
    draw.rounded_rectangle((45, 585, 1203, 1185), 34, fill=(4, 13, 36), outline=(24, 115, 245), width=5)
    draw.line((624, 615, 624, 1150), fill=(27, 105, 205), width=3)
    _rtl_text(draw, (585, 635), str(name)[:28], _font(48, True), (245, 250, 255))
    if username:
        draw.text((585, 695), "@" + str(username)[:30], font=_font(24), fill=(115, 180, 255), anchor="ra")
    _rtl_text(draw, (585, 775), f"لقب: {title}", _font(30, True), (205, 145, 255))
    _rtl_text(draw, (585, 840), f"سطح فعالیت: {metrics.get('activity', 0) // 25 + 1}", _font(29, True), (100, 200, 255))
    _rtl_text(draw, (585, 905), f"تاس‌های موفق: {metrics.get('dice', 0)}", _font(29, True), (245, 245, 255))
    _rtl_text(draw, (585, 970), f"دوستان: {friends}", _font(29, True), (100, 200, 255))
    _rtl_text(draw, (585, 1035), f"افتخارات: {len(earned)} از ۱۰۰", _font(27, True), (255, 205, 95))
    _rtl_text(draw, (1160, 650), f"نشان منتخب: {badge_name}", _font(28, True), (95, 195, 255))
    _rtl_text(draw, (1160, 725), "بیوگرافی", _font(29, True), (95, 195, 255))
    bio = prof.get("bio") or "هنوز بیوگرافی تنظیم نشده است."
    for i, line in enumerate(_wrap_fa(bio, 34, 4)):
        _rtl_text(draw, (1160, 785 + i * 48), line, _font(26), (240, 245, 255))
    _rtl_text(draw, (1160, 1055), f"لایک‌ها: {likes}", _font(30, True), (255, 110, 165))
    draw.text((624, 1145), "EGO  •  STRATEGY  •  VICTORY", font=_font(23, True), fill=(70, 145, 235), anchor="mm")

    out = BytesIO()
    base.save(out, format="JPEG", quality=94, optimize=True)
    out.seek(0)
    out.name = "blue_lock_player_profile.jpg"
    return out

async def send_social_profile(update, context, user_id):
    db = load_db()
    await refresh_user_achievements(db, user_id)
    save_db(db)
    photo = await render_profile_card(context, user_id, db)
    likes = len(db.get("social_likes", {}).get(str(user_id), []))
    viewer = update.effective_user.id
    already = str(viewer) in db.get("social_likes", {}).get(str(user_id), [])
    keyboard = [
        [InlineKeyboardButton("👥 مشاهده دوستان", callback_data=f"social:friends:{user_id}")],
        [InlineKeyboardButton("🏆 تالار افتخارات", callback_data=f"social:badges:{user_id}:0:earned"),
         InlineKeyboardButton("❤️ لایک کردن" if not already and viewer != user_id else "❤️ لایک شده", callback_data=f"social:like:{user_id}")],
    ]
    await context.bot.send_photo(
        chat_id=update.effective_chat.id, photo=photo,
        caption="👤 پروفایل بازیکن | بیوگرافی: بلو بیو متن",
        reply_markup=InlineKeyboardMarkup(keyboard),
        message_thread_id=getattr(update.effective_message, "message_thread_id", None)
    )


async def change_friendship(update, db, uid, target_id, add):
    key, other = str(uid), str(target_id)
    friends = db.setdefault("social_friends", {})
    mine = friends.setdefault(key, [])
    theirs = friends.setdefault(other, [])
    if add:
        if other in mine:
            await topic_reply(update.message, "این کاربر از قبل توی لیست دوستاته.")
            return
        mine.append(other); theirs.append(key)
        reply = "🤝 دوستی ثبت شد؛ هر دو نفر در لیست دوستان هم قرار گرفتید."
    else:
        if other not in mine:
            await topic_reply(update.message, "این کاربر توی لیست دوستانت نیست.")
            return
        mine.remove(other)
        if key in theirs: theirs.remove(key)
        reply = "دوستی حذف شد."
    await refresh_user_achievements(db, uid)
    await refresh_user_achievements(db, target_id)
    save_db(db)
    await topic_reply(update.message, reply)


async def send_friends_list(update, context, user_id):
    db = load_db()
    ids = db.get("social_friends", {}).get(str(user_id), [])
    if not ids:
        await topic_reply(update.effective_message, "هنوز دوستی ثبت نکردی.")
        return
    lines = ["👥 دوستان:"]
    for fid in ids[:50]:
        p = db.get("social_profiles", {}).get(str(fid), {})
        nm = p.get("first_name") or f"کاربر {fid}"
        lines.append(f"• {html.escape(nm)}")
    await topic_reply(update.effective_message, "\n".join(lines), parse_mode="HTML")


async def send_achievement_page(update, context, user_id, page, mode):
    db = load_db()
    await refresh_user_achievements(db, user_id)
    save_db(db)
    earned = set(db.get("achievements", {}).get(str(user_id), []))
    visible = [b for b in BADGE_DEFS if (b["id"] in earned if mode == "earned" else b["id"] not in earned and not b["hidden"])]
    page_size = 10
    pages = max(1, (len(visible) + page_size - 1) // page_size)
    page = max(0, min(page, pages - 1))
    chunk = visible[page * page_size:(page + 1) * page_size]
    lines = [f"🏆 تالار افتخارات • {len(earned)}/100", "🎖 نشان‌های کسب‌شده" if mode == "earned" else "🔒 افتخارات قفل‌شده", ""]
    for b in chunk:
        if mode == "earned":
            from datetime import datetime
            stamp = db.get("achievement_dates", {}).get(str(user_id), {}).get(b["id"])
            date_text = datetime.fromtimestamp(stamp).strftime("%Y-%m-%d") if stamp else "تاریخ نامشخص"
            lines.append(f"{b['rarity']}  {b['name']} — {date_text}")
        else:
            lines.append(f"{b['rarity']}  {b['name']}")
    if not chunk: lines.append("هنوز موردی در این بخش وجود نداره.")
    rows = []
    nav = []
    if page > 0: nav.append(InlineKeyboardButton("⬅️ قبلی", callback_data=f"social:badges:{user_id}:{page-1}:{mode}"))
    if page + 1 < pages: nav.append(InlineKeyboardButton("بعدی ➡️", callback_data=f"social:badges:{user_id}:{page+1}:{mode}"))
    if nav: rows.append(nav)
    rows.append([InlineKeyboardButton("🎖 نشان‌های من", callback_data=f"social:badges:{user_id}:0:earned"),
                 InlineKeyboardButton("🔒 قفل‌شده‌ها", callback_data=f"social:badges:{user_id}:0:locked")])
    rows.append([InlineKeyboardButton("👥 بازیکنان برتر", callback_data="social:leaders:0")])
    rows.append([InlineKeyboardButton("⭐ انتخاب نشان منتخب", callback_data=f"social:pick:{user_id}")])
    markup = InlineKeyboardMarkup(rows)
    query = getattr(update, "callback_query", None)
    if query and query.message:
        try:
            await query.message.edit_text("\n".join(lines), reply_markup=markup)
        except Exception as exc:
            if "message is not modified" not in str(exc).lower():
                raise
    else:
        await topic_reply(update.effective_message, "\n".join(lines), reply_markup=markup)


async def send_badge_picker(update, context, user_id):
    db = load_db()
    earned = set(db.get("achievements", {}).get(str(user_id), []))
    badges = [b for b in BADGE_DEFS if b["id"] in earned]
    if not badges:
        await topic_reply(update.effective_message, "هنوز نشانی نگرفتی؛ با فعالیت در بات افتخاراتت باز می‌شن.")
        return
    rows = []
    for b in badges[:50]:
        rows.append([InlineKeyboardButton(f"{b['name']} {b['rarity']}", callback_data=f"social:setbadge:{user_id}:{b['id']}")])
    await topic_reply(update.effective_message, "یکی از نشان‌هایی که واقعاً کسب کردی انتخاب کن:", reply_markup=InlineKeyboardMarkup(rows))


async def social_callback(update, context):
    q = update.callback_query
    parts = q.data.split(":")
    action = parts[1]
    db = load_db()
    if action == "like":
        target = int(parts[2]); actor = q.from_user.id
        if actor == target:
            await q.answer("نمی‌تونی خودت رو لایک کنی.", show_alert=True); return
        likes = db.setdefault("social_likes", {}).setdefault(str(target), [])
        if str(actor) in likes:
            await q.answer("قبلاً این بازیکن رو لایک کردی.", show_alert=True); return
        likes.append(str(actor))
        await refresh_user_achievements(db, target)
        save_db(db)
        await q.answer("لایک ثبت شد ❤️")
        # کارت با آمار جدید دوباره ارسال می‌شود.
        fake_update = update
        await send_social_profile(fake_update, context, target)
        return
    if action == "friends":
        await q.answer()
        target = int(parts[2])
        ids = db.get("social_friends", {}).get(str(target), [])
        lines = ["👥 دوستان این بازیکن:"]
        for fid in ids[:50]:
            name = db.get("social_profiles", {}).get(str(fid), {}).get("first_name", f"کاربر {fid}")
            lines.append("• " + html.escape(name))
        await q.message.reply_text("\n".join(lines), parse_mode="HTML")
        return
    if action == "badges":
        await q.answer()
        await send_achievement_page(update, context, int(parts[2]), int(parts[3]), parts[4])
        return
    if action == "pick":
        await q.answer()
        await send_badge_picker(update, context, int(parts[2]))
        return
    if action == "setbadge":
        target = int(parts[2]); badge_id = parts[3]
        if q.from_user.id != target:
            await q.answer("فقط صاحب پروفایل می‌تونه نشان منتخب رو عوض کنه.", show_alert=True); return
        if badge_id not in db.get("achievements", {}).get(str(target), []):
            await q.answer("این نشان رو هنوز کسب نکردی.", show_alert=True); return
        db.setdefault("social_profiles", {}).setdefault(str(target), {})["featured_badge"] = badge_id
        await refresh_user_achievements(db, target); save_db(db)
        await q.answer("نشان منتخب تغییر کرد.")
        await q.message.reply_text("⭐ نشان منتخب پروفایلت به‌روزرسانی شد.")
        return
    if action == "leaders":
        await q.answer()
        scores = []
        for uid, badges in db.get("achievements", {}).items():
            prof = db.get("social_profiles", {}).get(uid, {})
            scores.append((len(badges), prof.get("first_name", f"کاربر {uid}")))
        scores.sort(reverse=True)
        text = "👑 بازیکنان برتر بر اساس تعداد افتخار\n\n" + "\n".join(f"{i+1}. {html.escape(n)} — {c} نشان" for i,(c,n) in enumerate(scores[:15]))
        await q.message.reply_text(text, parse_mode="HTML")
        return


async def bot_access_guard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user:
        return
    db = load_db()
    if str(user.id) in db.get("bot_bans", {}) or str(user.id) in db.get("bot_mutes", {}):
        from telegram.ext import ApplicationHandlerStop
        raise ApplicationHandlerStop



# ================= BLUE LOCK WORLD - مستقل از اقتصاد اصلی =================
# دیتابیس WORLD کاملاً جدا از اقتصاد و قدرت بازی اصلی است.
WORLD_DB_FILE = "/app/data/blue_world_game.json"
WORLD_START_COINS = 500
WORLD_DAILY_REWARD = 250
WORLD_PULL_COST = 20000
WORLD_CLAIM_SECONDS = 300
WORLD_OFFLINE_INCOME_CAP = 100_000
WORLD_EXCLUSIVE_CLAIM_SECONDS = 180
WORLD_EXCLUSIVE_INCOME_CAP = 300_000

def world_claim_settings(active_card):
    """Return claim cooldown and pending-income cap for the active card."""
    card = next((c for c in WORLD_CARDS if c[0] == active_card), None)
    if card and card[1] == "Exclusive":
        return WORLD_EXCLUSIVE_CLAIM_SECONDS, WORLD_EXCLUSIVE_INCOME_CAP
    return WORLD_CLAIM_SECONDS, WORLD_OFFLINE_INCOME_CAP

def world_collect_ego(player, active_card, now=None):
    """Accumulate per-second EGO up to the active card's pending-balance cap.

    Exclusive cards use a 3-minute claim cooldown and 300,000 pending cap.
    All other rarities retain the standard 5-minute cooldown and 100,000 cap.
    The cap is a stored-balance ceiling, never a fixed payout.
    """
    now = int(now if now is not None else time.time())
    claim_seconds, income_cap = world_claim_settings(active_card)
    rate_per_second = max(0, int(world_card_income(player, active_card)))

    last_claim = int(player.get("last_ego_claim", 0) or 0)
    last_update = int(player.get("last_ego_update", 0) or 0)
    pending = max(0, int(player.get("pending_ego", 0) or 0))

    # New players receive only their first five-minute earning window.
    if last_claim <= 0:
        last_claim = now - claim_seconds
        last_update = last_claim
        player["last_ego_claim"] = last_claim

    if last_update <= 0:
        last_update = last_claim

    # Accrue only the unfilled portion of the 100k pending balance.
    elapsed = max(0, now - last_update)
    room = max(0, income_cap - pending)
    if rate_per_second > 0 and elapsed > 0 and room > 0:
        accrued = min(room, rate_per_second * elapsed)
        pending += accrued

    # Move the clock to now even at cap: time spent capped is discarded,
    # not banked for a later oversized payout.
    player["pending_ego"] = min(income_cap, pending)
    player["last_ego_update"] = now

    claim_wait = max(0, claim_seconds - max(0, now - last_claim))
    if claim_wait > 0:
        return 0, claim_wait

    gain = int(player["pending_ego"])
    if gain <= 0:
        return 0, claim_seconds

    # Pay the actual accumulated amount, then restart accumulation.
    player["pending_ego"] = 0
    player["last_ego_claim"] = now
    player["last_ego_update"] = now
    return gain, 0

WORLD_UPGRADE_MAX = 10  # سطح فعلی کارت؛ سیستم قدیمی و مستقل باقی می‌ماند

# Power Rank مستقل از Level است و فقط با تکه‌کارت ارتقا می‌گیرد.
WORLD_POWER_RANK_MAX = 10
WORLD_POWER_RANK_BADGES = {1: "⚪ D", 2: "🟢 C", 3: "🔵 B", 4: "🟣 A", 5: "🟡 S",
                           6: "🟠 SS", 7: "🔴 SSS", 8: "💎 EX", 9: "👑 LEGEND", 10: "🌌 GOD"}
# هزینه ارتقای Power Rank؛ از ۲۰ تکه شروع می‌شود و مجموع مسیر تا GOD برابر ۲۰۰۰ است.
WORLD_POWER_RANK_SHARD_COST = {2: 20, 3: 40, 4: 70, 5: 110, 6: 160, 7: 230, 8: 320, 9: 450, 10: 600}
WORLD_POWER_RANK_BONUS = {1: 0.00, 2: 0.02, 3: 0.04, 4: 0.06, 5: 0.09,
                          6: 0.12, 7: 0.15, 8: 0.19, 9: 0.23, 10: 0.30}

# هر کارت فقط یک بار در هر رنک اصلی ثبت شده؛ نسخه‌های ویژه کارت مستقل‌اند.
WORLD_CARDS = [
    # COMMON
    ("Yoichi Isagi", "Common", "⚽"), ("Rensuke Kunigami", "Common", "🔥"),
    ("Jingo Raichi", "Common", "🛡️"), ("Gurimu Igarashi", "Common", "🙏"),
    ("Okuhito Iemon", "Common", "🧤"), ("Yudai Imamura", "Common", "💈"),
    ("Asahi Naruhaya", "Common", "👟"), ("Wataru Kuon", "Common", "🪽"),
    ("Junichi Wanima", "Common", "🐊"), ("Keisuke Wanima", "Common", "🐊"),
    ("Hibiki Okawa", "Common", "🎯"), ("Kairu Saramadara", "Common", "⚡"),
    ("Taiga Tsunzaki", "Common", "💥"), ("Ryosuke Kira", "Common", "⭐"),
    # RARE
    ("Gin Gagamaru", "Rare", "🧤"), ("Hyoma Chigiri", "Rare", "💨"),
    ("Meguru Bachira", "Rare", "🐝"), ("Ikki Niko", "Rare", "👁️"),
    ("Zantetsu Tsurugi", "Rare", "🚀"), ("Kenyu Yukimiya", "Rare", "🕶️"),
    ("Jin Kiyora", "Rare", "🃏"), ("Ranze Kurona", "Rare", "🦈"),
    ("Nijiro Nanase", "Rare", "🌈"), ("Aoshi Tokimitsu", "Rare", "💪"),
    ("Shuto Sendou", "Rare", "🎬"), ("Gen Fukaku", "Rare", "🧤"),
    ("Jyubei Aryu", "Rare", "✨"), ("Reiji Hiiragi", "Rare", "♟️"),
    # EPIC (Reo intentionally Epic)
    ("Reo Mikage", "Epic", "💎"), ("Oliver Aiku", "Epic", "🐍"),
    ("Tabito Karasu", "Epic", "🖤"), ("Alexis Ness", "Epic", "🪄"),
    ("Eita Otoya", "Epic", "🥷"), ("Hiori Yo", "Epic", "🎮"),
    ("Teppei Neru", "Epic", "⚡"), ("Hajime Nishioka", "Epic", "🌟"),
    ("Miroku Darai", "Epic", "🛡️"), ("Tatsuki Wakatsuki", "Epic", "🔥"),
    ("Kenyu Yukimiya", "Epic", "🕶️"),
    # LEGENDARY
    ("Rin Itoshi", "Legendary", "❄️"), ("Sae Itoshi", "Legendary", "🎩"),
    ("Shoei Barou", "Legendary", "👑"), ("Ryusei Shidou", "Legendary", "💥"),
    ("Don Lorenzo", "Legendary", "💀"), ("Agi", "Legendary", "🧪"),
    ("Charles Chevalier", "Legendary", "🎭"),
    # MYTHIC
    ("Michael Kaiser", "Mythic", "🌹"), ("Noel Noa", "Mythic", "🐐"),
    ("Chris Prince", "Mythic", "💪"), ("Lavinho", "Mythic", "🕺"),
    ("Pablo Cavasoz", "Mythic", "🎨"), ("Leonardo Luna", "Mythic", "🌙"),
    ("Dada Silva", "Mythic", "🦍"), ("Adam Blake", "Mythic", "🎯"),
    # MASTER: coaches / master strikers including Julian Loki
    ("Marc Snuffy", "Master", "♟️"), ("Julian Loki", "Master", "⚡"),
    ("Noel Noa - Master", "Master", "🐐"), ("Chris Prince - Master", "Master", "💪"),
    ("Lavinho - Master", "Master", "🕺"),
    # EXCLUSIVE: special alternate editions, not duplicate base cards
    ("Kaiser - Kaiser Impact", "Exclusive", "🌌"),
    ("Isagi - Meta Vision", "Exclusive", "👁️"),
    ("Rin - Destroyer", "Exclusive", "❄️"),
    ("Barou - King Awakening", "Exclusive", "👑"),
    ("Bachira - Monster", "Exclusive", "🐝"),
    ("Nagi - Awakening", "Exclusive", "🌀"),
    ("Sae - World Class", "Exclusive", "🎩"),
    ("Loki - Godspeed", "Exclusive", "⚡"),
    ("Shidou - Demon Mode", "Exclusive", "💥"),
    ("Reo - Copy Mode", "Exclusive", "💎"),
    ("Chigiri - Golden Speed", "Exclusive", "💨"),
    ("Kunigami - Wild Card", "Exclusive", "🔥"),
]
WORLD_RARITY_WEIGHT = [
    ("Common", 43), ("Rare", 27), ("Epic", 16),
    ("Legendary", 8), ("Mythic", 4), ("Master", 1.7), ("Exclusive", 0.3)
]
WORLD_INCOME = {"Common": 5, "Rare": 10, "Epic": 20, "Legendary": 35,
                "Mythic": 60, "Master": 100, "Exclusive": 150}
WORLD_UPGRADE_COST = {"Common": 100, "Rare": 180, "Epic": 300,
                      "Legendary": 500, "Mythic": 800, "Master": 1200, "Exclusive": 1800}
WORLD_RANK_EMOJI = {"Common":"⚪", "Rare":"🔵", "Epic":"🟣", "Legendary":"🟡",
                    "Mythic":"🔴", "Master":"👑", "Exclusive":"🌌"}


# توانایی‌ها فقط در BLUE LOCK WORLD استفاده می‌شوند؛ هیچ تغییری در اقتصاد اصلی نمی‌دهند.
WORLD_ABILITY_MAP = {
    "Yoichi Isagi": ["Direct Shot", "Off-ball Movement", "Spatial Awareness"],
    "Isagi - Meta Vision": ["Meta Vision", "Direct Shot", "Two-Gun Volley"],
    "Rensuke Kunigami": ["Power Shot", "Physical Duel", "Left-Foot Finish"],
    "Jingo Raichi": ["Man Marking", "Stamina Press", "Ball Shield"],
    "Gin Gagamaru": ["Beast Reflex", "Acrobatic Save", "Long Throw"],
    "Hyoma Chigiri": ["Golden Speed", "Speed Dribble", "Cross Run"],
    "Chigiri - Golden Speed": ["Golden Speed", "Blazing Run", "Cut-in"],
    "Meguru Bachira": ["Monster Dribble", "Bee Shot", "Creative Pass"],
    "Bachira - Monster": ["Monster Dribble", "Ginga-style Feint", "Bee Shot"],
    "Reo Mikage": ["Copy Technique", "Versatile Pass", "Adaptive Control"],
    "Reo - Copy Mode": ["Copy Technique", "Adaptive Control", "Switch Play"],
    "Oliver Aiku": ["Predator Eye", "Man Marking", "Interception"],
    "Tabito Karasu": ["Feint Control", "Ball Retention", "Pressure Trap"],
    "Alexis Ness": ["Magical Pass", "Curve Pass", "Combination Play"],
    "Rin Itoshi": ["Puppet Control", "Precision Shot", "Destroyer Flow"],
    "Rin - Destroyer": ["Destroyer Flow", "Precision Shot", "Counter Press"],
    "Sae Itoshi": ["Elite Pass", "Midfield Control", "First Touch"],
    "Shoei Barou": ["Predator Eye", "King's Shot", "Chop Dribble"],
    "Barou - King Awakening": ["King's Shot", "Predator Eye", "Chop Dribble"],
    "Ryusei Shidou": ["Explosive Volley", "Acrobatic Finish", "Penalty Area Instinct"],
    "Michael Kaiser": ["Kaiser Impact", "Predator Eye", "Off-ball Run"],
    "Kaiser - Kaiser Impact": ["Kaiser Impact", "Magnus Curve", "Predator Eye"],
    "Julian Loki": ["Godspeed", "Explosive Acceleration", "Quick Counter"],
    "Loki - Godspeed": ["Godspeed", "Explosive Acceleration", "Quick Counter"],
    "Marc Snuffy": ["Tactical Adaptation", "Team Formation", "Precision Pass"],
    "Noel Noa": ["Ambidextrous Shot", "Direct Finish", "Balanced Control"],
    "Noel Noa - Master": ["Ambidextrous Shot", "Direct Finish", "Balanced Control"],
    "Chris Prince": ["Perfect Physicality", "Power Shot", "Aerial Duel"],
    "Chris Prince - Master": ["Perfect Physicality", "Power Shot", "Aerial Duel"],
    "Lavinho": ["Street Dribble", "Elastic Feint", "Creative Finish"],
    "Lavinho - Master": ["Street Dribble", "Elastic Feint", "Creative Finish"],
    "Nagi - Awakening": ["Trapping", "Five-Stage Fake Volley", "First-Touch Finish"],
    "Sae - World Class": ["Elite Pass", "Midfield Control", "First Touch"],
    "Shidou - Demon Mode": ["Explosive Volley", "Acrobatic Finish", "Penalty Area Instinct"],
}
WORLD_DEFAULT_ABILITIES = ["Pass", "Dribble", "Shot", "Defense", "Block"]


def world_abilities(name, data=None):
    # نام‌های سفارشی Abilityها در دیتابیس WORLD ذخیره می‌شوند.
    if data is None:
        data = world_load()
    base = list(WORLD_ABILITY_MAP.get(name, WORLD_DEFAULT_ABILITIES))
    overrides = data.get("ability_names", {}).get(name, {})
    return [overrides.get(item, item) for item in base]


def world_match_view(match):
    return (f"⚽ EGO MATCH | {match['id']}\n"
            f"🔵 {match['names'][0]}  {match['score'][0]} - {match['score'][1]}  {match['names'][1]} 🔴\n"
            f"🎯 مالک توپ: {match['names'][match['possession']]}\n"
            f"🔁 نوبت: {match['names'][match['turn']]}\n"
            + ("🛑 وضعیت: فرصت قطع پاس برای حریف\nحرکت مجاز: interception (با Ability قطع پاس)" if match.get("pending_interception") else "حرکت مجاز: pass / dribble / shot / defense / block"))


def world_round_robin(ids):
    rounds=[]; pool=list(ids)
    if len(pool)%2: pool.append(None)
    n=len(pool)
    for _ in range(n-1):
        games=[]
        for i in range(n//2):
            a,b=pool[i],pool[n-1-i]
            if a is not None and b is not None: games.append([a,b,None])
        rounds.append(games)
        pool=[pool[0]]+[pool[-1]]+pool[1:-1]
    return rounds


def world_owner(user):
    return bool(user and user.id == MAIN_OWNER_ID)


async def world_extra_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg, user = update.effective_message, update.effective_user
    if not msg or not msg.text or not user:
        return False
    cmd = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", msg.text).strip())
    low = cmd.casefold()
    if not low.startswith("بلو"):
        return False
    data = world_load(); player = world_player(data, user)

    # حذف ماژول‌های درخواستی از EGO WORLD: لیگ، World Boss و Clan War.
    removed_world_prefixes = (
        "بلو اگو لیگ ", "بلو باس", "بلو world boss", "بلو ورلد باس",
        "بلو حمله باس ", "بلو تیم وار ", "بلو پذیرش تیم وار ",
        "بلو رد تیم وار ", "بلو امتیاز تیم وار ", "بلو پایان تیم وار ",
    )
    if low.startswith(removed_world_prefixes):
        await msg.reply_text("این قابلیت طبق تنظیمات جدید از EGO WORLD حذف شده است.")
        return True

    # --- GLOBAL MARKET: خرید، فروش و مبادله امن کارت‌ها ---
    market = data.setdefault("market", {})
    trades = data.setdefault("card_trades", {})
    if low in ("بلو بازار", "بلو گلوبال مارکت", "بلو global market"):
        open_items = [(lid, item) for lid, item in market.items() if item.get("status") == "open"]
        open_items.sort(key=lambda pair: int(pair[1].get("created", 0)), reverse=True)
        if not open_items:
            await msg.reply_text("🌐 GLOBAL MARKET\nفعلاً آگهی فروشی وجود نداره.\nبرای فروش: بلو فروش کارت اسم کارت قیمت")
        else:
            lines = ["🌐 GLOBAL MARKET | آگهی‌های فعال"]
            for lid, item in open_items[:25]:
                lines.append(f"\n🆔 {lid} | 🃏 {item['card']}\n👤 {html.escape(item.get('seller_name','بازیکن'))} | 💰 {int(item['price']):,} اگو\nخرید: بلو خرید کارت {lid}")
            lines.append("\nفروش: بلو فروش کارت اسم دقیق کارت قیمت")
            await msg.reply_text("\n".join(lines))
        return True
    if low.startswith("بلو فروش کارت "):
        match = re.fullmatch(r"بلو فروش کارت (.+) (\d+)", cmd, flags=re.IGNORECASE)
        if not match:
            await msg.reply_text("فرمت: بلو فروش کارت اسم دقیق کارت قیمت\nمثال: بلو فروش کارت Isagi Yoichi 500")
            return True
        card_name, price_text = match.group(1).strip(), match.group(2)
        price = int(price_text)
        if price < 1 or price > 10_000_000:
            await msg.reply_text("قیمت باید بین ۱ تا ۱۰٬۰۰۰٬۰۰۰ اگو باشه.")
            return True
        if card_name not in player.get("cards", {}) or player["cards"].get(card_name, 0) < 1:
            await msg.reply_text("این کارت رو در کلکسیونت نداری.")
            return True
        # یک نسخه کارت برای آگهی رزرو می‌شود؛ تا زمان لغو/فروش قابل خرج‌کردن نیست.
        listed_reserved = sum(1 for x in market.values() if x.get("status") == "open" and x.get("seller_id") == str(user.id) and x.get("card") == card_name)
        trade_reserved = sum(1 for x in trades.values() if x.get("status") == "pending" and ((x.get("from_id") == str(user.id) and x.get("give_card") == card_name) or (x.get("to_id") == str(user.id) and x.get("want_card") == card_name)))
        reserved = listed_reserved + trade_reserved
        if reserved >= player["cards"].get(card_name, 0):
            await msg.reply_text("تمام نسخه‌های این کارت قبلاً برای فروش رزرو شده‌اند.")
            return True
        listing_id = f"M{int(time.time())}{random.randint(100,999)}"
        market[listing_id] = {"seller_id": str(user.id), "seller_name": user.full_name, "card": card_name,
                              "price": price, "status": "open", "created": int(time.time()),
                              "upgrade": int(player.get("upgrades", {}).get(card_name, 1))}
        world_save(data)
        await msg.reply_text(f"✅ آگهی ثبت شد!\n🆔 {listing_id}\n🃏 {card_name}\n💰 {price:,} اگو\nبرای دیدن آگهی‌ها: بلو بازار")
        return True
    if low.startswith("بلو خرید کارت "):
        listing_id = cmd[len("بلو خرید کارت "):].strip()
        item = market.get(listing_id)
        if not item or item.get("status") != "open":
            await msg.reply_text("این آگهی وجود نداره یا قبلاً فروخته/لغو شده.")
            return True
        if item.get("seller_id") == str(user.id):
            await msg.reply_text("نمی‌تونی آگهی خودت رو بخری.")
            return True
        price = int(item.get("price", 0))
        if price <= 0 or player["coins"] < price:
            await msg.reply_text(f"اگوی کافی نداری. قیمت کارت: {price:,}")
            return True
        seller = data.get("players", {}).get(item["seller_id"])
        if not seller or seller.get("cards", {}).get(item["card"], 0) < 1:
            item["status"] = "cancelled"
            world_save(data)
            await msg.reply_text("آگهی به دلیل موجود نبودن کارت فروشنده لغو شد.")
            return True
        player["coins"] -= price
        seller["coins"] = int(seller.get("coins", 0)) + price
        seller["cards"][item["card"]] -= 1
        if seller["cards"][item["card"]] <= 0:
            seller["cards"].pop(item["card"], None)
            if seller.get("active_card") == item["card"]:
                seller["active_card"] = ""
        player.setdefault("cards", {})[item["card"]] = player.setdefault("cards", {}).get(item["card"], 0) + 1
        player.setdefault("upgrades", {})[item["card"]] = max(int(player.get("upgrades", {}).get(item["card"], 1)), int(item.get("upgrade", 1)))
        item["status"] = "sold"; item["buyer_id"] = str(user.id); item["sold_at"] = int(time.time())
        world_save(data)
        await msg.reply_text(f"✅ خرید موفق!\n🃏 {item['card']} به کلکسیونت اضافه شد.\n💰 پرداخت: {price:,} اگو")
        return True
    if low.startswith("بلو لغو فروش "):
        listing_id = cmd[len("بلو لغو فروش "):].strip(); item = market.get(listing_id)
        if not item or item.get("status") != "open" or item.get("seller_id") != str(user.id):
            await msg.reply_text("آگهی فعال متعلق به تو پیدا نشد.")
            return True
        item["status"] = "cancelled"; item["cancelled_at"] = int(time.time()); world_save(data)
        await msg.reply_text(f"✅ آگهی {listing_id} لغو شد؛ کارتت آزاد شد.")
        return True
    if low.startswith("بلو پیشنهاد ترید "):
        target_msg = msg.reply_to_message
        target = target_msg.from_user if target_msg else None
        if not target or target.is_bot or target.id == user.id:
            await msg.reply_text("برای پیشنهاد ترید، روی پیام طرف مقابل ریپلای کن.\nفرمت: بلو پیشنهاد ترید کارت خودت | کارت درخواستی")
            return True
        pieces = cmd[len("بلو پیشنهاد ترید "):].split("|")
        if len(pieces) != 2:
            await msg.reply_text("فرمت: بلو پیشنهاد ترید کارت خودت | کارت درخواستی")
            return True
        give_card, want_card = (x.strip() for x in pieces)
        reserved = sum(1 for x in trades.values() if x.get("status") == "pending" and x.get("from_id") == str(user.id) and x.get("give_card") == give_card)
        reserved += sum(1 for x in market.values() if x.get("status") == "open" and x.get("seller_id") == str(user.id) and x.get("card") == give_card)
        requested_reserved = sum(1 for x in trades.values() if x.get("status") == "pending" and x.get("to_id") == str(user.id) and x.get("want_card") == want_card)
        requested_reserved += sum(1 for x in market.values() if x.get("status") == "open" and x.get("seller_id") == str(user.id) and x.get("card") == want_card)
        if player.get("cards", {}).get(give_card, 0) <= reserved:
            await msg.reply_text("نسخه آزاد از کارت پیشنهادی رو نداری.")
            return True
        if player.get("cards", {}).get(want_card, 0) <= requested_reserved:
            await msg.reply_text("کارت درخواستی خودت آزاد نیست یا قبلاً برای معامله رزرو شده.")
            return True
        tid = f"T{int(time.time())}{random.randint(100,999)}"
        trades[tid] = {"from_id": str(user.id), "from_name": user.full_name, "to_id": str(target.id),
                       "to_name": target.full_name, "give_card": give_card, "want_card": want_card,
                       "status": "pending", "created": int(time.time())}
        world_save(data)
        await msg.reply_text(f"🔁 پیشنهاد ترید برای {html.escape(target.full_name)} ثبت شد.\n🆔 {tid}\nتو می‌دی: {give_card}\nدرخواست داری: {want_card}\nطرف مقابل برای قبول بنویسه: بلو قبول ترید {tid}")
        return True
    if low.startswith("بلو قبول ترید ") or low.startswith("بلو رد ترید "):
        accepting = low.startswith("بلو قبول ترید ")
        tid = cmd.split()[-1]; trade = trades.get(tid)
        if not trade or trade.get("status") != "pending" or trade.get("to_id") != str(user.id):
            await msg.reply_text("پیشنهاد ترید فعالی برای تو پیدا نشد.")
            return True
        if not accepting:
            trade["status"] = "rejected"; world_save(data)
            await msg.reply_text("❎ پیشنهاد ترید رد شد.")
            return True
        seller = data.get("players", {}).get(trade["from_id"])
        if not seller or seller.get("cards", {}).get(trade["give_card"], 0) < 1 or player.get("cards", {}).get(trade["want_card"], 0) < 1:
            await msg.reply_text("یکی از دو کارت دیگر در کلکسیون صاحبش نیست؛ پیشنهاد قابل انجام نیست.")
            trade["status"] = "invalid"; world_save(data)
            return True
        give, want = trade["give_card"], trade["want_card"]
        seller["cards"][give] -= 1; player["cards"][want] -= 1
        if seller["cards"][give] <= 0:
            seller["cards"].pop(give, None)
            if seller.get("active_card") == give: seller["active_card"] = ""
        if player["cards"][want] <= 0:
            player["cards"].pop(want, None)
            if player.get("active_card") == want: player["active_card"] = ""
        player.setdefault("cards", {})[give] = player.setdefault("cards", {}).get(give, 0) + 1
        seller.setdefault("cards", {})[want] = seller.setdefault("cards", {}).get(want, 0) + 1
        trade["status"] = "completed"; trade["completed_at"] = int(time.time()); world_save(data)
        await msg.reply_text(f"✅ ترید انجام شد!\nدریافت کردی: {give}\nتحویل دادی: {want}")
        return True

    # --- 2v2 lobby ---
    if low == "بلو 2v2 ساخت":
        mid=f"D{int(time.time())}"; data.setdefault("duo_matches",{})[mid]={"id":mid,"players":[str(user.id)],"names":{str(user.id):user.full_name},"status":"lobby","turn":0,"possession":0,"score":[0,0],"steps":0}
        world_save(data); await msg.reply_text(f"⚽ لابی 2v2 ساخته شد. شناسه: {mid}\nسه بازیکن دیگر با «بلو 2v2 پیوستن {mid}» وارد شوند."); return True
    if low.startswith("بلو 2v2 پیوستن "):
        mid=cmd[len("بلو 2v2 پیوستن "):].strip(); game=data.setdefault("duo_matches",{}).get(mid)
        if not game or game["status"]!="lobby" or len(game["players"])>=4: await msg.reply_text("لابی پیدا نشد یا ظرفیتش پر شده."); return True
        uid=str(user.id)
        if uid in game["players"]: await msg.reply_text("از قبل عضو این لابی هستی."); return True
        if not player.get("active_card"): await msg.reply_text("برای ورود باید کارت فعال داشته باشی."); return True
        game["players"].append(uid); game["names"][uid]=user.full_name; world_save(data)
        await msg.reply_text(f"✅ وارد لابی شدی ({len(game['players'])}/4). تیم اول دو نفر اول و تیم دوم دو نفر بعدی هستند."); return True
    if low.startswith("بلو 2v2 شروع "):
        mid=cmd[len("بلو 2v2 شروع "):].strip(); game=data.setdefault("duo_matches",{}).get(mid)
        if not game or game["players"][0]!=str(user.id) or len(game["players"])!=4 or game["status"]!="lobby": await msg.reply_text("فقط سازنده و با حضور چهار بازیکن می‌تواند مسابقه را شروع کند."); return True
        game["status"]="active"; game["turn"]=0; world_save(data)
        names=[game["names"][x] for x in game["players"]]
        await msg.reply_text(f"⚽ 2v2 شروع شد!\n🔵 {names[0]} + {names[1]}\n🔴 {names[2]} + {names[3]}\nحرکت: بلو 2v2 حرکت {mid} pass/dribble/shot/defense"); return True
    if low.startswith("بلو 2v2 حرکت "):
        parts=cmd.split(maxsplit=4)
        if len(parts)<5: await msg.reply_text("فرمت: بلو 2v2 حرکت شناسه pass/dribble/shot/defense/block یا pass:شناسه‌هم‌تیمی"); return True
        mid,raw_action=parts[3],parts[4].strip(); game=data.setdefault("duo_matches",{}).get(mid)
        if not game or game.get("status")!="active": await msg.reply_text("مسابقه 2v2 فعال پیدا نشد."); return True
        try: idx=game["players"].index(str(user.id))
        except ValueError: await msg.reply_text("تو عضو این مسابقه نیستی."); return True
        if idx!=int(game["turn"]): await msg.reply_text("نوبت تو نیست."); return True
        players=game["players"]; team=idx//2; own=team==int(game.get("possession",0)); action=raw_action.casefold()
        pending=game.get("pending_interception")
        if pending:
            if team==int(pending["team"]): await msg.reply_text("⏳ اول بازیکن حریف باید برای قطع پاس اقدام کند."); return True
            if action not in ("interception","intercept","قطع پاس"):
                await msg.reply_text("حرکت حریف باید interception باشد."); return True
            success=random.randint(1,100)<=45
            game.pop("pending_interception",None)
            if success:
                game["possession"]=team; game["steps"]=0; game["turn"]=idx
                text="🛑 قطع پاس موفق شد؛ مالکیت توپ عوض شد."
            else:
                game["possession"]=int(pending["team"]); game["steps"]+=1
                recipient=pending.get("target")
                game["turn"]=players.index(recipient) if recipient in players else players.index(pending["passer"])
                text="❌ قطع پاس ناموفق بود؛ پاس به هم‌تیمی رسید."
            world_save(data); names=[game["names"][x] for x in players]
            await msg.reply_text(text+f"\n🔵 {game['score'][0]} - {game['score'][1]} 🔴\nنوبت: {names[game['turn']]}"); return True
        target=None
        if action == "pass":
            await msg.reply_text("برای پاس، شناسه هم‌تیمی را هم مشخص کن: pass:شناسه‌هم‌تیمی"); return True
        if action.startswith("pass:"):
            target=action.split(":",1)[1]
            if target not in players or players.index(target)//2!=team or target==str(user.id):
                await msg.reply_text("برای پاس باید شناسه یکی از دو هم‌تیمی دیگر خودت را وارد کنی."); return True
            action="pass"
        if action not in ("pass","dribble","shot","defense","block"):
            await msg.reply_text("حرکت مجاز: pass / pass:شناسه‌هم‌تیمی / dribble / shot / defense / block"); return True
        if action in ("pass","dribble","shot") and not own: await msg.reply_text("توپ دست تیم حریف است."); return True
        if action in ("defense","block") and own: await msg.reply_text("توپ دست تیم توست؛ پاس، دریبل یا شوت بزن."); return True
        if action=="pass":
            game["steps"]+=1; game["last_pass_target"]=target; game["pending_interception"]={"team":team,"passer":str(user.id),"target":target,"created":int(time.time())}
            game["turn"]=(idx+2)%4  # نوبت اولین بازیکن تیم مقابل
        elif action=="dribble": game["steps"]+=1; game["turn"]=(idx+1)%4
        elif action=="shot":
            chance=min(85,35+game["steps"]*10)
            scored=random.randint(1,100)<=chance
            if scored:
                game["score"][team]+=1
                season=data.get("ego_seasons",{}).get(data.get("active_ego_season"))
                if season and season.get("status")=="active":
                    for uid in players[team*2:team*2+2]: season.setdefault("points",{} )[uid]=season.setdefault("points",{}).get(uid,0)+3
            game["possession"]=1-team; game["steps"]=0; game["turn"]=(1-team)*2
        else:
            defense_success = random.random()<(.55 if action=="block" else .45)
            if defense_success:
                game["possession"]=team; game["steps"]=0; game["turn"]=idx
            else:
                game["turn"]=int(game["possession"])*2
        if max(game["score"]) >= 3:
            game["status"] = "finished"
            game["winner"] = 0 if game["score"][0] > game["score"][1] else 1
            winner_team = game["winner"]
            season=data.get("ego_seasons",{}).get(data.get("active_ego_season"))
            if season and season.get("status")=="active":
                season_points=season.setdefault("points",{})
                for uid in players[winner_team*2:winner_team*2+2]:
                    season_points[uid]=season_points.get(uid,0)+3
            for uid in players[winner_team*2:winner_team*2+2]:
                if uid in data.get("players",{}): data["players"][uid]["coins"] += 50
            world_save(data)
            names=[game["names"][x] for x in players]
            winners=f"{names[winner_team*2]} و {names[winner_team*2+1]}"
            await msg.reply_text(f"🏁 مسابقه 2v2 تمام شد!\n🔵 {game['score'][0]} - {game['score'][1]} 🔴\n🏆 برنده: {winners}\nهر بازیکن تیم برنده ۵۰ اگو و ۳ امتیاز فصل گرفت.")
            return True
        world_save(data); names=[game["names"][x] for x in players]
        extra=f"\n🛑 حریف فرصت قطع پاس دارد." if action=="pass" else ""
        await msg.reply_text(f"⚽ 2v2 | 🔵 {game['score'][0]} - {game['score'][1]} 🔴\nمالکیت: تیم {'آبی' if game['possession']==0 else 'قرمز'}\nنوبت بعدی: {names[game['turn']]}{extra}"); return True

    return False


async def world_extra_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await q.message.reply_text("این بخش با دستورهای متنی WORLD اجرا می‌شود؛ برای راهنما بنویس: بلو بازی")


def world_load():
    os.makedirs(os.path.dirname(WORLD_DB_FILE), exist_ok=True)
    try:
        with open(WORLD_DB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError, TypeError):
        data = {}
    data.setdefault("players", {}); data.setdefault("market", {}); data.setdefault("events", {})
    data.setdefault("card_images", {})
    return data


def world_save(data):
    os.makedirs(os.path.dirname(WORLD_DB_FILE), exist_ok=True)
    tmp = WORLD_DB_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, WORLD_DB_FILE)


def world_player(data, user):
    uid = str(user.id)
    if uid not in data["players"]:
        data["players"][uid] = {"name": user.full_name, "coins": WORLD_START_COINS,
            "cards": {}, "shards": 0, "created": int(time.time()), "last_daily": "",
            "last_ego_claim": 0, "active_card": "", "upgrades": {}, "pulls": 0,
            "missions": {"chat_days": 0, "daily_claims": 0},
            "first_ego_spin_bonus_claimed": False}
    p = data["players"][uid]
    p.setdefault("cards", {}); p.setdefault("upgrades", {}); p.setdefault("shards", 0)
    p.setdefault("last_ego_claim", 0); p.setdefault("last_ego_update", 0)
    p.setdefault("pending_ego", 0); p.setdefault("active_card", "")
    p.setdefault("chemistries", []); p.setdefault("card_condition", {})
    # Existing players are not treated as new entrants when this feature is deployed.
    if "first_ego_spin_bonus_claimed" not in p:
        p["first_ego_spin_bonus_claimed"] = True
    p["name"] = user.full_name
    p["username"] = getattr(user, "username", None) or p.get("username", "")
    return p


def world_first_ego_spin_bonus(player):
    """Grant a one-time 20,000 EGO welcome bonus on the first successful EGO claim."""
    if player.get("first_ego_spin_bonus_claimed", False):
        return 0
    player["first_ego_spin_bonus_claimed"] = True
    bonus = 20_000
    player["coins"] = int(player.get("coins", 0)) + bonus
    return bonus


def world_card_info(name):
    return next((c for c in WORLD_CARDS if c[0] == name), None)


def world_card_level(player, name):
    return max(1, min(WORLD_UPGRADE_MAX, int(player.get("upgrades", {}).get(name, 1))))


def world_card_power_rank(player, name):
    """رنک قدرت کارت؛ کاملاً جدا از Level فعلی کارت."""
    try:
        value = int(player.get("power_ranks", {}).get(name, 1))
    except (TypeError, ValueError):
        value = 1
    return max(1, min(WORLD_POWER_RANK_MAX, value))


def world_card_income(player, name):
    card = world_card_info(name)
    if not card: return 0
    base = WORLD_INCOME[card[1]]
    # Level قدیمی همچنان با فرمول قبلی درآمد می‌دهد.
    level = world_card_level(player, name)
    level_income = base + (level - 1) * max(2, round(base * 0.12))
    # Power Rank یک ضریب جداگانه و مستقل به درآمد همان کارت اضافه می‌کند.
    power_rank = world_card_power_rank(player, name)
    return max(1, round(level_income * (1 + WORLD_POWER_RANK_BONUS[power_rank])))


def world_menu_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 کیف پول", callback_data="world:wallet"), InlineKeyboardButton("⚡ برداشت اگو", callback_data="world:ego")],
        [InlineKeyboardButton("🎁 روزانه", callback_data="world:daily"), InlineKeyboardButton("🎴 جذب شخصیت", callback_data="world:pull")],
        [InlineKeyboardButton("📚 کلکسیون", callback_data="world:collection"), InlineKeyboardButton("⬆️ ارتقای Level", callback_data="world:upgrade")],
        [InlineKeyboardButton("🏅 ارتقای Power Rank", callback_data="world:powerrank")],
        [InlineKeyboardButton("🏆 رتبه‌بندی", callback_data="world:rank"), InlineKeyboardButton("📜 مأموریت‌ها", callback_data="world:missions")],
        [InlineKeyboardButton("🎯 Target Shoot", callback_data="world:target"), InlineKeyboardButton("🧠 Quiz", callback_data="world:quiz")],
        [InlineKeyboardButton("🥅 پنالتی", callback_data="world:penalty"), InlineKeyboardButton("🍀 جذب لاکی", callback_data="world:lucky")],
        [InlineKeyboardButton("📅 کوئست روزانه", callback_data="world:dailyquest")],
        [InlineKeyboardButton("🤖 دستیار هوشمند BLUE EGO", callback_data="world:ai")],
        [InlineKeyboardButton("🎭 مدیریت NPC گروه", callback_data="world:npc_group")],
    ])


async def world_show(update, context, text, markup=None, edit=False):
    q = update.callback_query
    if edit and q:
        try:
            await q.edit_message_text(text, reply_markup=markup)
            return
        except Exception:
            pass
    msg = update.effective_message
    if msg: await msg.reply_text(text, reply_markup=markup)
    elif q: await q.message.reply_text(text, reply_markup=markup)


async def world_daily(update, context, edit=False):
    data = world_load(); player = world_player(data, update.effective_user)
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if player.get("last_daily") == today:
        text = "⏳ جایزه روزانه‌ات رو امروز گرفتی. فردا دوباره سر بزن!"
    else:
        player["coins"] += WORLD_DAILY_REWARD; player["last_daily"] = today
        player.setdefault("missions", {})["daily_claims"] = player.get("missions", {}).get("daily_claims", 0) + 1
        text = f"🎁 جایزه روزانه دریافت شد!\n💰 +{WORLD_DAILY_REWARD} Ego Coin\nموجودی: {player['coins']}"
    world_save(data); await world_show(update, context, text, world_menu_markup(), edit)


async def world_send_card(update, context, player, name):
    card = world_card_info(name)
    if not card:
        await update.effective_message.reply_text("کارت موردنظر پیدا نشد."); return
    rarity = card[1]; level = world_card_level(player, name)
    income = world_card_income(player, name)
    cost = WORLD_UPGRADE_COST[rarity] * level
    abilities = world_abilities(name)
    power_rank = world_card_power_rank(player, name)
    caption = (f"{WORLD_RANK_EMOJI[rarity]} {name}\n🏅 Rarity: {rarity}\n"
               f"⭐ Level: {level}/{WORLD_UPGRADE_MAX}\n"
               f"⚡ Power Rank: {power_rank}/10  {WORLD_POWER_RANK_BADGES[power_rank]}\n"
               f"💰 Income: {income} EGO / SEC\n⬆️ Level Upgrade Cost: {cost} EGO\n\n⚡ ABILITIES\n" + "\n".join(f"• {a}" for a in abilities))
    # عکس اختصاصی آپلودشده اولویت دارد؛ در غیر این صورت کارت گرافیکی داخلی ساخته می‌شود.
    file_id = world_load().get("card_images", {}).get(name)
    if file_id:
        try:
            await update.effective_message.reply_photo(file_id, caption=caption)
            return
        except Exception:
            pass
    try:
        from PIL import Image, ImageDraw, ImageFont
        from io import BytesIO
        import math
        w, h = 900, 1200
        palette = {"Common":((18,35,55),(60,115,145)),"Rare":((10,35,85),(35,115,190)),
                   "Epic":((45,18,80),(130,55,180)),"Legendary":((75,48,8),(190,145,35)),
                   "Mythic":((75,12,25),(190,35,65)),"Master":((12,15,25),(190,155,75)),
                   "Exclusive":((10,25,55),(20,190,210))}
        c1,c2=palette[rarity]; im=Image.new("RGB",(w,h),c1); px=im.load()
        for y in range(h):
            t=y/(h-1)
            col=tuple(int(c1[i]*(1-t)+c2[i]*t) for i in range(3))
            for x in range(w): px[x,y]=col
        d=ImageDraw.Draw(im,"RGBA")
        for i in range(14):
            x=(i*137+70)%w; d.line((x,0,x-260,h),fill=(255,255,255,22),width=5)
        d.rounded_rectangle((28,28,w-28,h-28),radius=36,outline=(255,255,255,210),width=8)
        d.rounded_rectangle((58,58,w-58,205),radius=24,fill=(0,0,0,100),outline=(255,255,255,80),width=3)
        try: font_big=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",64); font_mid=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",34)
        except Exception: font_big=ImageFont.load_default(); font_mid=ImageFont.load_default()
        d.text((w//2,110),"BLUE LOCK WORLD",font=font_mid,fill=(220,240,255),anchor="mm")
        d.ellipse((170,300,730,860),outline=(255,255,255,150),width=10)
        d.ellipse((230,360,670,800),outline=(255,255,255,90),width=5)
        d.text((w//2,575),card[2],font=font_big,fill=(255,255,255),anchor="mm",stroke_width=2,stroke_fill=(0,0,0))
        # اسم کارت در چند خط جا می‌گیرد.
        label=name.upper(); chunks=[]
        while label:
            chunks.append(label[:22]); label=label[22:]
        yy=900
        for line in chunks[:2]: d.text((w//2,yy),line,font=font_mid,fill=(255,255,255),anchor="mm"); yy+=48
        d.text((w//2,1050),f"{rarity.upper()}  •  LEVEL {level}",font=font_mid,fill=(255,235,170),anchor="mm")
        out=BytesIO(); im.save(out,format="JPEG",quality=90); out.seek(0); out.name="world_card.jpg"
        await update.effective_message.reply_photo(out,caption=caption)
    except Exception:
        await update.effective_message.reply_text(caption)


# ================= CHARACTER FIGHT: reply challenge + 5 cards per player =================
WORLD_FIGHT_SIZES = {"1v1": 1, "2v2": 2, "3v3": 3, "5v5": 5}
WORLD_FIGHT_RARITY_POWER = {"Common": 100, "Rare": 130, "Epic": 165, "Legendary": 210,
                            "Mythic": 260, "Master": 310, "Exclusive": 360}

# شیمی‌ها مانند آیتم‌های Limited با شانس و هزینه مستقل
WORLD_CHEMISTRIES = [
    ("Isagi Yoichi", "Hiori Yo", "META VISION LINK", 150000, 1.0, 0.12),
    ("Rin Itoshi", "Sae Itoshi", "DESTROYER BROTHERS", 250000, 0.5, 0.15),
    ("Seishiro Nagi", "Reo Mikage", "PERFECT CHEMISTRY", 130000, 1.2, 0.12),
    ("Bachira Meguru", "Isagi Yoichi", "MONSTER LINK", 120000, 1.5, 0.10),
    ("Michael Kaiser", "Alexis Ness", "EMPEROR'S SUPPORT", 220000, 0.6, 0.15),
    ("Chigiri Hyoma", "Kunigami Rensuke", "RED WING", 100000, 2.0, 0.10),
    ("Barou Shoei", "Isagi Yoichi", "KING'S RIVALRY", 200000, 0.8, 0.14),
    ("Shidou Ryusei", "Sae Itoshi", "DEMONIC LINK", 280000, 0.5, 0.16),
    ("Oliver Aiku", "Niko Ikki", "IRON DEFENSE", 110000, 1.8, 0.10),
    ("Karasu Tabito", "Otoya Eita", "SHADOW DUO", 95000, 2.0, 0.09),
    ("Yukimiya Kenyu", "Isagi Yoichi", "GOLDEN VISION", 140000, 1.2, 0.11),
    ("Gagamaru Gin", "Raichi Jingo", "WILD DEFENSE", 85000, 2.5, 0.09),
    ("Don Lorenzo", "Michael Kaiser", "GOLDEN CHAOS", 300000, 0.4, 0.17),
    ("Charles Chevalier", "Shidou Ryusei", "CHAOS ENGINE", 230000, 0.7, 0.14),
    ("Lavinho", "Bachira Meguru", "FREE STYLE", 150000, 1.5, 0.11),
    ("Noel Noa", "Isagi Yoichi", "PERFECT STRIKER", 400000, 0.3, 0.20),
    ("Chris Prince", "Seishiro Nagi", "GENIUS TRAINING", 210000, 0.8, 0.13),
    ("Marc Snuffy", "Barou Shoei", "KING'S SYSTEM", 270000, 0.5, 0.16),
    ("Julian Loki", "Chigiri Hyoma", "LIGHTNING SPEED", 180000, 0.9, 0.12),
    ("Kunigami Rensuke", "Chigiri Hyoma", "KNIGHT'S RUSH", 90000, 2.2, 0.10),
]
WORLD_INJURY_LIMIT_EGO_CLAIMS = 20
WORLD_INJURY_SECONDS = 86400


def world_card_injury_state(player, card_name, now=None):
    now = int(now or time.time())
    state = player.setdefault("card_condition", {}).setdefault(card_name, {})
    until = int(state.get("injured_until", 0) or 0)
    if until <= now and until:
        state["injured_until"] = 0
        state["ego_claims"] = 0
        state["window_started"] = now
    return state


def world_card_is_injured(player, card_name, now=None):
    state = world_card_injury_state(player, card_name, now)
    return int(state.get("injured_until", 0) or 0) > int(now or time.time())


def world_record_ego_use(player, card_name, now=None):
    now = int(now or time.time())
    state = world_card_injury_state(player, card_name, now)
    if int(state.get("injured_until", 0) or 0) > now:
        return False, int(state["injured_until"])-now
    start = int(state.get("window_started", 0) or now)
    if now - start >= 86400:
        state["window_started"] = now
        state["ego_claims"] = 0
    state["ego_claims"] = int(state.get("ego_claims", 0)) + 1
    if state["ego_claims"] >= WORLD_INJURY_LIMIT_EGO_CLAIMS:
        state["injured_until"] = now + WORLD_INJURY_SECONDS
        return True, WORLD_INJURY_SECONDS
    return False, 0


def world_chemistry_for_pair(a, b):
    for item in WORLD_CHEMISTRIES:
        if {item[0], item[1]} == {a, b}:
            return item
    return None


def world_chemistry_bonus(player, selected_cards):
    owned = set(player.get("chemistries", []))
    selected = set(selected_cards)
    bonus = 0.0
    active_names = []
    for item in WORLD_CHEMISTRIES:
        key = item[2]
        if key in owned and item[0] in selected and item[1] in selected:
            bonus += item[5]
            active_names.append(f"{key} (+{round(item[5]*100)}%)")
    return bonus, active_names


# ================= BLUE LOCK TRAINING + COMBO =================
WORLD_TRAINING_STATS = {
    "shooting": ("⚽ شوت", "SHOOTING"),
    "dribbling": ("🌀 دریبل", "DRIBBLING"),
    "defense": ("🛡️ دفاع", "DEFENSE"),
    "vision": ("👁️ دید بازی", "VISION"),
}
WORLD_TRAINING_PLANS = {
    "10m": (600, 1, "۱۰ دقیقه"),
    "30m": (1800, 3, "۳۰ دقیقه"),
    "1h": (3600, 7, "۱ ساعت"),
    "3h": (10800, 20, "۳ ساعت"),
}
WORLD_TRAINING_LEVEL_XP = 100
WORLD_TRAINING_MAX_LEVEL = 15

# تخصص تمرینی تمام کارت‌های موجود؛ نسخه‌های ویژه هم تخصص متناسب با شخصیت اصلی دارند.
# هر Level در مهارت تخصصی ۲٪ و در مهارت‌های دیگر ۰٫۵٪ به قدرت فایت اضافه می‌کند.
WORLD_CHARACTER_TRAINING_FOCUS = {
    "Yoichi Isagi": "vision", "Isagi - Meta Vision": "vision",
    "Rensuke Kunigami": "shooting", "Kunigami - Wild Card": "shooting",
    "Jingo Raichi": "defense", "Gurimu Igarashi": "defense",
    "Okuhito Iemon": "defense", "Yudai Imamura": "dribbling",
    "Asahi Naruhaya": "dribbling", "Wataru Kuon": "defense",
    "Junichi Wanima": "dribbling", "Keisuke Wanima": "dribbling",
    "Hibiki Okawa": "shooting", "Kairu Saramadara": "dribbling",
    "Taiga Tsunzaki": "shooting", "Ryosuke Kira": "shooting",
    "Gin Gagamaru": "defense", "Hyoma Chigiri": "dribbling",
    "Chigiri - Golden Speed": "dribbling", "Meguru Bachira": "dribbling",
    "Bachira - Monster": "dribbling", "Ikki Niko": "vision",
    "Zantetsu Tsurugi": "dribbling", "Kenyu Yukimiya": "dribbling",
    "Jin Kiyora": "dribbling", "Ranze Kurona": "dribbling",
    "Nijiro Nanase": "vision", "Aoshi Tokimitsu": "defense",
    "Shuto Sendou": "shooting", "Gen Fukaku": "defense",
    "Jyubei Aryu": "defense", "Reiji Hiiragi": "vision",
    "Reo Mikage": "vision", "Reo - Copy Mode": "vision",
    "Oliver Aiku": "defense", "Tabito Karasu": "vision",
    "Alexis Ness": "vision", "Eita Otoya": "dribbling",
    "Hiori Yo": "vision", "Teppei Neru": "dribbling",
    "Hajime Nishioka": "shooting", "Miroku Darai": "defense",
    "Tatsuki Wakatsuki": "shooting", "Rin Itoshi": "shooting",
    "Rin - Destroyer": "shooting", "Sae Itoshi": "vision",
    "Sae - World Class": "vision", "Nagi - Awakening": "shooting", "Shoei Barou": "shooting",
    "Barou - King Awakening": "shooting", "Ryusei Shidou": "shooting",
    "Shidou - Demon Mode": "shooting", "Don Lorenzo": "defense",
    "Agi": "vision", "Charles Chevalier": "vision",
    "Michael Kaiser": "shooting", "Kaiser - Kaiser Impact": "shooting",
    "Noel Noa": "shooting", "Noel Noa - Master": "shooting",
    "Chris Prince": "shooting", "Chris Prince - Master": "shooting",
    "Lavinho": "dribbling", "Lavinho - Master": "dribbling",
    "Pablo Cavasoz": "dribbling", "Leonardo Luna": "shooting",
    "Dada Silva": "defense", "Adam Blake": "shooting",
    "Marc Snuffy": "vision", "Julian Loki": "dribbling",
    "Loki - Godspeed": "dribbling",
}


def world_training_focus(card_name):
    """مهارت شاخص شخصیت را برمی‌گرداند؛ برای کارت ناشناخته fallback متعادل است."""
    return WORLD_CHARACTER_TRAINING_FOCUS.get(card_name, "vision")


# هر شیمیِ فعال، یک حرکت ترکیبی اختصاصی هم در فایت اجرا می‌کند.
WORLD_COMBO_MOVES = {
    "META VISION LINK": ("DUAL META VISION", 0.04),
    "DESTROYER BROTHERS": ("BROTHERHOOD DESTRUCTION", 0.05),
    "PERFECT CHEMISTRY": ("GENIUS ONE-TWO", 0.04),
    "MONSTER LINK": ("MONSTER SYNC", 0.04),
    "EMPEROR'S SUPPORT": ("EMPEROR ASSIST", 0.05),
    "RED WING": ("RED WING BREAK", 0.035),
    "KING'S RIVALRY": ("KING VS EGOIST", 0.04),
    "DEMONIC LINK": ("DEMONIC VOLLEY", 0.05),
    "IRON DEFENSE": ("IRON WALL", 0.04),
    "SHADOW DUO": ("SHADOW PASS", 0.035),
    "GOLDEN VISION": ("GOLDEN ROUTE", 0.04),
    "WILD DEFENSE": ("WILD GUARD", 0.035),
    "GOLDEN CHAOS": ("GOLDEN TRAP", 0.055),
    "CHAOS ENGINE": ("CHAOS FINISH", 0.05),
    "FREE STYLE": ("FREESTYLE CHAIN", 0.04),
    "PERFECT STRIKER": ("WORLD-CLASS DIRECT SHOT", 0.06),
    "GENIUS TRAINING": ("GENIUS COMBINATION", 0.04),
    "KING'S SYSTEM": ("KING'S FORMATION", 0.05),
    "LIGHTNING SPEED": ("LIGHTNING BREAK", 0.045),
    "KNIGHT'S RUSH": ("KNIGHT RUSH", 0.035),
}


def world_training_state(player, card_name):
    root = player.setdefault("card_training", {})
    state = root.setdefault(card_name, {"stats": {}, "active": None})
    state.setdefault("stats", {})
    state.setdefault("active", None)
    for key in WORLD_TRAINING_STATS:
        state["stats"].setdefault(key, {"xp": 0, "level": 0})
    return state


def world_training_bonus(player, card_name):
    """EXP مهارت‌ها را با تخصص خود شخصیت به قدرت فایت تبدیل می‌کند."""
    state = world_training_state(player, card_name)
    focus = world_training_focus(card_name)
    bonus = 0.0
    for stat, values in state["stats"].items():
        level = min(WORLD_TRAINING_MAX_LEVEL, max(0, int(values.get("level", 0))))
        bonus += level * (0.02 if stat == focus else 0.005)
    return min(0.20, bonus)


def world_combo_for_selected(player, selected_cards):
    owned = set(player.get("chemistries", []))
    selected = set(selected_cards)
    combos = []
    extra = 0.0
    for item in WORLD_CHEMISTRIES:
        a, b, title = item[0], item[1], item[2]
        if title in owned and a in selected and b in selected:
            move, bonus = WORLD_COMBO_MOVES.get(title, (title + " COMBO", 0.03))
            combos.append((move, a, b, bonus))
            extra += bonus
    return combos, min(extra, 0.12)


def world_training_settle(data, now=None):
    """Auto-complete due training; persisted timestamps make it restart-safe."""
    now = int(now or time.time())
    completed = []
    for uid, player in data.get("players", {}).items():
        for card_name, state in player.get("card_training", {}).items():
            active = state.get("active")
            if not active or int(active.get("ends_at", 0)) > now:
                continue
            stat = active.get("stat")
            if stat not in WORLD_TRAINING_STATS:
                state["active"] = None
                continue
            xp = max(0, int(active.get("xp", 0)))
            stat_state = state.setdefault("stats", {}).setdefault(stat, {"xp": 0, "level": 0})
            stat_state["xp"] = int(stat_state.get("xp", 0)) + xp
            old_level = int(stat_state.get("level", 0))
            stat_state["level"] = min(WORLD_TRAINING_MAX_LEVEL, stat_state["xp"] // WORLD_TRAINING_LEVEL_XP)
            state["active"] = None
            completed.append({"uid": uid, "card": card_name, "stat": stat, "xp": xp,
                              "level": int(stat_state["level"]), "old_level": old_level,
                              "chat_id": int(active.get("chat_id", uid))})
    return completed


async def world_training_worker(app):
    """Background worker: training completes even if nobody sends a command."""
    while True:
        try:
            data = world_load()
            completed = world_training_settle(data)
            if completed:
                world_save(data)
                for item in completed:
                    label = WORLD_TRAINING_STATS[item["stat"]][0]
                    text = (f"🏋️ تمرین خودکار تمام شد!\n🎴 {item['card']}\n"
                            f"تمرین: {label}\n+{item['xp']} EXP\n"
                            f"سطح تمرین: {item['old_level']} → {item['level']}")
                    try:
                        await app.bot.send_message(chat_id=item["chat_id"], text=text)
                    except Exception:
                        # Completion is already saved; a failed notification must not duplicate XP.
                        pass
        except Exception as exc:
            print(f"[WORLD_TRAINING_WORKER] {exc!r}", file=sys.stderr)
        await asyncio.sleep(15)


def world_fight_card_power(player, card_name):
    card = world_card_info(card_name)
    if not card:
        return 0
    rarity = card[1]
    base = WORLD_FIGHT_RARITY_POWER.get(rarity, 100)
    level = world_card_level(player, card_name)
    power_rank = world_card_power_rank(player, card_name)
    # Level and Power Rank are separate factors and neither overwrites the other.
    level_factor = 1 + (level - 1) * 0.035
    rank_factor = 1 + WORLD_POWER_RANK_BONUS[power_rank]
    training_factor = 1 + world_training_bonus(player, card_name)
    return round(base * level_factor * rank_factor * training_factor)


def world_fight_status(fight):
    needed = int(fight["players_per_side"])
    lines = [f"⚔️ CHARACTER FIGHT | {fight['mode']}", f"شناسه فایت: {fight['id']}",
             f"هر بازیکن باید دقیقاً ۵ کارت انتخاب کند.", ""]
    for side, label in (("A", "🔵 تیم آبی"), ("B", "🔴 تیم قرمز")):
        members = fight["teams"].get(side, [])
        lines.append(f"{label} ({len(members)}/{needed})")
        for uid in members:
            person = fight["players"].get(str(uid), {})
            selected = person.get("cards", [])
            lines.append(f"• {person.get('name', uid)} — {'✅ انتخاب شد' if len(selected)==5 else f'{len(selected)}/5 کارت'}")
    lines += ["", f"مهلت لابی: تا {max(0, int(fight.get('expires', 0))-int(time.time()))//60} دقیقه دیگر"]
    return "\n".join(lines)


def world_fight_selection_markup(fight, user_id, page=0):
    member = fight.get("players", {}).get(str(user_id), {})
    selected = member.get("cards", [])
    # owned-card names are saved in the fight at panel-open time to keep pagination stable.
    names = member.get("available_cards", [])
    per_page = 8
    pages = max(1, (len(names) + per_page - 1) // per_page)
    page = max(0, min(int(page), pages - 1))
    rows = []
    chunk = names[page * per_page:(page + 1) * per_page]
    for i in range(0, len(chunk), 2):
        row = []
        for name in chunk[i:i+2]:
            mark = "✅ " if name in selected else "▫️ "
            idx = names.index(name)
            row.append(InlineKeyboardButton(mark + name[:24], callback_data=f"wf:toggle:{fight['id']}:{idx}"))
        rows.append(row)
    nav=[]
    if page > 0: nav.append(InlineKeyboardButton("⬅️ قبلی", callback_data=f"wf:page:{fight['id']}:{page-1}"))
    nav.append(InlineKeyboardButton(f"{page+1}/{pages}", callback_data="wf:noop"))
    if page + 1 < pages: nav.append(InlineKeyboardButton("بعدی ➡️", callback_data=f"wf:page:{fight['id']}:{page+1}"))
    if nav: rows.append(nav)
    rows.append([InlineKeyboardButton(f"☑️ تأیید ترکیب ({len(selected)}/5)", callback_data=f"wf:confirm:{fight['id']}")])
    return InlineKeyboardMarkup(rows)


def world_fight_selection_text(fight, user_id, page=0):
    member=fight.get("players",{}).get(str(user_id),{})
    names=member.get("available_cards",[]); selected=member.get("cards",[])
    pages=max(1,(len(names)+7)//8)
    return (f"🎴 انتخاب ترکیب فایت | {fight['mode']}\n"
            f"بازیکن: {member.get('name','')}\n"
            f"۵ کارت انتخاب کن: {len(selected)}/5\n"
            f"صفحه {page+1}/{pages}\n\n"
            + ("\n".join(f"✅ {x}" for x in selected) if selected else "هنوز کارتی انتخاب نکردی.")
            + "\n\nبرای انتخاب یا لغو، روی دکمه کارت بزن.")


def world_fight_lobby_markup(fid, accepted=False, team_mode=False):
    rows=[]
    if not accepted:
        rows.append([InlineKeyboardButton("✅ پذیرش فایت", callback_data=f"wf:accept:{fid}")])
    elif team_mode:
        rows.append([InlineKeyboardButton("🔵 پیوستن به تیم آبی", callback_data=f"wf:join:{fid}:A"),
                     InlineKeyboardButton("🔴 پیوستن به تیم قرمز", callback_data=f"wf:join:{fid}:B")])
    return InlineKeyboardMarkup(rows) if rows else None


async def world_fight_finish_callback(q, data, fight):
    needed=fight["players_per_side"]
    all_joined=all(len(fight["teams"][side])==needed for side in ("A","B"))
    all_selected=all(fight["players"].get(str(uid),{}).get("confirmed") for side in ("A","B") for uid in fight["teams"][side])
    if not (all_joined and all_selected):
        world_save(data)
        await q.message.reply_text("✅ ترکیبت ثبت شد!\n\n"+world_fight_status(fight))
        return
    scores={"A":0,"B":0}; report=[f"🏁 نتیجه CHARACTER FIGHT | {fight['mode']}",""]
    for side,label in (("A","🔵 تیم آبی"),("B","🔴 تیم قرمز")):
        report.append(label)
        for uid in fight["teams"][side]:
            profile=data.get("players",{}).get(str(uid),{}); member=fight["players"][str(uid)]
            subtotal=0; report.append(f"👤 {member['name']}")
            chem_bonus, active_chemistries = world_chemistry_bonus(profile, member["cards"])
            for card_name in member["cards"]:
                if world_card_is_injured(profile, card_name):
                    report.append(f"🩹 {card_name} مصدوم است و در ترکیب قابل استفاده نیست.")
                    continue
                cp=world_fight_card_power(profile,card_name); subtotal+=cp
                info=world_card_info(card_name); rarity=info[1] if info else "?"
                lvl=world_card_level(profile,card_name); pr=world_card_power_rank(profile,card_name)
                report.append(f"• {card_name} — {cp} قدرت | Lv.{lvl} | {WORLD_POWER_RANK_BADGES[pr]} | {rarity}")
            if chem_bonus:
                chem_extra = round(subtotal * chem_bonus)
                subtotal += chem_extra
                report.append("🔗 شیمی فعال: " + ", ".join(active_chemistries) + f" | پاداش +{chem_extra} قدرت")
            combos, combo_bonus = world_combo_for_selected(profile, member["cards"])
            if combos:
                combo_extra = round(subtotal * combo_bonus)
                subtotal += combo_extra
                for move, ca, cb, pct in combos:
                    report.append(f"💥 COMBO فعال: {move} ({ca} + {cb}) | +{round(pct*100)}%")
                report.append(f"قدرت اضافه Combo: +{combo_extra}")
            scores[side]+=subtotal; report.append(f"قدرت این بازیکن: {subtotal}\n")
        report.append(f"قدرت مجموع {label}: {scores[side]}\n")
    a_roll=random.uniform(0.96,1.04); b_roll=random.uniform(0.96,1.04)
    final_a=round(scores["A"]*a_roll); final_b=round(scores["B"]*b_roll)
    report += [f"🎲 ضریب مسابقه: آبی {a_roll:.3f} | قرمز {b_roll:.3f}",f"🔵 امتیاز نهایی: {final_a}",f"🔴 امتیاز نهایی: {final_b}",""]
    report.append("🤝 نتیجه: مساوی!" if final_a==final_b else "🏆 برنده: "+("تیم آبی" if final_a>final_b else "تیم قرمز"))
    fight["status"]="finished"; fight["result"]={"A":final_a,"B":final_b,"at":int(time.time())}
    world_save(data)
    report_text = "\n".join(report)
    # Telegram limits each message to 4096 characters; split long team reports safely.
    chunks = []
    current = ""
    for line in report_text.splitlines():
        candidate = line if not current else current + "\n" + line
        if len(candidate) > 3800 and current:
            chunks.append(current)
            current = line
        else:
            current = candidate
    if current:
        chunks.append(current)
    for chunk in chunks:
        await q.message.reply_text(chunk)


def world_training_card_markup(player, user_id):
    names = [n for n, count in sorted(player.get("cards", {}).items()) if int(count) > 0 and world_card_info(n)]
    rows = []
    for i in range(0, len(names), 2):
        rows.append([InlineKeyboardButton(n[:28], callback_data=f"wtrain:card:{user_id}:{names.index(n)}") for n in names[i:i+2]])
    return names, InlineKeyboardMarkup(rows) if rows else None


def world_training_stat_markup(user_id):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(WORLD_TRAINING_STATS["shooting"][0], callback_data=f"wtrain:stat:{user_id}:shooting"),
         InlineKeyboardButton(WORLD_TRAINING_STATS["dribbling"][0], callback_data=f"wtrain:stat:{user_id}:dribbling")],
        [InlineKeyboardButton(WORLD_TRAINING_STATS["defense"][0], callback_data=f"wtrain:stat:{user_id}:defense"),
         InlineKeyboardButton(WORLD_TRAINING_STATS["vision"][0], callback_data=f"wtrain:stat:{user_id}:vision")],
    ])


def world_training_duration_markup(user_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=f"wtrain:time:{user_id}:{key}")]
        for key, (_, _, label) in WORLD_TRAINING_PLANS.items()])


async def world_training_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    parts = q.data.split(":")
    if len(parts) < 4:
        await q.answer(); return
    action, owner_id = parts[1], parts[2]
    if str(q.from_user.id) != owner_id:
        await q.answer("این پنل مخصوص صاحبشه.", show_alert=True); return
    data = world_load(); player = world_player(data, q.from_user)
    if action == "card":
        names = context.user_data.get("world_training_cards", [])
        idx = int(parts[3])
        if idx < 0 or idx >= len(names):
            await q.answer("فهرست کارت‌ها منقضی شده؛ دوباره بلو تمرین رو بزن.", show_alert=True); return
        card = names[idx]
        if int(player.get("cards", {}).get(card, 0)) <= 0:
            await q.answer("این کارت در کلکسیونت نیست.", show_alert=True); return
        if world_card_is_injured(player, card):
            await q.answer("کارت مصدومه و فعلاً نمی‌تونه تمرین کنه.", show_alert=True); return
        state = world_training_state(player, card)
        if state.get("active"):
            await q.answer("این کارت همین الان در حال تمرینه.", show_alert=True); return
        context.user_data["world_training_card"] = card
        await q.answer()
        await q.message.reply_text(f"🏋️ کارت انتخاب شد: {card}\nنوع تمرین رو انتخاب کن:", reply_markup=world_training_stat_markup(q.from_user.id))
        return
    card = context.user_data.get("world_training_card")
    if not card or int(player.get("cards", {}).get(card, 0)) <= 0:
        await q.answer("کارت تمرین پیدا نشد؛ دوباره بلو تمرین رو بزن.", show_alert=True); return
    state = world_training_state(player, card)
    if state.get("active"):
        await q.answer("این کارت همین الان در حال تمرینه.", show_alert=True); return
    if action == "stat":
        stat = parts[3]
        if stat not in WORLD_TRAINING_STATS:
            await q.answer("نوع تمرین نامعتبره.", show_alert=True); return
        context.user_data["world_training_stat"] = stat
        await q.answer()
        await q.message.reply_text(f"🎴 {card}\nتمرین: {WORLD_TRAINING_STATS[stat][0]}\nمدت تمرین رو انتخاب کن:", reply_markup=world_training_duration_markup(q.from_user.id))
        return
    if action == "time":
        plan = parts[3]
        stat = context.user_data.get("world_training_stat")
        if plan not in WORLD_TRAINING_PLANS or stat not in WORLD_TRAINING_STATS:
            await q.answer("اطلاعات تمرین منقضی شده؛ دوباره شروع کن.", show_alert=True); return
        seconds, xp, label = WORLD_TRAINING_PLANS[plan]
        now = int(time.time())
        state["active"] = {"stat": stat, "started_at": now, "ends_at": now + seconds,
                           "xp": xp, "chat_id": q.message.chat_id}
        world_save(data); await q.answer("تمرین شروع شد!")
        await q.message.reply_text(f"🏋️ تمرین شروع شد!\n🎴 {card}\nنوع: {WORLD_TRAINING_STATS[stat][0]}\nمدت: {label}\nپاداش: {xp} EXP\n\nبعد از پایان زمان، EXP خودکار ثبت می‌شه؛ حتی اگر ربات یا خودت آفلاین باشی.")
        return
    await q.answer()


async def world_fight_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; data=world_load(); user=q.from_user; player=world_player(data,user)
    parts=q.data.split(":"); action=parts[1]
    if action=="noop": await q.answer(); return
    fid=parts[2] if len(parts)>2 else ""; fight=data.get("fights",{}).get(fid)
    if not fight or fight.get("status")!="lobby" or int(fight.get("expires",0))<int(time.time()):
        await q.answer("این فایت فعال نیست یا مهلتش تمام شده.",show_alert=True); return
    uid=str(user.id); member=fight.get("players",{}).get(uid)
    if action=="accept":
        if user.id not in fight["teams"]["B"]: await q.answer("فقط حریف دعوت‌شده می‌تواند بپذیرد.",show_alert=True); return
        fight["accepted"]=True; world_save(data); await q.answer("فایت پذیرفته شد!")
        await q.message.edit_reply_markup(reply_markup=world_fight_lobby_markup(fid,True,fight["players_per_side"]>1))
        for side in ("A","B"):
            for member_id in fight["teams"][side]:
                prof=data.get("players",{}).get(str(member_id),{})
                fight["players"][str(member_id)]["available_cards"]=[n for n,c in sorted(prof.get("cards",{}).items()) if int(c)>0 and world_card_info(n) and not world_card_is_injured(prof,n)]
        world_save(data)
        for member_id in fight["teams"]["A"]+fight["teams"]["B"]:
            try:
                await context.bot.send_message(fight["chat_id"], f"🎴 پنل انتخاب کارت برای {fight['players'][str(member_id)]['name']}\nپنل در همین گروه است؛ فقط صاحب پنل می‌تواند دکمه‌های خودش را بزند.", reply_markup=world_fight_selection_markup(fight,member_id,0))
            except Exception: pass
        return
    if action=="join":
        side=parts[3].upper()
        if not fight.get("accepted"): await q.answer("اول فایت باید پذیرفته شود.",show_alert=True); return
        if uid in fight["players"]: await q.answer("از قبل عضو فایت هستی.",show_alert=True); return
        if len(fight["teams"][side])>=fight["players_per_side"]: await q.answer("ظرفیت این تیم تکمیل است.",show_alert=True); return
        owned=[n for n,c in sorted(player.get("cards",{}).items()) if int(c)>0 and world_card_info(n) and not world_card_is_injured(player,n)]
        if len(owned)<5: await q.answer("حداقل ۵ کارت لازم داری.",show_alert=True); return
        fight["teams"][side].append(user.id); fight["players"][uid]={"name":user.full_name,"cards":[],"available_cards":owned,"confirmed":False}
        world_save(data); await q.answer("به تیم اضافه شدی!")
        await q.message.reply_text(f"✅ {user.full_name} به تیم {'آبی' if side=='A' else 'قرمز'} پیوست.")
        await context.bot.send_message(fight["chat_id"], f"🎴 پنل انتخاب کارت برای {user.full_name}\nپنل در همین گروه است؛ فقط صاحب پنل می‌تواند دکمه‌های خودش را بزند.", reply_markup=world_fight_selection_markup(fight,user.id,0))
        return
    if not member: await q.answer("عضو این فایت نیستی.",show_alert=True); return
    if action in ("page","toggle","confirm") and not fight.get("accepted"):
        await q.answer("اول فایت را بپذیر.",show_alert=True); return
    if action=="page":
        page=int(parts[3]); await q.answer(); await q.edit_message_text(world_fight_selection_text(fight,user.id,page),reply_markup=world_fight_selection_markup(fight,user.id,page)); return
    if action=="toggle":
        idx=int(parts[3]); names=member.get("available_cards",[])
        if idx<0 or idx>=len(names): await q.answer("کارت معتبر نیست.",show_alert=True); return
        name=names[idx]; selected=member.setdefault("cards",[])
        if name in selected: selected.remove(name)
        elif len(selected)>=5: await q.answer("فقط ۵ کارت می‌تونی انتخاب کنی.",show_alert=True); return
        else: selected.append(name)
        member["confirmed"]=False; world_save(data); await q.answer("انتخاب شد" if name in selected else "لغو شد")
        page=idx//8; await q.edit_message_text(world_fight_selection_text(fight,user.id,page),reply_markup=world_fight_selection_markup(fight,user.id,page)); return
    if action=="confirm":
        if len(member.get("cards",[]))!=5: await q.answer("باید دقیقاً ۵ کارت انتخاب کنی.",show_alert=True); return
        member["confirmed"]=True; world_save(data); await q.answer("ترکیب نهایی شد!")
        await q.edit_message_text("✅ ترکیبت تأیید شد. تا تکمیل ترکیب همه بازیکنان منتظر بمون.\n\n"+world_fight_status(fight))
        await world_fight_finish_callback(q,data,fight); return
    await q.answer()


async def world_fight_text_handler(update, context, data, player, cmd):
    msg = update.effective_message
    user = update.effective_user
    low = cmd.casefold()
    fights = data.setdefault("fights", {})

    # Challenge must be sent as a reply to the opponent's message in a group.
    m = re.fullmatch(r"بلو فایت\s+(1v1|2v2|3v3|5v5)", low)
    if m:
        if not msg.reply_to_message or not msg.reply_to_message.from_user:
            await msg.reply_text("برای شروع فایت، روی پیام حریف ریپلای کن و بنویس: بلو فایت 1v1\nحالت‌ها: 1v1، 2v2، 3v3، 5v5")
            return True
        opponent = msg.reply_to_message.from_user
        if opponent.is_bot or opponent.id == user.id:
            await msg.reply_text("❌ حریف معتبر انتخاب کن."); return True
        mode = m.group(1); per_side = WORLD_FIGHT_SIZES[mode]
        if len(player.get("cards", {})) < 5:
            await msg.reply_text("❌ برای فایت باید حداقل ۵ کارت در کلکسیونت داشته باشی."); return True
        opponent_profile = data.get("players", {}).get(str(opponent.id), {})
        if len(opponent_profile.get("cards", {})) < 5:
            await msg.reply_text("❌ حریف هنوز حداقل ۵ کارت در کلکسیونش ندارد."); return True
        fid = str(int(time.time()*1000)) + str(user.id)[-4:]
        fight = {"id": fid, "chat_id": msg.chat_id, "mode": mode, "players_per_side": per_side,
                 "teams": {"A": [user.id], "B": [opponent.id]},
                 "players": {str(user.id): {"name": user.full_name, "cards": []},
                             str(opponent.id): {"name": opponent.full_name, "cards": []}},
                 "status": "lobby", "created": int(time.time()), "expires": int(time.time())+1800}
        fights[fid] = fight; world_save(data)
        await msg.reply_text("⚔️ چالش فایت ثبت شد!\n" + world_fight_status(fight) +
            "\n\nحریف با دکمه زیر فایت را قبول کند.",
            reply_markup=world_fight_lobby_markup(fid, False, per_side > 1))
        return True

    m = re.fullmatch(r"بلو قبول فایت\s+(\d+)", low)
    if m:
        fid=m.group(1); fight=fights.get(fid)
        if not fight or fight.get("status")!="lobby" or int(fight.get("expires",0))<int(time.time()):
            await msg.reply_text("❌ این فایت وجود ندارد یا مهلتش تمام شده."); return True
        if not msg.reply_to_message or msg.reply_to_message.message_id == 0:
            await msg.reply_text("برای پذیرش، روی پیام چالش ریپلای کن و شناسه فایت را وارد کن."); return True
        if user.id not in fight["teams"]["B"]:
            await msg.reply_text("❌ فقط حریفی که به او چالش داده شده می‌تواند آن را بپذیرد."); return True
        fight["accepted"] = True; world_save(data)
        await msg.reply_text("✅ چالش پذیرفته شد! هر بازیکن می‌تواند با دستور زیر ۵ کارت خودش را انتخاب کند:\n"
            f"بلو انتخاب فایت {fid} اسم کارت ۱ | اسم کارت ۲ | اسم کارت ۳ | اسم کارت ۴ | اسم کارت ۵\n\n"
            + world_fight_status(fight))
        return True

    m = re.fullmatch(r"بلو پیوستن فایت\s+(\d+)\s+([ab])", low)
    if m:
        fid, side=m.group(1),m.group(2).upper(); fight=fights.get(fid)
        if not fight or fight.get("status")!="lobby" or int(fight.get("expires",0))<int(time.time()):
            await msg.reply_text("❌ لابی فایت پیدا نشد یا مهلتش تمام شده."); return True
        if not fight.get("accepted"):
            await msg.reply_text("⏳ اول حریف اصلی باید چالش را بپذیرد."); return True
        if user.id in fight["teams"]["A"] or user.id in fight["teams"]["B"]:
            await msg.reply_text("تو از قبل عضو این فایت هستی."); return True
        if len(fight["teams"][side]) >= fight["players_per_side"]:
            await msg.reply_text("ظرفیت این تیم تکمیل شده."); return True
        if len(player.get("cards",{})) < 5:
            await msg.reply_text("برای شرکت باید حداقل ۵ کارت داشته باشی."); return True
        fight["teams"][side].append(user.id); fight["players"][str(user.id)]={"name":user.full_name,"cards":[]}
        world_save(data); await msg.reply_text("✅ به تیم پیوستی. حالا ۵ کارتت رو انتخاب کن:\n"
            f"بلو انتخاب فایت {fid} اسم کارت ۱ | اسم کارت ۲ | اسم کارت ۳ | اسم کارت ۴ | اسم کارت ۵\n\n"+world_fight_status(fight))
        return True

    m = re.fullmatch(r"بلو انتخاب فایت\s+(\d+)\s+(.+)", cmd, flags=re.IGNORECASE)
    if m:
        fid, raw_cards=m.group(1),m.group(2); fight=fights.get(fid)
        if not fight or fight.get("status")!="lobby" or not fight.get("accepted"):
            await msg.reply_text("❌ فایت فعال و پذیرفته‌شده‌ای با این شناسه پیدا نشد."); return True
        member=fight.get("players",{}).get(str(user.id))
        if member is None:
            await msg.reply_text("❌ عضو این فایت نیستی."); return True
        names=[x.strip() for x in raw_cards.split("|")]
        if len(names)!=5 or len(set(names))!=5:
            await msg.reply_text("❌ باید دقیقاً ۵ کارت متفاوت وارد کنی و بین اسم‌ها | بگذاری."); return True
        owned=player.get("cards",{})
        missing=[n for n in names if n not in owned or int(owned.get(n,0))<1 or not world_card_info(n) or world_card_is_injured(player,n)]
        if missing:
            await msg.reply_text("❌ این کارت‌ها در کلکسیونت نیستند: "+", ".join(missing)); return True
        member["cards"]=names; world_save(data)
        needed=fight["players_per_side"]
        all_joined=all(len(fight["teams"][side])==needed for side in ("A","B"))
        all_selected=all(len(fight["players"].get(str(uid),{}).get("cards",[]))==5 for side in ("A","B") for uid in fight["teams"][side])
        if all_joined and all_selected:
            scores={"A":0,"B":0}; report=[f"🏁 نتیجه CHARACTER FIGHT | {fight['mode']}",""]
            for side,label in (("A","🔵 تیم آبی"),("B","🔴 تیم قرمز")):
                report.append(label)
                for uid in fight["teams"][side]:
                    profile=data.get("players",{}).get(str(uid),{})
                    selected=fight["players"][str(uid)]["cards"]
                    subtotal=0; report.append(f"👤 {fight['players'][str(uid)]['name']}")
                    chem_bonus, active_chemistries = world_chemistry_bonus(profile, selected)
                    for card_name in selected:
                        if world_card_is_injured(profile, card_name):
                            report.append(f"🩹 {card_name} مصدوم است و قدرتی اضافه نمی‌کند.")
                            continue
                        cp=world_fight_card_power(profile,card_name); subtotal+=cp
                        rarity=world_card_info(card_name)[1]; lvl=world_card_level(profile,card_name); pr=world_card_power_rank(profile,card_name)
                        report.append(f"• {card_name} — {cp} قدرت | Lv.{lvl} | {WORLD_POWER_RANK_BADGES[pr]} | {rarity}")
                    if chem_bonus:
                        chem_extra=round(subtotal*chem_bonus); subtotal+=chem_extra
                        report.append("🔗 شیمی فعال: "+", ".join(active_chemistries)+f" | پاداش +{chem_extra} قدرت")
                    combos, combo_bonus = world_combo_for_selected(profile, selected)
                    if combos:
                        combo_extra=round(subtotal*combo_bonus); subtotal+=combo_extra
                        for move, ca, cb, pct in combos:
                            report.append(f"💥 COMBO فعال: {move} ({ca} + {cb}) | +{round(pct*100)}%")
                        report.append(f"قدرت اضافه Combo: +{combo_extra}")
                    scores[side]+=subtotal; report.append(f"قدرت این بازیکن: {subtotal}\n")
                report.append(f"قدرت مجموع {label}: {scores[side]}\n")
            # Small controlled variance avoids making the higher displayed score an absolute certainty.
            a_roll=random.uniform(0.96,1.04); b_roll=random.uniform(0.96,1.04)
            final_a=round(scores["A"]*a_roll); final_b=round(scores["B"]*b_roll)
            report += [f"🎲 ضریب مسابقه: آبی {a_roll:.3f} | قرمز {b_roll:.3f}",f"🔵 امتیاز نهایی: {final_a}",f"🔴 امتیاز نهایی: {final_b}",""]
            if final_a==final_b: report.append("🤝 نتیجه: مساوی!")
            else: report.append("🏆 برنده: "+("تیم آبی" if final_a>final_b else "تیم قرمز"))
            fight["status"]="finished"; fight["result"]={"A":final_a,"B":final_b,"at":int(time.time())}
            world_save(data); await msg.reply_text("\n".join(report)); return True
        await msg.reply_text("✅ ۵ کارتت ثبت شد!\n\n"+world_fight_status(fight)); return True

    if low in ("بلو فایت", "بلو فایت هلپ", "بلو فایت help"):
        await msg.reply_text("⚔️ CHARACTER FIGHT\nروی پیام حریف ریپلای کن و بنویس: بلو فایت 1v1 (یا 2v2 / 3v3 / 5v5).\nحریف با دکمه پذیرش وارد می‌شود؛ هم‌تیمی‌ها با دکمه تیم آبی/قرمز می‌پیوندند.\nبعد از پذیرش، پنل انتخاب کارت داخل همان گروه فرستاده می‌شود؛ ۵ کارت را با لمس دکمه‌ها انتخاب و تأیید کن. نیازی به نوشتن اسم کارت یا شناسه نیست.")
        return True
    return False


async def world_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg=update.effective_message; user=update.effective_user
    if not msg or not msg.text or not user: return
    raw=unicodedata.normalize("NFKC",msg.text).strip(); cmd=re.sub(r"\s+"," ",raw); low=cmd.lower()
    if not low.startswith("بلو"): return
    data=world_load(); player=world_player(data,user)
    if world_training_settle(data):
        world_save(data)
    if await world_fight_text_handler(update, context, data, player, cmd):
        return
    if await world_extra_text_handler(update, context):
        return
    if low in ("بلو تمرین", "بلو ترینینگ", "بلو training"):
        names, markup = world_training_card_markup(player, user.id)
        context.user_data["world_training_cards"] = names
        if not names:
            await msg.reply_text("هنوز کارتی برای تمرین نداری."); return
        await msg.reply_text("🏋️ BLUE LOCK TRAINING\nیک کارت از کلکسیونت انتخاب کن:", reply_markup=markup); return
    if low in ("بلو وضعیت تمرین", "بلو تمرین ها", "بلو تمرین‌ها"):
        lines = ["🏋️ وضعیت تمرین کارت‌ها"]
        for card_name, state in player.get("card_training", {}).items():
            active = state.get("active")
            if active:
                left = max(0, int(active.get("ends_at", 0)) - int(time.time()))
                lines.append(f"⏳ {card_name}: {WORLD_TRAINING_STATS[active['stat']][0]} | {left//3600}ساعت {(left%3600)//60}دقیقه باقی‌مانده")
            else:
                levels = state.get("stats", {})
                summary = " | ".join(f"{WORLD_TRAINING_STATS[k][0]} Lv.{int(v.get('level',0))} ({int(v.get('xp',0))} EXP)" for k,v in levels.items() if int(v.get("xp",0)) or int(v.get("level",0)))
                if summary: lines.append(f"🟢 {card_name}: {summary}")
        await msg.reply_text("\n".join(lines) if len(lines)>1 else "هنوز تمرینی ثبت نکردی."); return
    if low in ("بلو شیمی", "بلو کمستری", "بلو chemistry"):
        lines = ["🔗 BLUE CHEMISTRY | LIMITED", "برای تلاش جهت دریافت هر شیمی بنویس: بلو جذب شیمی شماره", "شیمی فقط وقتی در فایت فعال می‌شود که هر دو کارت در ترکیب ۵تایی باشند.", ""]
        for i, item in enumerate(WORLD_CHEMISTRIES, 1):
            a, b, title, cost, chance, bonus = item
            owned = "✅" if title in player.get("chemistries", []) else "▫️"
            lines.append(f"{i}. {owned} {a} + {b} | {title} | شانس {chance}% | {cost:,} اگو | قدرت +{round(bonus*100)}%")
        await msg.reply_text("\n".join(lines)); return
    if low.startswith("بلو جذب شیمی "):
        m = re.fullmatch(r"بلو جذب شیمی\s+(\d+)", cmd, flags=re.IGNORECASE)
        if not m or not 1 <= int(m.group(1)) <= len(WORLD_CHEMISTRIES):
            await msg.reply_text("شماره شیمی معتبر نیست. فهرست: بلو شیمی"); return
        item = WORLD_CHEMISTRIES[int(m.group(1))-1]
        a, b, title, cost, chance, bonus = item
        if title in player.setdefault("chemistries", []):
            await msg.reply_text("این شیمی رو قبلاً گرفتی."); return
        if player.get("coins", 0) < cost:
            await msg.reply_text(f"برای تلاش این شیمی {cost:,} اگو لازمه."); return
        player["coins"] -= cost
        if random.random() * 100 < chance:
            player["chemistries"].append(title)
            result = f"🎉 LIMITED CHEMISTRY UNLOCKED!\n🔗 {title}\n{a} + {b}\n⚡ قدرت ترکیب در فایت: +{round(bonus*100)}%"
        else:
            result = f"🍀 این بار شیمی آزاد نشد.\n🔗 {title}\nهزینه تلاش: {cost:,} اگو\nشانس این شیمی: {chance}%"
        world_save(data); await msg.reply_text(result); return
    if low in ("بلو ریکاوری", "بلو درمان", "بلو وضعیت کارت"):
        lines = ["🏥 PLAYER RECOVERY | وضعیت کارت‌ها"]
        for card_name, count in sorted(player.get("cards", {}).items()):
            if int(count) <= 0: continue
            state = world_card_injury_state(player, card_name)
            until = int(state.get("injured_until", 0) or 0)
            if until > int(time.time()):
                left = until-int(time.time())
                lines.append(f"🩹 {card_name}: مصدوم | {left//3600} ساعت و {(left%3600)//60} دقیقه باقی‌مانده")
            else:
                claims = int(state.get("ego_claims", 0))
                lines.append(f"🟢 {card_name}: سالم | استفاده از بلو اگو: {claims}/{WORLD_INJURY_LIMIT_EGO_CLAIMS}")
        await msg.reply_text("\n".join(lines)); return
    if low in ("بلو کوئست", "بلو کوئست روزانه", "بلو مأموریت روزانه", "بلو ماموریت روزانه"):
        world_save(data); await msg.reply_text(world_daily_quest_text(player)); return
    if low.startswith("بلو هدیه کارت "):
        if not world_owner(user): await msg.reply_text("⛔ فقط مالک اصلی ربات اجازه این کار رو داره."); return
        raw=cmd[len("بلو هدیه کارت "):].strip(); target_id=world_owner_target_id(msg,raw,data)
        if "|" in raw:
            card_name,target_text=[x.strip() for x in raw.split("|",1)]; target_id=world_owner_target_id(msg,target_text,data)
        else: card_name=raw
        if not world_card_info(card_name) or not target_id:
            await msg.reply_text("فرمت: بلو هدیه کارت اسم دقیق کارت | آیدی یا @یوزرنیم\nیا روی پیام بازیکن ریپلای کن: بلو هدیه کارت اسم دقیق کارت"); return
        receiver=data.setdefault("players",{}).get(str(target_id))
        if receiver is None: receiver={"name":f"کاربر {target_id}","coins":WORLD_START_COINS,"cards":{},"upgrades":{},"shards":0,"active_card":"","last_ego_claim":0}; data["players"][str(target_id)]=receiver
        receiver.setdefault("cards",{})[card_name]=int(receiver["cards"].get(card_name,0))+1; receiver.setdefault("upgrades",{}).setdefault(card_name,1)
        world_save(data); await msg.reply_text(f"🎁 کارت {card_name} به بازیکن {target_id} داده شد."); return
    if low.startswith("بلو هدیه اگو"):
        if not world_owner(user): await msg.reply_text("⛔ فقط مالک اصلی ربات اجازه این کار رو داره."); return
        rest=cmd[len("بلو هدیه اگو"):].strip(); parts=rest.split(); amount=int(parts[0]) if parts and parts[0].isdigit() else 0
        target_id=world_owner_target_id(msg,rest,data)
        if amount<=0 or not target_id: await msg.reply_text("فرمت: بلو هدیه اگو مقدار آیدی یا @یوزرنیم\nیا روی پیام بازیکن ریپلای کن: بلو هدیه اگو مقدار"); return
        receiver=data.setdefault("players",{}).get(str(target_id))
        if receiver is None: receiver={"name":f"کاربر {target_id}","coins":WORLD_START_COINS,"cards":{},"upgrades":{},"shards":0,"active_card":"","last_ego_claim":0}; data["players"][str(target_id)]=receiver
        receiver["coins"]=int(receiver.get("coins",0))+amount; world_save(data); await msg.reply_text(f"🎁 {amount:,} اگو به بازیکن {target_id} داده شد."); return
    if low.startswith("بلو همگانی "):
        if not world_owner(user): await msg.reply_text("⛔ فقط مالک اصلی ربات می‌تونه رویداد همگانی اجرا کنه."); return
        m=re.fullmatch(r"بلو همگانی\s+(\d+)",cmd)
        if not m: await msg.reply_text("فرمت: بلو همگانی 400"); return
        amount=int(m.group(1))
        if not 1<=amount<=100000: await msg.reply_text("مقدار باید بین ۱ تا ۱۰۰٬۰۰۰ اگو باشه."); return
        count=0
        for profile in data.setdefault("players",{}).values(): profile["coins"]=int(profile.get("coins",0))+amount; count+=1
        data.setdefault("global_events",[]).append({"amount":amount,"players":count,"by":str(user.id),"at":int(time.time())})
        world_save(data); await msg.reply_text(f"🎉 رویداد همگانی انجام شد؛ به {count} بازیکن هرکدام {amount:,} اگو داده شد."); return
    if low in ("بلو اگو لاکی", "بلو جذب لاکی", "بلو lucky"):
        lucky={"Rare":27,"Epic":16,"Legendary":8,"Mythic":4,"Master":1.7,"Exclusive":0.3}
        if player["coins"]<30000: await msg.reply_text("برای جذب لاکی ۳۰٬۰۰۰ اگو لازمه."); return
        player["coins"]-=30000; rarity=random.choices(list(lucky),weights=list(lucky.values()),k=1)[0]
        card=random.choice([c for c in WORLD_CARDS if c[1]==rarity]); name=card[0]; duplicate=player.setdefault("cards",{}).get(name,0)>0
        player["cards"][name]=int(player["cards"].get(name,0))+1; player.setdefault("upgrades",{}).setdefault(name,1); player["pulls"]=int(player.get("pulls",0))+1
        if duplicate: player["shards"]=int(player.get("shards",0))+10
        bonus=world_quest_progress(player,"pull1")+world_quest_progress(player,"pull3")
        if rarity in ("Legendary","Mythic","Master","Exclusive"): bonus+=world_quest_progress(player,"legendary")
        world_save(data); await msg.reply_text(f"🍀 EGO LUCKY | ۳۰٬۰۰۰ اگو\n{WORLD_RANK_EMOJI[rarity]} {name}\n🏅 {rarity}"+("\n♻️ تکراری؛ ۱۰ تکه کارت" if duplicate else "\n✨ کارت جدید!")+(f"\n🎁 جایزه کوئست: {bonus} اگو" if bonus else "")); return
    if low in ("بلو پنالتی", "بلو اگو پنالتی"):
        game_id=f"{user.id}_{int(time.time()*1000)}"; data.setdefault("events",{})[game_id]={"kind":"penalty","user_id":user.id,"chat_id":msg.chat_id,"shots":0,"goals":0,"done":False,"expires":int(time.time())+300}
        world_save(data); await msg.reply_text("🥅 پنالتی اگو\n۵ بار ایموجی توپ فوتبال ⚽ رو از بخش ایموجی‌های متحرک تلگرام بفرست.\nهر پرتاب یک ضربه حساب می‌شه؛ حداقل ۳ گل از ۵ ضربه = ۱۱۰ اگو.\n⚽ شروع کن!"); return
    if low in ("بلو اگو هلپ", "بلو اگو help", "بلو ego help"):
        help_text = (
            "🟦 BLUE LOCK WORLD | EGO HELP\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "💰 اقتصاد و کلکسیون\n"
            "• بلو کیف پول — موجودی اگو و تکه‌کارت\n"
            "• بلو روزانه — دریافت جایزه روزانه\n"
            "• بلو اگو — برداشت درآمد کارت فعال؛ سقف موجودیِ جمع‌شده ۱۰۰٬۰۰۰ اگو\n"
            "• بلو جذب — جذب شخصیت با ۲۰٬۰۰۰ اگو\n"
            "• بلو اگو لاکی — جذب ویژه با ۳۰٬۰۰۰ اگو\n"
            "• بلو شیمی — فهرست ۲۰ شیمی Limited و شانس/هزینه آن‌ها\n"
            "• بلو جذب شیمی شماره — تلاش برای دریافت شیمی انتخابی\n"
            "• بلو ریکاوری — وضعیت خستگی و مصدومیت کارت‌ها\n"
            "• بلو کلکسیون — مشاهده کارت‌ها و Power Rank\n"
            "• بلو کارت فعال اسم کارت — انتخاب و مشاهده کارت\n"
            "• بلو ارتقا اسم کارت — افزایش Level کارت با اگو\n"
            "• بلو رنک کارت اسم کارت — افزایش Power Rank با تکه‌کارت\n"
            "• بلو هدیه مقدار — با ریپلای به بازیکن\n\n"
            "🌐 GLOBAL MARKET\n"
            "• بلو بازار — مشاهده آگهی‌های بازار جهانی\n"
            "• بلو فروش کارت اسم کارت قیمت — ثبت آگهی فروش\n"
            "• بلو خرید کارت شناسه — خرید کارت\n"
            "• بلو لغو فروش شناسه — لغو آگهی خودت\n"
            "• بلو پیشنهاد ترید کارت خودت | کارت درخواستی — با ریپلای به طرف مقابل\n"
            "• بلو قبول ترید شناسه / بلو رد ترید شناسه\n\n"
            "⚔️ CHARACTER FIGHT\n"
            "• روی پیام حریف ریپلای کن: بلو فایت 1v1 / 2v2 / 3v3 / 5v5\n"
            "• پذیرش: بلو قبول فایت شناسه\n"
            "• پیوستن هم‌تیمی: بلو پیوستن فایت شناسه A یا B\n"
            "• انتخاب دقیقاً ۵ کارت: بلو انتخاب فایت شناسه کارت۱ | کارت۲ | کارت۳ | کارت۴ | کارت۵\n"
            "• بعد از تکمیل اعضا و انتخاب کارت همه بازیکنان، نتیجه خودکار محاسبه می‌شود.\n\n"
            "📊 سایر\n"
            "• بلو رتبه‌بندی — جدول بازیکنان\n"
            "• بلو مأموریت — راهنمای مأموریت‌ها\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "🏅 Power Rank مستقل از Level فعلی کارت است.\n"
            "رنک‌ها: ⚪ D | 🟢 C | 🔵 B | 🟣 A | 🟡 S | 🟠 SS | 🔴 SSS | 💎 EX | 👑 LEGEND | 🌌 GOD\n"
            "💠 ارتقای Power Rank با تکه‌کارت انجام می‌شود و درآمد اگوی همان کارت را افزایش می‌دهد.\n"
            "هزینه ارتقا: ۱→۲:۲۰ | ۲→۳:۴۰ | ۳→۴:۷۰ | ۴→۵:۱۱۰ | ۵→۶:۱۶۰ | ۶→۷:۲۳۰ | ۷→۸:۳۲۰ | ۸→۹:۴۵۰ | ۹→۱۰:۶۰۰ تکه (مجموع ۲۰۰۰).\n"
            "⭐ Level کارت مستقل است و با Power Rank تغییر نمی‌کند.\n"
            "🛠 مدیریت Ability (فقط مالک اصلی):\n"
            "بلو تغییر ابیلیتی | اسم کارت | اسم فعلی | اسم جدید\n"
            "🛠 مالک: بلو هدیه کارت اسم کارت | آیدی / بلو هدیه اگو مقدار آیدی / بلو همگانی مقدار"
        )
        await msg.reply_text(help_text)
        return
    if low in ("بلو بازی","بلو world","بلو ورلد"):
        world_save(data)
        await msg.reply_text("🌍 BLUE LOCK WORLD\nاقتصاد و کلکسیون مستقل از بازی اصلی.\n🎴 جذب شخصیت: ۲۰٬۰۰۰ اگو با «بلو جذب».\n🎯 «بلو تارگت شوت» | 🧠 «بلو کویز»\n\n⚡ درآمد کارتت هر ثانیه جمع می‌شود؛ موجودی برداشت‌نشده کارت‌های عادی حداکثر ۱۰۰٬۰۰۰ اگو است؛ کارت‌های Exclusive تا ۳۰۰٬۰۰۰ اگو جمع می‌کنند. با رسیدن به سقف، درآمد متوقف می‌شود تا برداشت کنی. کول‌داون برداشت کارت عادی ۵ دقیقه و کارت Exclusive سه دقیقه است.\n🏋️ «بلو تمرین» برای شروع تمرین خودکار کارت و «بلو وضعیت تمرین» برای دیدن پیشرفت. EXP تمرین پس از پایان زمان خودکار ثبت می‌شود و سطح تمرین قدرت فایت را افزایش می‌دهد.\n🔗 «بلو شیمی» برای دیدن شیمی‌ها؛ اگر دو کارت هماهنگ و شیمی آن‌ها را داشته باشی، Combo اختصاصی در فایت فعال می‌شود.\n🎴 با «بلو کارت فعال اسم کارت» کارتت را انتخاب کن.\n⬆️ با «بلو ارتقا اسم کارت» Level کارت را با اگو بالا ببر.\n🏅 با «بلو رنک کارت اسم کارت» Power Rank را با تکه‌کارت ارتقا بده.",reply_markup=world_menu_markup()); return
    if low in ("بلو کیف پول","بلو موجودی","بلو سکه بازی"):
        world_save(data); await msg.reply_text(f"💰 کیف پول WORLD\n🪙 {player['coins']} Ego Coin\n💠 {player.get('shards',0)} تکه کارت\n🃏 کارت فعال: {player.get('active_card') or 'انتخاب نشده'}"); return
    if low in ("بلو اگو","بلو برداشت اگو","بلو دریافت اگو"):
        active=player.get("active_card")
        if not active or active not in player.get("cards",{}):
            await msg.reply_text("❌ اول یک کارت از کلکسیونت فعال کن: بلو کارت فعال اسم کارت"); return
        if world_card_is_injured(player, active):
            state = world_card_injury_state(player, active); left = int(state.get("injured_until", 0))-int(time.time())
            await msg.reply_text(f"🩹 کارت {active} مصدومه و تا {left//3600} ساعت و {(left%3600)//60} دقیقه دیگه استراحت می‌کنه."); return
        gain, remaining = world_collect_ego(player, active)
        world_save(data)
        if gain <= 0:
            await msg.reply_text(f"⏳ برداشت بعدی پس از {remaining//60:02d}:{remaining%60:02d} انجام می‌شه؛ درآمدت تا اون موقع ذخیره می‌مونه."); return
        injured, injury_left = world_record_ego_use(player, active)
        player["coins"]+=gain
        welcome_bonus = world_first_ego_spin_bonus(player)
        world_quest_progress(player,"ego2"); world_quest_progress(player,"ego10")
        world_save(data); extra = "\n🩹 کارت به‌دلیل استفاده زیاد مصدوم شد و ۲۴ ساعت استراحت می‌کند." if injured else ""
        bonus_text = f"\n🎁 جایزه اولین برداشت برای اسپین: +{welcome_bonus:,} اگو" if welcome_bonus else ""
        await msg.reply_text(f"⚡ EGO GENERATOR\n🃏 {active}\n💰 +{gain:,} Ego Coin{bonus_text}\n🏦 موجودی: {player['coins']:,}\n⏳ درآمد هر ثانیه جمع می‌شه؛ برداشت بعدی طبق کول‌داون کارت فعال انجام می‌شه.{extra}"); return
    if low in ("بلو روزانه","بلو جایزه روزانه"):
        await world_daily(update,context); return
    if low in ("بلو جذب","بلو جذب شخصیت","بلو گچا"):
        if player["coins"]<WORLD_PULL_COST: await msg.reply_text(f"برای جذب کارت {WORLD_PULL_COST} اگو لازمه."); return
        player["coins"]-=WORLD_PULL_COST; rarity=random.choices([x[0] for x in WORLD_RARITY_WEIGHT],weights=[x[1] for x in WORLD_RARITY_WEIGHT],k=1)[0]
        card=random.choice([c for c in WORLD_CARDS if c[1]==rarity]); name=card[0]; duplicate=player["cards"].get(name,0)>0
        player["cards"][name]=player["cards"].get(name,0)+1
        if duplicate: player["shards"]+=10
        player["pulls"]=player.get("pulls",0)+1; player.setdefault("upgrades",{}).setdefault(name,1)
        quest_bonus=world_quest_progress(player,"pull1")+world_quest_progress(player,"pull3")
        if rarity in ("Legendary","Mythic","Master","Exclusive"): quest_bonus+=world_quest_progress(player,"legendary")
        world_save(data)
        await msg.reply_text(f"🎴 جذب موفق!\n{WORLD_RANK_EMOJI[rarity]} {name}\n🏅 {rarity}\n"+("♻️ تکراری؛ ۱۰ تکه کارت گرفتی." if duplicate else "✨ کارت جدید به کلکسیون اضافه شد!")+(f"\n🎁 جایزه کوئست: {quest_bonus} اگو" if quest_bonus else "")); return
    if low in ("بلو کلکسیون","بلو کارت ها","بلو کارت‌ها"):
        cards=player.get("cards",{})
        if not cards: await msg.reply_text("کلکسیونت خالیه؛ با بلو جذب کارت بگیر!"); return
        lines=["📚 کلکسیون BLUE LOCK WORLD"]
        for name,count in sorted(cards.items()):
            c=world_card_info(name)
            if c:
                pr = world_card_power_rank(player, name)
                lines.append(f"{WORLD_RANK_EMOJI[c[1]]} {name} — {c[1]} ×{count} | Lv.{world_card_level(player,name)} | {WORLD_POWER_RANK_BADGES[pr]}"+(" ⭐ فعال" if player.get("active_card")==name else ""))
        world_save(data); await msg.reply_text("\n".join(lines)); return
    if low.startswith("بلو کارت فعال "):
        name=cmd[len("بلو کارت فعال "):].strip()
        if name not in player.get("cards",{}): await msg.reply_text("این کارت رو نداری؛ اسمش رو دقیق از کلکسیون کپی کن."); return
        player["active_card"]=name; world_quest_progress(player,"activate"); world_save(data); await world_send_card(update,context,player,name); return
    if low.startswith("بلو رنک کارت ") or low.startswith("بلو ارتقای رنک "):
        prefix = "بلو رنک کارت " if low.startswith("بلو رنک کارت ") else "بلو ارتقای رنک "
        name = cmd[len(prefix):].strip(); card = world_card_info(name)
        if not card or name not in player.get("cards", {}):
            await msg.reply_text("این کارت در کلکسیونت نیست؛ اسم دقیق کارت رو وارد کن."); return
        current_rank = world_card_power_rank(player, name)
        if current_rank >= WORLD_POWER_RANK_MAX:
            await msg.reply_text("🌌 این کارت به بالاترین Power Rank یعنی GOD رسیده."); return
        next_rank = current_rank + 1
        needed = WORLD_POWER_RANK_SHARD_COST[next_rank]
        shards = int(player.get("shards", 0))
        if shards < needed:
            await msg.reply_text(f"💠 تکه‌کارت کافی نداری.\nکارت: {name}\nارتقا: {WORLD_POWER_RANK_BADGES[current_rank]} ← {WORLD_POWER_RANK_BADGES[next_rank]}\nنیاز: {needed} تکه‌کارت\nموجودی: {shards}"); return
        player["shards"] = shards - needed
        player.setdefault("power_ranks", {})[name] = next_rank
        world_save(data)
        new_income = world_card_income(player, name)
        await msg.reply_text(f"🏅 POWER RANK ارتقا یافت!\n🃏 {name}\n{WORLD_POWER_RANK_BADGES[current_rank]} → {WORLD_POWER_RANK_BADGES[next_rank]}\n💠 تکه مصرف‌شده: {needed}\n💠 موجودی تکه: {player['shards']}\n💰 درآمد جدید: {new_income} اگو در هر ثانیه\n⭐ Level فعلی کارت بدون تغییر: {world_card_level(player, name)}/{WORLD_UPGRADE_MAX}"); return
    if low.startswith("بلو ارتقا "):
        name=cmd[len("بلو ارتقا "):].strip(); c=world_card_info(name)
        if not c or name not in player.get("cards",{}): await msg.reply_text("این کارت در کلکسیونت نیست."); return
        level=world_card_level(player,name)
        if level>=WORLD_UPGRADE_MAX: await msg.reply_text("⭐ کارت به حداکثر سطح ۱۰ رسیده."); return
        cost=WORLD_UPGRADE_COST[c[1]]*level
        if player["coins"]<cost: await msg.reply_text(f"اگوی کافی نداری. هزینه ارتقا: {cost}"); return
        player["coins"]-=cost; player["upgrades"][name]=level+1; world_save(data)
        await msg.reply_text(f"⬆️ ارتقا موفق!\n🃏 {name}\n⭐ Level: {level+1}/10\n💰 درآمد: {world_card_income(player,name)} اگو در هر ثانیه"); return
    if low in ("بلو ارتقا","بلو کارت ها ارتقا"):
        await msg.reply_text("برای ارتقا بنویس: بلو ارتقا اسم دقیق کارت\nمثال: بلو ارتقا Reo Mikage"); return
    if low in ("بلو رتبه","بلو رتبه بندی","بلو رتبه‌بندی","بلو لیدربورد"):
        top=sorted(data["players"].values(),key=lambda x:x.get("coins",0),reverse=True)[:10]
        await msg.reply_text("🏆 رتبه‌بندی WORLD\n"+("\n".join(f"{i}. {html.escape(v.get('name','بازیکن'))} — {v.get('coins',0)} 🪙" for i,v in enumerate(top,1)) if top else "هنوز بازیکنی نیست.")); return
    if low in ("بلو مأموریت","بلو ماموریت","بلو مأموریت‌ها","بلو ماموریت ها"):
        world_save(data); await msg.reply_text(world_daily_quest_text(player)); return
    if low.startswith("بلو عکس کارت "):
        if user.id!=MAIN_OWNER_ID: await msg.reply_text("فقط مالک اصلی ربات می‌تونه عکس کارت‌ها رو تنظیم کنه."); return
        name=cmd[len("بلو عکس کارت "):].strip()
        if not world_card_info(name): await msg.reply_text("اسم کارت پیدا نشد. اسم رو دقیق از فهرست کارت‌ها بفرست."); return
        context.user_data["world_waiting_card_image"]=name
        await msg.reply_text(f"حالا عکس {name} رو به‌صورت عکس (Photo) بفرست."); return
    if low.startswith("بلو هدیه"):
        if not msg.reply_to_message or not msg.reply_to_message.from_user: await msg.reply_text("روی پیام بازیکن ریپلای کن: بلو هدیه 100"); return
        target=msg.reply_to_message.from_user; m=re.search(r"بلو هدیه\s+(\d+)",cmd); amount=int(m.group(1)) if m else 0
        if target.is_bot or target.id==user.id or amount<=0 or amount>player["coins"]: await msg.reply_text("هدیه نامعتبره یا موجودی کافی نداری."); return
        receiver=world_player(data,target); player["coins"]-=amount; receiver["coins"]+=amount; world_save(data)
        await msg.reply_text(f"🎁 {amount} Ego Coin به {html.escape(target.full_name)} هدیه داده شد."); return


def world_today():
    return time.strftime("%Y-%m-%d", time.gmtime())


def world_daily_quest(player):
    today=world_today(); quest=player.setdefault("daily_quest", {})
    if quest.get("date") != today:
        pool=[
            {"id":"pull1","title":"یک بار جذب شخصیت کن","goal":1,"progress":0,"reward":25},
            {"id":"pull3","title":"سه بار جذب شخصیت انجام بده","goal":3,"progress":0,"reward":35},
            {"id":"ego2","title":"دو بار درآمد کارت فعال را برداشت کن","goal":2,"progress":0,"reward":30},
            {"id":"ego10","title":"۱۰ بار دستور بلو اگو را اجرا کن","goal":10,"progress":0,"reward":50},
            {"id":"activate","title":"یک کارت را فعال کن","goal":1,"progress":0,"reward":20},
            {"id":"target1","title":"یک بار Target Shoot بازی کن","goal":1,"progress":0,"reward":20},
            {"id":"quiz3","title":"سه پاسخ درست در کویز ثبت کن","goal":3,"progress":0,"reward":30},
            {"id":"legendary","title":"یک کارت Legendary یا بالاتر جذب کن","goal":1,"progress":0,"reward":50},
        ]
        selected=random.sample(pool,3)
        while sum(x["reward"] for x in selected)>100: selected=random.sample(pool,3)
        player["daily_quest"]={"date":today,"items":selected,"paid":False}
    return player["daily_quest"]


def world_quest_progress(player, quest_id, amount=1):
    quest=world_daily_quest(player)
    for item in quest.get("items",[]):
        if item["id"]==quest_id:
            item["progress"]=min(item["goal"],int(item.get("progress",0))+amount)
    if quest.get("items") and all(int(x.get("progress",0))>=int(x["goal"]) for x in quest["items"]) and not quest.get("paid"):
        reward=min(100,sum(int(x["reward"]) for x in quest["items"]))
        player["coins"]=int(player.get("coins",0))+reward
        quest["paid"]=True; quest["paid_amount"]=reward
        return reward
    return 0


def world_daily_quest_text(player):
    quest=world_daily_quest(player); lines=["📅 کوئست‌های روزانه EGO", "هر روز به‌صورت خودکار تغییر می‌کنند:"]
    for item in quest.get("items",[]):
        mark="✅" if item["progress"]>=item["goal"] else "▫️"
        lines.append(f"{mark} {item['title']} ({item['progress']}/{item['goal']}) | {item['reward']} اگو")
    if quest.get("paid"): lines.append(f"\n🎁 جایزه امروز دریافت شد: {quest.get('paid_amount',0)} اگو")
    else: lines.append("\nبا تکمیل هر سه مأموریت، جایزه خودکار واریز می‌شود؛ سقف ۱۰۰ اگو.")
    return "\n".join(lines)


def world_owner_target_id(msg, argument="", data=None):
    if msg.reply_to_message and msg.reply_to_message.from_user: return msg.reply_to_message.from_user.id
    m=re.search(r"(\d{5,})", argument or "")
    if m: return int(m.group(1))
    m=re.search(r"@([A-Za-z0-9_]{5,})", argument or "")
    if m and data:
        wanted=m.group(1).casefold()
        for uid, profile in data.get("players",{}).items():
            if str(profile.get("username","")).lstrip("@").casefold()==wanted: return int(uid)
    return None


async def world_photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user=update.effective_user; msg=update.effective_message
    name=context.user_data.get("world_waiting_card_image")
    if not user or user.id!=MAIN_OWNER_ID or not name or not msg or not msg.photo: return
    data=world_load(); data.setdefault("card_images",{})[name]=msg.photo[-1].file_id; world_save(data)
    context.user_data.pop("world_waiting_card_image",None)
    await msg.reply_text(f"✅ عکس کارت {name} ذخیره شد. از این به بعد در نمایش کارت استفاده می‌شه.")


async def world_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer(); action=q.data.split(":",1)[1]
    data=world_load(); player=world_player(data,q.from_user)
    if action=="daily": await world_daily(update,context,edit=True); return
    if action=="dailyquest": await q.edit_message_text(world_daily_quest_text(player),reply_markup=world_menu_markup()); return
    if action=="lucky": await q.message.reply_text("برای جذب لاکی بنویس: بلو اگو لاکی | هزینه هر بار ۳۰٬۰۰۰ اگو"); return
    if action=="penalty":
        game_id=f"{q.from_user.id}_{int(time.time()*1000)}"; data.setdefault("events",{})[game_id]={"kind":"penalty","user_id":q.from_user.id,"chat_id":q.message.chat_id,"shots":0,"goals":0,"done":False,"expires":int(time.time())+300}
        world_save(data); await q.edit_message_text("🥅 پنالتی اگو\n۵ بار ایموجی توپ فوتبال متحرک ⚽ رو بفرست. هر پرتاب یک ضربه حساب می‌شه؛ حداقل ۳ گل از ۵ ضربه = ۱۱۰ اگو.\n⚽ شروع کن!"); return
    if action in ("target", "quiz"):
        user=q.from_user; game_id=f"{user.id}_{int(time.time()*1000)}"
        if action=="target":
            target=random.randint(1,9)
            data["events"][game_id]={"kind":"target","target":target,"done":False,"expires":int(time.time())+30}
            world_save(data); await q.edit_message_text("🎯 TARGET SHOOT\nهدف مخفی شده؛ یکی از خانه‌ها رو انتخاب کن. ۳۰ ثانیه فرصت داری!",reply_markup=world_target_markup(game_id,user.id)); return
        player=world_player(data,user); used=player.setdefault("quiz_used",{"0":[],"1":[],"2":[]}); chosen=[]
        for stage in range(3):
            bank=WORLD_QUIZ_BANKS[stage]; used_ids=set(int(x) for x in used.get(str(stage),[])); available=[i for i in range(len(bank)) if i not in used_ids]
            if len(available)<3:
                used[str(stage)]=[]; available=list(range(len(bank)))
            if len(available)<3:
                await q.answer("سؤال‌های این مرحله کافی نیستند؛ بانک سؤال باید تکمیل شود.", show_alert=True); return
            picks=random.sample(available,3); chosen.extend([bank[i] for i in picks]); used[str(stage)]=list((used_ids|set(picks)))[-len(bank):]
        data["events"][game_id]={"kind":"quiz","questions":chosen,"question_index":0,"correct":0,"done":False,"expires":int(time.time())+900}
        world_save(data); prompt,options,_=chosen[0]
        await q.edit_message_text("🧠 BLUE LOCK QUIZ | مرحله ۱: آسان\nسؤال ۱/۳\n\n"+prompt,reply_markup=world_quiz_markup(game_id,user.id,options)); return
    if action=="ego":
        active=player.get("active_card")
        if not active or active not in player.get("cards",{}): text="❌ اول از کلکسیونت یک کارت فعال کن: بلو کارت فعال اسم کارت"
        elif world_card_is_injured(player, active):
            state=world_card_injury_state(player,active); left=int(state.get("injured_until",0))-int(time.time())
            text=f"🩹 کارت {active} مصدومه و تا {left//3600} ساعت و {(left%3600)//60} دقیقه دیگه استراحت می‌کنه."
        else:
            gain, remaining = world_collect_ego(player, active)
            world_save(data)
            if gain <= 0: text=f"⏳ {remaining//60:02d}:{remaining%60:02d} تا برداشت بعدی؛ درآمدت ذخیره می‌مونه."
            else:
                injured, _ = world_record_ego_use(player,active)
                player["coins"]+=gain
                welcome_bonus = world_first_ego_spin_bonus(player)
                world_quest_progress(player,"ego2"); world_quest_progress(player,"ego10")
                extra="\n🩹 کارت به‌دلیل استفاده زیاد مصدوم شد و ۲۴ ساعت استراحت می‌کند." if injured else ""
                bonus_text = f"\n🎁 جایزه اولین برداشت برای اسپین: +{welcome_bonus:,} اگو" if welcome_bonus else ""
                text=f"⚡ {active}\n💰 +{gain:,} اگو{bonus_text}\n🏦 موجودی: {player['coins']:,}\n⏳ درآمد هر ثانیه جمع می‌شه؛ برداشت بعدی طبق کول‌داون کارت فعال انجام می‌شه.{extra}"
    elif action=="wallet": text=f"💰 کیف پول WORLD\n🪙 {player['coins']} اگو\n💠 {player.get('shards',0)} تکه کارت\n🃏 فعال: {player.get('active_card') or 'نداری'}"
    elif action=="pull":
        if player["coins"]<WORLD_PULL_COST: text="برای جذب کارت اگوی کافی نداری."
        else:
            player["coins"]-=WORLD_PULL_COST; rarity=random.choices([x[0] for x in WORLD_RARITY_WEIGHT],weights=[x[1] for x in WORLD_RARITY_WEIGHT],k=1)[0]
            c=random.choice([c for c in WORLD_CARDS if c[1]==rarity]); duplicate=player["cards"].get(c[0],0)>0
            player["cards"][c[0]]=player["cards"].get(c[0],0)+1; player.setdefault("upgrades",{}).setdefault(c[0],1)
            if duplicate: player["shards"]+=10
            player["pulls"]=player.get("pulls",0)+1
            quest_bonus=world_quest_progress(player,"pull1")+world_quest_progress(player,"pull3")
            if c[1] in ("Legendary","Mythic","Master","Exclusive"): quest_bonus+=world_quest_progress(player,"legendary")
            text=f"🎴 {c[2]} {c[0]}\n{WORLD_RANK_EMOJI[rarity]} {rarity}"+("\n♻️ تکراری؛ ۱۰ تکه کارت" if duplicate else "\n✨ کارت جدید!")
    elif action=="collection":
        lines=[]
        for name,count in sorted(player.get("cards",{}).items()):
            c=world_card_info(name)
            if c:
                pr = world_card_power_rank(player, name)
                lines.append(f"{WORLD_RANK_EMOJI[c[1]]} {name} ×{count} | Lv.{world_card_level(player,name)} | {WORLD_POWER_RANK_BADGES[pr]}"+(" ⭐ فعال" if player.get("active_card")==name else ""))
        text="📚 کلکسیون\n"+("\n".join(lines) if lines else "هنوز کارتی نداری.")
    elif action=="upgrade": text="برای افزایش Level کارت با اگو بنویس: بلو ارتقا اسم دقیق کارت\nبرای انتخاب کارت فعال: بلو کارت فعال اسم دقیق کارت"
    elif action=="powerrank": text="🏅 POWER RANK\nبرای ارتقای نشان قدرت با تکه‌کارت بنویس: بلو رنک کارت اسم دقیق کارت\nاین سیستم از Level فعلی کارت جداست و Level را تغییر نمی‌دهد. هزینه‌ها از ۲۰ تا ۶۰۰ تکه‌کارت است و مجموعاً ۲۰۰۰ تکه لازم دارد."
    elif action=="rank":
        top=sorted(data["players"].values(),key=lambda x:x.get("coins",0),reverse=True)[:10]
        text="🏆 رتبه‌بندی Ego Coin\n"+"\n".join(f"{i}. {html.escape(v.get('name','بازیکن'))} — {v.get('coins',0)} 🪙" for i,v in enumerate(top,1))
    elif action=="missions": text="📜 مأموریت‌ها\n• دریافت جایزه روزانه\n• جذب شخصیت\n• فعال‌سازی کارت\n• برداشت اگو هر ۵ دقیقه\n• ارتقای کارت تا سطح ۱۰"
    else: text="🌍 BLUE LOCK WORLD"
    world_save(data); await q.edit_message_text(text,reply_markup=world_menu_markup())

# ================= MINI GAMES: TARGET SHOOT + 3-STAGE QUIZ + PENALTY =================
WORLD_QUIZ_QUESTIONS = [
    ("اسم مهاجم اصلی تیم Z در شروع داستان چیه؟", ["Yoichi Isagi", "Rin Itoshi", "Sae Itoshi", "Shoei Barou"], 0),
    ("کدوم شخصیت به لقب King معروفه؟", ["Bachira", "Barou", "Niko", "Hiori"], 1),
    ("دروازه‌بان غیرعادی تیم Z کیه؟", ["Gagamaru", "Kunigami", "Reo", "Karasu"], 0),
    ("برادر بزرگ‌تر رین چه کسیه؟", ["Nagi", "Sae", "Kaiser", "Loki"], 1),
    ("کدوم شخصیت به Monster معروفه؟", ["Bachira", "Aiku", "Ness", "Aryu"], 0),
    ("کدوم بازیکن دروازه‌بان تیم ملی زیر ۲۰ سال ژاپن بود؟", ["Oliver Aiku", "Rin Itoshi", "Chigiri", "Otoya"], 0),
    ("سلاح اصلی چگیری بیشتر با چی شناخته می‌شه؟", ["سرعت", "قدرت بدنی", "پاس بلند", "تکل"], 0),
    ("کایزر با کدوم ضربه شناخته می‌شه؟", ["Kaiser Impact", "Direct Shot", "Two-Gun Volley", "Flowing Star"], 0),
]


def world_quiz_bank(stage):
    """سؤال‌های بدون نسخه‌سازی مصنوعی؛ هر پاسخ از داده‌های واقعی کارت/توانایی می‌آید."""
    cards = [c for c in WORLD_CARDS if c[1] != "Common"]
    names = [c[0] for c in cards]
    bank = []
    if stage == 0:
        bank.extend([(q, list(opts), ans) for q, opts, ans in WORLD_QUIZ_QUESTIONS])
        # سؤال‌های آسان فقط از Abilityهایی ساخته می‌شوند که صاحب مشخص در نقشه توانایی‌ها دارند.
        for name, abilities in WORLD_ABILITY_MAP.items():
            if name not in names:
                continue
            for ability in abilities:
                distractors = [n for n in names if n != name]
                opts = [name] + random.Random(f"easy:{name}:{ability}").sample(distractors, 3)
                bank.append((f"کدام کارت توانایی {ability} را دارد؟", opts, 0))
    elif stage == 1:
        # فقط نمادهایی استفاده می‌شوند که در مجموعه کارت‌های غیر Common یکتا هستند.
        icon_owners = {}
        for name, rarity, icon in cards:
            icon_owners.setdefault(icon, []).append(name)
        for icon, owners in icon_owners.items():
            if len(owners) != 1:
                continue
            name = owners[0]
            distractors = [n for n in names if n != name]
            opts = [name] + random.Random(f"emoji:{icon}:{name}").sample(distractors, 3)
            bank.append((f"این سرنخ ایموجی مربوط به کدام کارت است؟\n{icon}", opts, 0))
    else:
        # مرحله سخت از Abilityهای مشخص و اختصاصی‌تر استفاده می‌کند؛ دیالوگ ساختگی نمایش داده نمی‌شود.
        preferred = ("Counter Press", "Magnus Curve", "Two-Gun Volley", "Ginga-style Feint",
                     "Penalty Area Instinct", "Tactical Adaptation", "Predator Eye",
                     "Puppet Control", "Explosive Volley", "Magical Pass", "Godspeed")
        for ability in preferred:
            owners = [name for name, abilities in WORLD_ABILITY_MAP.items() if ability in abilities and name in names]
            if len(owners) != 1:
                continue
            name = owners[0]
            distractors = [n for n in names if n != name]
            opts = [name] + random.Random(f"hard:{ability}:{name}").sample(distractors, 3)
            bank.append((f"کدام بازیکن با توانایی ویژهٔ «{ability}» شناخته می‌شود؟", opts, 0))

    # حذف سؤال‌های تکراری واقعی؛ هیچ برچسب «نسخه ۲» یا سؤال جعلی اضافه نمی‌شود.
    unique = []
    seen = set()
    for question in bank:
        key = question[0]
        if key not in seen and len(question[1]) == 4 and len(set(question[1])) == 4:
            seen.add(key)
            unique.append(question)
    return unique


WORLD_QUIZ_BANKS={i:world_quiz_bank(i) for i in range(3)}


def world_target_markup(game_id, owner_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton(str(r*3+c+1),callback_data=f"wgame:target:{game_id}:{owner_id}:{r*3+c+1}") for c in range(3)] for r in range(3)])


def world_quiz_markup(game_id, owner_id, options):
    return InlineKeyboardMarkup([[InlineKeyboardButton(str(label),callback_data=f"wgame:quiz:{game_id}:{owner_id}:{i}")] for i,label in enumerate(options)])


async def world_penalty_dice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg=update.effective_message; user=update.effective_user
    if not msg or not user or not msg.dice or msg.dice.emoji != "⚽": return
    data=world_load(); events=data.setdefault("events",{})
    active=[]
    for game_id, game in events.items():
        if game.get("kind")=="penalty" and not game.get("done") and int(game.get("user_id",-1))==user.id and int(game.get("chat_id",msg.chat_id))==msg.chat_id and int(game.get("expires",0))>=int(time.time()):
            active.append((game_id,game))
    if not active:
        await msg.reply_text("برای شروع پنالتی اول بنویس: بلو پنالتی")
        return
    game_id,game=max(active,key=lambda item:int(item[1].get("expires",0)))
    if int(game.get("shots",0))>=5:
        game["done"]=True; world_save(data); return
    # Telegram football dice: values 4 and 5 are goals; 1–3 are misses.
    game["shots"]=int(game.get("shots",0))+1
    scored=int(msg.dice.value) in (4,5)
    if scored: game["goals"]=int(game.get("goals",0))+1
    if game["shots"]>=5:
        game["done"]=True; reward=110 if int(game.get("goals",0))>=3 else 0
        player=world_player(data,user); player["coins"]=int(player.get("coins",0))+reward
        world_save(data)
        await msg.reply_text(f"🏁 پنالتی تموم شد!\n⚽ گل: {game['goals']}/5\n"+("🏆 حداقل ۳ گل از ۵ ضربه زدی؛ +۱۱۰ اگو!" if reward else "❌ برای جایزه باید حداقل ۳ گل از ۵ ضربه بزنی."))
        return
    world_save(data)
    await msg.reply_text(f"{'⚽ گل!' if scored else '❌ گل نشد!'}\n🥅 ضربه {game['shots']}/5 | گل‌ها: {game['goals']}\n۴ ضربه دیگه" if game['shots']==1 else f"{'⚽ گل!' if scored else '❌ گل نشد!'}\n🥅 ضربه {game['shots']}/5 | گل‌ها: {game['goals']}\nادامه بده؛ ایموجی ⚽ بعدی رو بفرست.")


async def world_mini_game_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; parts=q.data.split(":")
    if len(parts)!=5: await q.answer(); return
    _,kind,game_id,owner_s,choice_s=parts; owner_id=int(owner_s)
    if q.from_user.id!=owner_id: await q.answer("این بازی برای شخص دیگه‌ایه.",show_alert=True); return
    data=world_load(); game=data.setdefault("events",{}).get(game_id)
    if not game or game.get("done"): await q.answer("این بازی تمام شده.",show_alert=True); return
    if int(time.time())>int(game.get("expires",0)):
        game["done"]=True; world_save(data); await q.answer("زمان بازی تمام شد.",show_alert=True)
        try: await q.edit_message_text("⌛ زمان بازی تمام شد.")
        except Exception: pass
        return
    player=world_player(data,q.from_user); choice=int(choice_s)
    if kind=="penalty":
        if game.get("kind")!="penalty" or choice!=int(game.get("shots",0))+1: await q.answer("این ضربه قبلاً ثبت شده یا نوبتش نیست.",show_alert=True); return
        game["shots"]+=1; scored=random.random()<0.52
        if scored: game["goals"]+=1
        if game["shots"]==5:
            game["done"]=True; reward=110 if game["goals"]>=3 else 0; player["coins"]+=reward
            world_save(data); await q.answer("پنالتی تمام شد")
            await q.edit_message_text(f"🥅 پایان پنالتی\n⚽ گل: {game['goals']}/5\n"+("🏆 حداقل ۳ گل از ۵ ضربه زدی! +۱۱۰ اگو" if reward else "❌ برای جایزه باید حداقل ۳ گل از ۵ ضربه بزنی.")); return
        world_save(data); await q.answer("گل!" if scored else "از دست رفت!")
        await q.edit_message_text(f"🥅 ضربه {game['shots']}/5\n⚽ گل: {game['goals']} | ❌ از دست‌رفته: {game['shots']-game['goals']}\nضربه بعدی:",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"⚽ ضربه {game['shots']+1}",callback_data=f"wgame:penalty:{game_id}:{owner_id}:{game['shots']+1}")]])); return
    if kind=="target":
        if game.get("kind")!="target": await q.answer("بازی معتبر نیست.",show_alert=True); return
        game["done"]=True; quest_bonus=world_quest_progress(player,"target1")
        if choice==int(game["target"]):
            player["coins"]+=100; result="🎯 هدف رو زدی!\n💰 +۱۰۰ اگو"+(f"\n🎁 جایزه کوئست: {quest_bonus} اگو" if quest_bonus else "")
        else: result=f"❌ هدف شماره {game['target']} بود؛ این بار جایزه‌ای نگرفتی."+(f"\n🎁 جایزه کوئست: {quest_bonus} اگو" if quest_bonus else "")
        world_save(data); await q.answer("ثبت شد!"); await q.edit_message_text(result); return
    if kind=="quiz":
        if game.get("kind")!="quiz": await q.answer("آزمون معتبر نیست.",show_alert=True); return
        questions=game.get("questions",[]); qi=int(game.get("question_index",0))
        if qi>=len(questions): await q.answer("این آزمون تمام شده.",show_alert=True); return
        question,options,answer=questions[qi]
        if choice==int(answer):
            game["correct"]=int(game.get("correct",0))+1
            world_quest_progress(player,"quiz3")
        game["question_index"]=qi+1
        if qi+1<len(questions):
            next_q=questions[qi+1]; stage=(qi+1)//3; stage_name=("آسان","متوسط","سخت")[stage]
            world_save(data); await q.answer("جواب ثبت شد")
            await q.edit_message_text(f"🧠 BLUE LOCK QUIZ | مرحله {stage+1}: {stage_name}\nسؤال {(qi+1)%3+1}/3\n\n{next_q[0]}",reply_markup=world_quiz_markup(game_id,owner_id,next_q[1])); return
        game["done"]=True; correct=int(game.get("correct",0)); reward=290 if correct==9 else round(290*correct/9)
        player["coins"]+=reward; world_save(data); await q.answer("آزمون تمام شد!")
        await q.edit_message_text(f"🏁 آزمون ۹ سؤالی تمام شد!\n✅ پاسخ درست: {correct}/9\n💰 جایزه: {reward} اگو"+("\n🏆 هر ۹ سؤال درست بود!" if correct==9 else "")); return
    await q.answer()


async def world_mini_game_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg=update.effective_message; user=update.effective_user
    if not msg or not msg.text or not user: return
    cmd=re.sub(r"\s+"," ",unicodedata.normalize("NFKC",msg.text).strip()).casefold()
    if cmd not in ("بلو تارگت شوت","بلو target shoot","بلو کویز","بلو quiz"): return
    data=world_load(); player=world_player(data,user); game_id=f"{user.id}_{int(time.time()*1000)}"
    if cmd in ("بلو تارگت شوت","بلو target shoot"):
        data.setdefault("events",{})[game_id]={"kind":"target","target":random.randint(1,9),"done":False,"expires":int(time.time())+30}
        world_save(data); await msg.reply_text("🎯 TARGET SHOOT\nهدف مخفی شده؛ یکی از خانه‌ها رو انتخاب کن.\nجایزه: ۱۰۰ اگو",reply_markup=world_target_markup(game_id,user.id)); return
    used=player.setdefault("quiz_used",{"0":[],"1":[],"2":[]}); chosen=[]
    for stage in range(3):
        bank=WORLD_QUIZ_BANKS[stage]; used_ids=set(int(x) for x in used.get(str(stage),[])); available=[i for i in range(len(bank)) if i not in used_ids]
        if len(available)<3:
            used[str(stage)]=[]; available=list(range(len(bank)))
        if len(available)<3:
            await msg.reply_text("سؤال‌های این مرحله کافی نیستند؛ بانک سؤال باید تکمیل شود."); return
        picks=random.sample(available,3); chosen.extend([bank[i] for i in picks]); used[str(stage)]=list((used_ids|set(picks)))[-len(bank):]
    data.setdefault("events",{})[game_id]={"kind":"quiz","questions":chosen,"question_index":0,"correct":0,"done":False,"expires":int(time.time())+900}
    world_save(data); prompt,options,_=chosen[0]
    await msg.reply_text("🧠 BLUE LOCK QUIZ | مرحله ۱: آسان\nسؤال ۱/۳\n\n"+prompt,reply_markup=world_quiz_markup(game_id,user.id,options))

# ================= پایان BLUE LOCK WORLD =================


# ================= BLUE LIFE - اقتصاد مستقل دلاری =================
BLUE_LIFE_DB = os.environ.get("BLUE_LIFE_DB", "/app/data/blue_life.json")
BLUE_LIFE_START_CASH = 5000
BLUE_LIFE_JOBS = {
    "نظافتچی": 120, "کارمند رستوران": 220, "راننده": 350, "برنامه‌نویس": 550, "مدیر": 750,
    "پیک موتوری": 180, "فروشنده": 200, "آشپز": 300, "مکانیک": 380, "معلم": 420,
    "پرستار": 460, "طراح گرافیک": 500, "عکاس": 520, "حسابدار": 580, "مهندس": 650,
    "وکیل": 800, "پزشک": 900, "مدیر شرکت": 1100, "خلبان": 1250, "مدیرعامل": 1500
}
# 30 شغل تازه؛ 20 شغل قبلی بدون تغییر باقی می‌مانند.
BLUE_LIFE_EXTRA_JOBS = {
    "کشاورز": 420, "دامدار": 440, "ماهیگیر": 390, "نانوا": 360, "قصاب": 410,
    "باغدار": 400, "زنبوردار": 460, "معدن‌کار": 620, "جواهرساز": 720, "خیاط": 340,
    "کفاش": 330, "نجار": 430, "آهنگر": 500, "برق‌کار": 540, "لوله‌کش": 490,
    "معمار": 760, "استاد دانشگاه": 820, "کتابدار": 310, "داروساز": 780, "دامپزشک": 690,
    "خبرنگار": 480, "عکاس خبری": 450, "مترجم": 520, "راهنمای گردشگری": 430, "آتش‌نشان": 610,
    "مأمور پست": 300, "مدیر مزرعه": 650, "مدیر کارخانه": 900, "صادرکننده": 850, "واردکننده": 820
}
BLUE_LIFE_JOBS.update(BLUE_LIFE_EXTRA_JOBS)

BLUE_LIFE_HOUSES = {"خانه کوچک": 12000, "خانه متوسط": 35000, "خانه بزرگ": 85000, "پنت‌هاوس": 180000}
BLUE_LIFE_SHOP = {"غذا": 30, "نوشیدنی": 20, "هدیه معمولی": 100, "هدیه ویژه": 300, "لباس": 250, "وسیله خانه": 500}
BLUE_LIFE_RESTAURANT = {"همبرگر": 40, "پیتزا": 60, "مرغ سوخاری": 50, "نوشابه": 20, "کیک": 35}


def blue_life_load():
    try:
        with open(BLUE_LIFE_DB, "r", encoding="utf-8") as f:
            d = json.load(f)
            if isinstance(d, dict):
                d.setdefault("players", {}); d.setdefault("marriages", {})
                d.setdefault("marriage_records", {}); d.setdefault("marriage_loans", {})
                d.setdefault("mahr_pending", {}); d.setdefault("mahr_claims", {})
                d.setdefault("lawyers", {}); d.setdefault("lawyer_contracts", {})
                d.setdefault("court_cases", {}); d.setdefault("judges", [])
                d.setdefault("legal_settings", {"lawyer_fee": 500, "lawyer_case_limit": 3, "enabled": True})
                return d
    except (OSError, ValueError, TypeError):
        pass
    return {"players": {}, "marriages": {}, "marriage_records": {}, "marriage_loans": {},
        "mahr_pending": {}, "mahr_claims": {}, "lawyers": {}, "lawyer_contracts": {},
        "court_cases": {}, "judges": [], "legal_settings": {"lawyer_fee": 500, "lawyer_case_limit": 3, "enabled": True}}


def blue_life_save(data):
    folder = os.path.dirname(BLUE_LIFE_DB)
    if folder: os.makedirs(folder, exist_ok=True)
    tmp = BLUE_LIFE_DB + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, BLUE_LIFE_DB)


def blue_life_player(data, user):
    uid = str(user.id)
    players = data.setdefault("players", {})
    if uid not in players:
        players[uid] = {"name": user.full_name, "cash": BLUE_LIFE_START_CASH, "bank": 0,
            "love": 0, "closeness": 0, "spouse": None, "children": [], "house": None,
            "job": None, "last_salary": 0, "last_social": 0, "last_kiss": 0,
            "last_hug": 0, "last_sex": 0, "loan": 0, "loan_due": 0,
            "inventory": {}, "restaurant": None, "last_restaurant": 0}
    players[uid]["name"] = user.full_name
    players[uid].setdefault("cash", BLUE_LIFE_START_CASH); players[uid].setdefault("bank", 0)
    players[uid].setdefault("love", 0); players[uid].setdefault("closeness", 0)
    players[uid].setdefault("spouse", None); players[uid].setdefault("children", [])
    players[uid].setdefault("loan", 0); players[uid].setdefault("loan_due", 0)
    return players[uid]


def blue_life_name(data, uid):
    return data.get("players", {}).get(str(uid), {}).get("name", f"کاربر {uid}")


def blue_life_menu(p):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💗 روابط", callback_data="life:relations"), InlineKeyboardButton("👨‍👩‍👧 خانواده", callback_data="life:family")],
        [InlineKeyboardButton("🏦 بانک", callback_data="life:bank"), InlineKeyboardButton("💳 وام", callback_data="life:loan")],
        [InlineKeyboardButton("🏠 خانه", callback_data="life:house"), InlineKeyboardButton("🛒 شاپ", callback_data="life:shop")],
        [InlineKeyboardButton("💼 کار", callback_data="life:job"), InlineKeyboardButton("🍽 رستوران", callback_data="life:restaurant")],
        [InlineKeyboardButton("🤖 دستیار هوشمند BLUE LIFE", callback_data="life:ai")],
        [InlineKeyboardButton("🎭 مدیریت NPC گروه", callback_data="life:npc_group")],
        [InlineKeyboardButton("👤 پروفایل زندگی", callback_data="life:profile")]
    ])


def bl_marriage_key(uid, spouse):
    return ":".join(sorted((str(uid), str(spouse))))


def bl_marriage_record(data, uid, spouse):
    key = bl_marriage_key(uid, spouse)
    records = data.setdefault("marriage_records", {})
    return records.setdefault(key, {"members": sorted((str(uid), str(spouse))), "mahr": 0,
        "mahr_paid": 0, "created_at": int(time.time())})


def bl_is_judge(data, uid):
    uid = int(uid)
    try:
        owner = is_owner(uid, load_db())
    except Exception:
        owner = uid == MAIN_OWNER_ID
    return owner or uid in [int(x) for x in data.get("judges", [])]


def bl_case_visible(case, uid, data):
    uid = str(uid)
    return uid in (str(case.get("plaintiff")), str(case.get("defendant")),
        str(case.get("plaintiff_lawyer")), str(case.get("defendant_lawyer"))) or bl_is_judge(data, uid)


def bl_next_case_id(data):
    return str(max([int(x) for x in data.get("court_cases", {}) if str(x).isdigit()] + [1000]) + 1)


async def blue_life_legal_command(update, context, cmd, data, p, user, now):
    msg = update.effective_message
    uid = str(user.id)
    low = cmd.casefold()
    settings = data.setdefault("legal_settings", {"lawyer_fee": 500, "lawyer_case_limit": 3, "enabled": True})
    legal_prefixes = ("بلو وام ازدواج", "بلو مهریه", "بلو طلاق", "بلو وکیل", "بلو استخدام وکیل",
        "بلو استعفای وکیل", "بلو پرونده‌های من", "بلو دادگاه", "بلو شکایت", "بلو پرونده ",
        "بلو قاضی", "بلو رأی ", "بلو بستن پرونده ")
    is_legal_command = low in ("بلو وام ازدواج", "بلو مهریه", "بلو طلاق", "بلو وکیل", "بلو استعفای وکیل", "بلو پرونده‌های من", "بلو دادگاه", "بلو قاضی") or low.startswith(legal_prefixes)
    if is_legal_command and not settings.get("enabled", True) and not bl_is_judge(data, uid):
        await msg.reply_text("⚖️ سیستم قضایی فعلاً توسط مالک غیرفعال شده است.")
        return True

    # Marriage loan: one joint record per existing couple, split equally between partners.
    if low == "بلو وام ازدواج":
        await msg.reply_text("💍 وام ازدواج مشترک\nمبلغ: $20,000 | سود: ۵٪ | بازپرداخت کل: $21,000\nمهلت: ۱۴ روز\nفقط زوج‌های ثبت‌شده؛ هر زوج یک وام فعال. سهم هر نفر: دریافت $10,000 و بازپرداخت $10,500.\nدرخواست: بلو وام ازدواج درخواست\nوضعیت: بلو وام ازدواج وضعیت\nپرداخت: بلو وام ازدواج پرداخت مبلغ")
        return True
    if low == "بلو وام ازدواج درخواست":
        spouse = p.get("spouse")
        if not spouse:
            await msg.reply_text("⛔ فقط بازیکن متأهل می‌تواند وام ازدواج بگیرد."); return True
        partner = data.get("players", {}).get(str(spouse))
        if not partner or str(partner.get("spouse")) != uid:
            await msg.reply_text("اطلاعات ازدواج معتبر نیست؛ با مالک بات تماس بگیر."); return True
        key = bl_marriage_key(uid, spouse)
        loan = data.setdefault("marriage_loans", {}).get(key)
        if loan and loan.get("status") == "active":
            await msg.reply_text("این زوج از قبل وام ازدواج فعال دارد. برای دیدن بدهی: بلو وام ازدواج وضعیت"); return True
        data["marriage_loans"][key] = {"members": [uid, str(spouse)], "principal": 20000,
            "total_due": 21000, "remaining": {uid: 10500, str(spouse): 10500},
            "due_at": now + 14*86400, "created_at": now, "status": "active"}
        p["cash"] = int(p.get("cash",0)) + 10000
        partner["cash"] = int(partner.get("cash",0)) + 10000
        blue_life_save(data)
        await msg.reply_text(f"💍 وام مشترک ثبت شد. به حساب هر نفر $10,000 واریز شد.\nبدهی هر نفر: $10,500\nمهلت: ۱۴ روز")
        return True
    if low == "بلو وام ازدواج وضعیت":
        spouse = p.get("spouse")
        # Also find a loan by this member after divorce; divorce does not erase the debt.
        found = next(((k,v) for k,v in data.get("marriage_loans", {}).items() if uid in v.get("members", [])), None)
        if not found:
            await msg.reply_text("برای این بازیکن وام ازدواجی ثبت نشده است."); return True
        key, loan = found
        remaining = int(loan.get("remaining", {}).get(uid, 0))
        due = max(0, int(loan.get("due_at",0))-now)
        await msg.reply_text(f"💳 وضعیت وام ازدواج\nمبلغ اولیه: ${int(loan.get('principal',20000)):,}\nبدهی باقی‌مانده شما: ${remaining:,}\nمهلت: {'پایان‌یافته' if due == 0 else str(due//86400)+' روز و '+str((due%86400)//3600)+' ساعت'}\nوضعیت: {loan.get('status','active')}")
        return True
    m = re.fullmatch(r"بلو وام ازدواج پرداخت (\d+)", cmd)
    if m:
        amount = int(m.group(1)); found = next(((k,v) for k,v in data.get("marriage_loans", {}).items() if uid in v.get("members", [])), None)
        if not found:
            await msg.reply_text("وام ازدواجی برای پرداخت پیدا نشد."); return True
        key, loan = found; remaining = int(loan.get("remaining",{}).get(uid,0))
        if amount <= 0 or amount > remaining or amount > int(p.get("cash",0)):
            await msg.reply_text(f"مبلغ نامعتبر یا موجودی ناکافی است. بدهی شما: ${remaining:,} | کیف پول: ${int(p.get('cash',0)):,}"); return True
        p["cash"] -= amount; loan.setdefault("remaining",{})[uid] = remaining-amount
        if sum(int(x) for x in loan["remaining"].values()) == 0: loan["status"] = "paid"
        blue_life_save(data)
        await msg.reply_text(f"✅ ${amount:,} پرداخت شد. بدهی باقی‌مانده شما: ${remaining-amount:,}")
        return True

    # Mahr setting requires explicit acceptance from the spouse.
    if low == "بلو مهریه":
        spouse = p.get("spouse")
        if not spouse:
            claim = next((x for x in data.get("mahr_claims", {}).values() if uid in (str(x.get("debtor")), str(x.get("creditor"))) and x.get("status") == "open"), None)
            if not claim:
                await msg.reply_text("برای این بازیکن مهریه یا مطالبه بازی ثبت نشده است."); return True
            await msg.reply_text(f"📜 مطالبه مهریه\nمبلغ: ${int(claim.get('amount',0)):,}\nپرداخت‌شده: ${int(claim.get('paid',0)):,}\nباقی‌مانده: ${max(0,int(claim.get('amount',0))-int(claim.get('paid',0))):,}\nوضعیت: {claim.get('status')}")
            return True
        rec = bl_marriage_record(data, uid, spouse)
        claim = next((x for x in data.get("mahr_claims", {}).values() if x.get("marriage_key") == bl_marriage_key(uid,spouse) and x.get("status") == "open"), None)
        await msg.reply_text(f"💍 مهریه ثبت‌شده: ${int(rec.get('mahr',0)):,}\nپرداخت‌شده: ${int(rec.get('mahr_paid',0)):,}\nوضعیت: {'مطالبه باز دارد' if claim else ('پرداخت‌شده' if rec.get('mahr') and rec.get('mahr_paid',0)>=rec.get('mahr',0) else 'ثبت نشده/پرداخت‌نشده')}\nبرای پیشنهاد مبلغ: بلو مهریه تعیین مبلغ")
        return True
    m = re.fullmatch(r"بلو مهریه تعیین (\d+)", cmd)
    if m:
        spouse = p.get("spouse"); amount = int(m.group(1))
        if not spouse:
            await msg.reply_text("فقط زوج‌های متأهل می‌توانند مهریه تعیین کنند."); return True
        if not 0 <= amount <= 100000000:
            await msg.reply_text("مبلغ مهریه باید بین صفر تا ۱۰۰ میلیون دلار باشد."); return True
        key = bl_marriage_key(uid,spouse)
        data.setdefault("mahr_pending",{})[key] = {"from":uid,"to":str(spouse),"amount":amount,"created_at":now}
        blue_life_save(data)
        await msg.reply_text(f"📩 پیشنهاد مهریه ${amount:,} برای همسرت ارسال شد. طرف مقابل باید بنویسد: بلو مهریه تأیید")
        return True
    if low in ("بلو مهریه تأیید", "بلو مهریه تایید"):
        spouse = p.get("spouse")
        if not spouse:
            await msg.reply_text("ازدواج فعالی پیدا نشد."); return True
        key = bl_marriage_key(uid,spouse); pending = data.get("mahr_pending",{}).get(key)
        if not pending or str(pending.get("to")) != uid:
            await msg.reply_text("پیشنهاد مهریه‌ای برای تأیید وجود ندارد."); return True
        rec = bl_marriage_record(data,uid,spouse)
        rec["mahr_paid"] = min(int(rec.get("mahr_paid",0)), int(pending["amount"]))
        rec["mahr"] = int(pending["amount"])
        data["mahr_pending"].pop(key,None); blue_life_save(data)
        await msg.reply_text(f"✅ مهریه با رضایت هر دو نفر ثبت شد: ${rec['mahr']:,}")
        return True
    if low == "بلو مهریه وضعیت":
        spouse = p.get("spouse")
        if not spouse:
            claim = next((x for x in data.get("mahr_claims", {}).values() if uid in (str(x.get("debtor")), str(x.get("creditor"))) and x.get("status") == "open"), None)
            if not claim:
                await msg.reply_text("مطالبه مهریه‌ای برای این بازیکن وجود ندارد."); return True
            await msg.reply_text(f"📜 مهریه پرونده طلاق: ${int(claim.get('amount',0)):,} | پرداخت‌شده: ${int(claim.get('paid',0)):,} | باقی‌مانده: ${max(0,int(claim.get('amount',0))-int(claim.get('paid',0))):,}")
            return True
        rec = bl_marriage_record(data,uid,spouse)
        await msg.reply_text(f"💍 مهریه: ${int(rec.get('mahr',0)):,} | پرداخت‌شده: ${int(rec.get('mahr_paid',0)):,} | باقی‌مانده: ${max(0,int(rec.get('mahr',0))-int(rec.get('mahr_paid',0))):,}")
        return True
    m = re.fullmatch(r"بلو مهریه پرداخت(?: (\d+))?", cmd)
    if m:
        spouse = p.get("spouse")
        # After divorce, the active claim stores the debtor and creditor ids.
        claim = next((x for x in data.get("mahr_claims",{}).values() if x.get("debtor") == uid and x.get("status") == "open"), None)
        if spouse:
            key = bl_marriage_key(uid,spouse); rec = bl_marriage_record(data,uid,spouse)
            creditor = str(spouse); total = int(rec.get("mahr",0)); paid = int(rec.get("mahr_paid",0))
        elif claim:
            key = claim.get("marriage_key"); rec = data.get("marriage_records",{}).get(key,{})
            creditor = str(claim.get("creditor")); total = int(claim.get("amount",0)); paid = int(claim.get("paid",0))
        else:
            await msg.reply_text("مهریه قابل پرداختی پیدا نشد."); return True
        remaining = max(0,total-paid); amount = int(m.group(1)) if m.group(1) else remaining
        if amount <= 0 or amount > remaining or amount > int(p.get("cash",0)):
            await msg.reply_text(f"مبلغ نامعتبر یا موجودی ناکافی است. باقی‌مانده: ${remaining:,}"); return True
        p["cash"] -= amount
        creditor_player = data.get("players",{}).get(creditor)
        if creditor_player is not None: creditor_player["cash"] = int(creditor_player.get("cash",0))+amount
        if claim:
            claim["paid"] = paid+amount
            if claim["paid"] >= total: claim["status"] = "paid"
        else:
            rec["mahr_paid"] = paid+amount
        blue_life_save(data)
        await msg.reply_text(f"✅ مبلغ ${amount:,} بابت مهریه پرداخت شد. باقی‌مانده: ${remaining-amount:,}")
        return True

    if low == "بلو طلاق":
        spouse = p.get("spouse")
        if not spouse:
            await msg.reply_text("ازدواج فعالی برای طلاق پیدا نشد."); return True
        key = bl_marriage_key(uid,spouse); rec = bl_marriage_record(data,uid,spouse)
        remaining = max(0,int(rec.get("mahr",0))-int(rec.get("mahr_paid",0)))
        if remaining:
            claim_id = str(len(data.setdefault("mahr_claims",{}))+1)
            data["mahr_claims"][claim_id] = {"marriage_key":key,"debtor":str(spouse),"creditor":uid,
                "amount":remaining,"paid":0,"status":"open","created_at":now}
        # Break only the current relationship; any loan record remains untouched.
        p["spouse"] = None
        partner = data.get("players",{}).get(str(spouse))
        if partner and str(partner.get("spouse")) == uid: partner["spouse"] = None
        data.get("marriages",{}).pop(uid,None); data.get("marriages",{}).pop(str(spouse),None)
        blue_life_save(data)
        await msg.reply_text("💔 طلاق ثبت شد." + (f"\n📜 مهریه پرداخت‌نشده ${remaining:,} به‌عنوان بدهی ثبت شد؛ بدهی از بین نمی‌رود." if remaining else "\nمهریه پرداخت‌نشده‌ای وجود نداشت."))
        return True

    # Lawyers and representation.
    if low == "بلو وکیل":
        lawyers = data.get("lawyers", {})
        active = [(k,v) for k,v in lawyers.items() if v.get("active",True)]
        if not active: await msg.reply_text("👨‍⚖️ در حال حاضر وکیل فعالی ثبت نشده است."); return True
        lines=["👨‍⚖️ وکلای فعال:"]
        for lawyer_id, info in active[:30]: lines.append(f"• {info.get('name','وکیل')} — آیدی {lawyer_id}")
        lines.append("\nبرای استخدام، روی پیام وکیل ریپلای کن و بنویس: بلو استخدام وکیل")
        await msg.reply_text("\n".join(lines)); return True
    if low in ("بلو وکیل شدن", "بلو استخدام وکالت"):
        data.setdefault("lawyers",{})[uid] = {"name":user.full_name,"active":True,"since":now}
        blue_life_save(data); await msg.reply_text("⚖️ ثبت‌نام وکالت انجام شد. برای استعفا: بلو استعفای وکیل"); return True
    if low == "بلو استخدام وکیل":
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target or target.is_bot or str(target.id)==uid:
            await msg.reply_text("روی پیام وکیل موردنظر ریپلای کن."); return True
        lawyer = data.get("lawyers",{}).get(str(target.id))
        if not lawyer or not lawyer.get("active",True):
            await msg.reply_text("این بازیکن وکیل فعال نیست. وکیل باید ابتدا «بلو وکیل شدن» را اجرا کند."); return True
        data.setdefault("lawyer_contracts",{}).setdefault(uid,{"lawyer_id":str(target.id),"created_at":now,"active":True})
        blue_life_save(data); await msg.reply_text(f"🤝 درخواست همکاری با وکیل {target.full_name} ثبت شد. برای انتخاب او در پرونده: روی پیام وکیل ریپلای کن و بنویس بلو وکیل انتخاب شناسه_پرونده")
        return True
    if low == "بلو استعفای وکیل":
        if uid not in data.get("lawyers",{}): await msg.reply_text("تو به‌عنوان وکیل ثبت نشده‌ای."); return True
        data["lawyers"][uid]["active"] = False; blue_life_save(data)
        await msg.reply_text("📤 استعفای وکالت ثبت شد؛ پرونده‌های قبلی از سوابق حذف نمی‌شوند."); return True
    if low == "بلو پرونده‌های من":
        cases = [(cid,c) for cid,c in data.get("court_cases",{}).items() if uid in (str(c.get("plaintiff")),str(c.get("defendant")),str(c.get("plaintiff_lawyer")),str(c.get("defendant_lawyer")))]
        if not cases: await msg.reply_text("پرونده‌ای برای تو ثبت نشده است."); return True
        lines=["📂 پرونده‌های مرتبط با تو:"]+[f"#{cid} | {c.get('type')} | {c.get('status')}" for cid,c in cases[-20:]]
        await msg.reply_text("\n".join(lines)); return True

    m = re.fullmatch(r"بلو وکیل انتخاب (\d+)", cmd)
    if m:
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        case_id = m.group(1); case = data.get("court_cases",{}).get(case_id)
        if not target or not case:
            await msg.reply_text("روی پیام وکیل ریپلای کن و بنویس: بلو وکیل انتخاب شناسه_پرونده"); return True
        lawyer_id=str(target.id); lawyer=data.get("lawyers",{}).get(lawyer_id)
        if not lawyer or not lawyer.get("active",True): await msg.reply_text("این بازیکن وکیل فعال نیست."); return True
        if uid not in (str(case.get("plaintiff")),str(case.get("defendant"))): await msg.reply_text("فقط طرفین پرونده می‌توانند وکیل انتخاب کنند."); return True
        active_count=sum(1 for c in data.get("court_cases",{}).values() if c.get("status")=="pending" and lawyer_id in (str(c.get("plaintiff_lawyer")),str(c.get("defendant_lawyer"))))
        if active_count >= int(settings.get("lawyer_case_limit",3)): await msg.reply_text("ظرفیت پرونده فعال این وکیل تکمیل شده است."); return True
        fee=int(settings.get("lawyer_fee",500))
        if int(p.get("cash",0)) < fee: await msg.reply_text(f"برای استخدام این وکیل به ${fee:,} نیاز داری."); return True
        p["cash"]-=fee; data["players"].setdefault(lawyer_id,{"name":lawyer.get("name","وکیل"),"cash":0,"bank":0})
        data["players"][lawyer_id]["cash"] = int(data["players"][lawyer_id].get("cash",0))+fee
        field="plaintiff_lawyer" if uid==str(case.get("plaintiff")) else "defendant_lawyer"
        case[field]=lawyer_id; case.setdefault("lawyer_fees",{})[uid]=fee
        blue_life_save(data); await msg.reply_text(f"⚖️ وکیل انتخاب شد. ${fee:,} دستمزد به او پرداخت شد."); return True

    # Court complaints and case lookup.
    if low == "بلو دادگاه":
        await msg.reply_text("⚖️ دادگاه BLUE LIFE\nبرای شکایت، روی پیام متهم ریپلای کن و بنویس:\nبلو شکایت نوع شکایت | توضیحات\nانواع: پرداخت‌نکردن مهریه، پرداخت‌نکردن وام، اختلافات خانوادگی، اختلافات مالی، تخلف از قراردادهای بازی\nمشاهده: بلو پرونده شناسه\nوضعیت قاضی: بلو قاضی")
        return True
    if low.startswith("بلو شکایت "):
        target=msg.reply_to_message.from_user if msg.reply_to_message else None
        payload=cmd[len("بلو شکایت "):].strip(); parts=payload.split("|",1)
        if not target or target.is_bot or target.id==user.id or len(parts)!=2:
            await msg.reply_text("روی پیام متهم ریپلای کن و بنویس: بلو شکایت نوع شکایت | توضیحات"); return True
        case_type=parts[0].strip(); description=parts[1].strip()
        allowed={"پرداخت‌نکردن مهریه","پرداخت نکردن مهریه","پرداخت‌نکردن وام","پرداخت نکردن وام","اختلافات خانوادگی","اختلافات مالی","تخلف از قراردادهای بازی"}
        if case_type not in allowed or not description:
            await msg.reply_text("نوع شکایت معتبر نیست یا توضیحات خالی است. نوع‌های مجاز را از «بلو دادگاه» ببین."); return True
        cid=bl_next_case_id(data)
        data.setdefault("court_cases",{})[cid]={"id":cid,"plaintiff":uid,"plaintiff_name":user.full_name,
            "defendant":str(target.id),"defendant_name":target.full_name,"type":case_type,"description":description,
            "status":"pending","created_at":now,"judge":None,"verdict":None,"fine":0}
        blue_life_save(data)
        judges=data.get("judges",[])
        await msg.reply_text(f"📂 شکایت ثبت شد.\nشناسه پرونده: #{cid}\nشاکی: {user.full_name}\nمتهم: {target.full_name}\nوضعیت: در انتظار قاضی")
        for judge_id in judges:
            try: await context.bot.send_message(chat_id=int(judge_id), text=f"⚖️ پرونده جدید #{cid} برای بررسی ثبت شد.\nنوع: {case_type}\nشاکی: {user.full_name}\nمتهم: {target.full_name}\nبرای مشاهده: بلو پرونده {cid}")
            except Exception: pass
        return True
    m=re.fullmatch(r"بلو پرونده (\d+)",cmd)
    if m:
        cid=m.group(1); case=data.get("court_cases",{}).get(cid)
        if not case: await msg.reply_text("پرونده‌ای با این شناسه پیدا نشد."); return True
        if not bl_case_visible(case,uid,data): await msg.reply_text("⛔ فقط طرفین پرونده، وکلای آن‌ها یا قاضی اجازه مشاهده دارند."); return True
        await msg.reply_text(f"⚖️ پرونده #{cid}\nنوع: {case.get('type')}\nشاکی: {case.get('plaintiff_name')}\nمتهم: {case.get('defendant_name')}\nتوضیحات: {case.get('description')}\nوکیل شاکی: {case.get('plaintiff_lawyer') or 'ندارد'}\nوکیل متهم: {case.get('defendant_lawyer') or 'ندارد'}\nقاضی: {case.get('judge') or 'در انتظار تخصیص'}\nوضعیت: {case.get('status')}\nرأی: {case.get('verdict') or 'ثبت نشده'}\nجریمه ثبت‌شده: ${int(case.get('fine',0)):,}")
        return True
    if low == "بلو قاضی":
        if not bl_is_judge(data,uid): await msg.reply_text("👨‍⚖️ تو در حال حاضر قاضی ثبت‌شده نیستی."); return True
        pending=[(cid,c) for cid,c in data.get("court_cases",{}).items() if c.get("status")=="pending"]
        if not pending: await msg.reply_text("👨‍⚖️ پرونده منتظر رسیدگی وجود ندارد."); return True
        lines=["👨‍⚖️ پرونده‌های منتظر رسیدگی:"]+[f"#{cid} | {c.get('type')} | {c.get('plaintiff_name')} علیه {c.get('defendant_name')}" for cid,c in pending[-20:]]
        lines.append("\nثبت رأی: بلو رأی شناسه | متن رأی | جریمه")
        await msg.reply_text("\n".join(lines)); return True
    m=re.fullmatch(r"بلو رأی (\d+)\s*\|\s*(.+?)(?:\s*\|\s*(\d+))?",cmd)
    if m:
        if not bl_is_judge(data,uid): await msg.reply_text("⛔ فقط قاضی ثبت‌شده می‌تواند رأی ثبت کند."); return True
        cid=m.group(1); case=data.get("court_cases",{}).get(cid)
        if not case or case.get("status")!="pending": await msg.reply_text("پرونده باز با این شناسه پیدا نشد."); return True
        fine=int(m.group(3) or 0)
        if fine>100000000: await msg.reply_text("مبلغ جریمه بیش از حد مجاز است."); return True
        case["judge"]=uid; case["verdict"]=m.group(2).strip(); case["fine"]=fine; case["status"]="decided"; case["decided_at"]=now
        blue_life_save(data)
        await msg.reply_text(f"✅ رأی پرونده #{cid} ثبت شد.\nجریمه ثبت‌شده: ${fine:,}\nبرای بستن نهایی: بلو بستن پرونده {cid}")
        return True
    m=re.fullmatch(r"بلو بستن پرونده (\d+)",cmd)
    if m:
        if not bl_is_judge(data,uid): await msg.reply_text("⛔ فقط قاضی ثبت‌شده می‌تواند پرونده را ببندد."); return True
        case=data.get("court_cases",{}).get(m.group(1))
        if not case or case.get("status") not in ("pending","decided"): await msg.reply_text("پرونده قابل بستن پیدا نشد."); return True
        case["status"]="closed"; case["closed_at"]=now; case["judge"]=uid
        blue_life_save(data); await msg.reply_text(f"🔒 پرونده #{m.group(1)} بسته شد."); return True
    return False


async def blue_life_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg, user = update.effective_message, update.effective_user
    if not msg or not msg.text or not user: return
    cmd = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", msg.text).strip())
    low = cmd.lower()
    legal_prefixes = ("بلو وام ازدواج", "بلو مهریه", "بلو طلاق", "بلو وکیل", "بلو استخدام وکیل",
        "بلو استعفای وکیل", "بلو پرونده‌های من", "بلو دادگاه", "بلو شکایت", "بلو پرونده ",
        "بلو قاضی", "بلو رأی ", "بلو بستن پرونده ")
    if low in ("بلو وام ازدواج", "بلو مهریه", "بلو طلاق", "بلو وکیل", "بلو استعفای وکیل", "بلو پرونده‌های من", "بلو دادگاه", "بلو قاضی") or low.startswith(legal_prefixes):
        data = blue_life_load(); p = blue_life_player(data, user); now = int(time.time())
        handled = await blue_life_legal_command(update, context, cmd, data, p, user, now)
        if handled:
            return
    known = ("بلو لایف", "بلو ازدواج", "بلو سکس", "بلو بوس", "بلو بغل", "بلو تجاوز", "بلو خانواده", "بلو بانک", "بلو وام", "بلو خانه", "بلو شاپ", "بلو کار", "بلو رستوران", "بلو حقوق", "بلو دلار")
    if not (low in known or low.startswith(("بلو دلار ", "بلو بانک واریز ", "بلو بانک برداشت ", "بلو وام ", "بلو خانه خرید ", "بلو خرید ", "بلو استخدام ", "بلو سفارش ", "بلو دعوت رستوران"))): return
    data = blue_life_load(); p = blue_life_player(data, user); uid = str(user.id); now = int(time.time())
    if low == "بلو تجاوز":
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target or target.is_bot or target.id == user.id:
            await msg.reply_text("برای استفاده از بلو تجاوز، روی پیام بازیکن موردنظر ریپلای کن.")
            return
        tp = blue_life_player(data, target)
        last_event = int(p.get("boundary_event_last", 0))
        remaining = 180 - (now - last_event)
        if remaining > 0:
            mins, secs = divmod(remaining, 60)
            await msg.reply_text(f"⏳ این رویداد فقط هر ۳ دقیقه یک‌بار قابل استفاده است. {mins}:{secs:02d} تا نوبت بعدی مانده.")
            return
        # این دستور صرفاً یک رویداد غیرجنسیِ تجاوز به حریم/محدوده در بازی است.
        # پاداش‌ها از طرف بازی ایجاد می‌شوند و از موجودی هیچ بازیکنی کسر نمی‌شود.
        love_loss = 10
        closeness_loss = 15
        actor_reward = 500
        target_reward = 200
        tp["love"] = max(0, int(tp.get("love", 0)) - love_loss)
        tp["closeness"] = max(0, int(tp.get("closeness", 0)) - closeness_loss)
        p["boundary_event_last"] = now
        p["cash"] = int(p.get("cash", 0)) + actor_reward
        tp["cash"] = int(tp.get("cash", 0)) + target_reward
        blue_life_save(data)
        await msg.reply_text(
            f"🔴 پلیر {html.escape(user.full_name)} به حریم پلیر {html.escape(target.full_name)} تجاوز کرد!\n"
            f"❤️ عشق پلیر هدف: -{love_loss} (اکنون {tp['love']}/100)\n"
            f"🤝 صمیمیت پلیر هدف: -{closeness_loss} (اکنون {tp['closeness']}/100)\n"
            f"💵 پاداش بازی برای اجراکننده: +${actor_reward:,}\n"
            f"💵 پاداش بازی برای هدف: +${target_reward:,}\n"
            f"✅ از موجودی هیچ بازیکنی پولی کم نشد."
        )
        return
    if low == "بلو لایف":
        spouse = p.get("spouse")
        status = f"💍 متأهل با {html.escape(blue_life_name(data, spouse))}" if spouse else "💍 مجرد"
        text = (f"💵 <b>BLUE LIFE</b>\n👤 {html.escape(user.full_name)}\n💰 کیف پول: ${p['cash']:,}\n🏦 بانک: ${p['bank']:,}\n💼 شغل: {p.get('job') or 'بیکار'}\n🏠 خانه: {p.get('house') or 'ندارد'}\n{status}\n👶 فرزندان: {len(p.get('children', []))}")
        await msg.reply_text(text, parse_mode="HTML", reply_markup=blue_life_menu(p)); return
    if low == "بلو ازدواج":
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target or target.is_bot or target.id == user.id:
            await msg.reply_text("برای ازدواج، روی پیام یک بازیکن ریپلای کن و بنویس: بلو ازدواج"); return
        tp = blue_life_player(data, target)
        if p.get("spouse") or tp.get("spouse"):
            await msg.reply_text("یکی از این دو بازیکن در حال حاضر متأهل است."); return
        p["spouse"] = target.id; tp["spouse"] = user.id
        data.setdefault("marriages", {})[uid] = str(target.id); data["marriages"][str(target.id)] = uid
        p["love"] = min(100, p.get("love", 0)+10); tp["love"] = min(100, tp.get("love", 0)+10)
        blue_life_save(data)
        await msg.reply_text(f"💍 {user.full_name} و {target.full_name} با یکدیگر ازدواج کردند!"); return
    if low in ("بلو بوس", "بلو بغل", "بلو سکس"):
        target = msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target or target.is_bot or target.id == user.id:
            await msg.reply_text("روی پیام بازیکن موردنظر ریپلای کن."); return
        tp = blue_life_player(data, target)
        if low == "بلو سکس" and (p.get("spouse") != target.id or tp.get("spouse") != user.id):
            await msg.reply_text("این تعامل فقط برای زوج ثبت‌شده در بازی فعال است."); return
        key = {"بلو بوس":"last_kiss", "بلو بغل":"last_hug", "بلو سکس":"last_sex"}[low]
        cooldown = 60 if low == "بلو سکس" else 30
        if now - int(p.get(key, 0)) < cooldown:
            await msg.reply_text(f"⏳ کمی صبر کن؛ {cooldown-(now-int(p.get(key,0)))} ثانیه تا استفاده بعدی مانده."); return
        p[key] = now; tp[key] = now
        if low == "بلو بوس":
            p["love"] = min(100,p.get("love",0)+5); tp["love"] = min(100,tp.get("love",0)+5)
            p["closeness"] = min(100,p.get("closeness",0)+3); tp["closeness"] = min(100,tp.get("closeness",0)+3); reward=20; action="بوسید"
        elif low == "بلو بغل":
            p["love"] = min(100,p.get("love",0)+3); tp["love"] = min(100,tp.get("love",0)+3)
            p["closeness"] = min(100,p.get("closeness",0)+5); tp["closeness"] = min(100,tp.get("closeness",0)+5); reward=20; action="بغل کرد"
        else:
            p["love"] = min(100,p.get("love",0)+2); tp["love"] = min(100,tp.get("love",0)+2)
            p["closeness"] = min(100,p.get("closeness",0)+3); tp["closeness"] = min(100,tp.get("closeness",0)+3); reward=35; action="یک لحظه خصوصی دونفره داشت"
            # فرزندآوری صرفاً رویداد خانوادگی غیرصریح و با احتمال پایین، نه در هر نوبت
            p["family_counter"] = int(p.get("family_counter",0))+1
            if p["family_counter"] >= 5 and len(p.get("children",[])) < 5 and random.random() < 0.20:
                child={"name": f"فرزند {len(p.get('children',[]))+1}", "age_days":0}
                p.setdefault("children",[]).append(child); tp.setdefault("children",[]).append(dict(child)); p["family_counter"]=0
                family_note="\n👶 خبر خوش! یک عضو جدید به خانواده اضافه شد."
            else: family_note=""
        p["cash"] = int(p.get("cash",0))+reward; tp["cash"] = int(tp.get("cash",0))+reward
        blue_life_save(data)
        await msg.reply_text(f"💞 {user.full_name}، {target.full_name} رو {action}!\n❤️ عشق: {p['love']}/100\n🤝 صمیمیت: {p['closeness']}/100\n💵 هر نفر: +${reward}{locals().get('family_note','')}"); return
    if low == "بلو خانواده":
        spouse = p.get("spouse"); children=p.get("children",[])
        lines=["👨‍👩‍👧 خانواده",f"💍 همسر: {blue_life_name(data,spouse) if spouse else 'ندارد'}",f"👶 تعداد فرزندان: {len(children)}"]
        for i,ch in enumerate(children,1):
            age=int(ch.get("age_days",0)); years=age//365
            income=10 if years<6 else 30 if years<18 else 60
            lines.append(f"{i}. {ch.get('name','فرزند')} | سن: {years} سال | درآمد روزانه: ${income}")
        await msg.reply_text("\n".join(lines)); return
    if low == "بلو بانک":
        await msg.reply_text(f"🏦 BLUE BANK\n💰 کیف پول: ${p['cash']:,}\n🏦 سپرده: ${p['bank']:,}\n\nبرای واریز: بلو بانک واریز مبلغ\nبرای برداشت: بلو بانک برداشت مبلغ"); return
    m=re.fullmatch(r"بلو بانک (واریز|برداشت) (\d+)",cmd)
    if m:
        amount=int(m.group(2)); action=m.group(1)
        if amount<=0 or amount>1_000_000: await msg.reply_text("مبلغ نامعتبر است."); return
        if action=="واریز" and p["cash"]>=amount: p["cash"]-=amount; p["bank"]+=amount
        elif action=="برداشت" and p["bank"]>=amount: p["bank"]-=amount; p["cash"]+=amount
        else: await msg.reply_text("موجودی کافی نیست."); return
        blue_life_save(data); await msg.reply_text(f"🏦 تراکنش انجام شد.\n💰 کیف پول: ${p['cash']:,}\n🏦 بانک: ${p['bank']:,}"); return
    if low == "بلو وام":
        await msg.reply_text(f"💳 وام فعلی: ${p.get('loan',0):,}\nبرای درخواست: بلو وام مبلغ\nمبلغ مجاز: $500 تا $10,000"); return
    m=re.fullmatch(r"بلو وام (\d+)",cmd)
    if m:
        amount=int(m.group(1))
        if p.get("loan",0)>0 or not 500<=amount<=10000: await msg.reply_text("وام فعال داری یا مبلغ خارج از محدوده است."); return
        p["loan"]=int(amount*1.10); p["loan_due"]=now+7*86400; p["cash"]+=amount
        blue_life_save(data); await msg.reply_text(f"💳 وام ${amount:,} ثبت شد.\nبازپرداخت تا ۷ روز: ${p['loan']:,}"); return
    if low == "بلو خانه":
        lines=["🏠 خانه‌های قابل خرید:"]+[f"{n} — ${v:,}" for n,v in BLUE_LIFE_HOUSES.items()]
        lines.append("\nخرید: بلو خانه خرید نام خانه")
        await msg.reply_text("\n".join(lines)); return
    m=re.fullmatch(r"بلو خانه خرید (.+)",cmd)
    if m:
        name=m.group(1); price=BLUE_LIFE_HOUSES.get(name)
        if not price: await msg.reply_text("نام خانه معتبر نیست."); return
        if p["cash"]<price: await msg.reply_text("موجودی کافی نیست."); return
        p["cash"]-=price; p["house"]=name; blue_life_save(data); await msg.reply_text(f"🏠 خانه «{name}» خریداری شد."); return
    if low == "بلو شاپ":
        await msg.reply_text("🛒 BLUE SHOP\n"+"\n".join(f"{n} — ${v:,}" for n,v in BLUE_LIFE_SHOP.items())+"\n\nخرید: بلو خرید نام کالا"); return
    m=re.fullmatch(r"بلو خرید (.+)",cmd)
    if m:
        name=m.group(1); price=BLUE_LIFE_SHOP.get(name)
        if not price: await msg.reply_text("این کالا در شاپ نیست."); return
        if p["cash"]<price: await msg.reply_text("موجودی کافی نیست."); return
        p["cash"]-=price; p.setdefault("inventory",{})[name]=p.setdefault("inventory",{}).get(name,0)+1
        blue_life_save(data); await msg.reply_text(f"🛍 {name} خریداری شد. موجودی: ${p['cash']:,}"); return
    if low == "بلو کار":
        await msg.reply_text("💼 شغل‌ها:\n"+"\n".join(f"{n} — حقوق ${v:,} در ساعت" for n,v in BLUE_LIFE_JOBS.items())+"\n\nانتخاب شغل: بلو استخدام نام شغل\nدریافت حقوق: بلو حقوق"); return
    m=re.fullmatch(r"بلو استخدام (.+)",cmd)
    if m:
        name=m.group(1)
        if name not in BLUE_LIFE_JOBS: await msg.reply_text("این شغل موجود نیست."); return
        p["job"]=name; p["last_salary"]=now; blue_life_save(data); await msg.reply_text(f"💼 استخدام شدی: {name}\nحقوق ساعتی: ${BLUE_LIFE_JOBS[name]:,}"); return
    if low == "بلو حقوق":
        if not p.get("job"): await msg.reply_text("اول از بخش بلو کار یک شغل انتخاب کن."); return
        if now-int(p.get("last_salary",0))<3600: await msg.reply_text("⏳ حقوق هر یک ساعت قابل دریافت است."); return
        p["last_salary"]=now; amount=BLUE_LIFE_JOBS[p["job"]]; p["cash"]+=amount; blue_life_save(data); await msg.reply_text(f"💵 حقوق دریافت شد: ${amount:,}\nموجودی: ${p['cash']:,}"); return
    if low == "بلو رستوران":
        await msg.reply_text("🍽 BLUE RESTAURANT\n"+"\n".join(f"{n} — ${v:,}" for n,v in BLUE_LIFE_RESTAURANT.items())+"\n\nسفارش: بلو سفارش نام غذا\nدعوت: روی پیام بازیکن ریپلای کن و بنویس بلو دعوت رستوران"); return
    m=re.fullmatch(r"بلو سفارش (.+)",cmd)
    if m:
        name=m.group(1); price=BLUE_LIFE_RESTAURANT.get(name)
        if not price: await msg.reply_text("این غذا در منو نیست."); return
        if p["cash"]<price: await msg.reply_text("موجودی کافی نیست."); return
        p["cash"]-=price; p.setdefault("inventory",{})[name]=p.setdefault("inventory",{}).get(name,0)+1
        blue_life_save(data); await msg.reply_text(f"🍽 سفارش {name} ثبت شد. هزینه: ${price}"); return
    if low == "بلو دعوت رستوران":
        target=msg.reply_to_message.from_user if msg.reply_to_message else None
        if not target or target.is_bot or target.id==user.id: await msg.reply_text("روی پیام بازیکن موردنظر ریپلای کن."); return
        await msg.reply_text(f"🍽 {user.full_name} از {target.full_name} برای غذا دعوت کرد!"); return
    if low.startswith("بلو دلار "):
        if user.id != MAIN_OWNER_ID: await msg.reply_text("⛔ فقط مالک اصلی اجازه دارد."); return
        m=re.fullmatch(r"بلو دلار (\d+)",cmd)
        target=msg.reply_to_message.from_user if msg.reply_to_message else None
        if not m or not target: await msg.reply_text("روی پیام کاربر ریپلای کن و بنویس: بلو دلار مبلغ"); return
        amount=int(m.group(1)); tp=blue_life_player(data,target); tp["cash"]+=amount; blue_life_save(data)
        await msg.reply_text(f"👑 ${amount:,} به {target.full_name} اضافه شد."); return


async def blue_life_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; user=q.from_user; data=blue_life_load(); p=blue_life_player(data,user)
    await q.answer()
    action=q.data.split(":",1)[1]
    if action=="relations": text="💗 روابط\nبرای تعامل روی پیام بازیکن ریپلای کن:\nبلو بوس | بلو بغل\nازدواج: بلو ازدواج\nتعامل خصوصی زوج‌ها: بلو سکس (غیرصریح)"
    elif action=="family": text=f"👨‍👩‍👧 خانواده\nهمسر: {blue_life_name(data,p['spouse']) if p.get('spouse') else 'ندارد'}\nفرزندان: {len(p.get('children',[]))}\nبرای جزئیات بنویس: بلو خانواده"
    elif action=="bank": text=f"🏦 بانک\nکیف پول: ${p['cash']:,}\nسپرده: ${p['bank']:,}\nبلو بانک واریز مبلغ / بلو بانک برداشت مبلغ"
    elif action=="loan": text=f"💳 وام عادی: ${p.get('loan',0):,}\nدرخواست: بلو وام مبلغ\nوام ازدواج: بلو وام ازدواج"
    elif action=="house": text="🏠 خانه\n"+"\n".join(f"{n}: ${v:,}" for n,v in BLUE_LIFE_HOUSES.items())+"\nبلو خانه خرید نام خانه"
    elif action=="shop": text="🛒 فروشگاه\n"+"\n".join(f"{n}: ${v:,}" for n,v in BLUE_LIFE_SHOP.items())+"\nبلو خرید نام کالا"
    elif action=="job": text="💼 کار\n"+"\n".join(f"{n}: ${v:,}/ساعت" for n,v in BLUE_LIFE_JOBS.items())+"\nبلو استخدام نام شغل | بلو حقوق"
    elif action=="restaurant": text="🍽 رستوران\n"+"\n".join(f"{n}: ${v:,}" for n,v in BLUE_LIFE_RESTAURANT.items())+"\nبلو سفارش نام غذا"
    else: text=f"👤 پروفایل زندگی\n💰 کیف پول: ${p['cash']:,}\n🏦 بانک: ${p['bank']:,}\n❤️ عشق: {p.get('love',0)}/100\n🤝 صمیمیت: {p.get('closeness',0)}/100\n💼 شغل: {p.get('job') or 'بیکار'}"
    await q.message.reply_text(text)

# ================= پایان BLUE LIFE =================


# =====================================================================
# BLUE LIFE: LIVING WORLD UPDATE
# Additive feature layer: NPCs, country/economy, farms, parties, newspaper,
# 30 extra jobs, AI assistants and AI-assisted in-game legal drafting.
# Existing BLUE LIFE / BLUE EGO handlers and databases remain in place.
# =====================================================================

_BL_LEGACY_TEXT_HANDLER = blue_life_text_handler
_BL_LEGACY_LIFE_CALLBACK = blue_life_callback
_BL_LEGACY_WORLD_CALLBACK = world_callback

BLW_EXTRA_GOODS = {
    "گندم": 55, "ذرت": 48, "برنج": 62, "سیب": 45, "پرتقال": 42,
    "انگور": 70, "سیب‌زمینی": 38, "گوجه‌فرنگی": 40, "شیر": 50,
    "تخم‌مرغ": 35, "ماهی": 95, "نان": 65, "گوشت": 130,
    "چوب": 85, "سنگ": 60, "آهن": 160, "طلا": 950,
    "پارچه": 115, "لباس": 220, "دارو": 180, "عسل": 105, "کتاب": 75,
    "پنیر": 90, "مربا": 80, "مبلمان": 420, "جواهر": 1250,
}

BLW_CROPS = {
    "گندم": {"seed_price": 25, "grow_seconds": 600, "yield": 4},
    "ذرت": {"seed_price": 28, "grow_seconds": 720, "yield": 4},
    "برنج": {"seed_price": 32, "grow_seconds": 900, "yield": 4},
    "سیب": {"seed_price": 45, "grow_seconds": 1500, "yield": 3},
    "پرتقال": {"seed_price": 42, "grow_seconds": 1500, "yield": 3},
    "انگور": {"seed_price": 50, "grow_seconds": 1800, "yield": 3},
    "سیب‌زمینی": {"seed_price": 22, "grow_seconds": 540, "yield": 5},
    "گوجه‌فرنگی": {"seed_price": 24, "grow_seconds": 540, "yield": 5},
}

BLW_NPC_DEFS = {
    "الکساندر": {"name": "الکساندر", "role": "تاجر بزرگ", "personality": "باهوش، معامله‌گر و اهل چانه‌زنی", "cash": 65000,
        "inventory": {"طلا": 12, "پارچه": 35, "لباس": 18, "جواهر": 3, "چوب": 20}},
    "ریچارد": {"name": "ریچارد", "role": "رئیس بانک و وزیر دارایی", "personality": "منظم، محتاط و حسابگر", "cash": 180000,
        "inventory": {"دارو": 20, "آهن": 15, "پارچه": 10}},
    "توماس": {"name": "توماس", "role": "وکیل و مشاور حقوقی NPC", "personality": "آرام، دقیق و قانون‌مدار", "cash": 26000,
        "inventory": {"کتاب": 15, "پارچه": 8}},
    "ادوارد": {"name": "ادوارد", "role": "کارآگاه و وزیر کشور", "personality": "کنجکاو، دقیق و محتاط", "cash": 30000,
        "inventory": {"دارو": 12, "نان": 10}},
    "ویکتور": {"name": "ویکتور", "role": "سرمایه‌گذار و وزیر صنعت", "personality": "ریسک‌پذیر اما حسابگر", "cash": 120000,
        "inventory": {"آهن": 35, "چوب": 30, "مبلمان": 8}},
    "ماریا": {"name": "ماریا", "role": "کشاورز و وزیر کشاورزی", "personality": "مهربان، سخت‌کوش و اهل تولید", "cash": 80000,
        "inventory": {"گندم": 120, "ذرت": 90, "برنج": 55, "سیب": 45, "شیر": 50, "تخم‌مرغ": 70}},
    "دنیل": {"name": "دنیل", "role": "صاحب کارخانه و وزیر کار", "personality": "عمل‌گرا و اهل همکاری", "cash": 90000,
        "inventory": {"لباس": 35, "مبلمان": 12, "نان": 30, "پارچه": 35}},
    "اولیویا": {"name": "اولیویا", "role": "صاحب فروشگاه و وزیر تجارت", "personality": "اجتماعی، خوش‌برخورد و دقیق", "cash": 100000,
        "inventory": {"نان": 60, "گوشت": 25, "ماهی": 20, "پنیر": 35, "مربا": 25, "دارو": 15}},
    "هنری": {"name": "هنری", "role": "معدن‌دار", "personality": "کم‌حرف و قابل اعتماد", "cash": 70000,
        "inventory": {"سنگ": 90, "آهن": 70, "طلا": 5}},
    "النا": {"name": "النا", "role": "پزشک و وزیر سلامت", "personality": "دلسوز، منطقی و مسئولیت‌پذیر", "cash": 45000,
        "inventory": {"دارو": 55, "شیر": 20, "عسل": 15}},
    "عمر": {"name": "عمر", "role": "صادرکننده و وزیر حمل‌ونقل", "personality": "پرانرژی و اهل ارتباط", "cash": 85000,
        "inventory": {"ماهی": 20, "انگور": 25, "جواهر": 2, "پارچه": 20}},
    "سارا": {"name": "سارا", "role": "روزنامه‌نگار و وزیر فرهنگ", "personality": "خلاق، خوش‌بیان و حقیقت‌جو", "cash": 35000,
        "inventory": {"کتاب": 35, "لباس": 8, "مربا": 10}},
}

BLW_OFFICIALS = {
    "رئیس کشور": "ریچارد", "وزیر اقتصاد": "ریچارد", "وزیر کشاورزی": "ماریا",
    "وزیر تجارت": "اولیویا", "وزیر صنعت": "ویکتور", "وزیر کار": "دنیل",
    "وزیر کشور": "ادوارد", "وزیر سلامت": "النا", "وزیر حمل‌ونقل": "عمر",
    "وزیر فرهنگ": "سارا", "مشاور حقوقی دولت": "توماس",
}

BLW_EVENT_TEMPLATES = [
    ("برداشت پربار", "تولید محصولات کشاورزی افزایش یافت.", 0.12, -0.03),
    ("اختلال حمل‌ونقل", "انتقال بعضی کالاها کند شده و عرضه بازار کمی کاهش یافته است.", -0.10, 0.04),
    ("جشنواره خرید", "تقاضای بازار به دلیل جشنواره عمومی افزایش پیدا کرده است.", -0.02, 0.12),
    ("افتتاح کارگاه", "یک کارگاه تازه تولید کالا را افزایش داده است.", 0.10, 0.02),
    ("هفته صرفه‌جویی", "خانوارها خریدهای غیرضروری را کاهش داده‌اند.", 0.02, -0.08),
    ("نمایشگاه تجارت", "ارتباط میان تولیدکنندگان و فروشندگان بیشتر شده است.", 0.07, 0.08),
    ("بارندگی مناسب", "شرایط کشاورزی بهتر شده و پیش‌بینی محصول مثبت است.", 0.09, -0.02),
    ("تعمیر جاده‌ها", "پروژه تعمیر راه‌ها در کوتاه‌مدت عرضه را کمی کند کرده است.", -0.04, 0.01),
]


def blw_ensure(data):
    # Keep a one-time copy of the user's existing BLUE LIFE database before
    # the new schema is first written. Existing player/economy records remain.
    try:
        if os.path.isfile(BLUE_LIFE_DB):
            backup_path = BLUE_LIFE_DB + ".pre_living_world.bak"
            if not os.path.exists(backup_path):
                shutil.copy2(BLUE_LIFE_DB, backup_path)
    except OSError as backup_exc:
        print(f"[BLUE_LIFE_BACKUP_WARNING] {backup_exc!r}", file=sys.stderr)
    data.setdefault("living_world", {})
    world = data["living_world"]
    world.setdefault("country", {
        "name": "جمهوری بلو", "inflation": 3.2, "gdp": 250000, "unemployment": 7.5,
        "treasury": 250000, "tax_rate": 0.04, "supply_index": 1.0,
        "demand_index": 1.0, "last_tick": int(time.time()), "last_policy": "دولت تازه تشکیل شده است.",
        "last_policy_at": int(time.time()), "last_news_date": "", "last_event_at": 0,
    })
    country = world["country"]
    for key, value in {"inflation":3.2,"gdp":250000,"unemployment":7.5,"treasury":250000,
                       "tax_rate":0.04,"supply_index":1.0,"demand_index":1.0,"last_tick":int(time.time()),
                       "last_policy":"دولت تازه تشکیل شده است.","last_policy_at":int(time.time()),
                       "last_news_date":"","last_event_at":0}.items():
        country.setdefault(key, value)
    data.setdefault("npcs", {})
    for key, definition in BLW_NPC_DEFS.items():
        if key not in data["npcs"]:
            data["npcs"][key] = {**definition, "trust": {}, "last_trade_at": 0}
        else:
            npc = data["npcs"][key]
            for field, value in definition.items():
                npc.setdefault(field, value)
            npc.setdefault("trust", {})
            npc.setdefault("last_trade_at", 0)
    for key, default in {
        "npc_chats": {}, "npc_dialogues": [], "npc_games": {}, "npc_offers": [],
        "transactions": [], "world_events": [], "newspapers": [], "newspaper_subscriptions": {},
        "parties": {}, "party_invites": {}, "farms": {}, "assistant_history": {},
        "npc_game_pending": {}, "world_tick": {}, "npc_group_settings": {},
        "npc_group_history": {},
    }.items():
        data.setdefault(key, default)
    return data


def blw_npc_key(name, data):
    wanted = str(name).strip().casefold()
    for key, npc in data.get("npcs", {}).items():
        if wanted in (key.casefold(), str(npc.get("name", "")).casefold()):
            return key
    return None


def blw_price(data, item):
    country = data.get("living_world", {}).get("country", {})
    inflation = max(-5.0, min(30.0, float(country.get("inflation", 0))))
    base = int(BLW_EXTRA_GOODS.get(item, 100))
    return max(1, round(base * (1 + inflation / 100)))


def blw_log_transaction(data, kind, actor, counterparty, item, qty, total, tax=0):
    data.setdefault("transactions", []).append({
        "id": int(time.time() * 1000), "at": int(time.time()), "kind": kind,
        "actor": str(actor), "counterparty": str(counterparty), "item": str(item),
        "qty": int(qty), "total": int(total), "tax": int(tax),
    })
    data["transactions"] = data["transactions"][-500:]


def blw_npc_trade(data, user_id, npc_key, item, qty, buy=True):
    if qty < 1 or qty > 1000:
        return False, "تعداد باید بین ۱ تا ۱۰۰۰ باشد."
    npc = data.get("npcs", {}).get(npc_key)
    player = data.get("players", {}).get(str(user_id))
    if not npc or not player:
        return False, "بازیکن یا NPC پیدا نشد."
    inventory = player.setdefault("inventory", {})
    npc_inventory = npc.setdefault("inventory", {})
    unit = blw_price(data, item)
    tax_rate = max(0.0, min(0.15, float(data["living_world"]["country"].get("tax_rate", 0.04))))
    if buy:
        if int(npc_inventory.get(item, 0)) < qty:
            return False, f"موجودی {npc['name']} کافی نیست؛ موجودی فعلی: {int(npc_inventory.get(item,0))}."
        total = round(unit * 1.12 * qty)
        if int(player.get("cash", 0)) < total:
            return False, f"پولت کافی نیست. قیمت کل: ${total:,}"
        tax = round(total * tax_rate)
        player["cash"] -= total
        inventory[item] = int(inventory.get(item, 0)) + qty
        npc_inventory[item] -= qty
        npc["cash"] = int(npc.get("cash", 0)) + total - tax
        data["living_world"]["country"]["treasury"] += tax
        blw_log_transaction(data, "player_buy", user_id, npc_key, item, qty, total, tax)
        return True, f"🛒 از {npc['name']} خریدی: {qty} عدد {item}\nهزینه: ${total:,} | مالیات: ${tax:,}\nکیف پول: ${player['cash']:,}"
    if int(inventory.get(item, 0)) < qty:
        return False, f"موجودی تو از {item} کافی نیست."
    total = round(unit * 0.78 * qty)
    if int(npc.get("cash", 0)) < total:
        return False, f"موجودی مالی {npc['name']} برای این خرید کافی نیست."
    tax = round(total * tax_rate)
    inventory[item] -= qty
    player["cash"] = int(player.get("cash", 0)) + total - tax
    npc["cash"] -= total
    npc_inventory[item] = int(npc_inventory.get(item, 0)) + qty
    data["living_world"]["country"]["treasury"] += tax
    blw_log_transaction(data, "player_sell", user_id, npc_key, item, qty, total, tax)
    return True, f"💰 به {npc['name']} فروختی: {qty} عدد {item}\nدریافتی پس از مالیات: ${total-tax:,}\nکیف پول: ${player['cash']:,}"


def blw_npc_npc_trade(data):
    keys = list(data.get("npcs", {}))
    if len(keys) < 2:
        return None
    sellers = [k for k in keys if data["npcs"][k].get("inventory")]
    random.shuffle(sellers)
    for seller_key in sellers:
        seller = data["npcs"][seller_key]
        items = [i for i, n in seller.get("inventory", {}).items() if int(n) > 0 and i in BLW_EXTRA_GOODS]
        random.shuffle(items)
        for item in items:
            buyers = [k for k in keys if k != seller_key and int(data["npcs"][k].get("cash", 0)) >= blw_price(data,item)]
            buyers = [k for k in buyers if int(data["npcs"][k].get("inventory",{}).get(item,0)) < 100]
            if not buyers:
                continue
            buyer_key = random.choice(buyers)
            buyer = data["npcs"][buyer_key]
            qty = min(random.randint(1, 4), int(seller["inventory"][item]))
            total = blw_price(data,item) * qty
            if int(buyer["cash"]) < total:
                continue
            seller["inventory"][item] -= qty
            buyer["inventory"][item] = int(buyer["inventory"].get(item,0)) + qty
            buyer["cash"] -= total
            seller["cash"] = int(seller.get("cash",0)) + total
            blw_log_transaction(data, "npc_trade", seller_key, buyer_key, item, qty, total, 0)
            return f"{seller['name']} تعداد {qty} {item} به {buyer['name']} فروخت."
    return None


def blw_create_event(data, now=None):
    now = int(now or time.time())
    title, description, supply, demand = random.choice(BLW_EVENT_TEMPLATES)
    country = data["living_world"]["country"]
    country["supply_index"] = max(0.65, min(1.5, float(country.get("supply_index",1.0)) + supply))
    country["demand_index"] = max(0.65, min(1.5, float(country.get("demand_index",1.0)) + demand))
    event = {"id": str(now), "title": title, "description": description, "at": now,
             "supply_effect": supply, "demand_effect": demand, "kind": "world"}
    data.setdefault("world_events", []).append(event)
    data["world_events"] = data["world_events"][-100:]
    country["last_event_at"] = now
    return event


def blw_economy_tick(data, now=None):
    now = int(now or time.time())
    country = data["living_world"]["country"]
    last = int(country.get("last_tick", now))
    hours = min(24, max(0, (now - last) // 3600))
    if hours <= 0:
        return None
    for _ in range(int(hours)):
        supply = float(country.get("supply_index", 1.0))
        demand = float(country.get("demand_index", 1.0))
        inflation = float(country.get("inflation", 3.2))
        unemployment = float(country.get("unemployment", 7.5))
        delta = (demand - supply) * 0.42 + 0.025
        inflation = max(0.0, min(25.0, inflation + delta))
        employment_count = sum(1 for pl in data.get("players", {}).values() if pl.get("job"))
        population = max(1, len(data.get("players", {})))
        employment_ratio = employment_count / population
        unemployment = max(2.0, min(25.0, unemployment + (0.12 if employment_ratio < 0.35 else -0.08)))
        growth = 0.0015 + (supply - demand) * 0.001 - max(0, inflation - 8) * 0.00005
        country["gdp"] = max(10000, round(float(country.get("gdp",250000)) * (1 + growth)))
        country["inflation"] = round(inflation, 2)
        country["unemployment"] = round(unemployment, 2)
        # Markets slowly return toward balance after each economic cycle.
        country["supply_index"] = 1.0 + (supply - 1.0) * 0.75
        country["demand_index"] = 1.0 + (demand - 1.0) * 0.75
        # Autonomous NPC government decisions; values are deterministic and bounded.
        if inflation >= 9 and float(country.get("treasury",0)) >= 2500:
            country["treasury"] -= 2500
            country["inflation"] = max(0.0, round(country["inflation"] - 0.25, 2))
            country["last_policy"] = "ریچارد و اولیویا طرح تثبیت قیمت کالاهای ضروری را اجرا کردند."
        elif unemployment >= 10 and float(country.get("treasury",0)) >= 5000:
            country["treasury"] -= 5000
            country["unemployment"] = max(2.0, round(country["unemployment"] - 0.35, 2))
            country["last_policy"] = "دنیل و ویکتور طرح اشتغال و حمایت از کارگاه‌ها را آغاز کردند."
        elif inflation <= 2.0 and unemployment >= 8:
            country["tax_rate"] = max(0.02, round(float(country.get("tax_rate",0.04)) - 0.002, 3))
            country["last_policy"] = "دولت برای حمایت از کسب‌وکارها نرخ مالیات را کمی کاهش داد."
        else:
            country["last_policy"] = "دولت بر تعادل عرضه، تقاضا و اشتغال نظارت کرد."
        country["last_policy_at"] = now
    country["last_tick"] = last + int(hours) * 3600
    return {"hours": int(hours), "inflation": country["inflation"], "unemployment": country["unemployment"]}


def blw_economy_text(data):
    c = data["living_world"]["country"]
    officials = "\n".join(f"• {role}: {npc}" for role,npc in BLW_OFFICIALS.items())
    return (f"🏛️ {c.get('name','جمهوری بلو')}\n\n"
            f"📈 تورم: {float(c.get('inflation',0)):.2f}%\n"
            f"🏭 تولید ناخالص داخلی: ${int(c.get('gdp',0)):,}\n"
            f"👷 بیکاری: {float(c.get('unemployment',0)):.2f}%\n"
            f"🏦 خزانه کشور: ${int(c.get('treasury',0)):,}\n"
            f"🧾 مالیات معاملات NPC: {float(c.get('tax_rate',0))*100:.1f}%\n"
            f"📦 شاخص عرضه: {float(c.get('supply_index',1)):.2f} | تقاضا: {float(c.get('demand_index',1)):.2f}\n\n"
            f"🧠 آخرین تصمیم دولت NPC:\n{c.get('last_policy','هنوز تصمیمی ثبت نشده')}\n\n"
            f"🏛️ اعضای دولت:\n{officials}")


def blw_news_fallback(data, weekly=False):
    now = int(time.time())
    cutoff = now - (7*86400 if weekly else 86400)
    events = [e for e in data.get("world_events",[]) if int(e.get("at",0)) >= cutoff][-8:]
    trades = [t for t in data.get("transactions",[]) if int(t.get("at",0)) >= cutoff]
    c = data["living_world"]["country"]
    lines = ["📰 BLUE LIFE TIMES — گزارش هفتگی" if weekly else "📰 BLUE LIFE TIMES — روزنامه روزانه",
             time.strftime("تاریخ: %Y-%m-%d", time.gmtime(now)), "",
             f"🏛️ وضعیت کشور: تورم {c['inflation']}% | بیکاری {c['unemployment']}%",
             f"💹 تعداد معاملات ثبت‌شده: {len(trades)}"]
    if events:
        lines.append("\n🌍 رویدادهای ثبت‌شده:")
        lines.extend(f"• {e['title']}: {e['description']}" for e in events)
    if trades:
        lines.append("\n💰 بازار:")
        lines.extend(f"• {t['item']} ×{t['qty']} — ${int(t['total']):,}" for t in trades[-4:])
    lines.append("\nاین گزارش بر اساس داده‌های ثبت‌شده بازی تهیه شده است.")
    return "\n".join(lines)


async def blw_make_news(data, weekly=False, topic=None):
    fallback = blw_news_fallback(data, weekly)
    events = data.get("world_events", [])[-10:]
    trades = data.get("transactions", [])[-12:]
    country = data["living_world"]["country"]
    prompt = (
        "برای روزنامه خیالی بازی BLUE LIFE یک گزارش فارسی جذاب و کوتاه بنویس. "
        "فقط از داده‌های واقعی زیر استفاده کن؛ هیچ بازیکن، معامله، رویداد یا عددی را جعل نکن. "
        "اگر موضوعی داده ندارد، آن را ذکر نکن. این فقط دنیای بازی است.\n"
        f"نوع گزارش: {'هفتگی' if weekly else 'روزانه'}؛ موضوع: {topic or 'همه بخش‌ها'}\n"
        f"اقتصاد: {json.dumps(country, ensure_ascii=False)}\n"
        f"رویدادها: {json.dumps(events, ensure_ascii=False)}\n"
        f"معاملات: {json.dumps(trades, ensure_ascii=False)}\n"
        "عنوان، چند تیتر و جمع‌بندی داشته باش."
    )
    try:
        answer = await ask_gemini(prompt, [])
        return "📰 BLUE LIFE TIMES\n\n" + answer[:3500]
    except Exception:
        return fallback


async def blw_npc_chat(update, context, data, npc_key, prompt):
    msg = update.effective_message
    npc = data["npcs"][npc_key]
    uid = str(update.effective_user.id)
    key = f"{npc_key}:{uid}"
    history = data.setdefault("npc_chats", {}).get(key, [])[-8:]
    facts = {"name": npc["name"], "role": npc["role"], "personality": npc["personality"],
             "cash": int(npc.get("cash",0)), "inventory": npc.get("inventory",{})}
    instruction = (
        f"تو شخصیت داستانی {npc['name']} در بازی BLUE LIFE هستی. شغل: {npc['role']}. "
        f"شخصیت: {npc['personality']}. به فارسی طبیعی و با همین شخصیت حرف بزن. "
        "درباره موجودی و قیمت فقط از اطلاعات داده‌شده استفاده کن. "
        "هیچ معامله یا تغییر پولی را در متن قطعی اعلام نکن؛ معامله فقط با دستور رسمی بات انجام می‌شود. "
        "خودت را انسان واقعی معرفی نکن.\nاطلاعات عمومی NPC: " + json.dumps(facts, ensure_ascii=False) +
        "\nپیام بازیکن: " + str(prompt)[:1200]
    )
    try:
        answer = await ask_gemini(instruction, history)
    except Exception as exc:
        answer = f"الان ارتباطم با مرکز هوش مصنوعی قطع شده؛ بعداً دوباره بیا. ({str(exc)[:120]})"
    data = blw_ensure(blue_life_load())
    npc = data["npcs"].get(npc_key, npc)
    history = data.setdefault("npc_chats", {}).get(key, [])[-8:]
    history.extend([{"role":"user","content":str(prompt)[:1200]}, {"role":"assistant","content":answer[:1800]}])
    data["npc_chats"][key] = history[-16:]
    npc.setdefault("trust", {})[uid] = min(100, int(npc.get("trust",{}).get(uid,0)) + 1)
    blue_life_save(data)
    await msg.reply_text(f"🎭 {npc['name']} ({npc['role']}):\n{answer[:3000]}")


async def blw_npc_conversation(update, data):
    msg = update.effective_message
    names = random.sample(list(data["npcs"].keys()), 2)
    a, b = (data["npcs"][x] for x in names)
    country = data["living_world"]["country"]
    prompt = (
        "یک گفت‌وگوی کوتاه و طبیعی فارسی بین دو NPC خیالی بازی بنویس. "
        "گفت‌وگو باید به شرایط واقعی اقتصاد بازی وفادار باشد و هیچ معامله‌ای را اجراشده فرض نکند. "
        f"{a['name']}، نقش: {a['role']}، شخصیت: {a['personality']}. "
        f"{b['name']}، نقش: {b['role']}، شخصیت: {b['personality']}. "
        f"وضعیت کشور: تورم {country['inflation']} درصد، بیکاری {country['unemployment']} درصد. "
        "حداکثر ۸ خط گفت‌وگو تولید کن."
    )
    try:
        answer = await ask_gemini(prompt, [])
    except Exception:
        answer = (f"{a['name']}: {a['role']} این روزها بازار کمی تغییر کرده.\n"
                  f"{b['name']}: باید آمار عرضه و تقاضا رو بررسی کنیم.\n"
                  f"{a['name']}: موافقم؛ بهتره با تولیدکننده‌ها هماهنگ بشیم.")
    data = blw_ensure(blue_life_load())
    data.setdefault("npc_dialogues", []).append({"at":int(time.time()),"text":answer[:2500],"npcs":names})
    data["npc_dialogues"] = data["npc_dialogues"][-100:]
    blue_life_save(data)
    await msg.reply_text("🎭 گفت‌وگوی NPCها\n\n" + answer[:3000])


async def blw_assistant_reply(update, context, domain, prompt):
    user = update.effective_user
    msg = update.effective_message
    data = blw_ensure(blue_life_load())
    uid = str(user.id)
    if domain == "life":
        p = blue_life_player(data, user)
        private_context = {
            "cash":p.get("cash",0), "bank":p.get("bank",0), "job":p.get("job"),
            "house":p.get("house"), "spouse":p.get("spouse"), "inventory":p.get("inventory",{}),
            "love":p.get("love",0), "closeness":p.get("closeness",0),
        }
        system = "تو دستیار اختصاصی BLUE LIFE هستی. فقط درباره قوانین و داده‌های بازی راهنمایی کن؛ اعداد را از زمینه بخوان و چیزی جعل نکن."
    else:
        world_data = world_load()
        wp = world_player(world_data, user)
        private_context = {"ego_coins":wp.get("coins",0), "shards":wp.get("shards",0),
                           "active_card":wp.get("active_card"), "cards":list(wp.get("cards",{}).keys())[:40],
                           "missions":wp.get("missions",{})}
        system = "تو دستیار اختصاصی BLUE EGO هستی؛ فقط درباره BLUE LOCK WORLD و اطلاعات همین بازیکن راهنمایی کن."
    key = f"{domain}:{uid}"
    history = data.setdefault("assistant_history", {}).get(key, [])[-8:]
    full_prompt = (system + "\nاطلاعات خصوصی همین کاربر؛ فقط برای پاسخ به خودش استفاده کن: " +
                   json.dumps(private_context, ensure_ascii=False) + "\nپرسش: " + str(prompt)[:1600])
    try:
        answer = await ask_gemini(full_prompt, history)
    except Exception as exc:
        await msg.reply_text(f"⚠️ دستیار موقتاً نتوانست پاسخ بگیرد: {str(exc)[:220]}")
        return
    data = blw_ensure(blue_life_load())
    history = data.setdefault("assistant_history", {}).get(key, [])[-8:]
    history.extend([{"role":"user","content":str(prompt)[:1600]}, {"role":"assistant","content":answer[:2500]}])
    data["assistant_history"][key] = history[-16:]
    blue_life_save(data)
    await msg.reply_text(answer[:3500])


async def blw_legal_ai(update, data, user, case_id, mode):
    msg = update.effective_message
    uid = str(user.id)
    case = data.get("court_cases", {}).get(str(case_id))
    if not case:
        await msg.reply_text("پرونده‌ای با این شناسه پیدا نشد.")
        return
    if not bl_case_visible(case, uid, data):
        await msg.reply_text("⛔ فقط طرفین پرونده، وکلای همان پرونده یا قاضی مجاز می‌توانند از دستیار پرونده استفاده کنند.")
        return
    if mode == "defense" and uid not in (str(case.get("plaintiff_lawyer")), str(case.get("defendant_lawyer")), str(case.get("plaintiff")), str(case.get("defendant"))):
        await msg.reply_text("برای تهیه دفاعیه باید طرف پرونده یا وکیل ثبت‌شده آن باشی.")
        return
    prompt = (
        "تو دستیار حقوقیِ یک بازی شبیه‌سازی‌شده به نام BLUE LIFE هستی، نه وکیل دنیای واقعی. "
        "فقط بر اساس اطلاعات پرونده زیر کار کن. اگر مدرکی ارائه نشده، ادعای وجود مدرک نکن. "
        "حکم صادر نکن و جریمه یا پول را تغییر نده. "
        + ("یک پیش‌نویس دفاعیه منصفانه و مستدل برای نقش کاربر تهیه کن؛ ادعاهای تأییدنشده را مشخص کن." if mode == "defense" else
           "پرونده را بی‌طرفانه خلاصه کن، نقاط قوت و ضعف هر دو طرف و پرسش‌های لازم برای قاضی را فهرست کن؛ رأی نهایی نده.")
        + "\nنقش کاربر: " + ("قاضی" if bl_is_judge(data,uid) else "یکی از طرفین یا وکلای پرونده")
        + "\nپرونده: " + json.dumps({k:case.get(k) for k in ("id","type","plaintiff_name","defendant_name","description","status","verdict")}, ensure_ascii=False)
    )
    try:
        answer = await ask_gemini(prompt, [])
    except Exception as exc:
        await msg.reply_text(f"⚠️ دستیار حقوقی فعلاً پاسخ نداد: {str(exc)[:200]}")
        return
    title = "🧑‍⚖️ پیش‌نویس دفاعیه هوشمند" if mode == "defense" else "⚖️ تحلیل بی‌طرفانه پرونده"
    await msg.reply_text(f"{title} — پرونده #{case_id}\n\n{answer[:3500]}\n\nاین فقط پیشنهاد کمکی داخل بازی است؛ رأی و تغییرات پرونده فقط توسط قاضی مجاز ثبت می‌شود.")


async def blw_farm_command(update, data, user, cmd):
    msg = update.effective_message
    uid = str(user.id)
    player = blue_life_player(data, user)
    farms = data.setdefault("farms", {})
    farm = farms.setdefault(uid, {"land":False,"crops":[],"created_at":0})
    now = int(time.time())
    if cmd == "بلو مزرعه":
        crops = farm.get("crops", [])
        lines = ["🌾 مزرعه BLUE LIFE", f"زمین: {'خریداری‌شده' if farm.get('land') else 'نداری'}",
                 f"ظرفیت: {len(crops)}/4 قطعه", "",
                 "خرید زمین: بلو مزرعه خرید زمین", "محصولات و بذر: بلو بذر",
                 "خرید بذر: بلو بذر خرید نام محصول تعداد", "کاشت: بلو کاشت نام محصول",
                 "آبیاری: بلو آبیاری", "برداشت محصولات رسیده: بلو برداشت",
                 "فروش محصول: بلو فروش محصول نام محصول تعداد"]
        for c in crops:
            left=max(0,int(c.get("ready_at",now))-now)
            lines.append(f"• {c['crop']} — {'آماده برداشت' if left==0 else f'{left//60} دقیقه دیگر'}")
        await msg.reply_text("\n".join(lines)); return True
    if cmd == "بلو مزرعه خرید زمین":
        if farm.get("land"):
            await msg.reply_text("از قبل زمین مزرعه داری."); return True
        if int(player.get("cash",0)) < 3000:
            await msg.reply_text("برای خرید زمین به ۳۰۰۰ دلار نیاز داری."); return True
        player["cash"] -= 3000
        farm.update({"land":True,"created_at":now})
        blue_life_save(data); await msg.reply_text("🌱 زمین مزرعه با موفقیت خریداری شد. ظرفیت اولیه ۴ قطعه است."); return True
    if cmd == "بلو بذر":
        lines=["🌱 فهرست بذرها:"]+[f"• {name}: ${cfg['seed_price']} | رشد {cfg['grow_seconds']//60} دقیقه | برداشت {cfg['yield']} عدد" for name,cfg in BLW_CROPS.items()]
        lines.append("خرید: بلو بذر خرید نام محصول تعداد")
        await msg.reply_text("\n".join(lines)); return True
    m=re.fullmatch(r"بلو بذر خرید (.+?) (\d+)",cmd)
    if m:
        crop=m.group(1).strip(); qty=int(m.group(2))
        if crop not in BLW_CROPS or not 1<=qty<=100:
            await msg.reply_text("محصول یا تعداد نامعتبر است."); return True
        cost=BLW_CROPS[crop]["seed_price"]*qty
        player=data["players"][uid]
        if int(player.get("cash",0))<cost:
            await msg.reply_text(f"موجودی کافی نیست؛ هزینه ${cost:,} است."); return True
        player["cash"]-=cost
        inv=player.setdefault("inventory",{}); seed_key="بذر "+crop; inv[seed_key]=int(inv.get(seed_key,0))+qty
        blue_life_save(data); await msg.reply_text(f"🌱 {qty} بذر {crop} خریدی. هزینه: ${cost:,}"); return True
    m=re.fullmatch(r"بلو کاشت (.+)",cmd)
    if m:
        crop=m.group(1).strip(); player=data["players"][uid]
        if not farm.get("land"):
            await msg.reply_text("اول زمین بخر: بلو مزرعه خرید زمین"); return True
        if crop not in BLW_CROPS:
            await msg.reply_text("این محصول در فهرست بذرها نیست."); return True
        if len(farm.get("crops",[]))>=4:
            await msg.reply_text("ظرفیت مزرعه پر است؛ ابتدا محصول آماده را برداشت کن."); return True
        seed_key="بذر "+crop; inv=player.setdefault("inventory",{})
        if int(inv.get(seed_key,0))<1:
            await msg.reply_text("بذر نداری؛ از بخش «بلو بذر» خرید کن."); return True
        inv[seed_key]-=1
        cfg=BLW_CROPS[crop]
        farm.setdefault("crops",[]).append({"crop":crop,"planted_at":now,"ready_at":now+cfg["grow_seconds"],"watered":False})
        blue_life_save(data); await msg.reply_text(f"🌱 {crop} کاشته شد. زمان رشد حدود {cfg['grow_seconds']//60} دقیقه است."); return True
    if cmd == "بلو آبیاری":
        if not farm.get("land") or not farm.get("crops"):
            await msg.reply_text("محصولی برای آبیاری نداری."); return True
        changed=0
        for crop in farm["crops"]:
            if not crop.get("watered"):
                crop["watered"]=True; crop["ready_at"]=max(now,int(crop.get("ready_at",now))-120); changed+=1
        blue_life_save(data); await msg.reply_text(f"💧 {changed} قطعه آبیاری شد. آبیاری زمان رشد را تا ۲ دقیقه کاهش می‌دهد."); return True
    if cmd == "بلو برداشت":
        ready=[c for c in farm.get("crops",[]) if int(c.get("ready_at",0))<=now]
        if not ready:
            await msg.reply_text("هنوز محصولی آماده برداشت نیست."); return True
        inv=player.setdefault("inventory",{}); total={}
        for crop in ready:
            name=crop["crop"]; qty=BLW_CROPS[name]["yield"]+(1 if crop.get("watered") else 0)
            inv[name]=int(inv.get(name,0))+qty; total[name]=total.get(name,0)+qty
        farm["crops"]=[c for c in farm.get("crops",[]) if c not in ready]
        blue_life_save(data)
        await msg.reply_text("🌾 برداشت انجام شد:\n"+"\n".join(f"• {n}: {q} عدد" for n,q in total.items())); return True
    m=re.fullmatch(r"بلو فروش محصول (.+?) (\d+)",cmd)
    if m:
        item=m.group(1).strip(); qty=int(m.group(2))
        npc_key="اولیویا"
        ok,text=blw_npc_trade(data,uid,npc_key,item,qty,buy=False)
        if ok: blue_life_save(data)
        await msg.reply_text(text); return True
    return False


async def blw_party_command(update, data, user, cmd):
    msg=update.effective_message
    chat=update.effective_chat
    uid=str(user.id)
    parties=data.setdefault("parties",{})
    if chat.type not in ("group","supergroup"):
        await msg.reply_text("🎉 ساخت و مدیریت BLUE PARTY داخل گروه انجام می‌شود."); return True
    if cmd == "بلو پارتی":
        await msg.reply_text("🎉 BLUE PARTY\nساخت: بلو پارتی ساخت نام مهمانی\nدعوت: روی پیام بازیکن ریپلای کن و بنویس بلو پارتی دعوت\nپیوستن: بلو پارتی پیوستن شناسه\nوضعیت: بلو پارتی وضعیت\nخروج: بلو پارتی خروج\nدعوت NPC: بلو پارتی npc\nپایان: بلو پارتی پایان")
        return True
    if cmd.startswith("بلو پارتی ساخت "):
        title=cmd[len("بلو پارتی ساخت "):].strip()[:60]
        if not title:
            await msg.reply_text("نام مهمانی را بنویس."); return True
        active=next((x for x in parties.values() if x.get("chat_id")==chat.id and x.get("status")=="open" and x.get("host")==uid),None)
        if active:
            await msg.reply_text(f"از قبل مهمانی باز داری: #{active['id']}"); return True
        pid=str(max([int(x) for x in parties if str(x).isdigit()]+[1000])+1)
        parties[pid]={"id":pid,"chat_id":chat.id,"thread_id":getattr(msg,"message_thread_id",None),
                      "host":uid,"host_name":user.full_name,"title":title,"members":[uid],"member_names":{uid:user.full_name},
                      "invited":[],"npc_guests":[],"status":"open","created_at":int(time.time())}
        blue_life_save(data); await msg.reply_text(f"🎉 مهمانی «{title}» ساخته شد! شناسه: #{pid}\nبرای دعوت، روی پیام بازیکن ریپلای کن و بنویس بلو پارتی دعوت.")
        return True
    if cmd == "بلو پارتی دعوت":
        target=msg.reply_to_message.from_user if msg.reply_to_message else None
        party=next((x for x in parties.values() if x.get("chat_id")==chat.id and x.get("status")=="open" and uid in x.get("members",[])),None)
        if not party or not target or target.is_bot or target.id==user.id:
            await msg.reply_text("برای دعوت، در مهمانی فعال باش و روی پیام یک بازیکن ریپلای کن."); return True
        target_id=str(target.id)
        if target_id not in party["invited"] and target_id not in party["members"]:
            party["invited"].append(target_id)
        data.setdefault("party_invites",{}).setdefault(target_id,[]).append(party["id"])
        blue_life_save(data)
        await msg.reply_text(f"✉️ {target.full_name} به مهمانی «{party['title']}» دعوت شد. برای پیوستن: بلو پارتی پیوستن {party['id']}")
        return True
    m=re.fullmatch(r"بلو پارتی پیوستن (\d+)",cmd)
    if m:
        pid=m.group(1); party=parties.get(pid)
        if not party or party.get("status")!="open" or party.get("chat_id")!=chat.id:
            await msg.reply_text("مهمانی فعال با این شناسه پیدا نشد."); return True
        if uid not in party.get("invited",[]) and uid!=party.get("host"):
            await msg.reply_text("برای پیوستن باید دعوت شده باشی."); return True
        if uid not in party["members"]:
            if len(party["members"])>=30:
                await msg.reply_text("ظرفیت مهمانی ۳۰ نفر است."); return True
            party["members"].append(uid); party.setdefault("member_names",{})[uid]=user.full_name
        blue_life_save(data); await msg.reply_text(f"🎉 به مهمانی «{party['title']}» پیوستی!"); return True
    if cmd == "بلو پارتی وضعیت":
        active=[x for x in parties.values() if x.get("chat_id")==chat.id and x.get("status")=="open"]
        if not active:
            await msg.reply_text("در این گروه مهمانی فعالی وجود ندارد."); return True
        lines=["🎉 مهمانی‌های فعال:"]
        for party in active[-10:]:
            lines.append(f"#{party['id']} — {party['title']} | میزبان: {party['host_name']} | اعضا: {len(party['members'])} | NPC: {len(party['npc_guests'])}")
        await msg.reply_text("\n".join(lines)); return True
    if cmd == "بلو پارتی خروج":
        party=next((x for x in parties.values() if x.get("chat_id")==chat.id and x.get("status")=="open" and uid in x.get("members",[])),None)
        if not party:
            await msg.reply_text("در مهمانی فعالی عضو نیستی."); return True
        if uid==party["host"]:
            await msg.reply_text("میزبان نمی‌تواند خارج شود؛ مهمانی را با «بلو پارتی پایان» ببند."); return True
        party["members"].remove(uid); blue_life_save(data); await msg.reply_text("از مهمانی خارج شدی."); return True
    if cmd == "بلو پارتی npc":
        party=next((x for x in parties.values() if x.get("chat_id")==chat.id and x.get("status")=="open" and uid in x.get("members",[])),None)
        if not party:
            await msg.reply_text("اول یک مهمانی بساز یا به آن بپیوند."); return True
        choices=[k for k in data.get("npcs",{}) if k not in party.get("npc_guests",[])]
        if not choices:
            await msg.reply_text("همه NPCها قبلاً دعوت شده‌اند."); return True
        npc_key=random.choice(choices); party.setdefault("npc_guests",[]).append(npc_key)
        blue_life_save(data); await msg.reply_text(f"🎭 {data['npcs'][npc_key]['name']} دعوت را پذیرفت و به مهمانی اضافه شد!"); return True
    if cmd == "بلو پارتی پایان":
        party=next((x for x in parties.values() if x.get("chat_id")==chat.id and x.get("status")=="open" and x.get("host")==uid),None)
        if not party:
            await msg.reply_text("فقط میزبان مهمانی فعال می‌تواند آن را پایان دهد."); return True
        party["status"]="finished"; party["finished_at"]=int(time.time())
        data.setdefault("world_events",[]).append({"id":str(time.time()),"title":"مهمانی گروهی","description":f"مهمانی {party['title']} با {len(party['members'])} بازیکن و {len(party['npc_guests'])} NPC برگزار شد.","at":int(time.time()),"kind":"party"})
        blue_life_save(data); await msg.reply_text(f"🎊 مهمانی «{party['title']}» به پایان رسید. خاطره آن در تاریخچه جهان ثبت شد."); return True
    return False


def blw_group_npc_guide():
    return (
        "🎭 مدیریت NPCهای گروه\n\n"
        "فعال‌سازی: بلو npc گروه فعال\n"
        "خاموش‌کردن: بلو npc گروه غیرفعال\n"
        "وضعیت: بلو npc گروه وضعیت\n"
        "تنظیم بازه تصادفی (دقیقه): بلو npc گروه فاصله 1 40\n"
        "گفت‌وگوی هوش مصنوعی واقعی بین NPCها: بلو npc گروه گفتگو فعال / غیرفعال\n"
        "واکنش به گفت‌وگوی اعضا: بلو npc گروه واکنش فعال / غیرفعال\n\n"
        "بازه مجاز از ۱ تا ۴۰ دقیقه است. هر گروه تنظیمات و زمان‌بندی مستقل دارد. "
        "دستورهای مدیریتی فقط برای ادمین‌های همان گروه فعال‌اند."
    )


def blw_group_npc_settings(data, chat_id):
    all_settings=data.setdefault("npc_group_settings", {})
    key=str(chat_id)
    cfg=all_settings.setdefault(key, {
        "enabled": False,
        "min_interval_minutes": 1,
        "max_interval_minutes": 40,
        "next_message_at": 0,
        "last_message_at": 0,
        "talk_enabled": True,
        "react_enabled": True,
        "last_day": "",
        "daily_count": 0,
        "thread_id": None,
    })
    cfg.setdefault("enabled",False)
    cfg.setdefault("min_interval_minutes",1)
    cfg.setdefault("max_interval_minutes",40)
    cfg.setdefault("next_message_at",0)
    cfg.setdefault("last_message_at",0)
    cfg.setdefault("talk_enabled",True)
    cfg.setdefault("react_enabled",True)
    cfg.setdefault("last_day","")
    cfg.setdefault("daily_count",0)
    cfg.setdefault("thread_id",None)
    return cfg


async def blw_is_group_admin(update, context):
    chat=update.effective_chat
    user=update.effective_user
    if not chat or chat.type not in ("group","supergroup") or not user:
        return False
    try:
        member=await context.bot.get_chat_member(chat.id,user.id)
        return member.status in ("creator","administrator")
    except Exception:
        return False


def blw_group_npc_message(data, cfg):
    npcs=data.get("npcs",{})
    if not npcs:
        return None
    keys=list(npcs.keys())
    a_key=random.choice(keys)
    a=npcs[a_key]
    a_name=a.get("name",a_key)
    history=[]
    if cfg.get("talk_enabled") and len(keys)>1 and random.random()<0.58:
        b_key=random.choice([k for k in keys if k!=a_key])
        b=npcs[b_key]
        b_name=b.get("name",b_key)
        topics=[
            (f"{a_name}",f"امروز بازار شلوغ شده؛ تو چه خبر؟",f"{b_name}","تقاضا بیشتر شده. شاید وقت خوبی برای معامله باشه."),
            (a_name,"کسی از وضعیت کار و کسب امروز خبر داره؟",b_name,"من تازه از بازار برگشتم؛ چندتا کالا کمیاب شده."),
            (a_name,"به نظرتون آخر هفته کجا بریم؟",b_name,"من پیشنهاد می‌کنم یه دورهمی دوستانه برگزار کنیم!"),
            (a_name,"امروز با چند نفر از اهالی شهر صحبت کردم.",b_name,"من هم خبرهای تازه‌ای شنیدم؛ اوضاع شهر در حال تغییره."),
            (a_name,"کسی محصول یا کالای اضافه برای فروش داره؟",b_name,"بهتره اول قیمت بازار رو بررسی کنیم.")
        ]
        x=random.choice(topics)
        return f"🎭 {x[0]}: {x[1]}\n🎭 {x[2]}: {x[3]}"
    solo=[
        f"🎭 {a_name}: سلام به اهالی گروه! امروز چه خبر؟",
        f"🎭 {a_name}: من امروز سری به بازار زدم؛ اتفاق‌های جالبی در راهه.",
        f"🎭 {a_name}: کسی برای همکاری یا معامله پیشنهادی داره؟",
        f"🎭 {a_name}: یادتون نره وضعیت اقتصاد و قیمت‌ها رو بررسی کنید!",
        f"🎭 {a_name}: امروز حال‌وهوای شهر خیلی فرق کرده؛ شما هم متوجه شدین؟",
        f"🎭 {a_name}: اگر ایده‌ای برای بهتر شدن شهر دارید، با بقیه مطرح کنید."
    ]
    return random.choice(solo)


def blw_parse_npc_turns(answer, npc_names):
    """Turn Gemini's labelled dialogue into separate Telegram messages."""
    allowed={str(name).strip().casefold():str(name).strip() for name in npc_names if name}
    turns=[]
    for raw in str(answer or "").splitlines():
        line=raw.strip().lstrip("-•* ").strip()
        if not line:
            continue
        # Ignore headings and markdown wrappers; accept Persian or Latin colon.
        match=re.match(r"^([^:：]{1,45})\s*[:：]\s*(.+)$", line)
        if not match:
            continue
        speaker=match.group(1).strip().strip("🎭*_` ")
        content=match.group(2).strip().strip("*_` ")
        canonical=allowed.get(speaker.casefold())
        if not canonical or not content:
            continue
        turns.append({"speaker":canonical,"text":content[:900]})
        if len(turns)>=6:
            break
    # Keep a natural exchange: at least two turns, with no consecutive duplicate speaker.
    cleaned=[]
    for turn in turns:
        if cleaned and cleaned[-1]["speaker"]==turn["speaker"]:
            cleaned[-1]["text"] += " " + turn["text"]
        else:
            cleaned.append(turn)
    return cleaned[:6]


async def blw_group_npc_ai_message(data, cfg, chat_key):
    """Generate an AI dialogue and return speaker-labelled turns for separate sends."""
    npcs=data.get("npcs", {})
    if not npcs:
        return []
    keys=list(npcs.keys())
    if cfg.get("talk_enabled", True) and len(keys) >= 2:
        a_key,b_key=random.sample(keys, 2)
        a,b=npcs[a_key],npcs[b_key]
        a_name=str(a.get('name', a_key))
        b_name=str(b.get('name', b_key))
        country=data.get("living_world", {}).get("country", {})
        market=data.get("living_world", {}).get("market", {})
        group_history=data.setdefault("npc_group_history", {}).get(str(chat_key), [])[-6:]
        previous="\n".join(str(x.get("text", ""))[:700] for x in group_history if x.get("text"))
        prompt=(
            "برای گروه تلگرامی بازی BLUE LIFE یک مکالمه زنده و خودمانی بین دقیقاً همین دو NPC بساز. "
            "خروجی فقط دیالوگ باشد؛ هر نوبت را در یک خط جدا بنویس و دقیقاً از قالب «نام: جمله» استفاده کن. "
            "بین 4 تا 6 نوبت کوتاه و طبیعی تولید کن و گوینده‌ها را یکی‌درمیان عوض کن. "
            "از عنوان، مقدمه، شماره‌گذاری، بولت، توضیح صحنه و جمع‌بندی استفاده نکن. "
            "در نوبت آخر یکی از آن‌ها یک سؤال طبیعی از اعضای گروه بپرسد. "
            "شخصیت‌ها باید متفاوت باشند و مثل دو شهروند واقعی با هم حرف بزنند، نه مثل گزارشگر. "
            "به گفت‌وگوهای قبلی همین گروه توجه کن و جمله‌ها را تکرار نکن. "
            "هیچ معامله، پرداخت یا تغییر موجودی را انجام‌شده اعلام نکن. محتوا محترمانه و مناسب نوجوانان باشد.\n\n"
            f"نام NPC اول دقیقاً: {a_name}؛ شغل: {a.get('role','شهروند')}؛ شخصیت: {a.get('personality','کنجکاو')}.\n"
            f"نام NPC دوم دقیقاً: {b_name}؛ شغل: {b.get('role','شهروند')}؛ شخصیت: {b.get('personality','آرام')}.\n"
            f"وضعیت جهان بازی: تورم {country.get('inflation',0)}٪، بیکاری {country.get('unemployment',0)}٪، "
            f"عرضه {country.get('supply_index',1)}، تقاضا {country.get('demand_index',1)}.\n"
            f"گفت‌وگوهای قبلی همین گروه:\n{previous or 'هنوز گفت‌وگویی ثبت نشده.'}"
        )
        try:
            answer=await ask_gemini(prompt, [])
            turns=blw_parse_npc_turns(answer, [a_name,b_name])
            if len(turns)>=2:
                return turns
            print(f"[BLUE_LIFE_NPC_AI_DIALOGUE] Invalid turn format for group {chat_key}", file=sys.stderr)
        except Exception as exc:
            print(f"[BLUE_LIFE_NPC_AI_DIALOGUE] {chat_key}: {exc!r}", file=sys.stderr)
    # Fallback is deliberately a single clearly-labelled message when AI is unavailable/disabled.
    fallback=blw_group_npc_message(data, {**cfg, "talk_enabled": False})
    if not fallback:
        return []
    match=re.match(r"^🎭\s*([^:：]+)[:：]\s*(.*)$", fallback.strip())
    if match:
        return [{"speaker":match.group(1).strip(),"text":match.group(2).strip()}]
    return [{"speaker":"NPC","text":fallback[:900]}]


async def blw_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg, user = update.effective_message, update.effective_user
    if not msg or not msg.text or not user:
        return
    cmd = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", msg.text).strip())
    low = cmd.casefold()
    data = blw_ensure(blue_life_load())
    player = blue_life_player(data, user)
    uid = str(user.id)

    # Occasionally let an enabled group NPC react to a member's ordinary message.
    if msg.chat.type in ("group", "supergroup") and not low.startswith("بلو npc گروه") and not low.startswith("بلو "):
        group_cfg=data.get("npc_group_settings",{}).get(str(msg.chat_id),{})
        now=int(time.time())
        if group_cfg.get("enabled") and group_cfg.get("react_enabled",True) and now-int(group_cfg.get("last_reaction_at",0))>=600 and random.random()<0.12:
            if data.get("npcs"):
                npc=random.choice(list(data["npcs"].values()))
                reactions=["جالبه! بیشتر توضیح می‌دی؟","منم همین امروز درباره‌اش فکر می‌کردم.","نکته جالبی گفتی؛ باید توی شهر بررسیش کنیم.","موافقم، این موضوع می‌تونه روی بازار هم اثر بذاره.","چه خبر جالبی! بقیه هم نظری دارن؟"]
                try:
                    await msg.reply_text(f"🎭 {npc.get('name','یکی از NPCها')}: {random.choice(reactions)}")
                    group_cfg["last_reaction_at"]=now
                    blue_life_save(data)
                except Exception as reaction_exc:
                    print(f"[BLUE_LIFE_NPC_REACTION] {reaction_exc!r}",file=sys.stderr)

    # Per-group NPC broadcasting controls. Each Telegram group owns its own schedule.
    if low.startswith("بلو npc گروه"):
        if msg.chat.type not in ("group", "supergroup"):
            await msg.reply_text("این تنظیمات باید داخل همان گروه تلگرام انجام شود.")
            return
        if not await blw_is_group_admin(update, context):
            await msg.reply_text("⛔ فقط ادمین‌های همین گروه می‌توانند تنظیمات NPC را تغییر دهند.")
            return
        cfg=blw_group_npc_settings(data,msg.chat_id)
        if low in ("بلو npc گروه", "بلو npc گروه راهنما", "بلو npc گروه دستورات"):
            await msg.reply_text(blw_group_npc_guide())
            return
        if low == "بلو npc گروه فعال":
            cfg["enabled"]=True
            cfg["thread_id"]=getattr(msg,"message_thread_id",None)
            if not int(cfg.get("next_message_at",0)) or int(cfg.get("next_message_at",0))<=int(time.time()):
                cfg["next_message_at"]=int(time.time())+random.randint(int(cfg["min_interval_minutes"]),int(cfg["max_interval_minutes"]))*60
            blue_life_save(data)
            await msg.reply_text(f"✅ NPCها در این گروه فعال شدند. پیام بعدی در بازه {cfg['min_interval_minutes']} تا {cfg['max_interval_minutes']} دقیقه ارسال می‌شود.")
            return
        if low == "بلو npc گروه غیرفعال":
            cfg["enabled"]=False
            cfg["next_message_at"]=0
            blue_life_save(data)
            await msg.reply_text("⏸ ارسال خودکار NPCها فقط در همین گروه غیرفعال شد.")
            return
        if low == "بلو npc گروه وضعیت":
            state="فعال" if cfg.get("enabled") else "غیرفعال"
            nxt=max(0,int(cfg.get("next_message_at",0))-int(time.time()))
            await msg.reply_text(
                f"🎭 وضعیت NPCهای این گروه: {state}\n"
                f"بازه پیام: {cfg['min_interval_minutes']} تا {cfg['max_interval_minutes']} دقیقه\n"
                f"گفت‌وگوی هوش مصنوعی بین NPCها: {'فعال' if cfg.get('talk_enabled') else 'غیرفعال'}\n"
                f"واکنش به اعضا: {'فعال' if cfg.get('react_enabled') else 'غیرفعال'}\n"
                f"پیام بعدی: {'حدود '+str(max(1,(nxt+59)//60))+' دقیقه دیگر' if cfg.get('enabled') else 'زمان‌بندی نشده'}"
            )
            return
        m=re.fullmatch(r"بلو npc گروه فاصله (\d{1,2}) (\d{1,2})",cmd,re.I)
        if m:
            lo,hi=map(int,m.groups())
            if not (1<=lo<=40 and 1<=hi<=40 and lo<=hi):
                await msg.reply_text("❌ هر دو عدد باید بین ۱ تا ۴۰ باشند و عدد اول از دومی بیشتر نباشد. مثال: بلو npc گروه فاصله 1 40")
                return
            cfg["min_interval_minutes"]=lo
            cfg["max_interval_minutes"]=hi
            if cfg.get("enabled"):
                cfg["next_message_at"]=int(time.time())+random.randint(lo,hi)*60
            blue_life_save(data)
            await msg.reply_text(f"✅ بازه پیام NPCهای همین گروه روی {lo} تا {hi} دقیقه تنظیم شد.")
            return
        m=re.fullmatch(r"بلو npc گروه (گفتگو|واکنش) (فعال|غیرفعال)",cmd)
        if m:
            field="talk_enabled" if m.group(1)=="گفتگو" else "react_enabled"
            cfg[field]=m.group(2)=="فعال"
            blue_life_save(data)
            await msg.reply_text(f"✅ {'گفت‌وگوی NPCها' if field=='talk_enabled' else 'واکنش NPCها به اعضا'} در همین گروه {'فعال' if cfg[field] else 'غیرفعال'} شد.")
            return
        await msg.reply_text(blw_group_npc_guide())
        return

    # Button-driven assistants: the next message is private to the requesting user.
    waiting = context.user_data.pop("blw_waiting_assistant", None)
    if waiting in ("life", "ego"):
        await blw_assistant_reply(update, context, waiting, cmd)
        return

    if low in ("بلو دستیار", "بلو دستیار لایف", "بلو دستیار اگو"):
        domain = "ego" if low.endswith("اگو") else "life"
        context.user_data["blw_waiting_assistant"] = domain
        await msg.reply_text("🤖 پرسشت رو درباره " + ("BLUE EGO" if domain=="ego" else "BLUE LIFE") + " بنویس. حافظه این دستیار مخصوص حساب خودته.")
        return

    # AI-powered legal drafting and neutral case analysis.
    m=re.fullmatch(r"بلو دفاعیه هوشمند (\d+)",cmd)
    if m:
        await blw_legal_ai(update,data,user,m.group(1),"defense"); return
    m=re.fullmatch(r"بلو تحلیل هوشمند پرونده (\d+)",cmd)
    if m:
        await blw_legal_ai(update,data,user,m.group(1),"analysis"); return
    if low == "بلو وکیل هوشمند":
        await msg.reply_text("🧑‍⚖️ وکیل هوشمند BLUE LIFE\nاستخدام در پرونده: بلو استخدام وکیل هوشمند شناسه\nپیش‌نویس دفاعیه: بلو دفاعیه هوشمند شناسه\nتحلیل بی‌طرفانه برای قاضی/طرفین: بلو تحلیل هوشمند پرونده شناسه\nدسترسی فقط برای طرفین پرونده، وکلای ثبت‌شده و قاضی است. AI رأی صادر نمی‌کند و فقط در پرونده‌های داخل بازی کمک می‌کند.")
        return
    m=re.fullmatch(r"بلو استخدام وکیل هوشمند (\d+)",cmd)
    if m:
        cid=m.group(1); case=data.get("court_cases",{}).get(cid)
        if not case:
            await msg.reply_text("پرونده‌ای با این شناسه پیدا نشد."); return
        if uid not in (str(case.get("plaintiff")),str(case.get("defendant"))):
            await msg.reply_text("فقط شاکی یا متهم می‌تواند برای سمت خودش وکیل هوشمند استخدام کند."); return
        field="plaintiff_ai_lawyer" if uid==str(case.get("plaintiff")) else "defendant_ai_lawyer"
        case[field]=True; case[field+"_at"]=int(time.time())
        blue_life_save(data)
        await msg.reply_text("🤖 وکیل هوشمند برای سمت تو در این پرونده فعال شد؛ در حال تهیه پیش‌نویس دفاعیه...")
        await blw_legal_ai(update,data,user,cid,"defense")
        return

    # Country, ministers and world status.
    if low in ("بلو کشور", "بلو اقتصاد کشور", "بلو وضعیت کشور"):
        tick=blw_economy_tick(data)
        if tick: blue_life_save(data)
        await msg.reply_text(blw_economy_text(data)); return
    if low == "بلو وزارتخانه‌ها":
        await msg.reply_text("🏛️ کابینه NPC:\n"+"\n".join(f"• {r}: {n}" for r,n in BLW_OFFICIALS.items())+"\n\nاین مدیران با قوانین اقتصادی خودکار اداره کشور را انجام می‌دهند."); return
    if low == "بلو سیاست کشور":
        c=data["living_world"]["country"]
        await msg.reply_text(f"📜 آخرین تصمیم دولت NPC:\n{c.get('last_policy','ثبت نشده')}\nزمان: {time.strftime('%Y-%m-%d %H:%M UTC',time.gmtime(int(c.get('last_policy_at',0))))}"); return
    if low in ("بلو جهان", "بلو رویدادها", "بلو رویداد"):
        events=data.get("world_events",[])[-8:]
        if not events: await msg.reply_text("🌍 هنوز رویداد جهانی ثبت نشده است.")
        else: await msg.reply_text("🌍 رویدادهای اخیر BLUE LIFE:\n"+"\n".join(f"• {e['title']}: {e['description']}" for e in reversed(events)))
        return

    # NPC directory, AI conversation, inter-NPC dialogue and non-betting games.
    if low in ("بلو npc", "بلو ان پی سی"):
        await msg.reply_text("🎭 شخصیت‌های NPC:\n"+"\n".join(f"• {n['name']} — {n['role']}" for n in data["npcs"].values())+
            "\n\nگفت‌وگو: بلو صحبت نام NPC متن\nمعامله: بلو معامله نام NPC\nگفت‌وگوی NPCها: بلو گفتگوی npcها\nبازی NPCها: بلو بازی npc\nبازی با NPC: بلو بازی با npc نام NPC")
        return
    if low == "بلو گفتگوی npcها":
        await blw_npc_conversation(update,data); return
    m=re.fullmatch(r"بلو صحبت (.+?) (.+)",cmd,re.S)
    if m:
        npc_key=blw_npc_key(m.group(1),data)
        if not npc_key: await msg.reply_text("NPC پیدا نشد؛ فهرست: بلو npc"); return
        await blw_npc_chat(update,context,data,npc_key,m.group(2)); return
    if low == "بلو بازی npc":
        names=random.sample(list(data["npcs"].keys()),2)
        a,b=(data["npcs"][k] for k in names)
        score_a=random.randint(0,5); score_b=random.randint(0,5)
        if score_a==score_b: score_b=(score_b+1)%6
        winner=a if score_a>score_b else b
        result={"at":int(time.time()),"players":names,"score":[score_a,score_b],"winner":winner["name"]}
        data.setdefault("npc_games",{}).setdefault("history",[]).append(result)
        data["npc_games"]["history"]=data["npc_games"]["history"][-50:]
        data.setdefault("world_events",[]).append({"id":str(time.time()),"title":"مسابقه دوستانه NPCها","description":f"{a['name']} {score_a} - {score_b} {b['name']}؛ برنده: {winner['name']}","at":int(time.time()),"kind":"npc_game"})
        blue_life_save(data); await msg.reply_text(f"🎮 مسابقه دوستانه NPCها\n{a['name']} {score_a} - {score_b} {b['name']}\n🏆 برنده: {winner['name']}\nاین مسابقه بدون شرط‌بندی و بدون جابه‌جایی پول برگزار شد."); return
    m=re.fullmatch(r"بلو بازی با npc (.+)",cmd,re.I)
    if m:
        npc_key=blw_npc_key(m.group(1),data)
        if not npc_key: await msg.reply_text("NPC پیدا نشد."); return
        data.setdefault("npc_game_pending",{})[uid]={"npc":npc_key,"at":int(time.time())}
        blue_life_save(data); await msg.reply_text(f"🎮 بازی سنگ‌کاغذ‌قیچی با {data['npcs'][npc_key]['name']}\nانتخابت را بفرست: بلو انتخاب سنگ / کاغذ / قیچی"); return
    m=re.fullmatch(r"بلو انتخاب (سنگ|کاغذ|قیچی)",cmd)
    if m:
        pending=data.setdefault("npc_game_pending",{}).pop(uid,None)
        if not pending or int(time.time())-int(pending.get("at",0))>300:
            await msg.reply_text("بازی فعالی نداری؛ شروع: بلو بازی با npc نام NPC"); return
        choice=m.group(1); npc_choice=random.choice(["سنگ","کاغذ","قیچی"])
        win={"سنگ":"قیچی","کاغذ":"سنگ","قیچی":"کاغذ"}
        outcome="مساوی" if choice==npc_choice else ("بردی" if win[choice]==npc_choice else "NPC برد")
        npc=data["npcs"][pending["npc"]];
        if outcome=="بردی": npc.setdefault("trust",{})[uid]=min(100,int(npc.get("trust",{}).get(uid,0))+2)
        blue_life_save(data); await msg.reply_text(f"🎮 انتخاب تو: {choice}\nانتخاب {npc['name']}: {npc_choice}\nنتیجه: {outcome}\nاین بازی جایزه پولی یا شرط‌بندی ندارد."); return

    # NPC market and bilateral player/NPC transactions.
    if low.startswith("بلو معامله "):
        npc_key=blw_npc_key(cmd[len("بلو معامله "):],data)
        if not npc_key: await msg.reply_text("NPC پیدا نشد؛ فهرست: بلو npc"); return
        npc=data["npcs"][npc_key]
        lines=[f"🤝 بازار {npc['name']} — {npc['role']}",f"💵 موجودی مالی NPC: ${int(npc.get('cash',0)):,}","کالاهای موجود:"]
        for item,qty in npc.get("inventory",{}).items():
            if int(qty)>0: lines.append(f"• {item}: {qty} عدد | خرید از NPC: ${round(blw_price(data,item)*1.12):,} واحد")
        lines += ["\nخرید از NPC: بلو خرید از نام NPC نام کالا تعداد", "فروش به NPC: بلو فروش به نام NPC نام کالا تعداد"]
        await msg.reply_text("\n".join(lines)); return
    m=re.fullmatch(r"بلو خرید از (.+?) (.+?) (\d+)",cmd)
    if m:
        npc_key=blw_npc_key(m.group(1),data)
        if not npc_key: await msg.reply_text("NPC پیدا نشد."); return
        ok,text=blw_npc_trade(data,uid,npc_key,m.group(2),int(m.group(3)),True)
        if ok: blue_life_save(data)
        await msg.reply_text(text); return
    m=re.fullmatch(r"بلو فروش به (.+?) (.+?) (\d+)",cmd)
    if m:
        npc_key=blw_npc_key(m.group(1),data)
        if not npc_key: await msg.reply_text("NPC پیدا نشد."); return
        ok,text=blw_npc_trade(data,uid,npc_key,m.group(2),int(m.group(3)),False)
        if ok: blue_life_save(data)
        await msg.reply_text(text); return
    if low == "بلو پیشنهادات npc":
        offers=[o for o in data.get("npc_offers",[]) if int(o.get("expires",0))>int(time.time())]
        if not offers: await msg.reply_text("فعلاً پیشنهاد فعالی از NPCها وجود ندارد؛ بعداً دوباره سر بزن."); return
        await msg.reply_text("📨 پیشنهادهای NPC:\n"+"\n".join(f"#{o['id']} — {data['npcs'][o['npc']]['name']}؛ {o['qty']} عدد {o['item']}، هر واحد ${o['unit_price']:,}" for o in offers[-12:])+"\n\nبرای قبول: بلو قبول پیشنهاد شناسه")
        return
    m=re.fullmatch(r"بلو قبول پیشنهاد (\d+)",cmd)
    if m:
        offer=next((o for o in data.get("npc_offers",[]) if str(o.get("id"))==m.group(1) and int(o.get("expires",0))>int(time.time())),None)
        if not offer: await msg.reply_text("پیشنهاد پیدا نشد یا منقضی شده است."); return
        ok,text=blw_npc_trade(data,uid,offer["npc"],offer["item"],int(offer["qty"]),True)
        if ok:
            # Keep offer one-use; inventory is rechecked by the transaction function.
            offer["expires"]=0; blue_life_save(data)
        await msg.reply_text(text); return

    # Farm and production.
    if low.startswith(("بلو مزرعه", "بلو بذر", "بلو کاشت ", "بلو آبیاری", "بلو برداشت", "بلو فروش محصول ")):
        handled=await blw_farm_command(update,data,user,cmd)
        if handled: return

    # Parties / group celebrations.
    if low.startswith("بلو پارتی"):
        handled=await blw_party_command(update,data,user,cmd)
        if handled: return

    # Newspaper and archive.
    if low in ("بلو روزنامه", "بلو روزنامه روزانه", "بلو روزنامه هفتگی"):
        text=await blw_make_news(data,weekly=(low=="بلو روزنامه هفتگی"))
        data=blw_ensure(blue_life_load())
        data.setdefault("newspapers",[]).append({"at":int(time.time()),"weekly":low=="بلو روزنامه هفتگی","text":text})
        data["newspapers"]=data["newspapers"][-100:]; blue_life_save(data)
        await msg.reply_text(text[:3900]); return
    if low == "بلو آرشیو اخبار":
        papers=data.get("newspapers",[])[-10:]
        if not papers: await msg.reply_text("هنوز روزنامه‌ای در آرشیو نیست.")
        else: await msg.reply_text("🗂 آرشیو روزنامه‌ها:\n"+"\n".join(f"• {time.strftime('%Y-%m-%d %H:%M',time.gmtime(x['at']))} — {'هفتگی' if x.get('weekly') else 'روزانه'}" for x in reversed(papers)))
        return
    if low == "بلو روزنامه فعال":
        if msg.chat.type not in ("group","supergroup"):
            await msg.reply_text("فعال‌سازی روزنامه خودکار فقط در گروه ممکن است."); return
        data.setdefault("newspaper_subscriptions",{})[str(msg.chat_id)]={"enabled":True,"thread_id":getattr(msg,"message_thread_id",None),"last_date":""}
        blue_life_save(data); await msg.reply_text("📰 روزنامه خودکار فعال شد؛ هر روز ساعت ۰۹:۰۰ UTC در همین گروه منتشر می‌شود."); return
    if low == "بلو روزنامه غیرفعال":
        data.setdefault("newspaper_subscriptions",{}).pop(str(msg.chat_id),None)
        blue_life_save(data); await msg.reply_text("انتشار خودکار روزنامه در این گروه غیرفعال شد."); return
    if low.startswith("بلو خبرنگار"):
        topic=cmd[len("بلو خبرنگار"):].strip() or "گزارش مهم‌ترین اتفاقات بازی"
        text=await blw_make_news(data,weekly=False,topic=topic)
        await msg.reply_text("🎙️ گزارش خبرنگار BLUE LIFE\n\n"+text[:3500]); return

    return


async def living_world_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Message handler for additive BLUE LIFE living-world commands."""
    try:
        msg=update.effective_message
        if msg and context.user_data.pop("blw_feature_handled_message_id",None)==msg.message_id:
            return
        await blw_text_handler(update, context)
    except Exception as exc:
        print(f"[BLUE_LIFE_WORLD_ERROR] {type(exc).__name__}: {str(exc)[:350]}", file=sys.stderr)
        if update.effective_message:
            await update.effective_message.reply_text("⚠️ در اجرای این قابلیت خطایی رخ داد. اطلاعات قبلی بازی دست‌نخورده باقی مانده؛ دوباره امتحان کن.")


async def blue_life_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Intercept the next message after an AI assistant button before legacy commands.
    if context.user_data.get("blw_waiting_assistant") in ("life", "ego"):
        waiting=context.user_data.pop("blw_waiting_assistant")
        msg=update.effective_message
        if msg and msg.text:
            await blw_assistant_reply(update,context,waiting,msg.text.strip())
        return
    # Avoid the legacy generic "بلو خرید ..." handler swallowing NPC trades.
    text=(update.effective_message.text or "").strip() if update.effective_message else ""
    if re.match(r"^بلو خرید از ",text):
        await blw_text_handler(update,context)
        context.user_data["blw_feature_handled_message_id"] = update.effective_message.message_id
        return
    await _BL_LEGACY_TEXT_HANDLER(update, context)


async def blue_life_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    if q and q.data == "life:npc_group":
        await q.answer()
        await q.message.reply_text(blw_group_npc_guide()+"\n\nبرای اعمال تنظیمات، دستورها را در گروه اجرا کن.")
        return
    if q and q.data == "life:ai":
        await q.answer()
        context.user_data["blw_waiting_assistant"]="life"
        await q.message.reply_text("🤖 دستیار هوشمند BLUE LIFE آماده است. سؤال خودت درباره اقتصاد، شغل، مزرعه، NPC، کشور یا قوانین بازی را بنویس.")
        return
    await _BL_LEGACY_LIFE_CALLBACK(update, context)


async def world_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    if q and q.data == "world:npc_group":
        await q.answer()
        await q.message.reply_text(blw_group_npc_guide()+"\n\nبرای اعمال تنظیمات، دستورها را در گروه اجرا کن.")
        return
    if q and q.data == "world:ai":
        await q.answer()
        context.user_data["blw_waiting_assistant"]="ego"
        await q.message.reply_text("🤖 دستیار هوشمند BLUE EGO آماده است. درباره کارت‌ها، اگو، تمرین، فایت یا پیشرفتت سؤال کن.")
        return
    await _BL_LEGACY_WORLD_CALLBACK(update, context)


def blw_generate_npc_offer(data, now=None):
    now=int(now or time.time())
    sellers=[k for k,n in data.get("npcs",{}).items() if any(int(v)>0 for v in n.get("inventory",{}).values())]
    if not sellers:
        return None
    for _ in range(10):
        key=random.choice(sellers); npc=data["npcs"][key]
        items=[i for i,q in npc.get("inventory",{}).items() if int(q)>0 and i in BLW_EXTRA_GOODS]
        if not items: continue
        item=random.choice(items); qty=min(int(npc["inventory"][item]),random.randint(1,3))
        offer={"id":str(max([int(x.get("id",0)) for x in data.get("npc_offers",[]) if str(x.get("id","")).isdigit()]+[1000])+1),
               "npc":key,"item":item,"qty":qty,"unit_price":round(blw_price(data,item)*1.12),"created_at":now,"expires":now+6*3600}
        data.setdefault("npc_offers",[]).append(offer)
        data["npc_offers"]=[o for o in data["npc_offers"] if int(o.get("expires",0))>now][-80:]
        return offer
    return None


def blw_auto_npc_dialogue(data, now=None):
    now=int(now or time.time())
    keys=random.sample(list(data.get("npcs",{}).keys()),2)
    a,b=(data["npcs"][k] for k in keys)
    c=data["living_world"]["country"]
    topic="تورم" if float(c.get("inflation",0))>=7 else "تولید و تجارت"
    text=(f"{a['name']}: درباره {topic} باید با بقیه بخش‌ها هماهنگ بشیم.\n"
          f"{b['name']}: موافقم؛ عرضه {float(c.get('supply_index',1)):.2f} و تقاضا {float(c.get('demand_index',1)):.2f} رو زیر نظر می‌گیریم.\n"
          f"{a['name']}: نتیجه رو در نشست بعدی دولت و بازار بررسی می‌کنیم.")
    data.setdefault("npc_dialogues",[]).append({"at":now,"text":text,"npcs":keys,"automatic":True})
    data["npc_dialogues"]=data["npc_dialogues"][-100:]
    data.setdefault("world_events",[]).append({"id":str(now),"title":"گفت‌وگوی NPCها","description":f"{a['name']} و {b['name']} درباره {topic} گفت‌وگو کردند.","at":now,"kind":"npc_dialogue"})


def blw_auto_npc_game(data, now=None):
    now=int(now or time.time())
    keys=random.sample(list(data.get("npcs",{}).keys()),2)
    a,b=(data["npcs"][k] for k in keys)
    sa,sb=random.randint(0,5),random.randint(0,5)
    if sa==sb: sb=(sb+1)%6
    winner=a if sa>sb else b
    item={"at":now,"players":keys,"score":[sa,sb],"winner":winner["name"]}
    data.setdefault("npc_games",{}).setdefault("history",[]).append(item)
    data["npc_games"]["history"]=data["npc_games"]["history"][-50:]
    data.setdefault("world_events",[]).append({"id":str(now),"title":"مسابقه دوستانه NPCها","description":f"{a['name']} {sa} - {sb} {b['name']}؛ برنده: {winner['name']}","at":now,"kind":"npc_game"})


async def living_world_worker(application):
    """Persistent background economy/event/newspaper worker; no Gemini calls in the loop."""
    while True:
        outgoing=[]
        try:
            data=blw_ensure(blue_life_load())
            now=int(time.time())
            blw_economy_tick(data,now)
            tick=data.setdefault("world_tick",{})
            if now-int(tick.get("npc_trade",0))>=1200:
                blw_npc_npc_trade(data)
                tick["npc_trade"]=now
            if now-int(tick.get("npc_offer",0))>=3*3600:
                blw_generate_npc_offer(data,now)
                tick["npc_offer"]=now
            if now-int(tick.get("npc_talk",0))>=2*3600:
                blw_auto_npc_dialogue(data,now)
                tick["npc_talk"]=now
            if now-int(tick.get("npc_game",0))>=4*3600:
                blw_auto_npc_game(data,now)
                tick["npc_game"]=now
            if now-int(tick.get("event",0))>=6*3600:
                event=blw_create_event(data,now)
                tick["event"]=now
                print(f"[BLUE_LIFE_EVENT] {event['title']}")
            # Publish one automated newspaper per subscribed group each UTC day at/after 09:00.
            date=time.strftime("%Y-%m-%d",time.gmtime(now))
            hour=int(time.strftime("%H",time.gmtime(now)))
            for chat_id, sub in list(data.get("newspaper_subscriptions",{}).items()):
                if sub.get("enabled") and hour>=9 and sub.get("last_date")!=date:
                    paper=blw_news_fallback(data,weekly=False)
                    outgoing.append((int(chat_id),paper[:3900],sub.get("thread_id")))
                    sub["last_date"]=date
                    data.setdefault("newspapers",[]).append({"at":now,"weekly":False,"text":paper,"auto":True})
            data["newspapers"]=data.get("newspapers",[])[-100:]

            # Independently scheduled NPC messages for each opted-in Telegram group.
            # Interval is randomized per group and constrained to 1..40 minutes.
            group_settings=data.setdefault("npc_group_settings",{})
            for chat_key,cfg in list(group_settings.items()):
                if not cfg.get("enabled"):
                    continue
                lo=max(1,min(40,int(cfg.get("min_interval_minutes",1))))
                hi=max(lo,min(40,int(cfg.get("max_interval_minutes",40))))
                next_at=int(cfg.get("next_message_at",0))
                if next_at<=0:
                    cfg["next_message_at"]=now+random.randint(lo,hi)*60
                    continue
                if now<next_at:
                    continue
                # When NPC dialogue is enabled, generate the actual conversation through Gemini.
                # Each Telegram group gets its own recent dialogue context and independent history.
                turns=await blw_group_npc_ai_message(data,cfg,chat_key)
                if turns:
                    # Queue each NPC turn separately; the sender below spaces them out.
                    outgoing.append((int(chat_key),turns,cfg.get("thread_id"),"npc_turns"))
                    cfg["last_message_at"]=now
                    day=time.strftime("%Y-%m-%d",time.gmtime(now))
                    if cfg.get("last_day")!=day:
                        cfg["last_day"]=day
                        cfg["daily_count"]=0
                    cfg["daily_count"]=int(cfg.get("daily_count",0))+len(turns)
                    transcript="\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
                    data.setdefault("npc_group_history",{}).setdefault(str(chat_key),[]).append({"at":now,"text":transcript})
                    data["npc_group_history"][str(chat_key)]=data["npc_group_history"][str(chat_key)][-100:]
                cfg["next_message_at"]=now+random.randint(lo,hi)*60
            blue_life_save(data)
            for item in outgoing:
                if len(item)==4 and item[3]=="npc_turns":
                    chat_id,turns,thread_id,_kind=item
                    for index,turn in enumerate(turns):
                        try:
                            # Separate Telegram message for every NPC speaking turn.
                            await application.bot.send_message(
                                chat_id=chat_id,
                                text=f"🎭 {turn['speaker']}:\n{turn['text']}",
                                message_thread_id=thread_id,
                            )
                        except Exception as send_exc:
                            print(f"[BLUE_LIFE_NPC_SEND] {chat_id}: {send_exc!r}",file=sys.stderr)
                            break
                        if index < len(turns)-1:
                            await asyncio.sleep(random.randint(2,4))
                else:
                    chat_id,paper,thread_id=item
                    try:
                        await application.bot.send_message(chat_id=chat_id,text=paper,message_thread_id=thread_id)
                    except Exception as send_exc:
                        print(f"[BLUE_LIFE_NEWSPAPER_SEND] {chat_id}: {send_exc!r}",file=sys.stderr)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[BLUE_LIFE_WORKER_ERROR] {type(exc).__name__}: {str(exc)[:300]}",file=sys.stderr)
        await asyncio.sleep(60)


# ================= BLUE EGO INFINITE UNIVERSE EXTENSION =================
# Additive layer: keeps legacy BLUE LIFE / BLUE EGO systems and data intact.
# Gameplay decisions are deterministic/rule-based; Gemini is used for analysis only.
import hashlib as _ego_hashlib

_EGO_EXTENSION_VERSION = 1
_EGO_OLD_WORLD_TEXT_HANDLER = world_text_handler
_EGO_OLD_WORLD_CALLBACK = world_callback
_EGO_OLD_WORLD_MENU_MARKUP = world_menu_markup
_EGO_OLD_CMD_HELP = cmd_help
_EGO_OLD_SHOW_OWNER_PANEL = show_owner_panel
_EGO_OLD_OWNER_CALLBACK = owner_panel_callback
_EGO_OLD_OWNER_TEXT_HANDLER = owner_panel_text_handler

EGO_POSITIONS = {
    "ST": "مهاجم نوک", "CF": "مهاجم مرکزی", "LW": "وینگر چپ", "RW": "وینگر راست",
    "CAM": "هافبک هجومی", "CM": "هافبک مرکزی", "CDM": "هافبک دفاعی",
    "CB": "مدافع مرکزی", "LB": "مدافع چپ", "RB": "مدافع راست", "GK": "دروازه‌بان"
}
EGO_FORMATIONS = ("4-3-3", "4-2-3-1", "3-5-2", "4-4-2", "3-4-3")
EGO_TACTICS = {
    "هجومی": "attack", "ضدحمله": "counter", "مالکیت": "possession",
    "پرس": "press", "دفاعی": "defensive", "کناره": "wide"
}
EGO_EVOLUTION_PATHS = {
    "META VISION": {"fa": "دید متا", "focus": "vision"},
    "DIRECT STRIKER": {"fa": "مهاجم مستقیم", "focus": "shooting"},
    "SPATIAL PLAYMAKER": {"fa": "بازی‌ساز فضایی", "focus": "vision"},
    "KAISER IMPACT": {"fa": "کایزر ایمپکت", "focus": "shooting"},
    "PREDATOR DEFENDER": {"fa": "مدافع شکارچی", "focus": "defense"},
    "SPEED DOMINANCE": {"fa": "سلطه سرعت", "focus": "dribbling"},
    "COMPLETE FORWARD": {"fa": "مهاجم کامل", "focus": "balanced"},
}
EGO_POSITION_DEFAULTS = {
    "Yoichi Isagi": "ST", "Isagi - Meta Vision": "CAM", "Michael Kaiser": "ST",
    "Kaiser - Kaiser Impact": "ST", "Shoei Barou": "ST", "Barou - King Awakening": "ST",
    "Rin Itoshi": "CF", "Rin - Destroyer": "CF", "Ryusei Shidou": "ST",
    "Nagi - Awakening": "CF", "Meguru Bachira": "LW", "Bachira - Monster": "LW",
    "Hyoma Chigiri": "LW", "Chigiri - Golden Speed": "LW", "Alexis Ness": "CAM",
    "Hiori Yo": "CM", "Sae Itoshi": "CM", "Sae - World Class": "CM",
    "Oliver Aiku": "CB", "Don Lorenzo": "CB", "Gin Gagamaru": "GK",
    "Ikki Niko": "CDM", "Tabito Karasu": "CDM", "Reo Mikage": "CM",
    "Ranze Kurona": "RW", "Julian Loki": "RW", "Loki - Godspeed": "RW",
    "Rensuke Kunigami": "ST", "Noel Noa": "ST", "Noel Noa - Master": "ST",
    "Marc Snuffy": "CM", "Chris Prince": "ST", "Lavinho": "LW",
}
EGO_PERSONALITY_TRAITS = ("ریسک‌پذیر", "تحلیل‌گر", "تیمی", "مستقل", "تهاجمی", "خونسرد", "رقابتی", "خلاق")


def ego_root(data):
    root = data.setdefault("ego_universe", {})
    root.setdefault("version", _EGO_EXTENSION_VERSION)
    root.setdefault("config", {
        "enabled": True, "ai_enabled": True, "npc_world_enabled": True,
        "match_engine_enabled": True, "match_ai_enabled": True, "learning_enabled": True,
        "global_analytics_enabled": True, "npc_transfers_enabled": True,
        "npc_autonomy_enabled": True, "npc_interval_minutes": 10,
    })
    root["config"].setdefault("npc_transfers_enabled", True)
    root["config"].setdefault("match_ai_enabled", True)
    root["config"].setdefault("npc_autonomy_enabled", True)
    root.setdefault("autonomy_log", [])
    root.setdefault("world_history", [])
    root.setdefault("world_news", [])
    root.setdefault("npc_teams", {})
    root.setdefault("records", {})
    root.setdefault("scouting", {})
    root.setdefault("last_tick", 0)
    return root


def _ego_seed(uid, name, index, field):
    raw = f"{uid}:{name}:{index}:{field}".encode("utf-8")
    return int(_ego_hashlib.sha256(raw).hexdigest()[:12], 16)


def ego_instance_seed(uid, name, index):
    info = world_card_info(name) or (name, "Common", "⚽")
    rarity_bonus = {"Common": 0, "Rare": 3, "Epic": 6, "Legendary": 9,
                    "Mythic": 12, "Master": 15, "Exclusive": 18}.get(info[1], 0)
    stats = {}
    for key in ("shooting", "dribbling", "defense", "vision", "speed", "physical"):
        rng = random.Random(_ego_seed(uid, name, index, key))
        stats[key] = min(99, max(35, rng.randint(48, 82) + rarity_bonus))
    trait = EGO_PERSONALITY_TRAITS[_ego_seed(uid, name, index, "trait") % len(EGO_PERSONALITY_TRAITS)]
    default_pos = EGO_POSITION_DEFAULTS.get(name, "CM")
    iid = "EG" + _ego_hashlib.sha1(f"{uid}:{name}:{index}".encode()).hexdigest()[:10].upper()
    return {
        "id": iid, "name": name, "copy_index": index, "created_at": int(time.time()),
        "dna": stats, "potential": {k: min(100, v + random.Random(_ego_seed(uid, name, index, "pot:"+k)).randint(4, 18)) for k, v in stats.items()},
        "personality": {"main_trait": trait, "aggression": 45 + _ego_seed(uid,name,index,"agg") % 51,
                        "cooperation": 40 + _ego_seed(uid,name,index,"coop") % 56,
                        "risk": 35 + _ego_seed(uid,name,index,"risk") % 61,
                        "confidence": 45 + _ego_seed(uid,name,index,"conf") % 51},
        "position": default_pos, "secondary_positions": [], "evolution_path": "",
        "experience": 0, "evolution_points": 0, "career": {"matches": 0, "goals": 0, "assists": 0,
        "wins": 0, "mvp": 0, "shots": 0, "passes": 0, "tackles": 0, "saves": 0},
        "style_usage": {"shooting": 0, "dribbling": 0, "passing": 0, "defending": 0},
        "memory": [], "fatigue": 0, "fitness": 100, "last_recovery_at": int(time.time()), "owned": True,
    }


def ego_sync_instances(player, uid=None):
    uid = str(uid or "0")
    eu = player.setdefault("ego_universe", {})
    instances = eu.setdefault("card_instances", [])
    by_name = {}
    for inst in instances:
        by_name.setdefault(inst.get("name"), []).append(inst)
    for name, count in player.get("cards", {}).items():
        if not world_card_info(name):
            continue
        owned_count = max(0, int(count))
        current = by_name.get(name, [])
        for index, inst in enumerate(current):
            inst["owned"] = index < owned_count
        for idx in range(len(current), owned_count):
            instances.append(ego_instance_seed(uid, name, idx))
    # Old instances are retained as history if a future trade removes ownership.
    for name, items in by_name.items():
        if name not in player.get("cards", {}):
            for inst in items:
                inst["owned"] = False
    eu.setdefault("lineup", [])
    eu.setdefault("formation", "4-3-3")
    eu.setdefault("tactic", "هجومی")
    eu.setdefault("match_history", [])
    eu.setdefault("rivals", {})
    eu.setdefault("relationships", {})
    eu.setdefault("training_tree", {})
    eu.setdefault("achievements", [])
    eu.setdefault("career", {"matches": 0, "wins": 0, "draws": 0, "losses": 0, "goals": 0, "assists": 0})
    eu.setdefault("last_analysis", "")
    return instances


def ego_get_instance(player, name, uid=None):
    instances = ego_sync_instances(player, uid)
    return next((x for x in instances if x.get("name") == name and x.get("owned", True)), None)


def ego_effective_stats(player, name, uid=None):
    inst = ego_get_instance(player, name, uid)
    if not inst:
        return {}
    training = player.get("card_training", {}).get(name, {}).get("stats", {})
    tree = player.get("ego_universe", {}).get("training_tree", {}).get(name, {}).get("branches", {})
    now = int(time.time())
    last_recovery = int(inst.get("last_recovery_at", now) or now)
    recovered = max(0, (now - last_recovery) // 900)
    if recovered:
        inst["fatigue"] = max(0, int(inst.get("fatigue", 0)) - recovered)
        inst["fitness"] = min(100, int(inst.get("fitness", 100)) + recovered)
        inst["last_recovery_at"] = now
    out = {}
    for key, dna_key in (("shooting", "shooting"), ("dribbling", "dribbling"), ("defense", "defense"), ("vision", "vision")):
        level = int(training.get(key, {}).get("level", 0))
        tree_bonus = min(5, int(tree.get(key, 0)))
        path_bonus = 4 if inst.get("evolution_path") and EGO_EVOLUTION_PATHS.get(inst["evolution_path"], {}).get("focus") in (key, "balanced") else 0
        fatigue_penalty = min(8, int(inst.get("fatigue", 0)) // 12)
        out[key] = max(1, min(99, int(inst.get("dna", {}).get(dna_key, 50)) + level * 2 + tree_bonus + path_bonus - fatigue_penalty))
    out["speed"] = max(1, min(99, int(inst.get("dna", {}).get("speed", 50)) - min(6, int(inst.get("fatigue", 0)) // 15)))
    out["physical"] = int(inst.get("dna", {}).get("physical", 50))
    return out


def ego_card_profile_text(player, name, uid):
    info = world_card_info(name)
    inst = ego_get_instance(player, name, uid)
    if not info or not inst:
        return "❌ این کارت در کلکسیونت نیست."
    stats = ego_effective_stats(player, name, uid)
    dna = inst.get("dna", {})
    pot = inst.get("potential", {})
    career = inst.get("career", {})
    pr = world_card_power_rank(player, name)
    training = player.get("card_training", {}).get(name, {}).get("stats", {})
    return (f"🎴 {name}\n{WORLD_RANK_EMOJI.get(info[1], '⚽')} {info[1]} | Lv.{world_card_level(player,name)} | {WORLD_POWER_RANK_BADGES[pr]}\n"
            f"🆔 Instance: {inst['id']}\n📍 پست: {inst.get('position','CM')} — {EGO_POSITIONS.get(inst.get('position','CM'),'')}\n"
            f"🧬 DNA: شوت {dna.get('shooting')} | دریبل {dna.get('dribbling')} | دفاع {dna.get('defense')} | دید {dna.get('vision')}\n"
            f"⚡ مهارت مؤثر: شوت {stats.get('shooting')} | دریبل {stats.get('dribbling')} | دفاع {stats.get('defense')} | دید {stats.get('vision')} | سرعت {stats.get('speed')}\n"
            f"🌱 Potential: شوت {pot.get('shooting')} | دریبل {pot.get('dribbling')} | دفاع {pot.get('defense')} | دید {pot.get('vision')}\n"
            f"🧠 شخصیت: {inst.get('personality',{}).get('main_trait','متعادل')} | همکاری {inst.get('personality',{}).get('cooperation',50)}/100 | ریسک {inst.get('personality',{}).get('risk',50)}/100\n"
            f"🧭 Evolution: {inst.get('evolution_path') or 'هنوز انتخاب نشده'}\n"
            f"📊 سابقه: {career.get('matches',0)} بازی | {career.get('goals',0)} گل | {career.get('assists',0)} پاس گل | {career.get('wins',0)} برد\n"
            f"🏋️ خستگی: {inst.get('fatigue',0)}/100 | آمادگی: {inst.get('fitness',100)}/100")


def ego_select_lineup(player, names, uid):
    clean = []
    for name in names:
        name = name.strip()
        if name and name not in clean and ego_get_instance(player, name, uid):
            clean.append(name)
    if len(clean) < 3 or len(clean) > 5:
        return False, "برای ترکیب هوشمند باید ۳ تا ۵ کارت معتبر از کلکسیونت انتخاب کنی."
    player["ego_universe"]["lineup"] = clean
    return True, ""


def _ego_position_group(position):
    if position in ("ST", "CF", "LW", "RW"):
        return "ATT"
    if position in ("CAM", "CM", "CDM"):
        return "MID"
    if position in ("CB", "LB", "RB", "GK"):
        return "DEF"
    return "MID"


def ego_team_power(player, names, uid):
    """Position-aware team rating; formation balance now affects match outcomes."""
    eu = player.setdefault("ego_universe", {})
    formation = eu.get("formation", "4-3-3")
    targets = {
        "4-3-3": {"DEF": .40, "MID": .30, "ATT": .30},
        "4-2-3-1": {"DEF": .40, "MID": .50, "ATT": .10},
        "3-5-2": {"DEF": .30, "MID": .50, "ATT": .20},
        "4-4-2": {"DEF": .40, "MID": .40, "ATT": .20},
        "3-4-3": {"DEF": .30, "MID": .40, "ATT": .30},
    }.get(formation, {"DEF": .40, "MID": .30, "ATT": .30})
    total = 0.0
    groups = {"DEF": 0, "MID": 0, "ATT": 0}
    for name in names:
        stats = ego_effective_stats(player, name, uid)
        info = world_card_info(name)
        inst = ego_get_instance(player, name, uid)
        if not info or not stats or not inst:
            continue
        pos = inst.get("position", EGO_POSITION_DEFAULTS.get(name, "CM"))
        group = _ego_position_group(pos)
        groups[group] += 1
        if group == "ATT":
            relevant = stats.get("shooting", 50) * .42 + stats.get("dribbling", 50) * .28 + stats.get("speed", 50) * .20 + stats.get("vision", 50) * .10
        elif group == "MID":
            relevant = stats.get("vision", 50) * .35 + stats.get("dribbling", 50) * .25 + stats.get("defense", 50) * .20 + stats.get("shooting", 50) * .20
        else:
            relevant = stats.get("defense", 50) * .42 + stats.get("physical", 50) * .23 + stats.get("vision", 50) * .20 + stats.get("speed", 50) * .15
        base = WORLD_FIGHT_RARITY_POWER.get(info[1], 100)
        rank_bonus = WORLD_POWER_RANK_BONUS.get(world_card_power_rank(player, name), 0)
        position_bonus = 1.035 if pos in EGO_POSITIONS else 1.0
        fitness = .88 + int(inst.get("fitness", 100)) / 1000
        total += base * (.62 + relevant / 210) * (1 + rank_bonus) * position_bonus * fitness
    count = max(1, sum(groups.values()))
    balance_error = sum(abs(groups[k] / count - targets[k]) for k in targets)
    balance_multiplier = max(.88, min(1.06, 1.06 - balance_error * .22))
    return int(total * balance_multiplier)


def ego_chemistry_names(player, names):
    owned = set(player.get("chemistries", []))
    chosen = set(names)
    active = []
    for a, b, title, cost, chance, bonus in WORLD_CHEMISTRIES:
        if title in owned and a in chosen and b in chosen:
            active.append((title, bonus))
    return active


def ego_add_memory(inst, kind, text):
    mem = inst.setdefault("memory", [])
    mem.append({"at": int(time.time()), "kind": kind, "text": str(text)[:240]})
    inst["memory"] = mem[-30:]


def ego_match_simulate(data, player, user, opponent_names=None, ai_plan=None):
    root = ego_root(data)
    config = root["config"]
    if not config.get("enabled", True) or not config.get("match_engine_enabled", True):
        return "⛔ موتور مسابقه BLUE EGO توسط مالک غیرفعال شده است."
    uid = str(user.id)
    instances = ego_sync_instances(player, uid)
    owned = [x["name"] for x in instances if x.get("owned", True)]
    lineup = list(player.setdefault("ego_universe", {}).get("lineup", []))
    lineup = [n for n in lineup if n in owned]
    if len(lineup) < 3:
        lineup = sorted(set(owned), key=lambda n: world_fight_card_power(player,n), reverse=True)[:5]
        player["ego_universe"]["lineup"] = lineup
    if len(lineup) < 3:
        return "❌ حداقل ۳ کارت لازم داری تا مسابقه هوشمند اجرا بشه."
    if opponent_names is None:
        pool = [c[0] for c in WORLD_CARDS if c[0] not in lineup]
        rng = random.Random(int(time.time()) // 60 + user.id)
        opponent_names = rng.sample(pool, min(5, len(pool)))
    own_power = ego_team_power(player, lineup, uid)
    # Formation/tactic interplay: wide and counter systems reward appropriate roles.
    positions = [ego_get_instance(player, n, uid).get("position", "CM") for n in lineup if ego_get_instance(player, n, uid)]
    tactic = player["ego_universe"].get("tactic", "هجومی")
    if tactic == "کناره" and any(p in ("LW", "RW", "LB", "RB") for p in positions):
        own_power = int(own_power * 1.035)
    elif tactic == "پرس" and any(p in ("CDM", "CM", "CB") for p in positions):
        own_power = int(own_power * 1.025)
    elif tactic == "ضدحمله" and any(p in ("ST", "CF", "LW", "RW") for p in positions):
        own_power = int(own_power * 1.03)
    opp_power = sum(WORLD_FIGHT_RARITY_POWER.get((world_card_info(n) or (None,"Common"))[1],100) * random.Random(_ego_seed("npc",n,0,"power")).uniform(0.78,1.08) for n in opponent_names)
    tactic_factor = {"هجومی":1.035,"ضدحمله":1.025,"مالکیت":1.01,"پرس":1.015,"دفاعی":0.985,"کناره":1.01}.get(tactic,1.0)
    chem = ego_chemistry_names(player, lineup)
    own_power *= tactic_factor * (1 + sum(x[1] for x in chem))
    rng = random.Random(int(time.time()*1000) ^ user.id)
    own_goals = 0; opp_goals = 0; shots = {"own":0,"opp":0}; events = []
    own_possession = max(35, min(65, int(50 + (own_power-opp_power)/max(1,own_power+opp_power)*45 + rng.randint(-5,5))))
    ai_turns = (ai_plan or {}).get("turns", []) if isinstance(ai_plan, dict) else []
    allowed_actions = {"پاس ترکیبی", "دریبل", "حرکت بدون توپ", "شوت", "پاس عمقی", "پرس", "قطع توپ", "ارسال از جناح"}
    for turn_index, minute in enumerate((7, 14, 22, 31, 39, 48, 57, 66, 74, 83)):
        planned = ai_turns[turn_index] if turn_index < len(ai_turns) and isinstance(ai_turns[turn_index], dict) else {}
        side = planned.get("side") if planned.get("side") in ("own", "opponent") else ("own" if rng.random() < own_possession/100 else "opponent")
        if side == "own":
            actor = str(planned.get("actor", ""))
            if actor not in lineup: actor = rng.choice(lineup)
            stats = ego_effective_stats(player, actor, uid)
            inst_actor = ego_get_instance(player, actor, uid)
            personality = inst_actor.get("personality", {}) if inst_actor else {}
            cooperation = int(personality.get("cooperation",50)); risk = int(personality.get("risk",50)); aggression = int(personality.get("aggression",50))
            move = planned.get("action")
            if move not in allowed_actions: move = rng.choices(["پاس ترکیبی", "دریبل", "حرکت بدون توپ", "شوت"], weights=[25+stats.get("vision",50)//5+cooperation//12,15+stats.get("dribbling",50)//5+aggression//12,15+stats.get("vision",50)//6,20+stats.get("shooting",50)//3+risk//10])[0]
            if inst_actor:
                usage_key = "shooting" if move == "شوت" else "dribbling" if move == "دریبل" else "passing"
                usage=inst_actor.setdefault("style_usage",{}); usage[usage_key]=int(usage.get(usage_key,0))+1
            if move == "شوت":
                shots["own"] += 1
                chance = max(0.04, min(0.62, 0.12 + (stats.get("shooting",50)-60)*0.008 + (own_power-opp_power)/max(1,own_power+opp_power)*0.22))
                if rng.random() < chance:
                    own_goals += 1; events.append(f"{minute}' ⚽ {actor} گل زد! (تصمیم تاکتیکی AI؛ نتیجه با مهارت و شانس محاسبه شد)")
                else: events.append(f"{minute}' 🎯 شوت {actor} مهار شد یا از کنار دروازه رفت.")
            elif move in ("پرس", "قطع توپ"):
                events.append(f"{minute}' 🛡 {actor}: {move} و متوقف کردن جریان حمله حریف.")
            else:
                events.append(f"{minute}' 🔵 {actor}: {move} و پیشروی تیم.")
        else:
            actor = str(planned.get("actor", ""))
            if actor not in opponent_names: actor = rng.choice(opponent_names)
            action = planned.get("action") if planned.get("action") in allowed_actions else "شوت"
            if action in ("پرس", "قطع توپ"):
                events.append(f"{minute}' 🔴 {actor}: {action} برای متوقف کردن حمله شما.")
                continue
            shots["opp"] += 1 if action == "شوت" or rng.random() < 0.55 else 0
            rarity = (world_card_info(actor) or (None, "Common"))[1]
            opponent_attack_bonus = WORLD_FIGHT_RARITY_POWER.get(rarity,100) / 1200
            chance = max(0.03, min(0.42, 0.10 + (opp_power-own_power)/max(1,own_power+opp_power)*0.18 + opponent_attack_bonus*0.05))
            if action in ("شوت", "ارسال از جناح") and rng.random() < chance:
                opp_goals += 1; events.append(f"{minute}' 🔴 {actor} برای تیم حریف گل زد.")
            else: events.append(f"{minute}' 🛡 حمله {actor} توسط دفاع شما متوقف شد یا بی‌خطر شد.")
    win = own_goals > opp_goals
    draw = own_goals == opp_goals
    eu = player["ego_universe"]
    career = eu.setdefault("career", {"matches":0,"wins":0,"draws":0,"losses":0,"goals":0,"assists":0})
    career["matches"] = int(career.get("matches",0))+1
    career["wins" if win else "draws" if draw else "losses"] = int(career.get("wins" if win else "draws" if draw else "losses",0))+1
    career["goals"] = int(career.get("goals",0))+own_goals
    for name in lineup:
        inst = ego_get_instance(player,name,uid)
        if not inst: continue
        inst["career"]["matches"] = int(inst["career"].get("matches",0))+1
        inst["career"]["wins"] = int(inst["career"].get("wins",0))+(1 if win else 0)
        inst["experience"] = int(inst.get("experience",0))+12
        inst["evolution_points"] = int(inst.get("evolution_points",0))+2
        inst["fatigue"] = min(100,int(inst.get("fatigue",0))+4)
        inst["fitness"] = max(0,int(inst.get("fitness",100))-2)
        inst["last_recovery_at"] = int(time.time())
        personality=inst.setdefault("personality",{})
        personality["confidence"]=max(0,min(100,int(personality.get("confidence",50))+(1 if win else -1 if not draw else 0)))
        if tactic in ("مالکیت","ضدحمله"):
            personality["cooperation"]=min(100,int(personality.get("cooperation",50))+1)
        elif tactic=="هجومی":
            personality["risk"]=min(100,int(personality.get("risk",50))+1)
        if win:
            inst["career"]["mvp"] = int(inst["career"].get("mvp",0)) + (1 if name == lineup[0] else 0)
        ego_add_memory(inst,"match",f"مسابقه مقابل {', '.join(opponent_names[:2])}: {own_goals}-{opp_goals}")
    if lineup:
        scorer = lineup[0]
        inst = ego_get_instance(player,scorer,uid)
        if inst:
            inst["career"]["goals"] = int(inst["career"].get("goals",0))+own_goals
            inst["career"]["shots"] = int(inst["career"].get("shots",0))+shots["own"]
            inst["style_usage"]["shooting"] = int(inst["style_usage"].get("shooting",0))+shots["own"]
    # Pairwise chemistry memory grows only when cards actually share a lineup.
    rels = eu.setdefault("relationships", {})
    for i, first in enumerate(lineup):
        for second in lineup[i+1:]:
            key = "|".join(sorted((first, second)))
            rel = rels.setdefault(key, {"interactions": 0, "score": 50, "type": "Tactical Partnership"})
            rel["interactions"] = int(rel.get("interactions", 0)) + 1
            if win:
                rel["score"] = min(100, int(rel.get("score", 50)) + 1)
            elif not draw:
                rel["score"] = max(20, int(rel.get("score", 50)) - 1)
            if rel["score"] >= 85:
                rel["type"] = "Perfect Chemistry"
            elif rel["score"] <= 30:
                rel["type"] = "Unstable Partnership"
    # Evolution and achievements are earned from actual simulated matches.
    achievements = eu.setdefault("achievements", [])
    if career.get("matches", 0) >= 1 and "FIRST_MATCH" not in achievements:
        achievements.append("FIRST_MATCH")
    if career.get("wins", 0) >= 10 and "TEN_WINS" not in achievements:
        achievements.append("TEN_WINS")
    if career.get("goals", 0) >= 50 and "FIFTY_GOALS" not in achievements:
        achievements.append("FIFTY_GOALS")
    history_item = {"at":int(time.time()),"lineup":lineup,"opponent":opponent_names,"score":[own_goals,opp_goals],"result":"W" if win else "D" if draw else "L","tactic":tactic,"possession":own_possession,"shots":shots,"events":events}
    eu["match_history"].append(history_item); eu["match_history"] = eu["match_history"][-100:]
    root.setdefault("world_history",[]).append({"at":int(time.time()),"player":uid,"name":user.full_name,"score":[own_goals,opp_goals],"result":history_item["result"]})
    rival_key="NPC SELECT XI"
    rival=eu.setdefault("rivals",{}).setdefault(rival_key,{"matches":0,"wins":0,"losses":0,"draws":0})
    rival["matches"]+=1; rival["wins"]+=1 if win else 0; rival["draws"]+=1 if draw else 0; rival["losses"]+=1 if not win and not draw else 0
    root["world_history"] = root["world_history"][-500:]
    if win:
        for name in lineup:
            inst=ego_get_instance(player,name,uid)
            if inst: inst["evolution_points"] = int(inst.get("evolution_points",0))+1
    world_save(data)
    event_lines="\n".join(events[:10])
    return (f"⚽ EGO MATCH ENGINE\n🟦 {html.escape(user.full_name)} {own_goals} - {opp_goals} NPC 🟥\n"
            f"⏱️ مالکیت توپ: {own_possession}% | قدرت محاسباتی: {int(own_power)} مقابل {int(opp_power)}\n"
            f"♟️ تاکتیک: {tactic} | 🤝 شیمی فعال: {len(chem)}\n\n{event_lines}\n\n"
            f"📊 شوت‌ها: شما {shots['own']} | حریف {shots['opp']}\n"
            f"{'🏆 پیروزی!' if win else '🤝 مساوی!' if draw else '📉 شکست؛ گزارش عملکرد ذخیره شد.'}\n"
            f"🎁 هر کارت ترکیب +۱۲ تجربه و +۲ امتیاز تکامل دریافت کرد.")


def ego_ai_context(data, player, user):
    uid=str(user.id); instances=ego_sync_instances(player,uid); eu=player.get("ego_universe",{})
    lineup=eu.get("lineup",[])
    cards=[]
    for name in lineup[:5]:
        inst=ego_get_instance(player,name,uid)
        if inst:
            cards.append({"name":name,"rarity":(world_card_info(name) or (None,"?"))[1],"level":world_card_level(player,name),
                          "rank":world_card_power_rank(player,name),"stats":ego_effective_stats(player,name,uid),
                          "position":inst.get("position"),"path":inst.get("evolution_path"),"career":inst.get("career",{})})
    return {"player":user.full_name,"coins":player.get("coins",0),"shards":player.get("shards",0),"cards_owned":len([x for x in instances if x.get("owned",True)]),
            "lineup":cards,"formation":eu.get("formation","4-3-3"),"tactic":eu.get("tactic","هجومی"),
            "career":eu.get("career",{}),"recent_matches":eu.get("match_history",[])[-5:],
            "chemistries":player.get("chemistries",[]), "specialist_agents":ego_agent_reports(player,uid)}


async def ego_ai_reply(update, context, prompt):
    msg=update.effective_message; user=update.effective_user
    if not msg or not user: return
    data=world_load(); player=world_player(data,user); root=ego_root(data)
    if not root["config"].get("enabled",True) or not root["config"].get("ai_enabled",True):
        await msg.reply_text("⛔ دستیار هوشمند BLUE EGO توسط مالک غیرفعال شده است."); return
    context_data=ego_ai_context(data,player,user)
    history=player.setdefault("ego_universe",{}).setdefault("ai_history",[])[-8:]
    system=("تو EGO FOOTBALL DIRECTOR در بازی تلگرامی BLUE EGO هستی. فقط بر اساس داده‌های JSON واقعی زیر تحلیل کن. "
            "هیچ کارت، آمار، معامله، نتیجه یا قابلیتی را جعل نکن. اگر داده‌ای وجود ندارد صریح بگو. "
            "پیشنهادها باید منصفانه باشند و هیچ تغییری را بدون دستور کاربر اجرا نکن. پاسخ فارسی و کاربردی بده.\n\n"
            "REAL_GAME_DATA:\n"+json.dumps(context_data,ensure_ascii=False)[:9000]+"\n\nدرخواست کاربر: "+str(prompt)[:1500])
    try:
        answer=await ask_gemini(system,history)
        history.extend([{"role":"user","content":str(prompt)[:1200]},{"role":"assistant","content":answer[:2200]}])
        player["ego_universe"]["ai_history"]=history[-16:]
        player["ego_universe"]["last_analysis"]=answer[:2500]
        world_save(data)
        await msg.reply_text("🤖 EGO FOOTBALL DIRECTOR\n\n"+answer[:3900])
    except Exception as exc:
        err=str(exc)
        if "GEMINI_API_KEY" in err: hint="متغیر GEMINI_API_KEY در Railway تنظیم نشده است."
        elif "timed out" in err.lower(): hint="درخواست Gemini پس از مهلت ۶۰ ثانیه پاسخ نداد؛ دوباره امتحان کن."
        elif "401" in err or "403" in err: hint="کلید Gemini معتبر نیست یا دسترسی API فعال نیست."
        else: hint="اتصال یا تنظیمات مدل Gemini را بررسی کن."
        await msg.reply_text("⚠️ دستیار فعلاً پاسخ نداد. "+hint)


def ego_owner_config_text(data):
    cfg=ego_root(data)["config"]
    def flag(k): return "روشن ✅" if cfg.get(k,True) else "خاموش ⛔"
    return ("👑 BLUE EGO OWNER CONTROL\n\n"
            f"هسته جهان: {flag('enabled')}\nهوش مصنوعی: {flag('ai_enabled')}\nجهان NPC: {flag('npc_world_enabled')}\n"
            f"موتور مسابقه: {flag('match_engine_enabled')}\nتصمیم‌گیری AI مسابقه: {flag('match_ai_enabled')}\nیادگیری کارت: {flag('learning_enabled')}\nتحلیل جهانی: {flag('global_analytics_enabled')}\n"
            f"نقل‌وانتقالات NPC: {flag('npc_transfers_enabled')}\nتصمیم‌گیری مستقل NPC: {flag('npc_autonomy_enabled')}\nفاصله شبیه‌سازی NPC: {int(cfg.get('npc_interval_minutes',10))} دقیقه\n\n"
            "مدیر مستقل با Gemini تصمیم تاکتیکی و نقل‌وانتقال می‌گیرد؛ اعتبارسنجی بودجه و ترکیب داخل کد انجام می‌شود.\nاین تنظیمات فقط BLUE EGO را کنترل می‌کنند و به اقتصاد BLUE LIFE دست نمی‌زنند.")


def ego_owner_keyboard(data):
    cfg=ego_root(data)["config"]
    rows=[]
    for key,label in (("enabled","هسته جهان"),("ai_enabled","هوش مصنوعی"),("npc_world_enabled","جهان NPC"),
                      ("match_engine_enabled","موتور مسابقه"),("match_ai_enabled","تصمیم‌گیری AI مسابقه"),("learning_enabled","یادگیری کارت"),("global_analytics_enabled","تحلیل جهانی"),
                      ("npc_transfers_enabled","نقل‌وانتقالات NPC"),("npc_autonomy_enabled","تصمیم‌گیری مستقل NPC")):
        rows.append([InlineKeyboardButton(("✅ " if cfg.get(key,True) else "⛔ ")+label,callback_data="owner:ego_toggle_"+key)])
    rows.append([InlineKeyboardButton("📊 آمار BLUE EGO",callback_data="owner:ego_status"),InlineKeyboardButton("🌍 اجرای چرخه جهان",callback_data="owner:ego_tick")])
    rows.append([InlineKeyboardButton("⏱ تنظیم فاصله NPC",callback_data="owner:ego_interval")])
    rows.append([InlineKeyboardButton("🔙 راهنمای پنل",callback_data="owner:ego_help")])
    return InlineKeyboardMarkup(rows)


async def show_owner_panel(update, context):
    db=load_db(); uid=update.effective_user.id if update.effective_user else None
    if not uid or not is_owner(uid,db):
        await topic_reply(update.effective_message,"⛔ این پنل فقط برای مالک‌های رباته."); return
    keyboard=[
        [InlineKeyboardButton("👑 مالک کردن",callback_data="owner:make_owner"),InlineKeyboardButton("🛡 ادمین کردن",callback_data="owner:make_admin")],
        [InlineKeyboardButton("🚫 حذف ادمین",callback_data="owner:remove_admin"),InlineKeyboardButton("🔑 تنظیم دسترسی",callback_data="owner:permissions")],
        [InlineKeyboardButton("➖ حذف مالک",callback_data="owner:remove_owner"),InlineKeyboardButton("📋 لیست مدیران",callback_data="owner:list")],
        [InlineKeyboardButton("📊 آمار ربات",callback_data="owner:stats"),InlineKeyboardButton("💾 پشتیبان دیتابیس",callback_data="owner:backup")],
        [InlineKeyboardButton("👥 مدیریت نقش‌های گروه",callback_data="owner:group_roles"),InlineKeyboardButton("💵 آمار BLUE LIFE",callback_data="owner:life_stats")],
        [InlineKeyboardButton("⚖️ مدیریت قضایی",callback_data="owner:legal"),InlineKeyboardButton("👨‍⚖️ مدیریت قضات",callback_data="owner:judges")],
        [InlineKeyboardButton("📂 پرونده‌های دادگاه",callback_data="owner:cases"),InlineKeyboardButton("⚙️ تنظیمات قضایی",callback_data="owner:legal_settings")],
        [InlineKeyboardButton("⚽ مدیریت BLUE EGO",callback_data="owner:ego_status")],
    ]
    await topic_reply(update.effective_message,"👑 پنل مالک ربات\nتمام ابزارهای قبلی حفظ شده‌اند.\n\n⚽ بخش جدید: مدیریت جهان BLUE EGO",reply_markup=InlineKeyboardMarkup(keyboard))
    data=world_load()
    await topic_reply(update.effective_message,ego_owner_config_text(data),reply_markup=ego_owner_keyboard(data))


async def owner_panel_callback(update, context):
    q=update.callback_query
    if q and q.data.startswith("owner:ego_"):
        db=load_db()
        if not is_owner(q.from_user.id,db):
            await q.answer("فقط مالک اجازه استفاده دارد.",show_alert=True); return
        data=world_load(); root=ego_root(data); action=q.data.split(":",1)[1]
        if action.startswith("ego_toggle_"):
            key=action[len("ego_toggle_"):]
            if key not in root["config"]:
                await q.answer("تنظیم نامعتبر است.",show_alert=True); return
            root["config"][key]=not bool(root["config"].get(key,True)); world_save(data)
            await q.answer("تنظیم ذخیره شد.")
            await q.edit_message_text(ego_owner_config_text(data),reply_markup=ego_owner_keyboard(data)); return
        if action=="ego_status":
            await q.answer()
            players=len(data.get("players",{})); cards=sum(sum(max(0,int(v)) for v in p.get("cards",{}).values()) for p in data.get("players",{}).values())
            matches=len(root.get("world_history",[])); news=len(root.get("world_news",[]))
            await q.message.reply_text(f"📊 BLUE EGO STATUS\nبازیکنان ثبت‌شده: {players}\nکارت‌های ثبت‌شده: {cards}\nمسابقات جهان: {matches}\nاخبار جهان: {news}\nنسخه داده: {root.get('version')}",reply_markup=ego_owner_keyboard(data)); return
        if action=="ego_tick":
            await q.answer("چرخه جهان و مدیر مستقل اجرا می‌شوند.")
            result=ego_world_tick(data,force=True)
            if root["config"].get("npc_autonomy_enabled", True):
                try:
                    ai_result=await ego_autonomous_director(data)
                    if ai_result: result += "\n" + ai_result
                except Exception as exc:
                    root["npc_teams"]["last_ai_error"]=str(exc)[:300]
                    result += "\n⚠️ مدیر مستقل در دسترس نبود؛ چرخه مسابقه اجرا شد، اما تصمیم AI ثبت نشد."
            world_save(data)
            await q.message.reply_text("🌍 چرخه جهان اجرا شد.\n"+result,reply_markup=ego_owner_keyboard(data)); return
        if action=="ego_interval":
            await q.answer()
            context.user_data["ego_owner_wait_interval"]=True
            await q.message.reply_text("⏱ فاصله چرخه شبیه‌سازی NPC را به دقیقه بفرست (عدد ۱ تا ۶۰).")
            return
        if action=="ego_help":
            await q.answer(); await q.message.reply_text("مدیریت BLUE EGO فقط برای مالک اصلی/مالک‌های مجاز است. دکمه‌ها وضعیت موتورهای جدید را تغییر می‌دهند؛ سیستم‌های قدیمی حذف نمی‌شوند."); return
    await _EGO_OLD_OWNER_CALLBACK(update,context)


async def owner_panel_text_handler(update, context):
    if context.user_data.get("ego_owner_wait_interval") and update.effective_message and update.effective_user:
        db=load_db()
        if not is_owner(update.effective_user.id,db):
            context.user_data.pop("ego_owner_wait_interval",None)
            await update.effective_message.reply_text("⛔ فقط مالک اجازه تغییر این تنظیم را دارد."); return
        try:
            value=int(update.effective_message.text.strip())
        except (TypeError,ValueError):
            await update.effective_message.reply_text("فقط عدد ۱ تا ۶۰ بفرست."); return
        if not 1<=value<=60:
            await update.effective_message.reply_text("مقدار باید بین ۱ تا ۶۰ دقیقه باشد."); return
        data=world_load(); ego_root(data)["config"]["npc_interval_minutes"]=value; world_save(data)
        context.user_data.pop("ego_owner_wait_interval",None)
        await update.effective_message.reply_text(f"✅ فاصله چرخه NPC روی {value} دقیقه تنظیم شد."); return
    await _EGO_OLD_OWNER_TEXT_HANDLER(update,context)


async def cmd_help(update, context):
    await _EGO_OLD_CMD_HELP(update,context)
    if update.effective_message:
        await topic_reply(update.effective_message,
            "⚽ راهنمای تکمیلی BLUE EGO INFINITE\n"
            "بلو جهان | بلو پروفایل کارت اسم کارت | بلو DNA اسم کارت | بلو شخصیت اسم کارت\n"
            "بلو پست اسم کارت ST | بلو ترکیب اسم کارت | اسم کارت | اسم کارت\n"
            "بلو آرایش 4-3-3 | بلو تاکتیک هجومی/ضدحمله/مالکیت/پرس/دفاعی/کناره\n"
            "بلو مسابقه هوشمند | بلو تحلیل تیم | بلو دستیار متن سؤال\n"
            "بلو تکامل اسم کارت | بلو ارزش کارت اسم کارت | بلو تاریخچه اسم کارت\n"
            "بلو روابط اسم کارت + اسم کارت | بلو رکوردها | بلو گزارش | بلو رتبه جهانی\n"
            "بلو استعدادیابی | بلو تمرین درختی اسم کارت شاخه | بلو گفتگو با کارت اسم کارت متن\n"
            "بلو بازپخش | بلو رقبا | بلو وضعیت جهان | بلو خستگی | بلو بازار جهانی\n"
            "بلو تیم npc نام تیم | بلو گفتگو با کارت اسم کارت متن | بلو گزارشگر\n"
            "بلو تحلیل چندعاملی | بلو اخبار جهان | بلو جدول npc\n"
            "بلو نقل و انتقالات npc | بلو بازار npc\nبلو خرید npc اسم کارت | بلو فروش npc اسم کارت\n"
            "پست‌ها: ST, CF, LW, RW, CAM, CM, CDM, CB, LB, RB, GK")


async def world_menu_markup():
    return _EGO_OLD_WORLD_MENU_MARKUP()

# Replace above with a synchronous wrapper because legacy menu builders are synchronous.
def world_menu_markup():
    old=_EGO_OLD_WORLD_MENU_MARKUP()
    rows=[list(row) for row in old.inline_keyboard]
    rows.extend([
        [InlineKeyboardButton("🧬 پروفایل زنده کارت",callback_data="world:ego_profile"),InlineKeyboardButton("🧠 EGO Director",callback_data="world:ego_ai")],
        [InlineKeyboardButton("♟️ ترکیب و تاکتیک",callback_data="world:ego_team"),InlineKeyboardButton("⚽ مسابقه هوشمند",callback_data="world:ego_match")],
        [InlineKeyboardButton("🌍 جهان خودگردان",callback_data="world:ego_world"),InlineKeyboardButton("📊 تحلیل و رکورد",callback_data="world:ego_stats")],
        [InlineKeyboardButton("🔍 استعدادیابی",callback_data="world:ego_scout"),InlineKeyboardButton("💹 ارزش‌گذاری کارت",callback_data="world:ego_market")],
    ])
    return InlineKeyboardMarkup(rows)


EGO_NPC_TEAM_NAMES = ["Blue Phoenix", "Iron Wolves", "Red Vortex", "Shadow Eleven", "Nova Strikers", "Apex United", "Crimson Kings", "Silver Comets", "Black Orbit", "Storm Rovers", "Golden Axis", "Eclipse FC", "Titan Squad", "Frost United", "Neon Falcons", "Royal Pulse"]


def ego_ensure_npc_teams(root):
    teams=root.setdefault("npc_teams",{})
    if teams.get("clubs"):
        return teams["clubs"]
    pool=[c[0] for c in WORLD_CARDS]
    for index,name in enumerate(EGO_NPC_TEAM_NAMES):
        rng=random.Random(_ego_seed("npc-club",name,index,"roster"))
        roster=rng.sample(pool,min(5,len(pool)))
        power=sum(WORLD_FIGHT_RARITY_POWER.get((world_card_info(n) or (None,"Common"))[1],100) for n in roster)
        teams.setdefault("clubs",{})[name]={"name":name,"roster":roster,"formation":EGO_FORMATIONS[index%len(EGO_FORMATIONS)],
            "tactic":["هجومی","ضدحمله","مالکیت","پرس","دفاعی"][index%5],"power":power,"played":0,"wins":0,"draws":0,"losses":0,"goals_for":0,"goals_against":0}
    return teams["clubs"]


def ego_market_global_report(data):
    demand={}; owners={}; usage={}
    for uid,profile in data.get("players",{}).items():
        for name,count in profile.get("cards",{}).items():
            if int(count)>0:
                owners[name]=owners.get(name,0)+1
        eu=profile.get("ego_universe",{})
        for match in eu.get("match_history",[])[-30:]:
            for name in match.get("lineup",[]): usage[name]=usage.get(name,0)+1
    for name,owner_count in owners.items():
        info=world_card_info(name)
        if not info: continue
        rarity_factor={"Common":1,"Rare":1.2,"Epic":1.5,"Legendary":2,"Mythic":2.7,"Master":3.4,"Exclusive":4}.get(info[1],1)
        demand[name]=round((1+usage.get(name,0)*0.35)/(max(1,owner_count)**0.55)*rarity_factor,2)
    trending=sorted(demand.items(),key=lambda x:x[1],reverse=True)[:8]
    return ("💹 GLOBAL EGO MARKET\n"+
            ("\n".join(f"{i}. {name} | شاخص تقاضا: {score}" for i,(name,score) in enumerate(trending,1)) if trending else "هنوز داده کافی برای تحلیل بازار وجود ندارد.")+
            "\n\nشاخص تقاضا از تعداد مالکان و استفاده واقعی کارت‌ها در ترکیب‌ها تخمین زده می‌شود؛ قیمت معامله تضمین‌شده نیست.")


def ego_agent_reports(player, uid):
    eu=player.get("ego_universe",{}); lineup=eu.get("lineup",[])
    cards=[(n,ego_effective_stats(player,n,uid)) for n in lineup]
    if not cards: return {"tactical":"ترکیب ثبت نشده.","scouting":"کارت‌ها بررسی نشده‌اند.","fitness":"داده آمادگی موجود نیست."}
    avg=lambda k: round(sum(s.get(k,50) for _,s in cards)/len(cards))
    weak=min(cards,key=lambda x:sum(x[1].get(k,50) for k in ("shooting","dribbling","defense","vision")))
    tired=max(cards,key=lambda x:ego_get_instance(player,x[0],uid).get("fatigue",0))
    return {
        "tactical":f"میانگین دفاع {avg('defense')} و دید {avg('vision')} است؛ تاکتیک فعلی {eu.get('tactic','هجومی')}.",
        "scouting":f"کارت نیازمند بررسی بیشتر: {weak[0]}؛ ضعیف‌ترین مجموع مهارت مؤثر در ترکیب.",
        "fitness":f"بیشترین خستگی فعلی مربوط به {tired[0]} است ({ego_get_instance(player,tired[0],uid).get('fatigue',0)}/100)."
    }


def ego_world_tick(data, force=False):
    root=ego_root(data); cfg=root["config"]; now=int(time.time())
    if not cfg.get("enabled",True) or not cfg.get("npc_world_enabled",True):
        return "جهان NPC غیرفعال است."
    interval=max(1,min(60,int(cfg.get("npc_interval_minutes",10))))*60
    if not force and now-int(root.get("last_tick",0))<interval:
        left=interval-(now-int(root.get("last_tick",0)))
        return f"جهان فعال است؛ چرخه بعدی حدود {left//60} دقیقه دیگر اجرا می‌شود."
    root["last_tick"]=now
    clubs=ego_ensure_npc_teams(root)
    names=list(clubs)
    rng=random.Random(now//max(1,interval))
    first_name,second_name=rng.sample(names,2)
    first,second=clubs[first_name],clubs[second_name]
    p1=max(1,int(first.get("power",500))); p2=max(1,int(second.get("power",500)))
    probability=max(0.18,min(0.82,0.5+(p1-p2)/max(1,p1+p2)*0.7))
    goals1=rng.choices([0,1,2,3,4],[0.20,0.38,0.25,0.13,0.04])[0]
    goals2=rng.choices([0,1,2,3,4],[0.20,0.38,0.25,0.13,0.04])[0]
    if rng.random()<probability and goals1<=goals2: goals1+=1
    elif rng.random()>probability and goals2<=goals1: goals2+=1
    first["played"]+=1; second["played"]+=1
    first["goals_for"]+=goals1; first["goals_against"]+=goals2
    second["goals_for"]+=goals2; second["goals_against"]+=goals1
    if goals1>goals2: first["wins"]+=1; second["losses"]+=1
    elif goals2>goals1: second["wins"]+=1; first["losses"]+=1
    else: first["draws"]+=1; second["draws"]+=1
    # NPC coaches adapt one tactical choice after repeated losses; changes are bounded.
    for club in (first,second):
        if club["losses"]>=3 and club.get("tactic")!="دفاعی":
            club["tactic"]="دفاعی"
        elif club["wins"]>=3 and club.get("tactic")=="دفاعی":
            club["tactic"]="ضدحمله"
    item={"at":now,"teams":[first_name,second_name],"score":[goals1,goals2],"tactics":[first.get("tactic"),second.get("tactic")]}
    root.setdefault("npc_teams",{}).setdefault("recent_matches",[]).append(item)
    root["npc_teams"]["recent_matches"]=root["npc_teams"]["recent_matches"][-150:]
    news=f"⚽ {first_name} {goals1}-{goals2} {second_name} | تاکتیک‌ها: {first.get('tactic')} / {second.get('tactic')}"
    root.setdefault("world_news",[]).append({"at":now,"text":news})
    root["world_news"]=root["world_news"][-100:]
    return news


# NPC transfer market: clubs maintain budgets, negotiate simulated transfers, and update squad strength.
_EGO_BASE_WORLD_TICK = ego_world_tick

def ego_world_tick(data, force=False):
    before = int(ego_root(data).get("last_tick", 0))
    result = _EGO_BASE_WORLD_TICK(data, force=force)
    root = ego_root(data)
    after = int(root.get("last_tick", 0))
    did_tick = (after != before) or (force and result != "جهان NPC غیرفعال است.")
    if not did_tick or not root["config"].get("npc_transfers_enabled", True):
        return result
    # Autonomous mode delegates transfer/tactical choices to the Gemini director below.
    if root["config"].get("npc_autonomy_enabled", True):
        return result
    clubs = ego_ensure_npc_teams(root)
    transfer_state = root.setdefault("npc_teams", {})
    transfer_state["transfer_cycles"] = int(transfer_state.get("transfer_cycles", 0)) + 1
    for club in clubs.values():
        club.setdefault("budget", 45000 + int(club.get("power", 500)) * 18)
    if transfer_state["transfer_cycles"] % 3 != 0:
        return result
    buyers = [c for c in clubs.values() if len(c.get("roster", [])) < 8 and int(c.get("budget", 0)) >= 12000]
    sellers = [c for c in clubs.values() if len(c.get("roster", [])) > 3]
    if not buyers or not sellers:
        return result
    rng = random.Random(after // 60 + transfer_state["transfer_cycles"] * 97)
    buyer = rng.choice(buyers)
    possible = [c for c in sellers if c["name"] != buyer["name"] and any(n not in buyer["roster"] for n in c["roster"])]
    if not possible:
        return result
    seller = rng.choice(possible)
    candidates = [n for n in seller["roster"] if n not in buyer["roster"]]
    if not candidates:
        return result
    # Buyers prioritize a player who improves the weakest role in their current squad.
    group_counts = {"ATT": 0, "MID": 0, "DEF": 0}
    for n in buyer["roster"]:
        group_counts[_ego_position_group(EGO_POSITION_DEFAULTS.get(n, "CM"))] += 1
    weakest_group = min(group_counts, key=group_counts.get)
    candidates.sort(key=lambda n: (0 if _ego_position_group(EGO_POSITION_DEFAULTS.get(n, "CM")) == weakest_group else 1,
                                   -WORLD_FIGHT_RARITY_POWER.get((world_card_info(n) or (None, "Common"))[1], 100)))
    card_name = candidates[0]
    rarity = (world_card_info(card_name) or (None, "Common"))[1]
    base_price = WORLD_FIGHT_RARITY_POWER.get(rarity, 100) * 125
    price = int(base_price * rng.uniform(.88, 1.16))
    if int(buyer.get("budget", 0)) < price:
        price = int(buyer.get("budget", 0))
    if price < 8000:
        return result
    seller["roster"].remove(card_name)
    buyer["roster"].append(card_name)
    buyer["budget"] = int(buyer.get("budget", 0)) - price
    seller["budget"] = int(seller.get("budget", 0)) + price
    for club in (buyer, seller):
        club["power"] = sum(WORLD_FIGHT_RARITY_POWER.get((world_card_info(n) or (None, "Common"))[1], 100) for n in club["roster"])
    transfer = {"at": after, "card": card_name, "from": seller["name"], "to": buyer["name"], "price": price}
    history = transfer_state.setdefault("transfers", [])
    history.append(transfer)
    transfer_state["transfers"] = history[-100:]
    news = f"🔁 نقل‌وانتقال: {card_name} از {seller['name']} به {buyer['name']} پیوست؛ مبلغ {price:,} EGO"
    root.setdefault("world_news", []).append({"at": after, "text": news})
    root["world_news"] = root["world_news"][-100:]
    return (result + "\n" + news) if result else news


def _ego_extract_json(text_value):
    raw = str(text_value or "").strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("پاسخ مدیر مستقل JSON معتبر نداشت")
    return json.loads(raw[start:end + 1])


async def ego_autonomous_director(data):
    """Gemini independently manages NPC tactics and transfers; all actions are validated locally."""
    root = ego_root(data)
    cfg = root["config"]
    if not (cfg.get("enabled", True) and cfg.get("npc_world_enabled", True)
            and cfg.get("ai_enabled", True) and cfg.get("npc_autonomy_enabled", True)):
        return ""
    clubs = ego_ensure_npc_teams(root)
    for club in clubs.values():
        club.setdefault("budget", 45000 + int(club.get("power", 500)) * 18)
    recent = root.get("npc_teams", {}).get("recent_matches", [])[-12:]
    prior_decisions = root.get("autonomy_log", [])[-6:]
    compact = [{"name": c["name"], "roster": c.get("roster", []),
                "budget": int(c.get("budget", 0)), "power": int(c.get("power", 0)),
                "formation": c.get("formation", "4-3-3"), "tactic": c.get("tactic", "هجومی"),
                "record": {k: int(c.get(k, 0)) for k in ("played", "wins", "draws", "losses", "goals_for", "goals_against")}}
               for c in clubs.values()]
    available_tactics = ["هجومی", "ضدحمله", "مالکیت", "پرس", "دفاعی", "کناره"]
    prompt = (
        "تو مدیر فنی خودمختار لیگ BLUE EGO هستی. بدون دخالت بازیکن برای باشگاه‌های NPC تصمیم بگیر. "
        "فرم و نتایج اخیر را تحلیل کن؛ تاکتیک و آرایش هر تیم را متناسب با نقاط ضعفش تغییر بده. "
        "اگر یک باشگاه کمبود پست دارد، حداکثر یک نقل‌وانتقال منصفانه پیشنهاد کن. "
        "فقط از نام تیم‌ها و کارت‌های موجود در داده استفاده کن. بودجه منفی نساز. "
        "خروجی فقط JSON باشد و دقیقاً این ساختار را داشته باشد: "
        '{"teams":[{"name":"نام دقیق تیم","tactic":"یکی از هجومی،ضدحمله،مالکیت،پرس،دفاعی،کناره","formation":"یکی از 4-3-3,4-2-3-1,3-5-2,4-4-2,3-4-3"}],'
        '"transfer":{"buyer":"نام تیم خریدار","seller":"نام تیم فروشنده","card":"نام دقیق کارت","price":عدد},'
        '"reason":"دلیل کوتاه تصمیم‌ها"}. اگر معامله لازم نیست transfer را null بگذار. '
        "حداکثر ۴ تغییر تاکتیکی بده. تصمیم‌ها باید با آمار و بودجه سازگار باشند.\nDATA="
        + json.dumps({"clubs": compact, "recent_matches": recent, "previous_ai_decisions": prior_decisions}, ensure_ascii=False)[:14500]
    )
    answer = await ask_gemini(prompt, [])
    plan = _ego_extract_json(answer)
    changed = []
    allowed_tactics = set(available_tactics)
    allowed_formations = set(EGO_FORMATIONS)
    for item in (plan.get("teams") or [])[:4]:
        if not isinstance(item, dict):
            continue
        club = clubs.get(str(item.get("name", "")))
        if not club:
            continue
        tactic = item.get("tactic")
        formation = item.get("formation")
        updates = []
        if tactic in allowed_tactics and tactic != club.get("tactic"):
            club["tactic"] = tactic; updates.append("تاکتیک " + tactic)
        if formation in allowed_formations and formation != club.get("formation"):
            club["formation"] = formation; updates.append("آرایش " + formation)
        if updates:
            changed.append(club["name"] + ": " + "، ".join(updates))
    transfer_note = ""
    transfer = plan.get("transfer")
    if isinstance(transfer, dict):
        buyer = clubs.get(str(transfer.get("buyer", "")))
        seller = clubs.get(str(transfer.get("seller", "")))
        card = str(transfer.get("card", ""))
        if buyer and seller and buyer is not seller and card in seller.get("roster", []) and card not in buyer.get("roster", []):
            try:
                proposed = int(transfer.get("price", 0))
            except (TypeError, ValueError):
                proposed = 0
            rarity = (world_card_info(card) or (None, "Common"))[1]
            base = WORLD_FIGHT_RARITY_POWER.get(rarity, 100) * 125
            price = max(int(base * 0.65), min(int(base * 1.45), proposed))
            buyer_budget = int(buyer.get("budget", 0))
            if 3 < len(seller.get("roster", [])) <= 8 and len(buyer.get("roster", [])) < 8 and price >= 1000 and buyer_budget >= price:
                seller["roster"].remove(card); buyer["roster"].append(card)
                buyer["budget"] = buyer_budget - price
                seller["budget"] = int(seller.get("budget", 0)) + price
                for club in (buyer, seller):
                    club["power"] = sum(WORLD_FIGHT_RARITY_POWER.get((world_card_info(n) or (None, "Common"))[1], 100) for n in club["roster"])
                transfer_note = f"انتقال {card}: {seller['name']} ← {buyer['name']} با {price:,} EGO"
                state = root.setdefault("npc_teams", {})
                logs = state.setdefault("transfers", [])
                logs.append({"at": int(time.time()), "card": card, "from": seller["name"], "to": buyer["name"], "price": price, "decision_by": "AI_DIRECTOR"})
                state["transfers"] = logs[-150:]
    reason = str(plan.get("reason", "تصمیم‌گیری مستقل بر اساس عملکرد و منابع باشگاه‌ها."))[:350]
    summary_parts = changed[:]
    if transfer_note:
        summary_parts.append(transfer_note)
    if not summary_parts:
        summary_parts.append("پس از بررسی داده‌ها، تغییر فوری لازم تشخیص داده نشد.")
    summary = "🧠 مدیر مستقل NPC: " + " | ".join(summary_parts) + " | " + reason
    root.setdefault("world_news", []).append({"at": int(time.time()), "text": summary})
    root["world_news"] = root["world_news"][-120:]
    log = root.setdefault("autonomy_log", [])
    log.append({"at": int(time.time()), "summary": summary, "changes": changed, "transfer": transfer_note})
    root["autonomy_log"] = log[-100:]
    root["npc_teams"]["last_ai_director_at"] = int(time.time())
    root["npc_teams"]["last_ai_director_reason"] = reason
    return summary


async def ego_ai_resolve_latest_npc_match(data):
    """Gemini selects NPC match actions; Python resolves goals and updates the league table."""
    root = ego_root(data)
    state = root.setdefault("npc_teams", {})
    recent = state.setdefault("recent_matches", [])
    if not recent:
        return ""
    match = recent[-1]
    if match.get("ai_resolved"):
        return ""
    clubs = ego_ensure_npc_teams(root)
    names = match.get("teams", [])
    if len(names) != 2 or names[0] not in clubs or names[1] not in clubs:
        return ""
    first, second = clubs[names[0]], clubs[names[1]]
    first_roster, second_roster = first.get("roster", []), second.get("roster", [])
    prompt = ("تو مربی مسابقه لیگ BLUE EGO هستی. برای دو تیم NPC ده تصمیم مهم داخل زمین طراحی کن. "
        "فقط تصمیم و انتخاب بازیکن را تعیین کن؛ هرگز نتیجه یا تعداد گل را تعیین نکن. "
        "side باید team1 یا team2 باشد؛ actor باید دقیقاً از فهرست همان تیم باشد؛ action یکی از پاس، دریبل، شوت، پرس، قطع توپ، ارسال باشد. "
        "خروجی فقط JSON باشد: {\"turns\":[{\"side\":\"team1\",\"actor\":\"...\",\"action\":\"شوت\"}],\"commentary\":\"...\"} با دقیقاً ۱۰ turn.\nDATA="
        + json.dumps({"team1":{"name":names[0],"roster":first_roster,"power":first.get("power",500),"formation":first.get("formation"),"tactic":first.get("tactic")},
                      "team2":{"name":names[1],"roster":second_roster,"power":second.get("power",500),"formation":second.get("formation"),"tactic":second.get("tactic")},
                      "recent":recent[-6:]},ensure_ascii=False)[:8500])
    answer = await ask_gemini(prompt, [])
    plan = _ego_extract_json(answer)
    turns = plan.get("turns")
    if not isinstance(turns, list) or len(turns) < 5:
        raise ValueError("AI match plan incomplete")
    # Undo the provisional rule-based score recorded by ego_world_tick.
    old_a, old_b = match.get("score", [0, 0])
    first["played"] = max(0, int(first.get("played",0))-1)
    second["played"] = max(0, int(second.get("played",0))-1)
    first["goals_for"] = max(0, int(first.get("goals_for",0))-int(old_a)); first["goals_against"] = max(0,int(first.get("goals_against",0))-int(old_b))
    second["goals_for"] = max(0, int(second.get("goals_for",0))-int(old_b)); second["goals_against"] = max(0,int(second.get("goals_against",0))-int(old_a))
    if old_a > old_b:
        first["wins"] = max(0,int(first.get("wins",0))-1); second["losses"] = max(0,int(second.get("losses",0))-1)
    elif old_b > old_a:
        second["wins"] = max(0,int(second.get("wins",0))-1); first["losses"] = max(0,int(first.get("losses",0))-1)
    else:
        first["draws"] = max(0,int(first.get("draws",0))-1); second["draws"] = max(0,int(second.get("draws",0))-1)
    rng = random.Random(_ego_seed("npc-ai", str(match.get("at")), 0, "|".join(names)))
    score = {"team1":0,"team2":0}; events=[]; shots={"team1":0,"team2":0}
    powers={"team1":max(1,int(first.get("power",500))),"team2":max(1,int(second.get("power",500)))}
    rosters={"team1":first_roster,"team2":second_roster}
    for i, minute in enumerate((7,14,22,31,39,48,57,66,74,83)):
        turn = turns[i] if i < len(turns) and isinstance(turns[i],dict) else {}
        side = turn.get("side") if turn.get("side") in rosters else ("team1" if i%2==0 else "team2")
        actor = str(turn.get("actor",""))
        if actor not in rosters[side]: actor = (rosters[side] or ["بازیکن ناشناس"])[i % max(1,len(rosters[side]))]
        action = turn.get("action") if turn.get("action") in ("پاس","دریبل","شوت","پرس","قطع توپ","ارسال") else "پاس"
        if action in ("شوت","ارسال"):
            shots[side]+=1
            other="team2" if side=="team1" else "team1"
            rarity=(world_card_info(actor) or (None,"Common"))[1]
            skill_bonus=WORLD_FIGHT_RARITY_POWER.get(rarity,100)/1600
            chance=max(.035,min(.48,.12+(powers[side]-powers[other])/max(1,powers[side]+powers[other])*.22+skill_bonus*.06))
            if rng.random()<chance:
                score[side]+=1; events.append(f"{minute}' ⚽ {actor} گل زد.")
            else: events.append(f"{minute}' 🎯 {actor} موقعیت را از دست داد.")
        elif action in ("پرس","قطع توپ"):
            events.append(f"{minute}' 🛡 {actor} با {action} حمله حریف را متوقف کرد.")
        else:
            events.append(f"{minute}' ⚽ {actor} با {action} جریان بازی را پیش برد.")
    a,b=score["team1"],score["team2"]
    first["played"]+=1; second["played"]+=1
    first["goals_for"]+=a; first["goals_against"]+=b; second["goals_for"]+=b; second["goals_against"]+=a
    if a>b: first["wins"]+=1; second["losses"]+=1
    elif b>a: second["wins"]+=1; first["losses"]+=1
    else: first["draws"]+=1; second["draws"]+=1
    match.update({"score":[a,b],"events":events,"shots":shots,"ai_resolved":True,"engine":"Gemini decisions + Python resolution","commentary":str(plan.get("commentary",""))[:350]})
    root.setdefault("world_news",[]).append({"at":int(time.time()),"text":f"🧠 AI MATCH: {names[0]} {a}-{b} {names[1]} | {str(plan.get('commentary',''))[:180]}"})
    root["world_news"]=root["world_news"][-120:]
    return f"🧠 مسابقه NPC با تصمیم‌های Gemini اجرا شد: {names[0]} {a}-{b} {names[1]}"


async def ego_universe_worker(application):
    while True:
        try:
            data = world_load()
            result = ego_world_tick(data)
            if result and result.startswith("⚽"):
                cfg = ego_root(data)["config"]
                if cfg.get("npc_autonomy_enabled", True) and cfg.get("ai_enabled", True):
                    try:
                        match_result = await ego_ai_resolve_latest_npc_match(data)
                        if match_result:
                            result += "\n" + match_result
                    except Exception as match_ai_exc:
                        ego_root(data)["npc_teams"]["last_match_ai_error"] = str(match_ai_exc)[:300]
                        print(f"[EGO_MATCH_AI_NPC] {type(match_ai_exc).__name__}: {str(match_ai_exc)[:250]}", file=sys.stderr)
                    try:
                        director_result = await ego_autonomous_director(data)
                        if director_result:
                            result += "\n" + director_result
                    except Exception as ai_exc:
                        # Keep the world running, but do not fabricate an AI decision.
                        root = ego_root(data)
                        root["npc_teams"]["last_ai_error"] = str(ai_exc)[:300]
                        print(f"[EGO_AUTONOMY] {type(ai_exc).__name__}: {str(ai_exc)[:250]}", file=sys.stderr)
                world_save(data)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[EGO_UNIVERSE_WORKER] {type(exc).__name__}: {str(exc)[:250]}", file=sys.stderr)
        await asyncio.sleep(60)


async def ego_match_simulate_ai(data, player, user, opponent_names=None):
    """Gemini chooses key match actions; Python validates actions and resolves football outcomes."""
    root = ego_root(data)
    cfg = root["config"]
    if not cfg.get("ai_enabled", True) or not cfg.get("match_ai_enabled", True):
        return ego_match_simulate(data, player, user, opponent_names)
    uid = str(user.id)
    instances = ego_sync_instances(player, uid)
    owned = [x["name"] for x in instances if x.get("owned", True)]
    lineup = [n for n in player.setdefault("ego_universe", {}).get("lineup", []) if n in owned]
    if len(lineup) < 3:
        lineup = sorted(set(owned), key=lambda n: world_fight_card_power(player,n), reverse=True)[:5]
    if len(lineup) < 3:
        return "❌ حداقل ۳ کارت لازم داری تا مسابقه هوشمند اجرا بشه."
    if opponent_names is None:
        pool = [c[0] for c in WORLD_CARDS if c[0] not in lineup]
        opponent_names = random.Random(int(time.time()) // 60 + user.id).sample(pool, min(5, len(pool)))
    own_summary = [{"name": n, "stats": ego_effective_stats(player,n,uid), "position": (ego_get_instance(player,n,uid) or {}).get("position","CM"), "fatigue": (ego_get_instance(player,n,uid) or {}).get("fatigue",0)} for n in lineup]
    opp_summary = [{"name": n, "rarity": (world_card_info(n) or (None,"Common"))[1]} for n in opponent_names]
    eu = player.get("ego_universe", {})
    prompt = ("تو مربی و تحلیلگر مسابقه فوتبال BLUE EGO هستی. برای یک مسابقه ۱۰ لحظه مهم تاکتیکی طراحی کن. "
        "فقط تصمیم‌ها را انتخاب کن؛ نتیجه گل، برد و باخت را تعیین نکن. از بازیکنان واقعی فهرست استفاده کن. "
        "برای هر لحظه side یکی از own یا opponent، actor نام دقیق کارت همان تیم، action یکی از پاس ترکیبی، دریبل، حرکت بدون توپ، شوت، پاس عمقی، پرس، قطع توپ، ارسال از جناح باشد. "
        "برای تیم خودی به خستگی و مهارت‌ها و تاکتیک توجه کن. خروجی فقط JSON با ساختار {\"turns\":[{\"side\":\"own\",\"actor\":\"...\",\"action\":\"...\"}],\"commentary\":\"خلاصه کوتاه فارسی\"} باشد؛ دقیقاً ۱۰ turn.\nDATA="
        + json.dumps({"own_team":own_summary,"opponent":opp_summary,"formation":eu.get("formation","4-3-3"),"tactic":eu.get("tactic","هجومی"),"recent_matches":eu.get("match_history",[])[-3:]},ensure_ascii=False)[:10000])
    try:
        answer = await ask_gemini(prompt, [])
        plan = _ego_extract_json(answer)
        turns = plan.get("turns")
        if not isinstance(turns, list) or len(turns) < 5:
            raise ValueError("برنامه مسابقه AI ناقص بود")
        plan["turns"] = turns[:10]
        result = ego_match_simulate(data, player, user, opponent_names, ai_plan=plan)
        player.setdefault("ego_universe", {}).setdefault("match_history", [])[-1]["ai_commentary"] = str(plan.get("commentary", ""))[:500]
        world_save(data)
        return result + ("\n\n🧠 تحلیل مربی AI: " + str(plan.get("commentary", "تصمیم‌های مسابقه توسط Gemini انتخاب شدند."))[:500])
    except Exception as exc:
        print(f"[EGO_MATCH_AI] {type(exc).__name__}: {str(exc)[:250]}", file=sys.stderr)
        return "⚠️ مسابقه هوشمند با تصمیم‌گیری Gemini اجرا نشد؛ برای جلوگیری از نمایش نتیجه جعلی، مسابقه متوقف شد.\nکلید و مدل Gemini را بررسی کن و دوباره تلاش کن.\nجزئیات: " + str(exc)[:180]


async def world_callback(update, context):
    q=update.callback_query
    if not q: return
    if not q.data.startswith("world:ego_"):
        await _EGO_OLD_WORLD_CALLBACK(update,context); return
    await q.answer()
    data=world_load(); player=world_player(data,q.from_user); ego_sync_instances(player,q.from_user.id)
    action=q.data.split(":",1)[1]
    names=[x["name"] for x in player.get("ego_universe",{}).get("card_instances",[]) if x.get("owned",True)]
    if action=="ego_ai":
        context.user_data["ego_waiting_ai"]=True
        await q.message.reply_text("🤖 EGO FOOTBALL DIRECTOR آماده است. سؤال تحلیلی‌ات رو بفرست؛ اطلاعات واقعی کارت‌ها، ترکیب و مسابقاتت بررسی می‌شه.")
    elif action=="ego_profile":
        if not names: text="هنوز کارتی نداری. اول از بخش جذب شخصیت کارت بگیر."
        else:
            text="🧬 کارت موردنظر رو با دستور زیر بررسی کن:\nبلو پروفایل کارت اسم دقیق کارت\n\n"+"\n".join(f"• {n}" for n in list(dict.fromkeys(names))[:20])
        await q.message.reply_text(text)
    elif action=="ego_team":
        eu=player["ego_universe"]
        await q.message.reply_text(f"♟️ EGO TACTICAL CENTER\nترکیب فعلی: {', '.join(eu.get('lineup',[])) or 'تنظیم نشده'}\nآرایش: {eu.get('formation','4-3-3')}\nتاکتیک: {eu.get('tactic','هجومی')}\n\nترکیب: بلو ترکیب اسم کارت | اسم کارت | اسم کارت\nآرایش: بلو آرایش 4-3-3\nتاکتیک: بلو تاکتیک ضدحمله")
    elif action=="ego_match":
        text=await ego_match_simulate_ai(data,player,q.from_user)
        await q.message.reply_text(text)
    elif action=="ego_world":
        result=ego_world_tick(data); world_save(data); root=ego_root(data)
        latest=root.get("world_news",[])[-5:]
        await q.message.reply_text("🌍 BLUE EGO AUTONOMOUS WORLD\n"+result+"\n\n"+"\n".join(x["text"] for x in reversed(latest)))
    elif action=="ego_stats":
        eu=player.get("ego_universe",{}); c=eu.get("career",{})
        await q.message.reply_text(f"📊 EGO PERFORMANCE\nمسابقات: {c.get('matches',0)}\nبرد: {c.get('wins',0)}\nمساوی: {c.get('draws',0)}\nباخت: {c.get('losses',0)}\nگل: {c.get('goals',0)}\n\nتاریخچه: بلو تاریخچه\nرکوردها: بلو رکوردها")
    elif action=="ego_scout":
        await q.message.reply_text("🔍 EGO SCOUTING\nبرای بررسی استعداد کارت بنویس:\nبلو DNA اسم کارت\n\nبرای گزارش پتانسیل و نقاط قوت کارت از داده‌های واقعی DNA استفاده می‌شه.")
    elif action=="ego_market":
        await q.message.reply_text("💹 ارزش‌گذاری کارت\nبلو ارزش کارت اسم دقیق کارت\nقیمت پیشنهادی بر اساس کمیابی، Level، Power Rank، DNA، تکامل و سابقه محاسبه می‌شه؛ این قیمت تضمین معامله نیست.")
    world_save(data)


async def world_text_handler(update, context):
    msg=update.effective_message; user=update.effective_user
    if not msg or not msg.text or not user:
        return await _EGO_OLD_WORLD_TEXT_HANDLER(update,context)
    raw=unicodedata.normalize("NFKC",msg.text).strip(); cmd=re.sub(r"\s+"," ",raw); low=cmd.casefold()
    if context.user_data.pop("ego_waiting_ai",False):
        await ego_ai_reply(update,context,cmd); return
    if not low.startswith("بلو"):
        return await _EGO_OLD_WORLD_TEXT_HANDLER(update,context)
    data=world_load(); player=world_player(data,user); root=ego_root(data); uid=user.id
    ego_sync_instances(player,uid)
    if low in ("بلو جهان", "بلو جهان فوتبال", "بلو جهان خودگردان"):
        result=ego_world_tick(data); world_save(data)
        latest=root.get("world_news",[])[-8:]
        await msg.reply_text("🌍 BLUE EGO AUTONOMOUS UNIVERSE\n"+result+"\n\n"+"\n".join(x["text"] for x in reversed(latest)))
        return
    if low.startswith("بلو دستیار") or low.startswith("بلو هوش"):
        prompt=cmd.split(" ",2)[2].strip() if len(cmd.split(" ",2))>2 else "ترکیب و وضعیت فعلی من رو تحلیل کن."
        await ego_ai_reply(update,context,prompt); return
    if low.startswith("بلو پروفایل کارت ") or low.startswith("بلو کارت زنده "):
        name=cmd.split(" ",3)[3].strip() if len(cmd.split(" ",3))>3 else ""
        await msg.reply_text(ego_card_profile_text(player,name,uid)); return
    if low.startswith("بلو dna ") or low.startswith("بلو دی ان ای "):
        name=cmd.split(" ",2)[2].strip() if len(cmd.split(" ",2))>2 else ""
        inst=ego_get_instance(player,name,uid)
        if not inst: await msg.reply_text("❌ کارت در کلکسیونت نیست."); return
        await msg.reply_text(f"🧬 EGO DNA — {name}\nشناسه نسخه: {inst['id']}\nDNA: {json.dumps(inst['dna'],ensure_ascii=False)}\nPotential: {json.dumps(inst['potential'],ensure_ascii=False)}\nویژگی شخصیتی: {inst['personality']['main_trait']}\nاین DNA برای هر نسخه کارت مستقل و پایدار است.")
        return
    if low.startswith("بلو شخصیت "):
        name=cmd.split(" ",2)[2].strip(); inst=ego_get_instance(player,name,uid)
        if not inst: await msg.reply_text("❌ کارت در کلکسیونت نیست."); return
        p=inst["personality"]
        await msg.reply_text(f"🧠 EGO PERSONALITY — {name}\nویژگی اصلی: {p['main_trait']}\nتهاجم: {p['aggression']}/100\nهمکاری: {p['cooperation']}/100\nریسک‌پذیری: {p['risk']}/100\nاعتمادبه‌نفس: {p['confidence']}/100\nاین ویژگی‌ها در انتخاب‌های شبیه‌سازی‌شده اثر محدود دارن.")
        return
    if low.startswith("بلو پست "):
        parts=cmd.split()
        if len(parts)<4: await msg.reply_text("فرمت: بلو پست اسم کارت ST\nپست‌ها: "+", ".join(EGO_POSITIONS)); return
        pos=parts[-1].upper(); name=" ".join(parts[2:-1]); inst=ego_get_instance(player,name,uid)
        if pos not in EGO_POSITIONS: await msg.reply_text("پست نامعتبره: "+", ".join(EGO_POSITIONS)); return
        if not inst: await msg.reply_text("❌ کارت در کلکسیونت نیست."); return
        inst["position"]=pos; ego_add_memory(inst,"position",f"پست به {pos} تغییر کرد")
        world_save(data); await msg.reply_text(f"📍 پست {name} به {pos} ({EGO_POSITIONS[pos]}) تغییر کرد."); return
    if low.startswith("بلو ترکیب "):
        payload=cmd[len("بلو ترکیب "):].strip(); names=[x.strip() for x in payload.split("|")]
        ok,err=ego_select_lineup(player,names,uid)
        if not ok: await msg.reply_text("❌ "+err); return
        world_save(data); await msg.reply_text("✅ ترکیب ذخیره شد:\n"+"\n".join(f"{i+1}. {n}" for i,n in enumerate(names))+"\nحالا می‌تونی «بلو مسابقه هوشمند» رو اجرا کنی."); return
    if low.startswith("بلو آرایش "):
        formation=cmd.split(" ",2)[2].strip()
        if formation not in EGO_FORMATIONS: await msg.reply_text("آرایش معتبر: "+", ".join(EGO_FORMATIONS)); return
        player["ego_universe"]["formation"]=formation; world_save(data); await msg.reply_text("♟️ آرایش ذخیره شد: "+formation); return
    if low.startswith("بلو تاکتیک "):
        tactic=cmd.split(" ",2)[2].strip()
        if tactic not in EGO_TACTICS: await msg.reply_text("تاکتیک معتبر: "+"، ".join(EGO_TACTICS)); return
        player["ego_universe"]["tactic"]=tactic; world_save(data); await msg.reply_text("♟️ تاکتیک تیم ذخیره شد: "+tactic); return
    if low in ("بلو مسابقه هوشمند", "بلو شبیه سازی مسابقه", "بلو شبیه‌سازی مسابقه"):
        await msg.reply_text(await ego_match_simulate_ai(data,player,user)); return
    if low in ("بلو تحلیل تیم", "بلو گزارش تیم"):
        eu=player["ego_universe"]; lineup=eu.get("lineup",[])
        if not lineup: await msg.reply_text("ترکیب مشخص نشده؛ با «بلو ترکیب ...» انتخابش کن."); return
        rows=[]
        for n in lineup:
            inst=ego_get_instance(player,n,uid); st=ego_effective_stats(player,n,uid)
            rows.append(f"• {n} | {inst.get('position')} | شوت {st.get('shooting')} / دریبل {st.get('dribbling')} / دفاع {st.get('defense')} / دید {st.get('vision')}")
        chem=ego_chemistry_names(player,lineup)
        await msg.reply_text("📊 EGO TEAM ANALYSIS\nقدرت محاسباتی: "+str(ego_team_power(player,lineup,uid))+"\nآرایش: "+eu.get("formation","4-3-3")+"\nتاکتیک: "+eu.get("tactic","هجومی")+"\nشیمی فعال: "+str(len(chem))+"\n\n"+"\n".join(rows)); return
    if low.startswith("بلو تکامل "):
        payload=cmd[len("بلو تکامل "):].strip(); name=""; path=""
        for candidate in sorted(EGO_EVOLUTION_PATHS, key=len, reverse=True):
            suffix=" "+candidate
            if payload.upper().endswith(suffix):
                name=payload[:-len(suffix)].strip(); path=candidate; break
        if not name or not path:
            await msg.reply_text("فرمت: بلو تکامل اسم کارت META VISION\nمسیرها: "+", ".join(EGO_EVOLUTION_PATHS)); return
        inst=ego_get_instance(player,name,uid)
        if not inst: await msg.reply_text("❌ کارت در کلکسیونت نیست."); return
        if inst.get("evolution_path"): await msg.reply_text("این نسخه قبلاً مسیر تکامل انتخاب کرده: "+inst["evolution_path"]); return
        if int(inst.get("evolution_points",0))<30: await msg.reply_text(f"برای تکامل ۳۰ امتیاز لازم داری؛ فعلاً {inst.get('evolution_points',0)} داری. با مسابقه هوشمند امتیاز جمع کن."); return
        inst["evolution_points"]-=30; inst["evolution_path"]=path; ego_add_memory(inst,"evolution",path); world_save(data)
        await msg.reply_text(f"🧬 تکامل انجام شد!\n{name}\nمسیر: {path}\nتمرکز: {EGO_EVOLUTION_PATHS[path]['fa']}\nاین انتخاب روی مهارت مؤثر کارت اثر می‌ذاره."); return
    if low.startswith("بلو ارزش کارت "):
        name=cmd[len("بلو ارزش کارت "):].strip(); inst=ego_get_instance(player,name,uid); info=world_card_info(name)
        if not inst or not info: await msg.reply_text("❌ کارت در کلکسیونت نیست."); return
        stats=ego_effective_stats(player,name,uid); dna=sum(inst["dna"].values())/len(inst["dna"]); career=inst["career"]
        estimate=int(WORLD_FIGHT_RARITY_POWER.get(info[1],100)*10 + world_card_level(player,name)*180 + world_card_power_rank(player,name)*220 + dna*35 + career.get("goals",0)*8 + career.get("matches",0)*3)
        await msg.reply_text(f"💹 EGO MARKET APPRAISAL\n{name}\nکمیابی: {info[1]}\nLevel: {world_card_level(player,name)}\nPower Rank: {world_card_power_rank(player,name)}\nمیانگین DNA: {dna:.1f}\nسابقه: {career.get('matches',0)} بازی / {career.get('goals',0)} گل\nارزش محاسباتی پیشنهادی: {estimate:,} EGO\nاین فقط برآورد داخلی است، قیمت قطعی معامله نیست."); return
    if low.startswith("بلو روابط "):
        payload=cmd[len("بلو روابط "):].strip(); pair=[x.strip() for x in payload.split("+")]
        if len(pair)!=2 or not all(ego_get_instance(player,n,uid) for n in pair): await msg.reply_text("فرمت: بلو روابط Isagi + Hiori\nهر دو کارت باید در کلکسیونت باشن."); return
        a,b=pair; relation_key="|".join(sorted(pair)); rel=player["ego_universe"].setdefault("relationships",{}).setdefault(relation_key,{"interactions":0,"score":50,"type":"Tactical Partnership"})
        chem=next((x for x in WORLD_CHEMISTRIES if {x[0],x[1]}=={a,b} and x[2] in player.get("chemistries",[])),None)
        if chem: rel["score"]=min(100,int(rel.get("score",50))+10); rel["type"]="Perfect Chemistry"
        world_save(data)
        await msg.reply_text(f"🤝 EGO RELATIONSHIP\n{a} + {b}\nنوع رابطه: {rel['type']}\nهماهنگی: {rel['score']}/100\nشیمی شناخته‌شده: {'فعال' if chem else 'ندارد'}\nاین شاخص با حضور هم‌زمان در ترکیب و همکاری مسابقه‌ای توسعه پیدا می‌کنه."); return
    if low.startswith("بلو تاریخچه"):
        name=cmd[len("بلو تاریخچه"):].strip()
        eu=player["ego_universe"]
        if name:
            inst=ego_get_instance(player,name,uid)
            if not inst: await msg.reply_text("❌ کارت در کلکسیونت نیست."); return
            mem=inst.get("memory",[])[-10:]
            await msg.reply_text(f"📜 تاریخچه {name}\n"+("\n".join(f"• {x['kind']}: {x['text']}" for x in reversed(mem)) if mem else "هنوز رویداد مهمی ثبت نشده.")); return
        matches=eu.get("match_history",[])[-10:]
        await msg.reply_text("📜 آخرین مسابقات\n"+("\n".join(f"• {time.strftime('%m-%d %H:%M',time.localtime(x['at']))}: {x['score'][0]}-{x['score'][1]} | {x['result']}" for x in reversed(matches)) if matches else "هنوز مسابقه‌ای ثبت نشده.")); return
    if low in ("بلو رکوردها", "بلو تالار افتخارات", "بلو گزارش"):
        eu=player["ego_universe"]; career=eu.get("career",{}); root=ego_root(data)
        latest=root.get("world_history",[])[-10:]
        await msg.reply_text(f"🏆 EGO HALL OF FAME\nبازی‌ها: {career.get('matches',0)} | برد: {career.get('wins',0)} | مساوی: {career.get('draws',0)} | باخت: {career.get('losses',0)} | گل: {career.get('goals',0)}\n\n🌍 آخرین رکوردهای جهان:\n"+ ("\n".join(f"• {x.get('name','Player')}: {x['score'][0]}-{x['score'][1]} ({x['result']})" for x in reversed(latest)) if latest else "هنوز داده جهانی ثبت نشده.")); return
    if low.startswith("بلو استعدادیابی"):
        owned=[x for x in player["ego_universe"]["card_instances"] if x.get("owned",True)]
        if not owned: await msg.reply_text("اول کارت جذب کن."); return
        target=max(owned,key=lambda x:sum(x.get("potential",{}).values())/6)
        pot=target["potential"]
        await msg.reply_text(f"🔍 SCOUT REPORT\nکارت: {target['name']}\nاستعداد شوت: {pot['shooting']}\nدریبل: {pot['dribbling']}\nدفاع: {pot['defense']}\nدید: {pot['vision']}\nسرعت: {pot['speed']}\nقدرت بدنی: {pot['physical']}\nپیشنهاد استعدادیاب: مسیر تکامل را با توجه به پتانسیل اصلی انتخاب کن."); return
    if low.startswith("بلو تمرین درختی "):
        payload=cmd[len("بلو تمرین درختی "):].strip(); parts=payload.rsplit(" ",1)
        if len(parts)<2: await msg.reply_text("فرمت: بلو تمرین درختی اسم کارت shooting\nشاخه‌ها: shooting, dribbling, defense, vision"); return
        name,branch=parts[0],parts[1].lower(); inst=ego_get_instance(player,name,uid)
        if not inst or branch not in ("shooting","dribbling","defense","vision"): await msg.reply_text("کارت یا شاخه تمرین معتبر نیست."); return
        tree=player["ego_universe"].setdefault("training_tree",{}).setdefault(name,{"branches":{},"points":0})
        tree["branches"][branch]=min(5,int(tree["branches"].get(branch,0))+1); tree["points"]=int(tree.get("points",0))+1
        inst["experience"]+=5; world_save(data)
        await msg.reply_text(f"🧪 شاخه {branch} برای {name} ثبت شد. سطح شاخه: {tree['branches'][branch]}/5\nاین شاخه در کنار سیستم تمرین قدیمی کار می‌کنه و جایگزینش نمی‌شه."); return
    if low.startswith("بلو گفتگو با کارت "):
        if not root["config"].get("ai_enabled",True):
            await msg.reply_text("⛔ هوش مصنوعی BLUE EGO توسط مالک غیرفعال شده است."); return
        payload=cmd[len("بلو گفتگو با کارت "):].strip()
        owned_names=sorted(set(x["name"] for x in player["ego_universe"]["card_instances"] if x.get("owned",True)),key=len,reverse=True)
        chosen=next((n for n in owned_names if payload.startswith(n+" ")),None)
        if not chosen:
            await msg.reply_text("اسم کارت در کلکسیونت پیدا نشد. فرمت: بلو گفتگو با کارت اسم کارت متن پیام"); return
        user_prompt=payload[len(chosen):].strip(); inst=ego_get_instance(player,chosen,uid)
        if not user_prompt: await msg.reply_text("متن پیام رو هم بنویس."); return
        persona=(f"در یک نقش‌آفرینی داستانی و غیرواقعی، شخصیت {chosen} از Blue Lock را شبیه‌سازی کن. "
                 f"اطلاعات نسخه کارت: {json.dumps({'personality':inst['personality'],'evolution':inst.get('evolution_path'),'career':inst.get('career',{})},ensure_ascii=False)}. "
                 "ادعا نکن واقعاً آگاه هستی یا رویداد ثبت‌نشده‌ای رخ داده. کوتاه و فارسی جواب بده. پیام کاربر: "+user_prompt[:900])
        try:
            answer=await ask_gemini(persona,[])
            await msg.reply_text("🎭 "+chosen+"\n\n"+answer[:3000])
        except Exception:
            await msg.reply_text("⚠️ گفت‌وگوی کاراکتر فعلاً در دسترس نیست؛ تنظیمات Gemini رو بررسی کن.")
        return
    if low in ("بلو بازپخش", "بلو ریپلی", "بلو replay"):
        history=player["ego_universe"].get("match_history",[])
        if not history: await msg.reply_text("هنوز مسابقه هوشمندی ثبت نشده."); return
        item=history[-1]
        await msg.reply_text("🎥 EGO MATCH REPLAY\n"+f"نتیجه: {item['score'][0]}-{item['score'][1]} | تاکتیک: {item['tactic']} | مالکیت: {item['possession']}%\n\n"+"\n".join(item.get("events",[])))
        return
    if low in ("بلو رتبه جهانی", "بلو جدول جهانی"):
        scores=[]
        for pid, prof in data.get("players",{}).items():
            eu=prof.get("ego_universe",{}); c=eu.get("career",{})
            scores.append((int(c.get("wins",0))*3+int(c.get("draws",0)),prof.get("name","Player"),c))
        scores.sort(reverse=True)
        await msg.reply_text("🌐 EGO GLOBAL RANKING\n"+("\n".join(f"{i}. {html.escape(n)} — امتیاز {score} | برد {c.get('wins',0)}" for i,(score,n,c) in enumerate(scores[:10],1)) if scores else "هنوز رتبه‌ای ثبت نشده.")); return
    if low in ("بلو رقبا", "بلو رقابت‌ها"):
        rivals=player["ego_universe"].get("rivals",{})
        await msg.reply_text("⚔️ EGO RIVALS\n"+("\n".join(f"• {k}: {v.get('matches',0)} تقابل | برد {v.get('wins',0)}" for k,v in rivals.items()) if rivals else "هنوز رقیب ثبت‌شده‌ای نداری. مسابقه هوشمند انجام بده تا سابقه رقابت ساخته بشه.")); return
    if low in ("بلو تحلیل چندعاملی", "بلو تحلیل تخصصی"):
        reports=ego_agent_reports(player,uid)
        if root["config"].get("ai_enabled", True):
            context_json=json.dumps(ego_ai_context(data,player,user),ensure_ascii=False)[:9000]
            prompts=[
                "تو مربی تاکتیکی فوتبال هستی. فقط بر اساس داده زیر، ترکیب و آرایش و تاکتیک را ارزیابی کن و ۳ پیشنهاد عملی بده. اطلاعات نساز. فارسی و کوتاه.\n"+context_json,
                "تو استعدادیاب حرفه‌ای هستی. نقاط قوت/ضعف DNA و پتانسیل کارت‌های ترکیب را از داده زیر بررسی کن و ۳ پیشنهاد رشد بده. اطلاعات نساز. فارسی و کوتاه.\n"+context_json,
                "تو مربی آمادگی و مدیریت خستگی هستی. وضعیت آمادگی، خستگی و توزیع بازی کارت‌ها را از داده زیر تحلیل کن و ۳ پیشنهاد بده. اطلاعات نساز. فارسی و کوتاه.\n"+context_json,
            ]
            results=await asyncio.gather(*(ask_gemini(prompt,[]) for prompt in prompts),return_exceptions=True)
            labels=("♟️ مربی تاکتیک","🔍 استعدادیاب","🏥 مربی آمادگی")
            blocks=[]
            for label,result,fallback in zip(labels,results,(reports["tactical"],reports["scouting"],reports["fitness"])):
                value=str(result) if not isinstance(result,Exception) else fallback+"\n(تحلیل محلی؛ اتصال هوش مصنوعی در دسترس نبود.)"
                blocks.append(label+"\n"+value[:1300])
            await msg.reply_text("🧠 EGO SPECIALIST ANALYSIS\n\n"+"\n\n".join(blocks))
        else:
            await msg.reply_text("🧠 EGO SPECIALIST ANALYSIS\n\n♟️ مربی تاکتیک: "+reports["tactical"]+"\n\n🔍 استعدادیاب: "+reports["scouting"]+"\n\n🏥 مربی آمادگی: "+reports["fitness"])
        return
    if low in ("بلو گزارشگر", "بلو گزارشگر مسابقه"):
        history=player["ego_universe"].get("match_history",[])
        if not history: await msg.reply_text("هنوز مسابقه‌ای برای گزارش وجود نداره."); return
        item=history[-1]
        if not root["config"].get("ai_enabled",True): await msg.reply_text("⛔ هوش مصنوعی توسط مالک غیرفعال شده."); return
        prompt=("گزارشگر فارسی فوتبال باش. فقط همین رویدادهای واقعی را روایت کن و هیچ گل یا اتفاق تازه‌ای اضافه نکن.\n"+
                json.dumps({"score":item["score"],"events":item["events"],"tactic":item["tactic"],"possession":item["possession"]},ensure_ascii=False))
        try:
            answer=await ask_gemini(prompt,[])
            await msg.reply_text("🎙️ EGO LIVE COMMENTATOR\n\n"+answer[:3500])
        except Exception:
            await msg.reply_text("گزارشگر هوشمند فعلاً در دسترس نیست؛ بازپخش متنی: بلو بازپخش")
        return
    if low in ("بلو اخبار جهان", "بلو روزنامه اگو"):
        latest=ego_root(data).get("world_news",[])[-10:]
        await msg.reply_text("📰 BLUE EGO WORLD NEWS\n"+("\n".join("• "+x["text"] for x in reversed(latest)) if latest else "هنوز خبری ثبت نشده.")); return
    if low in ("بلو بازار جهانی", "بلو تحلیل بازار جهانی"):
        await msg.reply_text(ego_market_global_report(data)); return
    if low.startswith("بلو خرید npc "):
        name=cmd[len("بلو خرید npc "):].strip(); info=world_card_info(name)
        if not info: await msg.reply_text("اسم کارت معتبر نیست؛ اسم دقیق کارت را بنویس."); return
        clubs=ego_ensure_npc_teams(root)
        sellers=[c for c in clubs.values() if name in c.get("roster",[])]
        if not sellers: await msg.reply_text("این کارت فعلاً در بازار تیم‌های NPC موجود نیست."); return
        rarity_prices={"Common":300,"Rare":600,"Epic":1000,"Legendary":1600,"Mythic":2500,"Master":3500,"Exclusive":5000}
        price=rarity_prices.get(info[1],500)
        seller=min(sellers,key=lambda c:int(c.get("budget",0)))
        if int(player.get("coins",0))<price:
            await msg.reply_text(f"💸 قیمت {name}: {price:,} EGO\nموجودی تو: {int(player.get('coins',0)):,} EGO"); return
        if int(player.get("cards",{}).get(name,0))>=5:
            await msg.reply_text("حداکثر ۵ نسخه از هر کارت می‌تونی نگه داری."); return
        player["coins"]=int(player.get("coins",0))-price
        player.setdefault("cards",{})[name]=int(player["cards"].get(name,0))+1
        seller["roster"].remove(name); seller["budget"]=int(seller.get("budget",45000))+price
        seller["power"]=sum(WORLD_FIGHT_RARITY_POWER.get((world_card_info(n) or (None,"Common"))[1],100) for n in seller["roster"])
        root.setdefault("world_news",[]).append({"at":int(time.time()),"text":f"🛒 {name} از {seller['name']} به کلکسیون یک بازیکن منتقل شد."})
        world_save(data)
        await msg.reply_text(f"✅ خرید انجام شد!\nکارت: {name}\nتیم فروشنده: {seller['name']}\nپرداخت: {price:,} EGO\nموجودی جدید: {int(player['coins']):,} EGO"); return
    if low.startswith("بلو فروش npc "):
        name=cmd[len("بلو فروش npc "):].strip(); info=world_card_info(name)
        if not info or int(player.get("cards",{}).get(name,0))<1:
            await msg.reply_text("این کارت را نداری یا اسمش معتبر نیست."); return
        eu=player.get("ego_universe",{}); lineup=eu.get("lineup",[])
        if int(player["cards"].get(name,0))==1 and (player.get("active_card")==name or name in lineup):
            await msg.reply_text("اول این کارت را از ترکیب و کارت فعال خارج کن؛ آخرین نسخه کارت فعال فروخته نمی‌شود."); return
        rarity_prices={"Common":300,"Rare":600,"Epic":1000,"Legendary":1600,"Mythic":2500,"Master":3500,"Exclusive":5000}
        price=max(100,int(rarity_prices.get(info[1],500)*0.55))
        clubs=ego_ensure_npc_teams(root)
        buyers=[c for c in clubs.values() if len(c.get("roster",[]))<8 and int(c.get("budget",45000))>=price and name not in c.get("roster",[])]
        if not buyers: await msg.reply_text("فعلاً هیچ تیم NPC ظرفیت یا بودجه خرید این کارت را ندارد."); return
        buyer=max(buyers,key=lambda c:int(c.get("budget",0)))
        player["cards"][name]=int(player["cards"].get(name,0))-1
        player["coins"]=int(player.get("coins",0))+price
        buyer["roster"].append(name); buyer["budget"]=int(buyer.get("budget",45000))-price
        buyer["power"]=sum(WORLD_FIGHT_RARITY_POWER.get((world_card_info(n) or (None,"Common"))[1],100) for n in buyer["roster"])
        if player["cards"][name]<=0: player["cards"].pop(name,None)
        world_save(data)
        await msg.reply_text(f"✅ فروش به NPC انجام شد!\nکارت: {name}\nتیم خریدار: {buyer['name']}\nدریافتی: {price:,} EGO\nموجودی جدید: {int(player['coins']):,} EGO"); return
    if low in ("بلو نقل و انتقالات npc", "بلو نقل‌وانتقالات npc", "بلو بازار npc"):
        state=ego_root(data).setdefault("npc_teams",{}); transfers=state.get("transfers",[])[-12:]
        await msg.reply_text("🔁 NPC TRANSFER MARKET\n"+("\n".join(f"• {x['card']}: {x['from']} ← {x['to']} | {int(x['price']):,} EGO" for x in reversed(transfers)) if transfers else "هنوز نقل‌وانتقالی انجام نشده. چرخه‌های جهان NPC را فعال نگه دار.") ); return
    if low in ("بلو جدول npc", "بلو لیگ npc"):
        clubs=ego_ensure_npc_teams(root)
        ranked=sorted(clubs.values(),key=lambda c:(int(c.get("wins",0))*3+int(c.get("draws",0)),int(c.get("goals_for",0))-int(c.get("goals_against",0))),reverse=True)
        lines=[f"{i}. {c['name']} | امتیاز {int(c.get('wins',0))*3+int(c.get('draws',0))} | {c.get('wins',0)} برد | تفاضل {int(c.get('goals_for',0))-int(c.get('goals_against',0)):+d}" for i,c in enumerate(ranked,1)]
        await msg.reply_text("🏆 BLUE EGO NPC LEAGUE\n"+"\n".join(lines)); return
    if low.startswith("بلو تیم npc "):
        team_name=cmd[len("بلو تیم npc "):].strip(); clubs=ego_ensure_npc_teams(root); club=clubs.get(team_name)
        if not club:
            await msg.reply_text("تیم پیدا نشد. برای دیدن تیم‌ها بنویس: بلو جهان"); return
        await msg.reply_text(f"🏟️ {team_name}\nقدرت: {club['power']}\nآرایش: {club['formation']}\nتاکتیک: {club['tactic']}\nبازی: {club['played']} | برد: {club['wins']} | مساوی: {club['draws']} | باخت: {club['losses']}\n\nترکیب:\n"+"\n".join("• "+n for n in club['roster'])); return
    if low in ("بلو خستگی", "بلو وضعیت جهان"):
        instances=[x for x in player["ego_universe"]["card_instances"] if x.get("owned",True)]
        await msg.reply_text("🏥 وضعیت کارت‌ها\n"+("\n".join(f"• {x['name']}: خستگی {x.get('fatigue',0)} | آمادگی {x.get('fitness',100)}" for x in instances[:25]) if instances else "کارت نداری.")); return
    # Keep every legacy command and handler available.
    return await _EGO_OLD_WORLD_TEXT_HANDLER(update,context)

# ================= END BLUE EGO INFINITE UNIVERSE EXTENSION =================

def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "متغیر TELEGRAM_TOKEN تنظیم نشده است."
        )

    async def _world_post_init(application):
        application.create_task(world_training_worker(application))
        application.create_task(living_world_worker(application))
        application.create_task(ego_universe_worker(application))

    app = ApplicationBuilder().token(BOT_TOKEN).post_init(_world_post_init).build()

    app.add_handler(MessageHandler(filters.ALL, bot_access_guard), group=-3)
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CallbackQueryHandler(menu_callback, pattern=r"^blue:"))
    app.add_handler(CallbackQueryHandler(owner_panel_callback, pattern=r"^owner:"))
    app.add_handler(CallbackQueryHandler(social_callback, pattern=r"^social:"))
    app.add_handler(CallbackQueryHandler(ttt_callback, pattern=r"^ttt:"))
    app.add_handler(CallbackQueryHandler(group_role_callback, pattern=r"^grole:"))
    app.add_handler(CallbackQueryHandler(world_callback, pattern=r"^world:"))
    app.add_handler(CallbackQueryHandler(blue_life_callback, pattern=r"^life:"))
    app.add_handler(CallbackQueryHandler(world_fight_callback, pattern=r"^wf:"))
    app.add_handler(CallbackQueryHandler(world_training_callback, pattern=r"^wtrain:"))
    app.add_handler(CallbackQueryHandler(world_mini_game_callback, pattern=r"^wgame:"))
    app.add_handler(CallbackQueryHandler(world_extra_callback, pattern=r"^wextra:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, owner_panel_text_handler), group=-2)
    app.add_handler(CommandHandler("addadmin", cmd_addadmin))
    app.add_handler(CommandHandler("sethelp", cmd_sethelp))
    app.add_handler(CommandHandler("setroster", cmd_setroster))
    app.add_handler(CommandHandler("delplayer", cmd_delplayer))
    app.add_handler(CommandHandler("hcalc", cmd_hcalc))
    app.add_handler(CommandHandler("stats", cmd_stats))

    # دستورات قدیمی ساخت تورنمنت هم برای سازگاری حفظ شده‌اند.
    app.add_handler(CommandHandler("newtournament", t_new))
    app.add_handler(CommandHandler("done", t_done))
    app.add_handler(CommandHandler("result", t_result))
    app.add_handler(CommandHandler("table", t_table))
    app.add_handler(CommandHandler("status", t_status))
    app.add_handler(CommandHandler("delete", t_delete))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, group_management_handler), group=-1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, blue_life_text_handler), group=5)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, living_world_text_handler), group=6)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, world_text_handler), group=1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, world_mini_game_text_handler), group=4)
    app.add_handler(MessageHandler(filters.Dice.ALL, world_penalty_dice_handler), group=4)
    app.add_handler(MessageHandler(filters.PHOTO, world_photo_handler), group=1)

    # دستورات فارسی تورنمنت
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            tournament_text_handler
        ),
        group=0
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            process_full_banner
        ),
        group=2
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        ),
        group=3
    )

    # Restore timers after process restart; each timer remains scoped to its own group and user.
    try:
        for key, item in load_db().get("group_timers", {}).items():
            chat_id = int(key.split(":", 1)[0])
            app.create_task(_group_timer_worker(
                app, chat_id, key, float(item.get("deadline", 0)), item.get("thread_id")
            ))
    except Exception as exc:
        print(f"[TIMER_RESTORE_ERROR] {exc!r}", file=sys.stderr)


    print("Bot is running...")

    app.run_polling()


if __name__ == "__main__":
    main()