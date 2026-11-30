"""Optional hunter-life systems for SOLO LEVELING: SHADOW LEGACY.
All rewards and cooldowns are stored in SQLite; each command is private-chat only.
"""
import random
import time
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
import database as db
from system_cards import render_system_card
from progression import add_xp, get_player_skills

MONSTERS = [
    ("Goblin Scout", "E", 18, 12, 18),
    ("Fanged Wolf", "E", 24, 16, 22),
    ("Steel-armored Orc", "D", 38, 25, 32),
    ("Ice Bear", "C", 55, 38, 48),
    ("Demon Knight", "B", 82, 58, 72),
]
ZONES = ["شهر متروکه", "جنگل یخ‌زده", "قلعه شیاطین", "قلمرو سایه‌ها", "منطقه قرمز"]
EVENTS = [
    ("تاجر مرموز", "یک تاجر دوره‌گرد پیدایش شده؛ ۲۰ سکه به تو داد.", 20, 0),
    ("صندوق پنهان", "یک صندوق قدیمی پیدا کردی؛ ۱ کریستال به دست آوردی.", 0, 1),
    ("شکارچی زخمی", "به شکارچی کمک کردی؛ ۱۵ تجربه گرفتی.", 0, 0),
    ("هیولای فراری", "رد یک هیولای فراری را پیدا کردی؛ ۱۰ سکه گرفتی.", 10, 0),
]
RECIPES = {
    "health_potion": {"label": "معجون سلامتی", "cost": {"Herb": 2}, "gold": 15, "type": "potion"},
    "mana_potion": {"label": "معجون مانا", "cost": {"Crystal Shard": 2}, "gold": 15, "type": "potion"},
    "shadow_crystal": {"label": "کریستال سایه", "cost": {"Monster Core": 3}, "gold": 40, "type": "material"},
}


