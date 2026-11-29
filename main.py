import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

import config
import database as db
from system_cards import render_system_card

from progression import (
    init_progression_db,
    unlock_available_skills,
    get_progression_info,
    get_player_skills,
)

from combat import init_combat_db

from awakening import setup_awakening
from stats_ui import setup_stats
from protection_ui import setup_protection_ui
from daily_quests import setup_daily_quests
from training import setup_training
from pvp import setup_pvp
from ranked import setup_ranked
from ranked_season import setup_ranked_season
from dungeon import setup_dungeon
from shadows import setup_shadows
from world_boss import setup_world_boss

# Shop, Inventory and image-card commands
from shop_cards import (
    setup_shop_cards,
    shop_command,
    inventory_command,
)
from hunter_life import setup_hunter_life


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


# =========================================================
# MAIN MENU
# =========================================================

def main_menu_keyboard():
    keyboard = [
        [
            InlineKeyboardButton(
                "👤 Profile",
                callback_data="menu_profile"
            ),
            InlineKeyboardButton(
                "📊 Status",
                callback_data="menu_status"
            ),
        ],
        [
            InlineKeyboardButton(
                "⚔️ Battle",
                callback_data="menu_battle"
            ),
            InlineKeyboardButton(
                "🏰 Dungeon",
                callback_data="menu_dungeon"
            ),
        ],
        [
            InlineKeyboardButton(
                "🌑 Shadows",
                callback_data="menu_shadows"
            ),
            InlineKeyboardButton(
                "🎒 Inventory",
                callback_data="menu_inventory"
            ),
        ],
        [
            InlineKeyboardButton(
                "🛒 Shop",
                callback_data="menu_shop"
            ),
            InlineKeyboardButton(
                "✨ Awakening",
                callback_data="menu_awakening"
            ),
        ],
        [
            InlineKeyboardButton(
                "📈 Upgrade Stats",
                callback_data="menu_upgrade"
            ),
            InlineKeyboardButton(
                "📜 My Skills",
                callback_data="menu_skills"
            ),
        ],
        [
            InlineKeyboardButton("🌍 Hunter Life", callback_data="menu_life"),
        ],
        [
            InlineKeyboardButton(
                "🎯 Daily Quests",
                callback_data="menu_daily"
            ),
            InlineKeyboardButton(
                "🛡 Rank Protection",
                callback_data="menu_protection"
            ),
        ],
    ]

    return InlineKeyboardMarkup(keyboard)


def back_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "⬅️ Main Menu",
                callback_data="menu_home"
            )
        ]
    ])


def battle_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🏋️ Training",
                callback_data="training"
            )
        ],
        [
            InlineKeyboardButton(
                "🏆 Ranked Match",
                callback_data="ranked_info"
            )
        ],
        [
            InlineKeyboardButton(
                "⬅️ Main Menu",
                callback_data="menu_home"
            )
        ],
    ])


# =========================================================
# PLAYER REGISTRATION
# =========================================================

async def start_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user

    if update.effective_chat.type != "private":
        await update.message.reply_text(
            "برای ساخت شخصیت و استفاده از منو، "
            "ربات را در گفتگوی خصوصی باز کن و /start بزن."
        )
        return

    player = db.get_player(user.id)

    if not player:
        db.register_player(
            user_id=user.id,
            username=user.username or "",
            name=user.first_name or "Hunter"
        )

        unlock_available_skills(user.id)

        await update.message.reply_text(
            "🌑 به دنیای SOLO LEVELING: SHADOW LEGACY خوش آمدی!\n\n"
            "شخصیتت ساخته شد.\n"
            "برای شروع مسیر شکارچی‌ها از منوی زیر استفاده کن."
        )

    else:
        unlock_available_skills(user.id)

        await update.message.reply_text(
            "🌑 دوباره به دنیای Shadow Legacy برگشتی!"
        )

    await update.message.reply_text(
        "⚔️ MAIN MENU",
        reply_markup=main_menu_keyboard()
    )


