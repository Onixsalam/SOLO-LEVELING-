"""Optional hunter-life systems for SOLO LEVELING: SHADOW LEGACY.
All rewards and cooldowns are stored in SQLite; each command is private-chat only.
"""
import random
import time
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import CommandHandler, CallbackQueryHandler, ContextTypes
import database as db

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
    if not _private(update):
        await update.effective_message.reply_text("این بخش فقط در گفتگوی خصوصی قابل استفاده است."); return
    uid = update.effective_user.id
    if not _player(uid):
        await update.effective_message.reply_text("ابتدا /start را بزن."); return
    with db.connect() as con:
        player = con.execute("SELECT hp,max_hp,level FROM players WHERE user_id=?", (uid,)).fetchone()
        if not player or player[0] <= 0:
            await update.effective_message.reply_text("❤️ ابتدا سلامتی‌ات را بازیابی کن."); return
        wait = _cooldown(con, uid, "hunt", 300)
        if wait:
            await update.effective_message.reply_text(f"⏳ برای شکار بعدی {wait//60} دقیقه و {wait%60} ثانیه صبر کن."); return
        monster, rank, xp, gold, damage = random.choice(MONSTERS)
        loss = min(max(0, player[0]-1), random.randint(max(1, damage//2), damage))
        con.execute("UPDATE players SET hp=hp-?, xp=xp+?, gold=gold+?, kills=kills+1 WHERE user_id=?", (loss,xp,gold,uid))
        con.execute("INSERT OR IGNORE INTO inventory(user_id,item_name,item_type,quantity) VALUES(?,?,?,1)", (uid,"Monster Core","material"))
        con.execute("UPDATE life_stats SET hunts=hunts+1 WHERE user_id=?", (uid))
        con.execute("INSERT OR IGNORE INTO life_stats(user_id) VALUES(?)", (uid,))
        con.execute("UPDATE life_stats SET hunts=hunts+1 WHERE user_id=?", (uid,))
        unlocked, title = _achievement(con, uid, "first_hunt", "اولین شکار")
    msg = f"⚔️ شکار موفق!\nهیولا: {monster} ({rank})\n💥 آسیب دریافتی: {loss}\n⭐ تجربه: +{xp}\n🪙 سکه: +{gold}\n🧩 هسته هیولا: +1"
    if unlocked: msg += f"\n🏅 دستاورد جدید: {title}"
    await update.effective_message.reply_text(msg)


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
    await update.effective_message.reply_text(msg)


async def random_event(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _private(update): await update.effective_message.reply_text("رویدادها فقط در گفتگوی خصوصی فعال‌اند."); return
    uid=update.effective_user.id
    if not _player(uid): await update.effective_message.reply_text("ابتدا /start را بزن."); return
    with db.connect() as con:
        wait=_cooldown(con,uid,"event",900)
        if wait: await update.effective_message.reply_text(f"⏳ رویداد بعدی {wait//60} دقیقه دیگر فعال می‌شود."); return
        title,desc,gold,crystals=random.choice(EVENTS)
        xp=15 if title=="شکارچی زخمی" else 0
        con.execute("UPDATE players SET gold=gold+?,crystals=crystals+?,xp=xp+? WHERE user_id=?",(gold,crystals,xp,uid))
        con.execute("INSERT OR IGNORE INTO life_stats(user_id) VALUES(?)",(uid,))
        con.execute("UPDATE life_stats SET events=events+1 WHERE user_id=?",(uid,))
    await update.effective_message.reply_text(f"🎲 رویداد: {title}\n{desc}")


async def craft(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _private(update): await update.effective_message.reply_text("ساخت آیتم فقط در گفتگوی خصوصی فعال است."); return
    uid=update.effective_user.id
    if not _player(uid): await update.effective_message.reply_text("ابتدا /start را بزن."); return
    if not context.args:
        lines=["🛠 دستور ساخت: /craft health_potion | /craft mana_potion | /craft shadow_crystal", "مواد لازم:"]
        for key,r in RECIPES.items(): lines.append(f"{key}: " + ", ".join(f"{k}×{v}" for k,v in r['cost'].items()) + f" + {r['gold']} سکه")
        await update.effective_message.reply_text("\n".join(lines)); return
    key=context.args[0].lower(); recipe=RECIPES.get(key)
    if not recipe: await update.effective_message.reply_text("این دستور ساخت وجود ندارد."); return
    with db.connect() as con:
        p=con.execute("SELECT gold FROM players WHERE user_id=?",(uid,)).fetchone()
        if not p or p[0]<recipe['gold']: await update.effective_message.reply_text("سکه کافی نداری."); return
        for item,qty in recipe['cost'].items():
            row=con.execute("SELECT quantity FROM inventory WHERE user_id=? AND item_name=?",(uid,item)).fetchone()
            if not row or row[0]<qty: await update.effective_message.reply_text(f"مواد کافی نیست: {item} ×{qty}"); return
        con.execute("UPDATE players SET gold=gold-? WHERE user_id=?",(recipe['gold'],uid))
        for item,qty in recipe['cost'].items(): con.execute("UPDATE inventory SET quantity=quantity-? WHERE user_id=? AND item_name=?",(qty,uid,item))
        _add_item(con, uid, recipe['label'], recipe['type'], 1)
        con.execute("INSERT OR IGNORE INTO life_stats(user_id) VALUES(?)",(uid,))
        con.execute("UPDATE life_stats SET crafts=crafts+1 WHERE user_id=?",(uid,))
        unlocked,title=_achievement(con,uid,"first_craft","استاد ساخت‌وساز")
    msg=f"✅ {recipe['label']} ساخته شد."
    if unlocked: msg+=f"\n🏅 دستاورد: {title}"
    await update.effective_message.reply_text(msg)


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
    buttons=[[InlineKeyboardButton("⚔️ شکار هیولا",callback_data="life_hunt"),InlineKeyboardButton("🧭 اکتشاف",callback_data="life_explore")],
             [InlineKeyboardButton("🎲 رویداد",callback_data="life_event"),InlineKeyboardButton("🛠 ساخت",callback_data="life_craft")],
             [InlineKeyboardButton("🏅 دستاوردها",callback_data="life_achievements"),InlineKeyboardButton("🏪 بازار",callback_data="life_market")],
             [InlineKeyboardButton("⬅️ منوی اصلی",callback_data="menu_home")]]
    await q.edit_message_text("🌍 زندگی شکارچی\nیکی از فعالیت‌ها را انتخاب کن:",reply_markup=InlineKeyboardMarkup(buttons))

async def life_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    if not q.message or q.message.chat.type!="private" or q.from_user.id!=q.message.chat.id:
        await q.answer("این منو متعلق به صاحب آن است.",show_alert=True); return
    await q.answer()
    uid=q.from_user.id
    if q.data=="life_hunt": await hunt(update,context)
    elif q.data=="life_explore": await explore(update,context)
    elif q.data=="life_event": await random_event(update,context)
    elif q.data=="life_craft": await q.message.reply_text("برای دستور ساخت /craft را بزن.")
    elif q.data=="life_achievements": await achievements(update,context)
    elif q.data=="life_market": await market(update,context)


def setup_hunter_life(application):
    init_hunter_life_db()
    for command, callback in [("hunt",hunt),("explore",explore),("event",random_event),("craft",craft),("achievements",achievements),("market",market)]:
        application.add_handler(CommandHandler(command,callback))
    application.add_handler(CallbackQueryHandler(life_menu,pattern=r"^menu_life$"))
    application.add_handler(CallbackQueryHandler(life_callback,pattern=r"^life_(hunt|explore|event|craft|achievements|market)$"))