def init_hunter_life_db():
    with db.connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS life_cooldowns(user_id INTEGER, action TEXT, until_ts INTEGER, PRIMARY KEY(user_id,action));
        CREATE TABLE IF NOT EXISTS life_achievements(user_id INTEGER, code TEXT, unlocked_at INTEGER DEFAULT (strftime('%s','now')), PRIMARY KEY(user_id,code));
        CREATE TABLE IF NOT EXISTS market_listings(id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL, item_name TEXT NOT NULL, quantity INTEGER NOT NULL, price INTEGER NOT NULL, created_at INTEGER DEFAULT (strftime('%s','now')));
        CREATE TABLE IF NOT EXISTS life_stats(user_id INTEGER PRIMARY KEY, hunts INTEGER DEFAULT 0, explorations INTEGER DEFAULT 0, crafts INTEGER DEFAULT 0, events INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS life_encounters(user_id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL, monster_name TEXT NOT NULL, rank TEXT NOT NULL, level INTEGER NOT NULL, hp INTEGER NOT NULL, max_hp INTEGER NOT NULL, attack INTEGER NOT NULL, xp_reward INTEGER NOT NULL, gold_reward INTEGER NOT NULL, created_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS group_encounters(chat_id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL, creator_id INTEGER NOT NULL, monster_name TEXT NOT NULL, rank TEXT NOT NULL, level INTEGER NOT NULL, hp INTEGER NOT NULL, max_hp INTEGER NOT NULL, attack INTEGER NOT NULL, xp_reward INTEGER NOT NULL, gold_reward INTEGER NOT NULL, created_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS group_encounter_members(chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, joined_at INTEGER NOT NULL, PRIMARY KEY(chat_id,user_id));
        CREATE TABLE IF NOT EXISTS life_event_choices(user_id INTEGER PRIMARY KEY, title TEXT NOT NULL, safe_gold INTEGER NOT NULL, risk_gold INTEGER NOT NULL, risk_xp INTEGER NOT NULL, created_at INTEGER NOT NULL);
        """)


def _private(update):
    return update.effective_chat and update.effective_chat.type == "private"


def _player(uid):
    return db.get_player(uid)


def _cooldown(con, uid, action, seconds):
    now = int(time.time())
    row = con.execute("SELECT until_ts FROM life_cooldowns WHERE user_id=? AND action=?", (uid, action)).fetchone()
    if row and row[0] > now:
        return row[0] - now
    con.execute("INSERT INTO life_cooldowns(user_id,action,until_ts) VALUES(?,?,?) ON CONFLICT(user_id,action) DO UPDATE SET until_ts=excluded.until_ts", (uid, action, now + seconds))
    return 0


def _achievement(con, uid, code, title):
    cur = con.execute("INSERT OR IGNORE INTO life_achievements(user_id,code) VALUES(?,?)", (uid, code))
    return bool(cur.rowcount), title


def _add_item(con, uid, name, item_type, quantity):
    row = con.execute(
        "SELECT id FROM inventory WHERE user_id=? AND item_name=? AND item_type=? ORDER BY id LIMIT 1",
        (uid, name, item_type),
    ).fetchone()
    if row:
        con.execute("UPDATE inventory SET quantity=quantity+? WHERE id=?", (quantity, row['id']))
    else:
        con.execute("INSERT INTO inventory(user_id,item_name,item_type,quantity) VALUES(?,?,?,?)",
                    (uid, name, item_type, quantity))


async def hunt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat and update.effective_chat.type != "private":
        await start_group_hunt(update, context)
        return
    uid=update.effective_user.id
    player=_player(uid)
    if not player:
        await update.effective_message.reply_text("ابتدا /start را بزن."); return
    with db.connect() as con:
        active=con.execute("SELECT * FROM life_encounters WHERE user_id=?",(uid,)).fetchone()
        if active:
            await update.effective_message.reply_text(f"نبرد فعالی با {active['monster_name']} داری. به پیام نبرد Reply بزن و attack یا نام مهارتت را بفرست."); return
        hp=con.execute("SELECT hp,level,power FROM players WHERE user_id=?",(uid,)).fetchone()
        if not hp or hp['hp']<=0:
            await update.effective_message.reply_text("سلامتی‌ات کافی نیست؛ اول HP را بازیابی کن."); return
        wait=_cooldown(con,uid,"hunt",300)
        if wait:
            await update.effective_message.reply_text(f"برای شکار بعدی {wait//60} دقیقه و {wait%60} ثانیه صبر کن."); return
        level=max(1,int(hp['level'] or 1)); power=max(1,int(hp['power'] or 1))
        monster,_,_,_,_=random.choice(MONSTERS)
        ml=max(1,level+random.randint(-1,2)); rank='E' if ml<6 else 'D' if ml<11 else 'C' if ml<21 else 'B' if ml<36 else 'A' if ml<56 else 'S'
        maxhp=75+ml*19+power//3; attack=4+ml*2+power//30
        xp=12+ml*5; gold=8+ml*3
    msg=await update.effective_message.reply_text(
        f"⚔️ MONSTER ENCOUNTER\n\n{monster} [{rank}]\nLevel: {ml}\nHP: {maxhp}/{maxhp}\n\n"
        "برای حمله، به همین پیام Reply کن و بنویس attack یا نام یکی از مهارت‌هایت. برای دفاع بنویس guard."
    )
    with db.connect() as con:
        con.execute("INSERT OR REPLACE INTO life_encounters(user_id,message_id,monster_name,rank,level,hp,max_hp,attack,xp_reward,gold_reward,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(uid,msg.message_id,monster,rank,ml,maxhp,maxhp,attack,xp,gold,int(time.time())))


async def start_group_hunt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start one shared monster encounter in a group. Players act by replying to its card."""
    chat = update.effective_chat
    uid = update.effective_user.id
    player = _player(uid)
    if not player:
        await update.effective_message.reply_text("برای ساخت شخصیت، ابتدا در گفتگوی خصوصی ربات /start را اجرا کن.")
        return
    with db.connect() as con:
        existing = con.execute("SELECT * FROM group_encounters WHERE chat_id=?", (chat.id,)).fetchone()
        if existing:
            await update.effective_message.reply_text("در این گروه یک شکار فعال وجود دارد؛ برای شرکت به کارت نبرد Reply بزن.")
            return
        row = con.execute("SELECT level,power FROM players WHERE user_id=?", (uid,)).fetchone()
        level = max(1, int(row['level'] or 1)); power = max(1, int(row['power'] or 1))
        monster, _, _, _, _ = random.choice(MONSTERS)
        ml = max(1, level + random.randint(-1, 2))
        rank = 'E' if ml < 6 else 'D' if ml < 11 else 'C' if ml < 21 else 'B' if ml < 36 else 'A' if ml < 56 else 'S'
        maxhp = 100 + ml * 24 + power // 2
        attack = 4 + ml * 2 + power // 35
        xp = 15 + ml * 6; gold = 10 + ml * 3
    card = ("╔═══════ ⚔️ BATTLE ═══════╗\n"
            f"       {monster.upper()}\n          RANK {rank}\n"
            "╠════════════════════════╣\n"
            f"  HUNTER          MONSTER\n  LV.{level:<8}     LV.{ml}\n"
            f"  HP {player['hp']}/{player['max_hp']}       ███████░░\n"
            f"  MONSTER HP {maxhp}/{maxhp}\n"
            "╠════════════════════════╣\n"
            "  برای شرکت، به همین پیام Reply کن و نام مهارت یا attack/guard را بفرست.\n"
            "╚════════════════════════╝")
    msg = await update.effective_message.reply_text(card)
    with db.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        con.execute("INSERT INTO group_encounters(chat_id,message_id,creator_id,monster_name,rank,level,hp,max_hp,attack,xp_reward,gold_reward,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (chat.id,msg.message_id,uid,monster,rank,ml,maxhp,maxhp,attack,xp,gold,int(time.time())))
        con.execute("INSERT OR IGNORE INTO group_encounter_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(chat.id,uid,int(time.time())))


async def group_hunt_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.effective_message
    if not m or not m.reply_to_message or not update.effective_chat or update.effective_chat.type == 'private':
        return False
    uid = update.effective_user.id; chat_id = update.effective_chat.id
    move = (m.text or '').strip().lower()
    with db.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        enc = con.execute("SELECT * FROM group_encounters WHERE chat_id=? AND message_id=?",(chat_id,m.reply_to_message.message_id)).fetchone()
        if not enc: return False
        player = con.execute("SELECT * FROM players WHERE user_id=?",(uid,)).fetchone()
        if not player:
            await m.reply_text("برای شرکت، ابتدا در گفتگوی خصوصی ربات /start را اجرا کن."); return True
        con.execute("INSERT OR IGNORE INTO group_encounter_members(chat_id,user_id,joined_at) VALUES(?,?,?)",(chat_id,uid,int(time.time())))
        skill = None
        if move not in ('guard','دفاع','block','attack','basic strike','حمله'):
            skill = con.execute("SELECT skill_name,damage FROM player_skills WHERE user_id=? AND LOWER(skill_name)=?",(uid,move)).fetchone()
            if not skill:
                await m.reply_text("مهارت معتبر نیست؛ attack، guard یا نام دقیق مهارتت را Reply کن."); return True
        if move in ('guard','دفاع','block'):
            damage = 0; received = max(1,int(enc['attack']*0.25))
        else:
            damage = max(8,int(skill['damage'] if skill else 10)+int(enc['level']*0.7))
            received = int(enc['attack']*random.uniform(.35,.7))
        remaining = max(0,int(enc['hp'])-damage)
        new_hp = max(0,int(player['hp'])-received)
        con.execute("UPDATE players SET hp=? WHERE user_id=?",(new_hp,uid))
        if remaining <= 0:
            members = con.execute("SELECT user_id FROM group_encounter_members WHERE chat_id=?",(chat_id,)).fetchall()
            con.execute("DELETE FROM group_encounters WHERE chat_id=?",(chat_id,))
            con.execute("DELETE FROM group_encounter_members WHERE chat_id=?",(chat_id,))
            for member in members:
                mid = member['user_id']
                con.execute("UPDATE players SET gold=gold+?,kills=kills+1 WHERE user_id=?",(enc['gold_reward'],mid))
                _add_item(con,mid,'Monster Core','material',1)
                known=con.execute("SELECT id FROM monsters WHERE user_id=? AND monster_name=? LIMIT 1",(mid,enc['monster_name'])).fetchone()
                if known: con.execute("UPDATE monsters SET quantity=quantity+1 WHERE id=?",(known['id'],))
                else: con.execute("INSERT INTO monsters(user_id,monster_name,quantity) VALUES(?,?,1)",(mid,enc['monster_name']))
        else:
            con.execute("UPDATE group_encounters SET hp=? WHERE chat_id=?",(remaining,chat_id))
    if remaining <= 0:
        for member in members: add_xp(member['user_id'],int(enc['xp_reward']))
        await context.bot.edit_message_text(chat_id=chat_id,message_id=enc['message_id'],text=f"╔══════ ⚔️ BATTLE CLEAR ══════╗\n{enc['monster_name']} شکست خورد!\nپاداش هر شرکت‌کننده: +{enc['xp_reward']} XP | +{enc['gold_reward']} Gold | Monster Core ×1\n╚══════════════════════════╝")
        await m.reply_text("🏆 شکار گروهی با موفقیت تمام شد!")
    else:
        try:
            await context.bot.edit_message_text(chat_id=chat_id,message_id=enc['message_id'],text=f"⚔️ GROUP BATTLE\n{enc['monster_name']} [{enc['rank']}]\nHP هیولا: {remaining}/{enc['max_hp']}\nآخرین حرکت: {m.from_user.first_name} — {move}\nبرای حرکت بعدی به همین کارت Reply کنید.")
        except Exception: pass
        await m.reply_text(f"آسیب: {damage} | آسیب دریافتی: {received} | HP شخصی: {new_hp}/{player['max_hp']}")
        if new_hp <= 0: await m.reply_text("شکارچی از نبرد خارج شد؛ بقیه اعضا می‌توانند ادامه دهند.")
    return True


async def hunt_reply_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await group_hunt_reply(update, context):
        return
    m=update.effective_message
    if not m or not m.reply_to_message or not _private(update): return
    uid=update.effective_user.id
    with db.connect() as con:
        enc=con.execute("SELECT * FROM life_encounters WHERE user_id=? AND message_id=?",(uid,m.reply_to_message.message_id)).fetchone()
        if not enc: return
        player=con.execute("SELECT hp,max_hp,mp FROM players WHERE user_id=?",(uid,)).fetchone()
        if not player: return
        move=(m.text or '').strip().lower()
        if move in ('guard','دفاع','block'):
            damage=max(1,int(enc['attack']*0.25)); player_damage=max(1,int(enc['attack']*0.35))
        else:
            skills=con.execute("SELECT skill_name,damage,skill_type FROM player_skills WHERE user_id=?",(uid,)).fetchall()
            skill=next((x for x in skills if x['skill_name'].lower()==move),None)
            if move not in ('attack','basic strike','حمله') and not skill:
                await m.reply_text('مهارت معتبر نیست. attack، guard یا نام دقیق مهارتت را بفرست.'); return
            damage=max(8,int(skill['damage'] if skill else 10)+int(enc['level']*0.7))
            player_damage=int(enc['attack']*random.uniform(.65,1.0))
        left=max(0,int(enc['hp'])-damage)
        newhp=max(0,int(player['hp'])-player_damage)
        con.execute("UPDATE players SET hp=? WHERE user_id=?",(newhp,uid))
        if left<=0:
            con.execute("DELETE FROM life_encounters WHERE user_id=?",(uid,))
            con.execute("INSERT OR IGNORE INTO life_stats(user_id) VALUES(?)",(uid,))
            con.execute("UPDATE life_stats SET hunts=hunts+1 WHERE user_id=?",(uid,))
            _add_item(con,uid,'Monster Core','material',1)
            known=con.execute("SELECT id FROM monsters WHERE user_id=? AND monster_name=? LIMIT 1",(uid,enc['monster_name'])).fetchone()
            if known:
                con.execute("UPDATE monsters SET quantity=quantity+1 WHERE id=?",(known['id'],))
            else:
                con.execute("INSERT INTO monsters(user_id,monster_name,quantity) VALUES(?,?,1)",(uid,enc['monster_name']))
            con.execute("UPDATE players SET gold=gold+?,kills=kills+1 WHERE user_id=?",(enc['gold_reward'],uid))
        else:
            con.execute("UPDATE life_encounters SET hp=? WHERE user_id=?",(left,uid))
    if left<=0:
        add_xp(uid,int(enc['xp_reward']))
        await m.reply_text(f"🏆 پیروزی! {enc['monster_name']} شکست خورد.\nآسیب واردشده: {damage}\nXP: +{enc['xp_reward']} | Gold: +{enc['gold_reward']}\nMonster Core: +1")
    else:
        suffix = "\nشکست خوردی؛ شکار پایان یافت." if newhp<=0 else "\nبرای حرکت بعدی دوباره به پیام نبرد Reply کن."
        await m.reply_text(f"⚔️ نوبت بعد\nآسیب تو: {damage}\nHP هیولا: {left}/{enc['max_hp']}\nآسیب دریافتی: {player_damage}\nHP تو: {newhp}/{player['max_hp']}" + suffix)
        if newhp<=0:
            with db.connect() as con: con.execute("DELETE FROM life_encounters WHERE user_id=?",(uid,))


async def explore(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _private(update):
        await update.effective_message.reply_text("اکتشاف فقط در گفتگوی خصوصی فعال است."); return
    uid=update.effective_user.id
    if not _player(uid): await update.effective_message.reply_text("ابتدا /start را بزن."); return
    zone=random.choice(ZONES)
    with db.connect() as con:
        wait=_cooldown(con,uid,"explore",600)
        if wait:
            await update.effective_message.reply_text(f"⏳ {wait//60} دقیقه تا اکتشاف بعدی."); return
        reward=random.choice([("Herb","material"),("Crystal Shard","material"),("Monster Core","material")])
        _add_item(con, uid, reward[0], reward[1], 1)
        con.execute("INSERT OR IGNORE INTO life_stats(user_id) VALUES(?)",(uid,))
        con.execute("UPDATE life_stats SET explorations=explorations+1 WHERE user_id=?",(uid,))
        unlocked,title=_achievement(con,uid,"first_explore","جهان‌گرد")
    msg=f"🧭 منطقه: {zone}\n🎒 پیدا کردی: {reward[0]} ×1"
    if unlocked: msg+=f"\n🏅 دستاورد: {title}"
    await update.effective_message.reply_photo(
        photo=render_system_card("اکتشاف", "EXPLORATION • گزارش منطقه", msg.splitlines()),
        caption="🧭 گزارش اکتشاف ثبت شد.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ زندگی شکارچی", callback_data="menu_life")], [InlineKeyboardButton("🏠 منوی اصلی", callback_data="menu_home")]]) if update.callback_query else None
    )


async def random_event(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _private(update): await update.effective_message.reply_text("رویدادها فقط در گفتگوی خصوصی فعال‌اند."); return
    uid=update.effective_user.id
    if not _player(uid): await update.effective_message.reply_text("ابتدا /start را بزن."); return
    with db.connect() as con:
        wait=_cooldown(con,uid,"event",900)
        if wait: await update.effective_message.reply_text(f"رویداد بعدی {wait//60} دقیقه دیگر فعال می‌شود."); return
        title=random.choice(["صندوق مهروموم‌شده","شکارچی گرفتار","کاروان مرموز","شکاف ناپایدار"])
        con.execute("INSERT OR REPLACE INTO life_event_choices(user_id,title,safe_gold,risk_gold,risk_xp,created_at) VALUES(?,?,?,?,?,?)",(uid,title,12,35,30,int(time.time())))
    await update.effective_message.reply_text(f"🎲 رویداد ویژه: {title}\nدو راه داری: مسیر امن با پاداش کم، یا مسیر خطرناک با شانس پاداش بیشتر. انتخاب کن.",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("مسیر امن",callback_data="life_event_safe"),InlineKeyboardButton("مسیر خطرناک",callback_data="life_event_risk")]]))


