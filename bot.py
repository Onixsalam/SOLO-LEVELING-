import os
import json
import random
import re
import unicodedata
import time
import html
from functools import wraps

from telegram import Update
from telegram.ext import (
    ApplicationBuilder, MessageHandler, CommandHandler,
    filters, ContextTypes, ApplicationHandlerStop
)

BOT_TOKEN = os.environ.get("TELEGRAM_TOKEN")
MAIN_OWNER_ID = 8462425432

DB_FILE = "/app/data/tournaments.json"

DICE_WORDS = [
    "کنترل", "شوت", "پاس", "درگ", "مچ", "دریبل", "دفاع",
    "سیو", "پانچ", "قطع", "فیک", "پرس", "بلاک"
]

DART_WORD = "تکل"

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
                db = json.load(f)
                if not isinstance(db, dict):
                    raise ValueError("Invalid database format")
                db.setdefault("tournaments", {})
                db.setdefault("admins", [MAIN_OWNER_ID])
                db.setdefault("help_msg", None)
                db.setdefault("players", {})
                return db
        except Exception:
            pass

    return {
        "tournaments": {},
        "admins": [MAIN_OWNER_ID],
        "help_msg": None,
        "players": {}
    }


def save_db(db):
    os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)

    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)


def is_admin(user_id, db):
    return user_id in db.get("admins", [MAIN_OWNER_ID])


