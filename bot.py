import os
import json
import random
import re
import unicodedata
from functools import wraps

from telegram import Update, ChatPermissions
from telegram.ext import (
    ApplicationBuilder, MessageHandler, CommandHandler,
    filters, ContextTypes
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
                return json.load(f)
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



ABILITY_DICE_ALIASES = {
    "DIRECT SHOT": "شوت",
    "SHOT": "شوت",
    "DRIBBLE": "دریبل",
    "PASS": "پاس",
    "CONTROL": "کنترل",
    "DRAG": "درگ",
    "MATCH UP": "مچ",
    "DEFENCE": "دفاع",
    "DEFENSE": "دفاع",
    "SAVE": "سیو",
    "PUNCH": "پانچ",
    "CUT": "قطع",
    "FAKE": "فیک",
    "FAKE SHOT": "فیک",
    "PRESS": "پرس",
    "PERSS": "پرس",
    "BLOCK": "بلاک",
}


def ability_dice_word(ability_name):
    normalized = clean_text(ability_name).strip()
    if normalized in ABILITY_DICE_ALIASES:
        return ABILITY_DICE_ALIASES[normalized]

    # برای نام‌هایی مثل "POWER DRIBBLE" یا "LONG SHOT"
    for key, dice_word in sorted(
        ABILITY_DICE_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True
    ):
        if key in normalized.split():
            return dice_word

    return None


def get_character_ability_bonus(player_data, dice_word):
    abilities = player_data.get("abilities", {})
    total = 0

    for ability_name, value in abilities.items():
        if ability_dice_word(ability_name) == dice_word:
            try:
                total += int(value)
            except (TypeError, ValueError):
                continue

    return total


async def cmd_add_ability(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    db = load_db()
    user = update.effective_user

    if not user or not is_admin(user.id, db):
        await update.message.reply_text("فقط مالک یا ادمین می‌تواند ابلیتی ثبت کند.")
        return

    parts = update.message.text.strip().split()
    if len(parts) < 5 or parts[0] != "بلو" or parts[1] != "ابلیتی":
        await update.message.reply_text(
            "فرمت: بلو ابلیتی [اسم بازیکن] [اسم ابلیتی] [مثبت]\\n"
            "مثال: بلو ابلیتی Nagi DIRECT SHOT 2"
        )
        return

    try:
        bonus = int(parts[-1].replace("+", ""))
    except ValueError:
        await update.message.reply_text("مقدار مثبت باید عدد باشد.")
        return

    if bonus < 0:
        await update.message.reply_text("مقدار ابلیتی نمی‌تواند منفی باشد.")
        return

    body = parts[2:-1]
    player_name = None
    ability_parts = None

    # پیدا کردن اسم بازیکن بدون حساسیت به حروف کوچک و بزرگ
    # چون clean_text متن را به حروف بزرگ تبدیل می‌کند، کلیدهای roster
    # ممکن است با شکل نوشته‌شده در دستور دقیقاً یکسان نباشند.
    registered_players = db.get("players", {})
    normalized_players = {
        clean_text(name).strip(): name
        for name in registered_players
    }

    for size in range(len(body), 0, -1):
        candidate = " ".join(body[:size])
        matched_name = normalized_players.get(clean_text(candidate).strip())
        if matched_name is not None:
            player_name = matched_name
            ability_parts = body[size:]
            break

    if not player_name or not ability_parts:
        await update.message.reply_text(
            "بازیکن پیدا نشد یا اسم ابلیتی وارد نشده. "
            "اول بازیکن را با /setroster ثبت کن."
        )
        return

    ability_name = clean_text(" ".join(ability_parts)).strip()
    player_data = db["players"][player_name]
    player_data.setdefault("abilities", {})
    player_data["abilities"][ability_name] = bonus

    save_db(db)
    dice_word = ability_dice_word(ability_name)
    linked_text = f"؛ روی دستور «{dice_word}» اعمال می‌شود" if dice_word else (
        "؛ برای این نام، نوع تاس به‌صورت خودکار تشخیص داده نشد"
    )

    await update.message.reply_text(
        f"ابلیتی {ability_name} برای {player_name} با مثبت {bonus} ثبت شد{linked_text}."
    )

pending_hcalc = {}


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    if context.chat_data.get(
        "last_processed_banner_id"
    ) == update.message.message_id:
        return

    text = update.message.text.strip()
    chat_id = update.effective_chat.id
    db = load_db()
    chat_str = str(chat_id)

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

                await update.message.reply_text(
                    f"➕ {text} اضافه شد. "
                    f"(تعداد: {len(tournament['teams'])})"
                )
                return

    parts = text.split()

    if not parts:
        return

    character_name = None
    word = parts[0]
    mod = None

    # حالت ابلیتی مستقیم: کاربر فقط نام ابلیتی را می‌فرستد؛
    # بازیکنی که این ابلیتی را دارد از دیتابیس تشخیص داده می‌شود.
    ability_text = clean_text(text).strip()
    ability_matches = []

    for registered_name, player_data in db.get("players", {}).items():
        for registered_ability, value in player_data.get("abilities", {}).items():
            if clean_text(registered_ability).strip() == ability_text:
                try:
                    bonus_value = int(value)
                except (TypeError, ValueError):
                    continue

                mapped_word = ability_dice_word(registered_ability)
                if mapped_word:
                    ability_matches.append(
                        (registered_name, mapped_word, bonus_value)
                    )

    if len(ability_matches) == 1:
        character_name, word, detected_bonus = ability_matches[0]
        # مقدار ابلیتی از دیتابیس خوانده می‌شود؛ مود دستی لازم نیست.
        mod = None
    elif len(ability_matches) > 1:
        await update.message.reply_text(
            "این ابلیتی برای چند بازیکن ثبت شده؛ برای مشخص‌شدن بازیکن، "
            "اسم کاراکتر را هم قبل از ابلیتی بنویس."
        )
        return

    # حالت قدیمی: «شوت» یا «شوت 2»
    if word not in DICE_WORDS and character_name is None:
        # حالت کاراکتری: «Nagi شوت»؛ نام باید در فهرست بازیکنان باشد.
        for size in range(len(parts) - 1, 0, -1):
            candidate = " ".join(parts[:size])
            candidate_word = parts[size] if size < len(parts) else None
            if candidate in db.get("players", {}) and candidate_word in DICE_WORDS:
                character_name = candidate
                word = candidate_word
                if size + 1 < len(parts):
                    try:
                        mod = int(parts[size + 1].replace("+", ""))
                    except ValueError:
                        return
                    if size + 2 < len(parts):
                        return
                break

    if character_name is None:
        if len(parts) > 1:
            try:
                mod = int(parts[1].replace("+", ""))
                if len(parts) > 2:
                    return
            except ValueError:
                return

    if word in DICE_WORDS:
        msg1 = await context.bot.send_dice(
            chat_id=chat_id,
            emoji="🎲"
        )

        d1 = msg1.dice.value

        msg2 = await context.bot.send_dice(
            chat_id=chat_id,
            emoji="🎲"
        )

        d2 = msg2.dice.value

        base = d2 - d1
        ability_bonus = 0
        if character_name:
            ability_bonus = get_character_ability_bonus(
                db["players"][character_name], word
            )

        total_mod = (mod if mod is not None else 0) + ability_bonus
        result = base + total_mod

        reply = f"تاس اول: {d1}\nتاس دوم: {d2}\n"
        if mod is not None:
            reply += f"مود دستی: {mod:+d}\n"
        if ability_bonus:
            reply += f"ابلیتی {character_name}: {ability_bonus:+d}\n"
        reply += f"نتیجه: {result:+d}"

        await update.message.reply_text(reply)
        return

    if word == DART_WORD:
        if len(parts) > 1:
            return

        msg = await context.bot.send_dice(
            chat_id=chat_id,
            emoji="🎯"
        )

        val = msg.dice.value

        await update.message.reply_text(f"دارت: {val}")
        return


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

    if update.message.text and "بلو هلپ" in update.message.text:
        help_txt = db.get("help_msg")

        if help_txt:
            await update.message.reply_text(help_txt)
            return

        default_help = (
            "🤖 راهنمای ربات\n\n"
            "🎲 بخش تاس:\n"
            "کلمات: کنترل، شوت، پاس، درگ، مچ، دریبل، دفاع، "
            "سیو، پانچ، قطع، فیک، پرس، بلاک\n"
            "مثال: شوت +3\n\n"
            "🎯 بخش دارت:\n"
            "کلمه: تکل\n\n"
            "💰 بخش اقتصاد (فقط ادمین):\n"
            "/setroster [لیست]\n"
            "/delplayer [اسم]\n"
            "/hcalc [2v2]\n"
            "/stats [اسم]\n\n"
            "🏆 بخش تورمنت:\n"
            "ساخت تورمنت حذفی 10\n"
            "ساخت تورمنت لیگی 16\n"
            "ثبت نام [اسم]\n"
            "تیم بندی 2 به 2\n"
            "/done برای بستن ثبت‌نام\n"
            "/result تیمA 3-2 تیمB\n"
            "/table برای جدول لیگ\n"
            "/status برای وضعیت\n"
            "/delete برای حذف تورنمنت\n\n"
            "👑 دستورات مالک:\n"
            "/addadmin [آیدی]\n"
            "/sethelp [متن]"
        )

        await update.message.reply_text(default_help)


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


# =========================
# مدیریت گروه با دستورهای بلو
# =========================

def parse_mute_duration(value):
    match = re.fullmatch(r"(\d+)(m|h|d)", value.lower())
    if not match:
        return None

    amount = int(match.group(1))
    unit = match.group(2)
    if amount <= 0:
        return None

    seconds = amount * {"m": 60, "h": 3600, "d": 86400}[unit]
    return seconds


def full_chat_permissions():
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_invite_users=True
    )


async def group_management_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.message
    if not message or not message.text:
        return

    text = message.text.strip()
    match = re.fullmatch(r"بلو\s+(بن|آنبن|سکوت(?:\s+\d+[mMhHdD])?|رفع\s+سکوت)", text)
    if not match:
        return

    db = load_db()
    actor = update.effective_user

    if not actor or not is_admin(actor.id, db):
        await message.reply_text("فقط مالک یا ادمین مجاز می‌تواند از این دستور استفاده کند.")
        return

    if message.chat.type not in ("group", "supergroup"):
        await message.reply_text("این دستور فقط داخل گروه قابل استفاده است.")
        return

    if not message.reply_to_message or not message.reply_to_message.from_user:
        await message.reply_text("برای استفاده از این دستور باید روی پیام کاربر ریپلای کنی.")
        return

    target = message.reply_to_message.from_user

    if target.is_bot or target.id == actor.id:
        await message.reply_text("این کاربر قابل مدیریت نیست.")
        return

    try:
        member = await context.bot.get_chat_member(message.chat_id, target.id)
        if member.status in ("administrator", "creator"):
            await message.reply_text("نمی‌توان روی مالک یا ادمین گروه این محدودیت را اعمال کرد.")
            return

        action = match.group(1)

        if action == "بن":
            await context.bot.ban_chat_member(
                chat_id=message.chat_id,
                user_id=target.id
            )
            await message.reply_text(f"{target.full_name} بن شد.")

        elif action == "آنبن":
            await context.bot.unban_chat_member(
                chat_id=message.chat_id,
                user_id=target.id,
                only_if_banned=True
            )
            await message.reply_text(f"بن {target.full_name} برداشته شد.")

        elif action.startswith("سکوت"):
            duration_match = re.search(r"\s+(\d+[mMhHdD])$", action)
            until_date = None

            if duration_match:
                seconds = parse_mute_duration(duration_match.group(1))
                if seconds is None:
                    await message.reply_text("زمان نامعتبر است. نمونه: 10m یا 2h یا 1d")
                    return
                from datetime import datetime, timezone, timedelta
                until_date = datetime.now(timezone.utc) + timedelta(seconds=seconds)

            await context.bot.restrict_chat_member(
                chat_id=message.chat_id,
                user_id=target.id,
                permissions=ChatPermissions(can_send_messages=False),
                until_date=until_date
            )
            duration_label = "نامحدود" if until_date is None else duration_match.group(1)
            await message.reply_text(f"{target.full_name} به مدت {duration_label} سکوت شد.")

        elif action == "رفع سکوت":
            await context.bot.restrict_chat_member(
                chat_id=message.chat_id,
                user_id=target.id,
                permissions=full_chat_permissions()
            )
            await message.reply_text(f"سکوت {target.full_name} برداشته شد.")

    except Exception as exc:
        # پیام خطای قابل فهم؛ جزئیات فنی در لاگ سرور باقی می‌ماند.
        print(f"Group management error: {exc}")
        await message.reply_text(
            "عملیات انجام نشد. بررسی کن ربات ادمین گروه باشد و دسترسی بن و محدودکردن اعضا را داشته باشد."
        )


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

    app.add_handler(
        MessageHandler(
            filters.TEXT & filters.Regex(r"^بلو ابلیتی(?:\s|$)"),
            cmd_add_ability
        ),
        group=0
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & filters.Regex(r"^بلو\s+(?:بن|آنبن|سکوت(?:\s+\d+[mMhHdD])?|رفع\s+سکوت)$"),
            group_management_handler
        ),
        group=0
    )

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
            filters.TEXT & filters.Regex(r"^بلو هلپ$"),
            cmd_help
        ),
        group=1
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