# =========================================================
# PROFILE
# =========================================================

async def show_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    player = db.get_player(user_id)
    if not player:
        await update.effective_message.reply_text("❌ ابتدا /start را اجرا کن.")
        return
    lang = context.user_data.setdefault("panel_languages", {}).get("profile", "fa")
    lines = ([f"Hunter ID: {user_id}", f"Name: {player['name'] or update.effective_user.first_name}", f"Level: {player['level']} | Rank: {player['rank']}", f"Power: {player['power']}", f"Gold: {player['gold']} | Crystals: {player['crystals']}"] if lang == "en" else [f"شناسه شکارچی: {user_id}", f"نام: {player['name'] or update.effective_user.first_name}", f"سطح: {player['level']}  |  رتبه: {player['rank']}", f"قدرت: {player['power']}", f"طلا: {player['gold']}  |  کریستال: {player['crystals']}"])
    await update.effective_message.reply_photo(
        photo=render_system_card("Hunter Profile" if lang == "en" else "پرونده شکارچی", "PLAYER PROFILE", lines),
        caption="👤 Hunter Profile" if lang == "en" else "👤 کارت پروفایل شکارچی",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🇮🇷 فارسی / 🇬🇧 English", callback_data="panel_lang_profile_fa")], [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu_home")]])
    )


# =========================================================
# STATUS
# =========================================================

async def show_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    player = db.get_player(user_id)
    if not player:
        await update.effective_message.reply_text("❌ ابتدا /start را اجرا کن.")
        return
    lang = context.user_data.setdefault("panel_languages", {}).get("status", "fa")
    lines = ([f"Level: {player['level']} | Power: {player['power']}", f"HP: {player['hp']} / {player['max_hp']}", f"MP: {player['mp']} / {player['max_mp']}", f"Strength STR: {player['STR']}", f"Agility AGI: {player['AGI']}", f"Vitality VIT: {player['VIT']}", f"Intelligence INT: {player['INT']} | Sense SEN: {player['SEN']}"] if lang == "en" else [f"سطح: {player['level']}  |  قدرت: {player['power']}", f"HP: {player['hp']} / {player['max_hp']}", f"MP: {player['mp']} / {player['max_mp']}", f"قدرت بدنی STR: {player['STR']}", f"چابکی AGI: {player['AGI']}", f"استقامت VIT: {player['VIT']}", f"هوش INT: {player['INT']}  |  حس SEN: {player['SEN']}"])
    await update.effective_message.reply_photo(
        photo=render_system_card("Hunter Status" if lang == "en" else "وضعیت شکارچی", "PLAYER STATUS • ATTRIBUTES", lines, accent=(100,170,255)),
        caption="📊 Hunter Status" if lang == "en" else "📊 کارت وضعیت و ویژگی‌ها",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🇮🇷 فارسی / 🇬🇧 English", callback_data="panel_lang_status_fa")], [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu_home")]])
    )


# =========================================================
# SKILLS
# =========================================================