async def event_choice_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; uid=q.from_user.id
    if not q.message or q.message.chat.type!='private' or q.message.chat.id!=uid:
        await q.answer("این رویداد متعلق به شما نیست.",show_alert=True); return
    with db.connect() as con:
        ev=con.execute("SELECT * FROM life_event_choices WHERE user_id=?",(uid,)).fetchone()
        if not ev:
            await q.answer("این رویداد منقضی شده است.",show_alert=True); return
        risk=q.data.endswith('_risk'); success=(not risk) or random.random()<0.55
        gold=int(ev['risk_gold'] if success and risk else ev['safe_gold'] if not risk else 0)
        xp=int(ev['risk_xp'] if success and risk else 8 if not risk else 0)
        con.execute("UPDATE players SET gold=gold+? WHERE user_id=?",(gold,uid))
        con.execute("INSERT OR IGNORE INTO life_stats(user_id) VALUES(?)",(uid,))
        con.execute("UPDATE life_stats SET events=events+1 WHERE user_id=?",(uid,))
        con.execute("DELETE FROM life_event_choices WHERE user_id=?",(uid,))
    if xp: add_xp(uid,xp)
    await q.answer("نتیجه رویداد ثبت شد.")
    await q.edit_message_text(f"رویداد: {ev['title']}\nنتیجه: {'موفقیت‌آمیز' if success else 'ناموفق'}\nGold: +{gold}\nXP: +{xp}")