def admin_only(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        db = load_db()

        if not update.effective_user or not is_admin(
            update.effective_user.id, db
        ):
            if update.message:
                await update.message.reply_text(
                    "⛔ فقط مالک یا ادمین دسترسی دارد."
                )
            return

        return await func(update, context)

    return wrapper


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



# =========================
# قابلیت‌های اجتماعی گروه
# =========================

TITLES = [
    ("⚽ گلزن قهار", "⚽"), ("👑 پادشاه زمین", "👑"),
    ("🧤 دیوار دفاعی", "🧤"), ("⚡ برق‌آسا", "⚡"),
    ("🎯 تک‌تیرانداز", "🎯"), ("🦅 عقاب زمین", "🦅"),
    ("🔥 آتش‌فشان", "🔥"), ("🧠 نابغه فوتبال", "🧠"),
    ("🐺 گرگ تنها", "🐺"), ("🦈 شکارچی", "🦈"),
    ("💎 الماس آبی", "💎"), ("🌪 طوفان", "🌪"),
    ("🥶 یخ‌بندان", "🥶"), ("🦁 شیر میدان", "🦁"),
    ("🕶 استاد خونسردی", "🕶"), ("🚀 موشک", "🚀"),
    ("🎩 جادوگر", "🎩"), ("🛡 سپر آهنین", "🛡"),
    ("🦊 روباه مکار", "🦊"), ("🐉 اژدها", "🐉"),
    ("🌟 ستاره گروه", "🌟"), ("🏹 کماندار", "🏹"),
    ("🌀 گردباد", "🌀"), ("🐐 اسطوره", "🐐"),
    ("🎮 گیمر حرفه‌ای", "🎮"), ("🧨 انفجاری", "🧨"),
    ("🌑 سایه مرموز", "🌑"), ("☄️ شهاب‌سنگ", "☄️"),
    ("🦾 ماشین جنگی", "🦾"), ("🪽 بال پرواز", "🪽"),
    ("🎭 استاد فریب", "🎭"), ("🔱 فرمانروا", "🔱"),
    ("🧊 کول‌من", "🧊"), ("🐆 یوز سریع", "🐆"),
    ("💥 بمب متحرک", "💥"), ("🪄 شعبده‌باز", "🪄"),
    ("🦉 جغد دانا", "🦉"), ("🏆 قهرمان", "🏆"),
    ("🧿 چشم عقاب", "🧿"), ("🌊 موج‌سوار", "🌊"),
    ("🪨 صخره", "🪨"), ("🦇 شب‌گرد", "🦇"),
    ("🌋 آتشفشان خاموش", "🌋"), ("🪐 فرازمینی", "🪐"),
    ("🧬 نابغه تاکتیک", "🧬"), ("🦅 شاهین", "🦅"),
    ("🎇 درخشان", "🎇"), ("🥷 نینجا", "🥷"),
    ("🔮 پیشگو", "🔮"), ("🏅 افسانه گروه", "🏅")
]

TRUTH_QUESTIONS = [
    "تا حالا شده از روی خجالت چیزی رو نگی؟",
    "یه راز بی‌خطر و بامزه درباره خودت بگو که کمتر کسی می‌دونه.",
    "آخرین باری که از کسی خوشت اومد، چه ویژگی‌ای توجهت رو جلب کرد؟",
    "تا حالا از کسی خوشت اومده ولی بهش نگفته باشی؟ لازم نیست اسم ببری.",
    "به نظرت چه چیزی باعث می‌شه به یک نفر اعتماد کنی؟",
    "اگه قرار باشه به یکی از اعضای گروه یک تعریف واقعی بکنی، چی می‌گی؟",
    "بامزه‌ترین سوتی‌ای که دادی چی بوده؟",
    "اگه می‌تونستی یک روز جای یک شخصیت انیمه باشی، کی رو انتخاب می‌کردی؟",
    "بیشتر از همه توی گروه با کی شوخی می‌کنی؟",
    "آخرین باری که از ته دل خندیدی کی بود؟",
    "چه مهارتی دوست داری یاد بگیری؟",
    "اگه همین الان می‌تونستی سفر بری، کجا می‌رفتی؟",
    "کدوم عادتت رو دوست داری تغییر بدی؟",
    "بزرگ‌ترین ترست در یک مسابقه چیه؟",
    "تا حالا پیام اشتباهی رو برای آدم اشتباهی فرستادی؟",
    "کدوم انیمه رو می‌تونی چند بار تماشا کنی؟",
    "اگه یک قدرت خاص داشتی، چی انتخاب می‌کردی؟",
    "بیشتر اهل برنامه‌ریزی هستی یا تصمیم لحظه‌ای؟",
    "عجیب‌ترین غذایی که امتحان کردی چی بوده؟",
    "کدوم آهنگ رو این روزها زیاد گوش می‌دی؟",
    "تا حالا به خاطر یک بازی تا دیروقت بیدار موندی؟",
    "اگه می‌تونستی با یک شخصیت معروف حرف بزنی، کی بود؟",
    "بهترین تعریفی که تا حالا شنیدی چی بوده؟",
    "کدوم ویژگی خودت رو بیشتر دوست داری؟",
    "اگه قرار بود یک لقب برای خودت انتخاب کنی، چی بود؟",
    "آخرین چیزی که بابتش هیجان‌زده شدی چی بود؟",
    "کدوم کار رو همیشه عقب می‌ندازی؟",
    "اگه یک روز نامرئی می‌شدی، چه کار بی‌خطری می‌کردی؟",
    "از بین شوت، پاس و دریبل کدوم رو بیشتر دوست داری؟",
    "تا حالا شده وسط خنده نتونی حرف بزنی؟",
    "به نظرت خنده‌دارترین عضو گروه کیه؟",
    "اگه فقط یک بازی رو نگه داری، کدومه؟",
    "چه چیزی خیلی سریع حالت رو خوب می‌کنه؟",
    "کدوم تصمیم کوچیکت نتیجه بزرگی داشت؟",
    "دوست داری بقیه تو رو با چه ویژگی‌ای بشناسن؟"
]


def mention_html(user_data):
    uid = int(user_data.get("user_id", 0))
    name = html.escape(user_data.get("name") or "بازیکن")
    username = user_data.get("username")
    if username:
        return "@" + html.escape(username)
    return f'<a href="tg://user?id={uid}">{name}</a>'


def remember_group_user(db, chat_id, user, message_id):
    if not user or user.is_bot:
        return
    groups = db.setdefault("social_groups", {})
    group = groups.setdefault(str(chat_id), {"users": {}, "couple_at": 0, "enemy_at": 0})
    group.setdefault("users", {})[str(user.id)] = {
        "user_id": user.id,
        "name": user.full_name or user.first_name or "بازیکن",
        "username": user.username,
        "last_message_id": message_id,
        "last_seen": int(time.time())
    }


def get_group_users(group, exclude_id=None):
    users = list(group.get("users", {}).values())
    return [u for u in users if u.get("user_id") != exclude_id]


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    if context.chat_data.get("last_processed_banner_id") == update.message.message_id:
        return

    raw_text = update.message.text.strip()
    chat_id = update.effective_chat.id
    db = load_db()
    remember_group_user(db, chat_id, update.effective_user, update.message.message_id)
    chat_str = str(chat_id)

    if re.search(r"TEAM\s*\d+\s*\|", clean_text(raw_text)):
        save_db(db)
        return

    # دستورات فارسی با پیشوند «بلو»؛ دستورهای قدیمی بدون پیشوند هم حفظ شده‌اند.
    command_text = re.sub(r"^بلو[\s‌]+", "", raw_text, count=1).strip()
    command_text = command_text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    command_lower = command_text.casefold()
    group = db.setdefault("social_groups", {}).setdefault(chat_str, {"users": {}, "couple_at": 0, "enemy_at": 0})

    if raw_text.strip() == "بلو هلپ":
        await cmd_help(update, context)
        save_db(db)
        return

    # لقب فعلی و میزان پیشرفت تا لقب بعدی
    if command_lower == "لقب":
        me = str(update.effective_user.id) if update.effective_user else None
        pdata = db.setdefault("social_players", {}).setdefault(me or "0", {})
        title = pdata.get("title")
        if title:
            await update.message.reply_text(
                f"🏷 لقب فعلی تو: {title}\n🎲 پیشرفت لقب بعدی: {pdata.get('title_progress', 0)}/30 تاس موفق"
            )
        else:
            await update.message.reply_text("هنوز لقبی نگرفتی! اولین تاس مثبتت رو بزن تا لقب اولت رو بگیری 🎲")
        save_db(db)
        return

    # تشویق: انتخاب یک عضو شناخته‌شده گروه
    if command_lower == "تشویق":
        candidates = get_group_users(group, update.effective_user.id if update.effective_user else None)
        if not candidates:
            await update.message.reply_text("هنوز عضوهای کافی از گروه رو ندیدم؛ چند نفر پیام بدن تا بشناسمشون 😄")
            save_db(db)
            return
        target = random.choice(candidates)
        praises = ["👏 این بشر استعداد داره!", "🌟 ستاره‌ی جمع خودمونه!", "🔥 یکی به این بازیکن توپ بده!", "🏆 امروز تشویق گروه برای اینه!", "💙 حضورش گروه رو جذاب‌تر می‌کنه!"]
        await update.message.reply_text(f"{random.choice(praises)}\n{mention_html(target)}", parse_mode="HTML")
        save_db(db)
        return

    # حقیقت: انتخاب تصادفی از اعضایی که قبلاً در گروه دیده شده‌اند و ریپلای به آخرین پیامشان
    if command_lower == "حقیقت":
        candidates = get_group_users(group, update.effective_user.id if update.effective_user else None)
        if not candidates:
            await update.message.reply_text("هنوز کسی رو برای سؤال پیدا نکردم؛ بذار چند نفر توی گروه پیام بدن 😅")
            save_db(db)
            return
        target = random.choice(candidates)
        question = random.choice(TRUTH_QUESTIONS)
        try:
            await update.message.reply_text(
                f"🤔 نوبت حقیقتِ {mention_html(target)}!\n{question}",
                parse_mode="HTML",
                reply_to_message_id=target.get("last_message_id"),
                allow_sending_without_reply=True
            )
        except Exception:
            await update.message.reply_text(f"🤔 نوبت حقیقتِ {mention_html(target)}!\n{question}", parse_mode="HTML")
        save_db(db)
        return

    # زوج و دشمن با محدودیت زمانی برای هر گروه
    if command_lower in ("زوج", "دشمن"):
        now = int(time.time())
        key = "couple_at" if command_lower == "زوج" else "enemy_at"
        cooldown = 8 * 3600 if command_lower == "زوج" else 5 * 3600
        remaining = cooldown - (now - int(group.get(key, 0)))
        if remaining > 0:
            hours, rem = divmod(remaining, 3600)
            minutes = rem // 60
            await update.message.reply_text(f"⏳ هنوز زوده! {hours} ساعت و {minutes} دقیقه دیگه دوباره امتحان کن.")
            save_db(db)
            return
        candidates = get_group_users(group)
        if len(candidates) < 2:
            await update.message.reply_text("برای این دستور حداقل دو عضوِ شناخته‌شده لازمه؛ چند نفر پیام بدن 😄")
            save_db(db)
            return
        first, second = random.sample(candidates, 2)
        group[key] = now
        label = "💞 زوج تصادفی گروه" if command_lower == "زوج" else "⚔️ دشمن‌های خیالی امروز"
        await update.message.reply_text(f"{label}:\n{mention_html(first)}  ×  {mention_html(second)}", parse_mode="HTML")
        save_db(db)
        return

    # «بلو کیه؟ هر عبارتی»؛ عبارت بعد از کی عیناً در پاسخ می‌آید.
    who_match = re.fullmatch(r"کی\s+(.+?)[؟?]", command_text)
    if who_match:
        description = who_match.group(1).strip()
        candidates = get_group_users(group)
        if candidates:
            target = random.choice(candidates)
            await update.message.reply_text(f"😂 به نظر بلو، {mention_html(target)} {html.escape(description)}!", parse_mode="HTML")
        else:
            await update.message.reply_text("هنوز اعضای گروه رو نمی‌شناسم؛ چند نفر پیام بدن تا انتخاب کنم 😄")
        save_db(db)
        return

    # ثبت بازیکنان تورنمنت هنگام دریافت متن
    if chat_str in db.get("tournaments", {}):
        tournament = db["tournaments"][chat_str]
        if tournament.get("stage") == "collecting_teams":
            if (raw_text not in DICE_WORDS and raw_text != DART_WORD and not raw_text.startswith("/") and not raw_text.isdigit()):
                tournament["teams"].append(raw_text)
                save_db(db)
                await update.message.reply_text(f"➕ {raw_text} اضافه شد. (تعداد: {len(tournament['teams'])})")
                return

    parts = command_text.split()
    if not parts:
        save_db(db)
        return

    word = parts[0]
    mod = None
    if len(parts) > 1:
        try:
            mod = int(parts[1].replace("+", ""))
            if len(parts) > 2:
                save_db(db)
                return
        except ValueError:
            save_db(db)
            return

    if word in DICE_WORDS:
        msg1 = await context.bot.send_dice(chat_id=chat_id, emoji="🎲")
        d1 = msg1.dice.value
        msg2 = await context.bot.send_dice(chat_id=chat_id, emoji="🎲")
        d2 = msg2.dice.value
        base = d2 - d1
        result = base + (mod if mod is not None else 0)
        reply = f"تاس اول: {d1}\nتاس دوم: {d2}\n"
        if mod is not None:
            reply += f"مود: {mod:+d}\n"
        reply += f"نتیجه: {result:+d}"
        await update.message.reply_text(reply)

        # لقب با اولین تاس مثبت و سپس هر ۳۰ تاس موفق؛ موفق یعنی نتیجه نهایی بیشتر از صفر.
        if result > 0 and update.effective_user and not update.effective_user.is_bot:
            pdata = db.setdefault("social_players", {}).setdefault(str(update.effective_user.id), {"success_total": 0, "title_progress": 0})
            pdata.setdefault("success_total", 0)
            pdata.setdefault("title_progress", 0)
            pdata["success_total"] = int(pdata.get("success_total", 0)) + 1
            new_title = None
            if not pdata.get("title"):
                chosen = random.choice(TITLES)
                new_title = chosen[0]
                pdata["title"] = new_title
                pdata["title_progress"] = 0
            else:
                pdata["title_progress"] = int(pdata.get("title_progress", 0)) + 1
                if pdata["title_progress"] >= 30:
                    options = [t for t in TITLES if t[0] != pdata.get("title")]
                    chosen = random.choice(options)
                    new_title = chosen[0]
                    pdata["title"] = new_title
                    pdata["title_progress"] = 0
            if new_title:
                user_mention = mention_html({"user_id": update.effective_user.id, "name": update.effective_user.full_name, "username": update.effective_user.username})
                await update.message.reply_text(f"🎉 تبریک! {user_mention} لقب جدید گرفت: {new_title}", parse_mode="HTML")
        save_db(db)
        return

    if word == DART_WORD:
        if len(parts) > 1:
            save_db(db)
            return
        msg = await context.bot.send_dice(chat_id=chat_id, emoji="🎯")
        await update.message.reply_text(f"دارت: {msg.dice.value}")
        save_db(db)
        return

    save_db(db)


@admin_only
async def cmd_setroster(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()

    if "players" not in db:
        db["players"] = {}

    text = update.message.text.split(maxsplit=1)

    if len(text) < 2:
        await update.message.reply_text(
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

    await update.message.reply_text(
        f"✅ تعداد {added} بازیکن جدید ثبت شد. "
        "حالا می‌تونی بنر بفرستی."
    )


@admin_only
async def cmd_delplayer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "فرمت: /delplayer [اسم بازیکن]\n"
            "مثال: /delplayer Seishiro Nagi"
        )
        return

    name = " ".join(context.args)
    db = load_db()

    if name in db.get("players", {}):
        del db["players"][name]
        save_db(db)

        await update.message.reply_text(
            f"🗑 بازیکن {name} با موفقیت حذف شد."
        )
    else:
        await update.message.reply_text(
            f"⛔ بازیکنی با اسم {name} پیدا نشد."
        )


@admin_only
async def cmd_hcalc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "فرمت: /hcalc [نوع بازی]\n"
            "مثال: /hcalc 2v2"
        )
        return

    match_type = context.args[0].lower()

    if match_type not in PRICES:
        await update.message.reply_text(
            "نوع بازی نامعتبره. (1v1 تا 5v5)"
        )
        return

    pending_hcalc[update.effective_chat.id] = match_type

    await update.message.reply_text(
        "آماده‌ام. حالا کل متن بنر رو برام کپی کن "
        "و بفرست تا پول همه رو یکجا حساب کنم."
    )


async def process_full_banner(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id

    if chat_id not in pending_hcalc:
        return

    raw_text = update.message.text
    normalized_text = clean_text(raw_text)

    if not re.search(r"TEAM\s*\d+\s*\|", normalized_text):
        return

    context.chat_data["last_processed_banner_id"] = update.message.message_id

    db = load_db()
    match_type = pending_hcalc[chat_id]

    lines = normalized_text.splitlines()

    current_team_players = {}
    player_changes = {}

    for line in lines:

        if re.search(r"TEAM\s*\d+\s*\|", line):
            current_team_players = get_team_players(line, db)
            continue

        move = find_move(line)

        if not move or not current_team_players:
            continue

        if "❯" in line:
            move_data = line.split("❯", 1)[1]
        else:
            move_data = line

        counts = extract_player_counts(
            move_data,
            current_team_players
        )

        if not counts:
            continue

        bonus = get_bonus(line)

        for player, total_count in counts.items():

            if player not in db.get("players", {}):
                continue

            player_data = db["players"][player]

            old_stats = player_data.get("stats", {}).get(
                match_type, {}
            )

            old_count = old_stats.get(move, 0)

            diff = total_count - old_count

            if diff <= 0:
                continue

            final_move_name = move

            if bonus is not None:
                if bonus >= 11:
                    final_move_name = "LEGEND " + move
                elif bonus >= 7:
                    final_move_name = "SUPER " + move

            price = PRICES[match_type].get(
                final_move_name,
                PRICES[match_type].get(move, 0)
            )

            money = 0 if bonus is not None and bonus < 0 else diff * price

            player_changes.setdefault(player, {
                "money": 0,
                "moves": [],
                "stats": {}
            })

            player_changes[player]["money"] += money

            player_changes[player]["moves"].append({
                "move": final_move_name,
                "diff": diff,
                "money": money,
                "bonus": bonus
            })

            player_changes[player]["stats"][move] = total_count

    if not player_changes:
        await update.message.reply_text(
            "⛔ هیچ حرکت جدیدی برای بازیکن‌ها پیدا نشد "
            "یا همه حرکت‌ها قبلاً حساب شده‌اند."
        )

        del pending_hcalc[chat_id]
        return

    report = f"📊 فاکتور کل بنر ({match_type})\n\n"
    grand_total = 0

    for player, changes in player_changes.items():

        player_data = db["players"][player]

        if "stats" not in player_data:
            player_data["stats"] = {}

        if match_type not in player_data["stats"]:
            player_data["stats"][match_type] = {}

        for move, count in changes["stats"].items():
            player_data["stats"][match_type][move] = count

        player_data["money"] = (
            player_data.get("money", 0) + changes["money"]
        )

        grand_total += changes["money"]

        report += f"👤 {player}\n"

        for item in changes["moves"]:
            bonus_text = ""

            if item["bonus"] is not None:
                bonus_text = f" (تاس {item['bonus']:+d})"

            report += (
                f"  └ {item['diff']} تا {item['move']} جدید"
                f"{bonus_text}: {item['money']:,} پول\n"
            )

        report += "\n"

    save_db(db)

    report += f"💵 مجموع کل واریزی: {grand_total:,}"

    await update.message.reply_text(report)

    del pending_hcalc[chat_id]


@admin_only
async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "فرمت: /stats [اسم بازیکن]\n"
            "مثال: /stats Seishiro Nagi"
        )
        return

    player = " ".join(context.args)
    db = load_db()

    if player not in db.get("players", {}):
        await update.message.reply_text("بازیکن پیدا نشد.")
        return

    p = db["players"][player]

    report = f"📊 آمار {player}:\n\n"

    for mt, stats in p.get("stats", {}).items():
        report += f"بازی {mt}:\n"

        for move, count in stats.items():
            report += f"  {move}: {count}\n"

        report += "\n"

    report += f"💰 پول کل: {p.get('money', 0):,}"

    await update.message.reply_text(report)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    help_txt = db.get("help_msg")
    if help_txt:
        await update.effective_message.reply_text(help_txt)
        return

    default_help = (
        "بلو  راهنما:\n"
        "🎲 تاس:\n"
        "بلو شوت +3\n"
        "بلو پاس\n"
        "بلو دریبل\n"
        "بلو دفاع\n"
        "بلو بلاک\n"
        "بلو کنترل\n"
        "بلو درگ\n"
        "بلو مچ\n"
        "بلو سیو\n"
        "بلو پانچ\n"
        "بلو قطع\n"
        "بلو فیک\n"
        "بلو پرس\n\n"
        "🎯 دارت:\n"
        "بلو تکل\n\n"
        "👤 شخصی‌سازی:\n"
        "بلو اسم آقای ایکس\n\n"
        "🧠 یاد دادن:\n"
        "بلو یادبگیر سلام | سلام رفیق\n\n"
        "🏆 تورنمنت:\n"
        "بلو ساخت تورنمنت حذفی 10\n"
        "بلو ساخت تورنمنت لیگی 16\n"
        "ثبت نام [اسم]\n\n"
        "👑 مدیریت:\n"
        "بلو ادمین\n"
        "بلو بن\n"
        "بلو آنبن\n"
        "بلو سکوت\n"
        "بلو رفع سکوت\n\n"
        "🎉 سرگرمی:\n"
        "بلو لقب | بلو تشویق | بلو حقیقت\n"
        "بلو زوج | بلو دشمن\n"
        "بلو کی [هر عبارتی]؟\n\n"
        "اگه چیزی خواستی  فقط بلو رو صدا کن"
    )
    await update.effective_message.reply_text(default_help)


async def cmd_addadmin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()

    if not update.effective_user:
        return

    if update.effective_user.id != MAIN_OWNER_ID:
        return

    if not context.args:
        return

    try:
        new_id = int(context.args[0])
        db.setdefault("admins", [MAIN_OWNER_ID])

        if new_id not in db["admins"]:
            db["admins"].append(new_id)
            save_db(db)

            await update.message.reply_text(
                f"✅ ادمین {new_id} اضافه شد."
            )

    except (ValueError, KeyError):
        return


async def cmd_sethelp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()

    if not update.effective_user:
        return

    if update.effective_user.id != MAIN_OWNER_ID:
        return

    parts = update.message.text.split(maxsplit=1)

    if len(parts) < 2:
        return

    text = parts[1]

    db["help_msg"] = text
    save_db(db)

    await update.message.reply_text(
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


@admin_only
async def t_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text(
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
        await update.message.reply_text(
            "⛔ ظرفیت باید عدد باشد."
        )
        return

    if mode not in ("حذفی", "لیگی") or not (2 <= capacity <= 100):
        await update.message.reply_text(
            "⛔ نوع تورنمنت یا ظرفیت نامعتبر است.\n"
            "ظرفیت باید بین ۲ تا ۱۰۰ باشد."
        )
        return

    create_tournament(
        update.effective_chat.id,
        mode,
        capacity
    )

    await update.message.reply_text(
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
    # پشتیبانی از دستورهای تورنمنت با پیشوند «بلو»؛ ثبت‌نام بدون پیشوند هم می‌ماند.
    text = re.sub(r"^بلو[\s‌]+", "", text, count=1).strip()
    chat_id = update.effective_chat.id

    db = load_db()
    chat_key = str(chat_id)

    # تبدیل اعداد فارسی و عربی به انگلیسی
    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789"
    )

    normalized = text.translate(translation)

    # -------------------------
    # ساخت تورنمنت
    # -------------------------

    create_match = re.fullmatch(
        r"ساخت\s+تورمنت\s+(حذفی|لیگی)\s+(\d+)",
        normalized
    )

    if create_match:
        if not update.effective_user or not is_admin(
            update.effective_user.id, db
        ):
            await update.message.reply_text(
                "⛔ فقط مالک یا ادمین می‌تواند تورنمنت بسازد."
            )
            return

        mode = create_match.group(1)
        capacity = int(create_match.group(2))

        if not (2 <= capacity <= 100):
            await update.message.reply_text(
                "⛔ ظرفیت باید بین ۲ تا ۱۰۰ باشد."
            )
            return

        create_tournament(chat_id, mode, capacity)

        await update.message.reply_text(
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
            await update.message.reply_text(
                "⛔ در این گروه تورنمنت فعالی وجود ندارد."
            )
            return

        t = db["tournaments"][chat_key]

        if t.get("stage") != "registration" or not t.get(
            "registration_open", False
        ):
            await update.message.reply_text(
                "🔒 ثبت‌نام این تورنمنت بسته شده است."
            )
            return

        if not update.effective_user:
            return

        user_id = update.effective_user.id
        player_name = signup_match.group(1).strip()

        if not player_name or len(player_name) > 40:
            await update.message.reply_text(
                "⛔ اسم بازیکن باید بین ۱ تا ۴۰ کاراکتر باشد."
            )
            return

        participants = t.setdefault("participants", [])

        if any(
            p.get("user_id") == user_id
            for p in participants
        ):
            await update.message.reply_text(
                "⚠️ تو قبلاً در این تورنمنت ثبت‌نام کردی."
            )
            return

        if any(
            p.get("name", "").casefold() == player_name.casefold()
            for p in participants
        ):
            await update.message.reply_text(
                "⚠️ این اسم قبلاً ثبت شده؛ یک اسم دیگر انتخاب کن."
            )
            return

        if len(participants) >= t["capacity"]:
            t["registration_open"] = False
            save_db(db)

            await update.message.reply_text(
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

        await update.message.reply_text(report)
        return

    # -------------------------
    # لغو ثبت‌نام
    # -------------------------

    if normalized in ("لغو ثبت نام", "لغو ثبت‌نام"):
        if chat_key not in db.get("tournaments", {}):
            return

        t = db["tournaments"][chat_key]

        if not t.get("registration_open", False):
            await update.message.reply_text(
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
            await update.message.reply_text(
                "⛔ ثبت‌نامی از تو پیدا نشد."
            )
            return

        t["participants"] = new_participants
        save_db(db)

        await update.message.reply_text(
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
        if not update.effective_user or not is_admin(
            update.effective_user.id, db
        ):
            await update.message.reply_text(
                "⛔ فقط مالک یا ادمین می‌تواند تیم‌بندی کند."
            )
            return

        if chat_key not in db.get("tournaments", {}):
            await update.message.reply_text(
                "⛔ ابتدا یک تورنمنت بساز."
            )
            return

        t = db["tournaments"][chat_key]

        if t.get("stage") != "registration":
            await update.message.reply_text(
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
            await update.message.reply_text(
                "⛔ اندازه تیم معتبر نیست.\n"
                "مثال: تیم بندی 2 به 2"
            )
            return

        participants = t.get("participants", [])

        if len(participants) < t["capacity"] and t.get(
            "registration_open", False
        ):
            await update.message.reply_text(
                f"⛔ هنوز ظرفیت تکمیل نشده.\n"
                f"ثبت‌نام: {len(participants)}/{t['capacity']}\n"
                "برای بستن زودتر ثبت‌نام، /done را بزن."
            )
            return

        if len(participants) < team_size_a * 2:
            await update.message.reply_text(
                "⛔ تعداد بازیکن‌ها برای ساخت حداقل دو تیم کافی نیست."
            )
            return

        teams, reserves = make_team_names(
            participants,
            team_size_a
        )

        if len(teams) < 2:
            await update.message.reply_text(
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

        await update.message.reply_text(report)
        return


@admin_only
async def t_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id not in db["tournaments"]:
        await update.message.reply_text(
            "⛔ تورنمنتی در این گروه وجود ندارد."
        )
        return

    t = db["tournaments"][chat_id]

    if t.get("stage") != "registration":
        await update.message.reply_text(
            "⛔ ثبت‌نام در مرحله فعلی قابل بستن نیست."
        )
        return

    if len(t.get("participants", [])) < 2:
        await update.message.reply_text(
            "⛔ حداقل دو بازیکن برای بستن ثبت‌نام لازم است."
        )
        return

    t["registration_open"] = False
    save_db(db)

    await update.message.reply_text(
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


@admin_only
async def t_result(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id not in db["tournaments"]:
        await update.message.reply_text(
            "⛔ تورنمنتی پیدا نشد."
        )
        return

    t = db["tournaments"][chat_id]

    if t.get("stage") != "running":
        await update.message.reply_text(
            "⛔ این تورنمنت در حال اجرا نیست."
        )
        return

    parsed = parse_result_args(context.args)

    if not parsed:
        await update.message.reply_text(
            "فرمت درست:\n"
            "/result تیمA 3-2 تیمB"
        )
        return

    team_a, sa, sb, team_b = parsed

    if team_a == team_b:
        return

    if t["mode"] == "حذفی":

        if sa == sb:
            await update.message.reply_text(
                "⛔ در مسابقه حذفی نتیجه مساوی قابل قبول نیست."
            )
            return

        if not t.get("bracket"):
            await update.message.reply_text(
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
            await update.message.reply_text(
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
            await update.message.reply_text(
                f"✅ برنده: {winner}\n"
                "نتیجه ثبت شد."
            )

        elif result:
            await update.message.reply_text(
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
            await update.message.reply_text(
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
            await update.message.reply_text(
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

        await update.message.reply_text(
            f"✅ نتیجه ثبت شد:\n"
            f"{team_a} {sa}-{sb} {team_b}"
        )


@admin_only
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

    await update.message.reply_text(txt)


@admin_only
async def t_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id not in db["tournaments"]:
        await update.message.reply_text(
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

    await update.message.reply_text(
        f"📊 وضعیت تورنمنت\n\n"
        f"🏆 نوع: {t['mode']}\n"
        f"👥 ثبت‌نام: {len(participants)}/{capacity}\n"
        f"⚽ اندازه تیم: {team_text}\n"
        f"📌 وضعیت: {stage_text}\n"
        f"🔒 ثبت‌نام: "
        f"{'باز' if t.get('registration_open') else 'بسته'}"
    )


@admin_only
async def t_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    db = load_db()

    if chat_id in db["tournaments"]:
        del db["tournaments"][chat_id]

        save_db(db)

        await update.message.reply_text(
            "🗑 تورنمنت حذف شد."
        )
    else:
        await update.message.reply_text(
            "⛔ تورنمنتی برای حذف وجود ندارد."
        )

# =========================
# اجرای ربات
# =========================

def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "متغیر TELEGRAM_TOKEN تنظیم نشده است."
        )

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("help", cmd_help))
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

    print("Bot is running...")

    app.run_polling()


if __name__ == "__main__":
    main()