async def show_skills(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id

    skills = get_player_skills(user_id)

    if not skills:
        if update.callback_query:
            await update.callback_query.edit_message_text(
                "📜 هنوز مهارتی آزاد نکرده‌ای.",
                reply_markup=back_keyboard()
            )
        else:
            await update.effective_message.reply_text(
                "📜 هنوز مهارتی آزاد نکرده‌ای.",
                reply_markup=back_keyboard()
            )
        return

    text = "📜 YOUR SKILLS\n━━━━━━━━━━━━━━━━━━\n\n"

    for skill in skills:
        text += (
            f"⚔️ {skill['skill_name']}\n"
            f"🔹 Type: {skill['skill_type']}\n"
            f"💥 Damage: {skill['damage']}\n"
            f"🔵 MP Cost: {skill['mp_cost']}\n"
            f"⏳ Cooldown: {skill['cooldown']}s\n\n"
        )

    if update.callback_query:
        await update.callback_query.edit_message_text(
            text,
            reply_markup=back_keyboard()
        )
    else:
        await update.effective_message.reply_text(
            text,
            reply_markup=back_keyboard()
        )


# =========================================================
# UNIFIED HOLOGRAPHIC PANELS + PER-PANEL LANGUAGE
# =========================================================
PANEL_CONTENT = {
    "battle": {
        "en": ("Battle", "COMBAT CENTER", ["Choose training or ranked combat.", "Friendly duels are started by replying to a player's message."], [("🏋️ Training", "training"), ("🏆 Ranked Match", "ranked_info")]),
        "fa": ("مبارزه", "مرکز نبرد", ["تمرین یا مسابقه رتبه‌ای را انتخاب کن.", "دوئل دوستانه با پاسخ‌دادن به پیام بازیکن آغاز می‌شود."], [("🏋️ تمرین", "training"), ("🏆 مسابقه رتبه‌ای", "ranked_info")]),
    },
    "dungeon": {
        "en": ("Dungeon Gates", "GATE CONTROL", ["View active gates and enter an available dungeon.", "Team and solo entry are handled by the gate system."], [("🔄 Refresh Gates", "dungeon_refresh"), ("🚪 Enter / Dungeon", "dungeon_enter_menu")]),
        "fa": ("دروازه‌های دانجن", "کنترل دروازه", ["دروازه‌های فعال را ببین و وارد دانجن شو.", "ورود انفرادی و تیمی از سیستم دروازه انجام می‌شود."], [("🔄 تازه‌سازی دروازه‌ها", "dungeon_refresh"), ("🚪 ورود به دانجن", "dungeon_enter_menu")]),
    },
    "shadows": {
        "en": ("Shadow Army", "SHADOW COMMAND", ["Manage your summoned shadows.", "Choose a command to control your army."], [("🔄 Refresh Army", "shadows_refresh"), ("⚔️ Attack", "shadow_cmd_attack"), ("🛡 Defend", "shadow_cmd_defend"), ("👣 Follow", "shadow_cmd_follow")]),
        "fa": ("ارتش سایه‌ها", "فرماندهی سایه", ["سایه‌های احضارشده‌ات را مدیریت کن.", "برای کنترل ارتش یک فرمان انتخاب کن."], [("🔄 تازه‌سازی ارتش", "shadows_refresh"), ("⚔️ حمله", "shadow_cmd_attack"), ("🛡 دفاع", "shadow_cmd_defend"), ("👣 دنبال‌کردن", "shadow_cmd_follow")]),
    },
    "awakening": {
        "en": ("Awakening", "AWAKENING SYSTEM", ["Discover your hunter class and awakening progress."], [("✨ Open Awakening", "awakening")]),
        "fa": ("بیداری", "سیستم بیداری", ["کلاس شکارچی و پیشرفت بیداری خودت را مشاهده کن."], [("✨ ورود به بیداری", "awakening")]),
    },
    "upgrade": {
        "en": ("Attribute Upgrade", "STATUS DEVELOPMENT", ["Spend available points to improve your hunter attributes."], [("📈 Open Attributes", "stats_menu")]),
        "fa": ("ارتقای ویژگی‌ها", "توسعه وضعیت", ["امتیازهای آزاد را برای تقویت ویژگی‌های شکارچی خرج کن."], [("📈 ارتقای ویژگی‌ها", "stats_menu")]),
    },
    "daily": {
        "en": ("Daily Quests", "DAILY MISSIONS", ["Review missions, progress and claimable rewards."], [("📜 Open Quests", "daily_open")]),
        "fa": ("مأموریت‌های روزانه", "ماموریت روزانه", ["مأموریت‌ها، میزان پیشرفت و جایزه‌های آماده دریافت را ببین."], [("📜 نمایش مأموریت‌ها", "daily_open")]),
    },
    "protection": {
        "en": ("Rank Protection", "RANK DEFENSE", ["Review your protection status and available options."], [("🛡 Open Protection", "protection_menu")]),
        "fa": ("محافظت رتبه", "دفاع از رتبه", ["وضعیت محافظت رتبه و گزینه‌های موجود را بررسی کن."], [("🛡 نمایش محافظت رتبه", "protection_menu")]),
    },
    "life": {
        "en": ("Hunter Life", "FIELD ACTIVITIES", ["Hunt monsters, explore zones, handle events, craft items, earn achievements and trade."], [("⚔️ Monster Hunt", "life_hunt"), ("🧭 Exploration", "life_explore"), ("🎲 Random Event", "life_event"), ("🛠 Craft", "life_craft"), ("🏅 Achievements", "life_achievements"), ("🏪 Player Market", "life_market")]),
        "fa": ("زندگی شکارچی", "فعالیت‌های میدانی", ["هیولا شکار کن، مناطق را بگرد، رویدادها را انجام بده، آیتم بساز، دستاورد بگیر و معامله کن."], [("⚔️ شکار هیولا", "life_hunt"), ("🧭 اکتشاف", "life_explore"), ("🎲 رویداد تصادفی", "life_event"), ("🛠 ساخت آیتم", "life_craft"), ("🏅 دستاوردها", "life_achievements"), ("🏪 بازار بازیکنان", "life_market")]),
    },
    "skills": {
        "en": ("Hunter Skills", "SKILL ARCHIVE", ["Review the skills unlocked for your current class."], []),
        "fa": ("مهارت‌های شکارچی", "آرشیو مهارت‌ها", ["مهارت‌های آزادشده برای کلاس فعلی خودت را ببین."], []),
    },
    "profile": {
        "en": ("Hunter Profile", "PLAYER RECORD", ["Your hunter identity and progression record."], []),
        "fa": ("پروفایل شکارچی", "پرونده بازیکن", ["اطلاعات هویتی و پیشرفت شکارچی تو."], []),
    },
    "status": {
        "en": ("Hunter Status", "PLAYER ATTRIBUTES", ["Health, mana, level and combat attributes."], []),
        "fa": ("وضعیت شکارچی", "ویژگی‌های بازیکن", ["سلامتی، مانا، سطح و ویژگی‌های مبارزه."], []),
    },
}

async def send_holo_panel(target_message, context, panel_key, user_id):
    panel = PANEL_CONTENT[panel_key]
    lang = context.user_data.setdefault("panel_languages", {}).get(panel_key, "en")
    title, subtitle, lines, actions = panel[lang]
    rows = []
    for i in range(0, len(actions), 2):
        rows.append([InlineKeyboardButton(label, callback_data=cb) for label, cb in actions[i:i+2]])
    rows.append([InlineKeyboardButton("🇮🇷 فارسی" if lang == "en" else "🇬🇧 English", callback_data=f"panel_lang_{panel_key}_{'fa' if lang == 'en' else 'en'}")])
    rows.append([InlineKeyboardButton("⬅️ Main Menu" if lang == "en" else "⬅️ منوی اصلی", callback_data="menu_home")])
    photo = render_system_card(title, subtitle, lines)
    await target_message.reply_photo(photo=photo, caption=("SYSTEM PANEL" if lang == "en" else "پنل سیستم"), reply_markup=InlineKeyboardMarkup(rows))

async def panel_language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q.message or q.message.chat.type != "private" or q.from_user.id != q.message.chat.id:
        await q.answer("این پنل متعلق به صاحب آن است.", show_alert=True); return
    _, _, key, lang = q.data.split("_", 3)
    if key not in PANEL_CONTENT or lang not in ("fa", "en"):
        await q.answer("درخواست نامعتبر است.", show_alert=True); return
    context.user_data.setdefault("panel_languages", {})[key] = lang
    await q.answer("زبان پنل تغییر کرد.")
    if key == "profile":
        await show_profile(update, context)
    elif key == "status":
        await show_status(update, context)
    else:
        await send_holo_panel(q.message, context, key, q.from_user.id)

async def panel_action_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    if not q.message or q.message.chat.type != "private" or q.from_user.id != q.message.chat.id:
        await q.answer("این پنل متعلق به صاحب آن است.", show_alert=True); return
    # Actions that are already implemented by their owning modules keep their native handlers.
    if q.data == "daily_open":
        await q.answer(); await q.message.reply_text("/daily")
    elif q.data == "dungeon_enter_menu":
        await q.answer(); await q.message.reply_text("/gates")
    elif q.data == "protection_menu":
        await q.answer(); await q.message.reply_text("/protection")
    else:
        await q.answer("این عملیات از پنل مربوطه اجرا می‌شود.")

# =========================================================
# MENU CALLBACK
# =========================================================

async def menu_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if not query.message or query.message.chat.type != "private":
        await query.answer()
        return

    if query.from_user.id != query.message.chat.id:
        await query.answer(
            "این منو متعلق به شخص دیگری است.",
            show_alert=True
        )
        return

    await query.answer()
    action = query.data

    if action == "menu_home":
        # Photo cards cannot be converted into text with edit_message_text.
        if query.message.photo:
            await query.message.delete()
            await query.message.chat.send_message(
                "⚔️ MAIN MENU",
                reply_markup=main_menu_keyboard()
            )
        else:
            await query.edit_message_text(
                "⚔️ MAIN MENU",
                reply_markup=main_menu_keyboard()
            )
        return

    if action == "menu_profile":
        await show_profile(update, context)
        return

    if action == "menu_status":
        await show_status(update, context)
        return

    if action == "menu_skills":
        await send_holo_panel(query.message, context, "skills", query.from_user.id)
        return

    if action == "menu_battle":
        await send_holo_panel(query.message, context, "battle", query.from_user.id)
        return

    if action == "menu_dungeon":
        await send_holo_panel(query.message, context, "dungeon", query.from_user.id)
        return

    if action == "menu_shadows":
        await send_holo_panel(query.message, context, "shadows", query.from_user.id)
        return

    if action == "menu_inventory":
        await inventory_command(update, context)
        return

    if action == "menu_shop":
        await shop_command(update, context)
        return

    if action == "menu_awakening":
        await send_holo_panel(query.message, context, "awakening", query.from_user.id)
        return

    if action == "menu_upgrade":
        await send_holo_panel(query.message, context, "upgrade", query.from_user.id)
        return

    if action == "menu_daily":
        await send_holo_panel(query.message, context, "daily", query.from_user.id)
        return

    if action == "menu_protection":
        await send_holo_panel(query.message, context, "protection", query.from_user.id)
        return


# =========================================================
# RANKED INFO
# =========================================================

async def ranked_info_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if not query.message or query.message.chat.type != "private":
        await query.answer()
        return

    if query.from_user.id != query.message.chat.id:
        await query.answer(
            "این منو متعلق به شخص دیگری است.",
            show_alert=True
        )
        return

    await query.answer()
    await query.edit_message_text(
        "🏆 RANKED MATCH\n\n"
        "برای ورود به صف مسابقه:\n"
        "/ranked\n\n"
        "برای مشاهده رتبه:\n"
        "/rank\n\n"
        "برای لغو جستجو:\n"
        "/rankcancel",
        reply_markup=back_keyboard()
    )


# =========================================================
# HELP
# =========================================================

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    text = (
        "📖 SHADOW LEGACY HELP\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "🔹 /start - شروع بازی\n"
        "🔹 /stats - وضعیت و ارتقای ویژگی‌ها\n"
        "🔹 /daily - مأموریت‌های روزانه\n"
        "🔹 /training - تمرین\n"
        "🔹 /awakening - بیداری\n"
        "🔹 /protection - محافظت رتبه\n"
        "🔹 /shop - فروشگاه\n"
        "🔹 /inventory - کیف آیتم‌ها\n"
        "🔹 /card profile - کارت پروفایل\n"
        "🔹 /card status - کارت وضعیت\n\n"
        "⚔️ BATTLE\n"
        "🔹 /duel - شروع دوئل دوستانه با Reply\n"
        "🔹 /ranked - ورود به مسابقه رتبه‌ای\n"
        "🔹 /rank - مشاهده رتبه\n"
        "🔹 /rankcancel - لغو جستجوی مسابقه\n\n"
        "🏰 DUNGEON\n"
        "🔹 /gates - مشاهده دروازه‌ها\n"
        "🔹 /dungeon - ورود به دروازه\n\n"
        "🌑 SHADOWS\n"
        "🔹 /shadows - مشاهده ارتش سایه‌ها\n"
        "🔹 /shadowinfo - اطلاعات سایه‌ها\n\n"
        "👑 WORLD BOSS\n"
        "🔹 /worldboss - وضعیت باس جهانی\n"
        "🔹 /wbattack - حمله به باس\n\n"
        "🌍 HUNTER LIFE\n"
        "🔹 /hunt - شکار هیولا (هر ۵ دقیقه)\n"
        "🔹 /explore - اکتشاف (هر ۱۰ دقیقه)\n"
        "🔹 /event - رویداد تصادفی (هر ۱۵ دقیقه)\n"
        "🔹 /craft - ساخت آیتم\n"
        "🔹 /achievements - دستاوردها\n"
        "🔹 /market - بازار بازیکنان\n"
    )

    await update.message.reply_text(text)


# =========================================================
# PRIVATE MENU PROTECTION
# =========================================================

async def reject_group_menu(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_chat.type != "private":
        await update.message.reply_text(
            "⚠️ منوی اصلی بازی فقط در گفتگوی خصوصی قابل استفاده است."
        )


# =========================================================
# APPLICATION SETUP
# =========================================================

def setup_application(application: Application):

    # Database
    db.init_db()

    # Core systems
    init_progression_db()
    init_combat_db()

    # Awakening and progression-related systems
    setup_awakening(application)
    setup_stats(application)

    # Player systems
    setup_training(application)
    setup_daily_quests(application)
    setup_protection_ui(application)

    # Combat systems
    setup_pvp(application)
    setup_ranked(application)
    setup_ranked_season(application)

    # World systems
    setup_dungeon(application)
    setup_shadows(application)
    setup_world_boss(application)

    # Shop, Inventory and image cards
    setup_shop_cards(application)
    setup_hunter_life(application)

    # Main commands
    application.add_handler(
        CommandHandler("start", start_command)
    )

    application.add_handler(
        CommandHandler("help", help_command)
    )

    # Main menu callbacks
    application.add_handler(
        CallbackQueryHandler(
            menu_callback,
            pattern=r"^menu_"
        )
    )

    application.add_handler(
        CallbackQueryHandler(
            ranked_info_callback,
            pattern=r"^ranked_info$"
        )
    )

    application.add_handler(CallbackQueryHandler(panel_language_callback, pattern=r"^panel_lang_(battle|dungeon|shadows|awakening|upgrade|daily|protection|life|skills|profile|status)_(fa|en)$"))
    application.add_handler(CallbackQueryHandler(panel_action_callback, pattern=r"^(daily_open|dungeon_enter_menu|protection_menu)$"))


# =========================================================
# MAIN
# =========================================================

def main():
    if not config.BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN در متغیرهای Railway تنظیم نشده است."
        )

    application = (
        Application.builder()
        .token(config.BOT_TOKEN)
        .build()
    )

    setup_application(application)

    logger.info(
        "SOLO LEVELING: SHADOW LEGACY started."
    )

    application.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