def craft_panel_text(language="fa"):
    if language == "en":
        return (
            "🛠 CRAFTING WORKSHOP\n\n"
            "Choose an item to craft. Materials and coins are deducted only after all requirements are verified.\n\n"
            "🧪 Health Potion\n   Herb ×2  +  15 Gold\n\n"
            "🔷 Mana Potion\n   Crystal Shard ×2  +  15 Gold\n\n"
            "🌑 Shadow Crystal\n   Monster Core ×3  +  40 Gold\n\n"
            "Select a recipe below:"
        )
    return (
        "🛠 کارگاه ساخت‌وساز\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "برای ساخت، یکی از دستورها را انتخاب کن. مواد و سکه فقط پس از بررسی کامل موجودی کم می‌شوند.\n\n"
        "🧪 معجون سلامتی\n   🌿 گیاه ×۲  +  🪙 ۱۵ سکه\n\n"
        "🔷 معجون مانا\n   💎 تکه کریستال ×۲  +  🪙 ۱۵ سکه\n\n"
        "🌑 کریستال سایه\n   🧩 هسته هیولا ×۳  +  🪙 ۴۰ سکه\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "یکی از دستورهای ساخت را انتخاب کن:"
    )


def craft_keyboard(language="fa"):
    labels = {
        "health_potion": "🧪 معجون سلامتی" if language == "fa" else "🧪 Health Potion",
        "mana_potion": "🔷 معجون مانا" if language == "fa" else "🔷 Mana Potion",
        "shadow_crystal": "🌑 کریستال سایه" if language == "fa" else "🌑 Shadow Crystal",
    }
    lang_label = "🇬🇧 English" if language == "fa" else "🇮🇷 فارسی"
    back_label = "⬅️ زندگی شکارچی" if language == "fa" else "⬅️ Hunter Life"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(labels["health_potion"], callback_data="life_craft_make:health_potion")],
        [InlineKeyboardButton(labels["mana_potion"], callback_data="life_craft_make:mana_potion")],
        [InlineKeyboardButton(labels["shadow_crystal"], callback_data="life_craft_make:shadow_crystal")],
        [InlineKeyboardButton(lang_label, callback_data="life_craft_lang")],
        [InlineKeyboardButton(back_label, callback_data="menu_life"), InlineKeyboardButton("🏠 منوی اصلی" if language == "fa" else "🏠 Main Menu", callback_data="menu_home")],
    ])


async def craft(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _private(update):
        await update.effective_message.reply_text("ساخت آیتم فقط در گفتگوی خصوصی فعال است."); return
    uid=update.effective_user.id
    if not _player(uid):
        await update.effective_message.reply_text("ابتدا /start را بزن."); return
    if not context.args:
        lang = context.user_data.get("craft_language", "fa")
        await update.effective_message.reply_text(craft_panel_text(lang), reply_markup=craft_keyboard(lang))
        return
    key=context.args[0].lower(); recipe=RECIPES.get(key)
    if not recipe:
        await update.effective_message.reply_text("این دستور ساخت وجود ندارد."); return
    result = await _craft_item(uid, key)
    await update.effective_message.reply_text(result)


async def _craft_item(uid, key):
    recipe = RECIPES.get(key)
    if not recipe:
        return "این دستور ساخت وجود ندارد."
    with db.connect() as con:
        con.execute("BEGIN IMMEDIATE")
        player = con.execute("SELECT gold FROM players WHERE user_id=?", (uid,)).fetchone()
        if not player:
            return "شخصیت پیدا نشد. ابتدا /start را بزن."
        if player["gold"] < recipe["gold"]:
            return f"🪙 سکه کافی نداری. نیاز: {recipe['gold']} سکه."
        for item, qty in recipe["cost"].items():
            available = con.execute(
                "SELECT COALESCE(SUM(quantity),0) AS total FROM inventory WHERE user_id=? AND item_name=?",
                (uid, item),
            ).fetchone()["total"]
            if available < qty:
                return f"❌ مواد کافی نیست: {item} ×{qty} | موجودی: {available}"
        con.execute("UPDATE players SET gold=gold-? WHERE user_id=?", (recipe["gold"], uid))
        for item, qty in recipe["cost"].items():
            remaining = qty
            rows = con.execute(
                "SELECT id, quantity FROM inventory WHERE user_id=? AND item_name=? AND quantity>0 ORDER BY id",
                (uid, item),
            ).fetchall()
            for row in rows:
                take = min(remaining, row["quantity"])
                con.execute("UPDATE inventory SET quantity=quantity-? WHERE id=?", (take, row["id"]))
                remaining -= take
                if remaining == 0:
                    break
        _add_item(con, uid, recipe["label"], recipe["type"], 1)
        con.execute("DELETE FROM inventory WHERE user_id=? AND quantity<=0", (uid,))
        con.execute("INSERT OR IGNORE INTO life_stats(user_id) VALUES(?)", (uid,))
        con.execute("UPDATE life_stats SET crafts=crafts+1 WHERE user_id=?", (uid,))
        unlocked, title = _achievement(con, uid, "first_craft", "استاد ساخت‌وساز")
    result = f"✅ {recipe['label']} ساخته شد."
    if unlocked:
        result += f"\n🏅 دستاورد جدید: {title}"
    return result


async def craft_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q.message or q.message.chat.type != "private" or q.from_user.id != q.message.chat.id:
        await q.answer("این پنل متعلق به صاحب آن است.", show_alert=True)
        return
    await q.answer()
    language = context.user_data.get("craft_language", "fa")
    if q.data == "life_craft_lang":
        language = "en" if language == "fa" else "fa"
        context.user_data["craft_language"] = language
        await q.edit_message_text(craft_panel_text(language), reply_markup=craft_keyboard(language))
        return
    key = q.data.split(":", 1)[1]
    result = await _craft_item(q.from_user.id, key)
    prefix = "Craft result" if language == "en" else "نتیجه ساخت"
    await q.message.reply_text(f"{prefix}:\n{result}", reply_markup=craft_keyboard(language))


async def achievements(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _private(update): await update.effective_message.reply_text("دستاوردها در گفتگوی خصوصی نمایش داده می‌شوند."); return
    uid=update.effective_user.id
    if not _player(uid): await update.effective_message.reply_text("ابتدا /start را بزن."); return
    with db.connect() as con:
        rows=con.execute("SELECT code,unlocked_at FROM life_achievements WHERE user_id=? ORDER BY unlocked_at",(uid,)).fetchall()
        stats=con.execute("SELECT hunts,explorations,crafts,events FROM life_stats WHERE user_id=?",(uid,)).fetchone()
    names={"first_hunt":"اولین شکار","first_explore":"جهان‌گرد","first_craft":"استاد ساخت‌وساز"}
    text="🏅 دستاوردهای شکارچی\n"+"\n".join("• "+names.get(r['code'],r['code']) for r in rows) if rows else "🏅 هنوز دستاوردی آزاد نکرده‌ای."
    if stats: text+=f"\n\n⚔️ شکار: {stats[0]} | 🧭 اکتشاف: {stats[1]}\n🛠 ساخت: {stats[2]} | 🎲 رویداد: {stats[3]}"
    await update.effective_message.reply_text(text)


async def market(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _private(update): await update.effective_message.reply_text("بازار فقط در گفتگوی خصوصی فعال است."); return
    uid=update.effective_user.id
    if not _player(uid): await update.effective_message.reply_text("ابتدا /start را بزن."); return
    if not context.args:
        with db.connect() as con: rows=con.execute("SELECT id,item_name,quantity,price,seller_id FROM market_listings ORDER BY id DESC LIMIT 15").fetchall()
        if not rows: text="🏪 بازار بازیکنان خالی است. برای فروش: /market sell نام_آیتم تعداد قیمت"
        else: text="🏪 بازار بازیکنان\n"+"\n".join(f"#{r['id']} {r['item_name']} ×{r['quantity']} — {r['price']} سکه | فروشنده {r['seller_id']}" for r in rows)+"\n\nخرید: /market buy شماره"
        await update.effective_message.reply_text(text); return
    if context.args[0]=="sell" and len(context.args)>=4:
        item=" ".join(context.args[1:-2]);
        try: qty,price=int(context.args[-2]),int(context.args[-1])
        except ValueError: await update.effective_message.reply_text("تعداد و قیمت باید عدد باشند."); return
        if qty<1 or price<1 or price>1000000: await update.effective_message.reply_text("تعداد یا قیمت نامعتبر است."); return
        with db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            row=con.execute("SELECT quantity,id FROM inventory WHERE user_id=? AND item_name=? ORDER BY id LIMIT 1",(uid,item)).fetchone()
            if not row or row[0]<qty: await update.effective_message.reply_text("آیتم کافی در کیف نداری."); return
            changed=con.execute("UPDATE inventory SET quantity=quantity-? WHERE id=? AND quantity>=?",(qty,uid if False else row['id'],qty)).rowcount
            if changed != 1:
                await update.effective_message.reply_text("موجودی تغییر کرده؛ دوباره تلاش کن."); return
            con.execute("INSERT INTO market_listings(seller_id,item_name,quantity,price) VALUES(?,?,?,?)",(uid,item,qty,price))
        await update.effective_message.reply_text("✅ آیتمت در بازار ثبت شد."); return
    if context.args[0]=="buy" and len(context.args)==2:
        try: lid=int(context.args[1])
        except ValueError: await update.effective_message.reply_text("شماره آگهی نامعتبر است."); return
        with db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            row=con.execute("SELECT seller_id,item_name,quantity,price FROM market_listings WHERE id=?",(lid,)).fetchone()
            p=con.execute("SELECT gold FROM players WHERE user_id=?",(uid,)).fetchone()
            if not row: await update.effective_message.reply_text("این آگهی دیگر موجود نیست."); return
            if row['seller_id']==uid: await update.effective_message.reply_text("نمی‌توانی آگهی خودت را بخری."); return
            if not p or p[0]<row['price']: await update.effective_message.reply_text("سکه کافی نداری."); return
            con.execute("UPDATE players SET gold=gold-? WHERE user_id=?",(row['price'],uid))
            con.execute("UPDATE players SET gold=gold+? WHERE user_id=?",(row['price'],row['seller_id']))
            _add_item(con, uid, row['item_name'], "item", row['quantity'])
            deleted = con.execute("DELETE FROM market_listings WHERE id=?",(lid,)).rowcount
            if deleted != 1:
                raise RuntimeError("آگهی هم‌زمان خریداری شده است.")
        await update.effective_message.reply_text(f"✅ {row['item_name']} خریداری شد."); return
    await update.effective_message.reply_text("دستورها:\n/market\n/market sell نام_آیتم تعداد قیمت\n/market buy شماره")


async def life_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    if not q.message or q.message.chat.type!="private" or q.from_user.id!=q.message.chat.id:
        await q.answer("این منو متعلق به صاحب آن است.",show_alert=True); return
    await q.answer()
    lang=context.user_data.get("life_language", "fa")
    labels=( [("⚔️ Monster Hunt","life_hunt"),("🧭 Exploration","life_explore"),("🎲 Random Event","life_event"),("🛠 Craft","life_craft"),("🏅 Achievements","life_achievements"),("🏪 Player Market","life_market")] if lang=="en" else [("⚔️ شکار هیولا","life_hunt"),("🧭 اکتشاف","life_explore"),("🎲 رویداد","life_event"),("🛠 ساخت","life_craft"),("🏅 دستاوردها","life_achievements"),("🏪 بازار","life_market")])
    buttons=[[InlineKeyboardButton(label,callback_data=cb) for label,cb in labels[i:i+2]] for i in range(0,len(labels),2)]
    buttons += [[InlineKeyboardButton("🇮🇷 فارسی / 🇬🇧 English",callback_data="life_lang_toggle")],[InlineKeyboardButton("⬅️ Main Menu" if lang=="en" else "⬅️ منوی اصلی",callback_data="menu_home")]]
    lines=( ["Hunt monsters for XP, gold and loot.","Explore zones to find rare materials.","Handle random world events.","Craft items, earn achievements and trade."] if lang=="en" else ["شکار هیولا برای تجربه، سکه و غنیمت.","اکتشاف مناطق برای یافتن مواد کمیاب.","رویدادهای تصادفی جهان را انجام بده.","آیتم بساز، دستاورد بگیر و معامله کن."] )
    await q.message.reply_photo(photo=render_system_card("Hunter Life" if lang=="en" else "زندگی شکارچی", "HUNTER LIFE • ACTIVITY SELECT", lines, accent=(70,205,255)), caption="Choose an activity:" if lang=="en" else "🌍 فعالیت موردنظرت رو انتخاب کن:", reply_markup=InlineKeyboardMarkup(buttons))

async def life_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    if not q.message or q.message.chat.type!="private" or q.from_user.id!=q.message.chat.id:
        await q.answer("این منو متعلق به صاحب آن است.",show_alert=True); return
    await q.answer()
    uid=q.from_user.id
    if q.data=="life_lang_toggle":
        current=context.user_data.get("life_language", "fa")
        context.user_data["life_language"]="en" if current=="fa" else "fa"
        await life_menu(update, context)
    elif q.data=="life_hunt": await hunt(update,context)
    elif q.data=="life_explore": await explore(update,context)
    elif q.data=="life_event": await random_event(update,context)
    elif q.data=="life_craft":
        lang=context.user_data.get("craft_language", "fa")
        await q.message.reply_text(craft_panel_text(lang), reply_markup=craft_keyboard(lang))
    elif q.data=="life_achievements": await achievements(update,context)
    elif q.data=="life_market": await market(update,context)


def setup_hunter_life(application):
    init_hunter_life_db()
    for command, callback in [("hunt",hunt),("explore",explore),("event",random_event),("craft",craft),("achievements",achievements),("market",market)]:
        application.add_handler(CommandHandler(command,callback))
    application.add_handler(CallbackQueryHandler(life_menu,pattern=r"^menu_life$"))
    application.add_handler(CallbackQueryHandler(craft_callback, pattern=r"^life_craft_(?:lang|make:(?:health_potion|mana_potion|shadow_crystal))$"))
    application.add_handler(CallbackQueryHandler(life_callback,pattern=r"^life_(hunt|explore|event|craft|achievements|market|lang_toggle)$"))
    application.add_handler(CallbackQueryHandler(event_choice_callback, pattern=r"^life_event_(safe|risk)$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, hunt_reply_handler), group=1)
