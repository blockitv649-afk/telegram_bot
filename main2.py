#!/usr/bin/env python3
"""
NAJMI PREMIUM BOT - Guest Account Generator
With Complete Admin Panel
File Sending Fixed
"""

import asyncio
import aiohttp
import aiosqlite
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from io import BytesIO

try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import (
        Application,
        CommandHandler,
        ContextTypes,
        MessageHandler,
        filters,
        CallbackQueryHandler
    )
    from telegram.constants import ParseMode
    from telegram.error import TelegramError
except ImportError as e:
    print("❌ Dependencies missing! Install with:")
    print("pip install python-telegram-bot[async] aiohttp aiosqlite")
    exit(1)

# ==================== CONFIGURATION ====================
BOT_TOKEN = "8139029830:AAGARWNMJxdC5irDaYJM0YdLOAY6xxqZt6k"
ADMIN_ID = 6694298612  # YOUR TELEGRAM ID
START_IMAGE_URL = "https://ibb.co/JWRcg72m"
API_BASE_URL = "https://chutiyahacker-ra.vercel.app/gen"
VISIT_API_URL = "https://visit-gbuk.vercel.app/visit"

AVAILABLE_SERVERS = ["ME", "IND", "ID", "VN", "TH", "BD", "PK", "TW", "EU", "RU", "NA", "SAC", "BR"]

INITIAL_CREDITS = 100
GENERATE_COST = 10
VISIT_COST = 20
DAILY_FREE_CREDITS = 20
REFERRAL_CREDITS = 20

DB_FILE = "bot_database.db"

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def is_admin(user_id: int) -> bool:
    """Check if user is admin."""
    return user_id == ADMIN_ID

# ==================== DATABASE FUNCTIONS ====================
async def init_database():
    """Initialize SQLite database."""
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                credits INTEGER DEFAULT 100,
                referred_by INTEGER DEFAULT NULL,
                last_free DATE DEFAULT NULL,
                vip_until TEXT DEFAULT NULL,
                is_banned INTEGER DEFAULT 0,
                join_date TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()

async def get_user(user_id: int) -> Optional[Dict]:
    """Get user data from database."""
    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,)
        )
        row = await cursor.fetchone()
        await cursor.close()
        
        if row:
            return {
                "user_id": row[0],
                "credits": row[1],
                "referred_by": row[2],
                "last_free": row[3],
                "vip_until": row[4],
                "is_banned": bool(row[5]),
                "join_date": row[6]
            }
        return None

async def get_all_users() -> List[Dict]:
    """Get all users from database."""
    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute("SELECT * FROM users")
        rows = await cursor.fetchall()
        await cursor.close()
        
        users = []
        for row in rows:
            users.append({
                "user_id": row[0],
                "credits": row[1],
                "referred_by": row[2],
                "last_free": row[3],
                "vip_until": row[4],
                "is_banned": bool(row[5]),
                "join_date": row[6]
            })
        return users

async def create_user(user_id: int, referred_by: int = None):
    """Create new user in database."""
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            """INSERT OR IGNORE INTO users 
               (user_id, credits, referred_by, join_date) VALUES (?, ?, ?, ?)""",
            (user_id, INITIAL_CREDITS, referred_by, datetime.now().isoformat())
        )
        await db.commit()
        
        if referred_by:
            await db.execute(
                "UPDATE users SET credits = credits + ? WHERE user_id = ?",
                (REFERRAL_CREDITS, referred_by)
            )
            await db.commit()

async def update_credits(user_id: int, amount: int):
    """Update user's credits."""
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "UPDATE users SET credits = credits + ? WHERE user_id = ?",
            (amount, user_id)
        )
        await db.commit()

async def set_vip_status(user_id: int, days: int):
    """Set VIP status for a user."""
    vip_until = (datetime.now() + timedelta(days=days)).isoformat()
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "UPDATE users SET vip_until = ? WHERE user_id = ?",
            (vip_until, user_id)
        )
        await db.commit()

async def update_last_free(user_id: int):
    """Update last free credit claim date."""
    today = datetime.now().date().isoformat()
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "UPDATE users SET last_free = ? WHERE user_id = ?",
            (today, user_id)
        )
        await db.commit()

async def set_ban_status(user_id: int, banned: bool = True):
    """Ban or unban a user."""
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "UPDATE users SET is_banned = ? WHERE user_id = ?",
            (1 if banned else 0, user_id)
        )
        await db.commit()

async def is_vip(user_id: int) -> bool:
    """Check if user has active VIP status."""
    user = await get_user(user_id)
    if not user or not user["vip_until"]:
        return False
    
    try:
        vip_until = datetime.fromisoformat(user["vip_until"])
        return vip_until > datetime.now()
    except:
        return False

async def get_bot_stats() -> Dict:
    """Get bot statistics."""
    async with aiosqlite.connect(DB_FILE) as db:
        # Total users
        cursor = await db.execute("SELECT COUNT(*) FROM users")
        total_users = (await cursor.fetchone())[0]
        await cursor.close()
        
        # Active users (not banned)
        cursor = await db.execute("SELECT COUNT(*) FROM users WHERE is_banned = 0")
        active_users = (await cursor.fetchone())[0]
        await cursor.close()
        
        # Banned users
        cursor = await db.execute("SELECT COUNT(*) FROM users WHERE is_banned = 1")
        banned_users = (await cursor.fetchone())[0]
        await cursor.close()
        
        # Total credits in system
        cursor = await db.execute("SELECT SUM(credits) FROM users")
        total_credits = (await cursor.fetchone())[0] or 0
        await cursor.close()
        
        # VIP users
        cursor = await db.execute("SELECT COUNT(*) FROM users WHERE vip_until IS NOT NULL")
        vip_users = (await cursor.fetchone())[0]
        await cursor.close()
        
        # Users joined today
        today = datetime.now().date().isoformat()
        cursor = await db.execute(
            "SELECT COUNT(*) FROM users WHERE DATE(join_date) = ?",
            (today,)
        )
        new_today = (await cursor.fetchone())[0]
        await cursor.close()
        
        return {
            "total_users": total_users,
            "active_users": active_users,
            "banned_users": banned_users,
            "total_credits": total_credits,
            "vip_users": vip_users,
            "new_today": new_today
        }

# ==================== API FUNCTIONS ====================
async def generate_account(name: str, slot: str, server: str) -> Optional[str]:
    """Generate guest account via API."""
    params = {
        "name": name,
        "slot": slot,
        "server": server.lower()
    }
    
    async with aiohttp.ClientSession() as session:
        for attempt in range(3):
            try:
                async with session.get(API_BASE_URL, params=params, timeout=30) as response:
                    if response.status == 200:
                        text_response = await response.text()
                        
                        if text_response and len(text_response) > 10:
                            try:
                                data = await response.json()
                                if isinstance(data, dict):
                                    if "account" in data:
                                        return data["account"]
                                    elif "username" in data and "password" in data:
                                        return f"Username: {data['username']}\nPassword: {data['password']}"
                                    else:
                                        return str(data)
                            except:
                                return text_response
            except:
                if attempt < 2:
                    await asyncio.sleep(2)
    
    return None

async def visit_account(uid: str, region: str) -> Optional[str]:
    """Visit account via visit API."""
    params = {
        "uid": uid,
        "region": region.lower()
    }
    
    async with aiohttp.ClientSession() as session:
        for attempt in range(3):
            try:
                async with session.get(VISIT_API_URL, params=params, timeout=30) as response:
                    if response.status == 200:
                        text_response = await response.text()
                        
                        if text_response and len(text_response) > 10:
                            try:
                                data = await response.json()
                                if isinstance(data, dict):
                                    if "success" in data:
                                        if data["success"]:
                                            return f"✅ Visit Successful!\n\nUID: {uid}\nRegion: {region.upper()}\nMessage: {data.get('message', 'Done')}"
                                        else:
                                            return f"❌ Visit Failed!\n\nUID: {uid}\nError: {data.get('error', 'Unknown')}"
                                    else:
                                        return str(data)
                            except:
                                return text_response
            except:
                if attempt < 2:
                    await asyncio.sleep(2)
    
    return None

# ==================== USER COMMAND HANDLERS ====================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    await create_user(user_id)
    
    if context.args:
        try:
            referred_by = int(context.args[0])
            if referred_by != user_id:
                await create_user(user_id, referred_by)
        except:
            pass
    
    welcome_text = f"""
🔥 <b>WELCOME TO @{context.bot.username} 🔥</b>

⚠️ <b>RULES & COMMANDS</b>

1️⃣ <b>GUEST ACCOUNT GENERATE</b>  
👉 /generate username 1 server

2️⃣ <b>VISIT ACCOUNT</b>  
👉 /visit UID server  
📌 Example: <code>/visit 5513136279 ind</code>

<b>Available Servers:</b> ME, IND, ID, VN, TH, BD, PK, TW, EU, RU, NA, SAC, BR

3️⃣ <b>CHECK BALANCE</b>  
👉 /balance

4️⃣ <b>EARN FREE CREDIT</b>  
👉 /free_credit

5️⃣ <b>REFER & EARN</b>  
👉 /refer

6️⃣ <b>BUY CREDIT / VIP</b>  
👉 /bay_credit

💳 <b>COST:</b>
• Generate = {GENERATE_COST} Credits  
• Visit = {VISIT_COST} Credits  
• Daily Free = {DAILY_FREE_CREDITS} Credits  

👑 <b>VIP:</b>
• 10 Days – Unlimited  
• 1 Month – Unlimited
    """
    
    try:
        await update.message.reply_photo(
            photo=START_IMAGE_URL,
            caption=welcome_text,
            parse_mode=ParseMode.HTML
        )
    except:
        await update.message.reply_text(
            welcome_text,
            parse_mode=ParseMode.HTML
        )

async def generate_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    user = await get_user(user_id)
    if not user:
        await create_user(user_id)
        user = await get_user(user_id)
    
    if user["is_banned"]:
        await update.message.reply_text("❌ You are banned!")
        return
    
    if len(context.args) != 3:
        await update.message.reply_text(
            "❌ <b>Wrong format!</b>\n\n"
            "👉 <b>Correct format:</b> <code>/generate username 1 server</code>\n"
            "📌 <b>Example:</b> <code>/generate player123 1 IND</code>",
            parse_mode=ParseMode.HTML
        )
        return
    
    username, slot, server = context.args
    
    if server.upper() not in AVAILABLE_SERVERS:
        await update.message.reply_text(
            f"❌ <b>Invalid server!</b>\n"
            f"📌 <b>Available:</b> {', '.join(AVAILABLE_SERVERS)}",
            parse_mode=ParseMode.HTML
        )
        return
    
    if not await is_vip(user_id) and user["credits"] < GENERATE_COST:
        await update.message.reply_text(
            f"❌ <b>Insufficient credits!</b>\n\n"
            f"💰 Your balance: {user['credits']} credits\n"
            f"💳 Required: {GENERATE_COST} credits",
            parse_mode=ParseMode.HTML
        )
        return
    
    # DEDUCT CREDITS FIRST
    if not await is_vip(user_id):
        await update_credits(user_id, -GENERATE_COST)
    
    processing_msg = await update.message.reply_text(
        f"🔄 <b>Generating account...</b>\n\n"
        f"👤 Username: {username}\n"
        f"🎮 Server: {server.upper()}\n"
        f"⏳ Please wait...",
        parse_mode=ParseMode.HTML
    )
    
    account_details = await generate_account(username, slot, server)
    
    if not account_details:
        # REFUND CREDITS IF FAILED
        if not await is_vip(user_id):
            await update_credits(user_id, GENERATE_COST)
        
        await processing_msg.edit_text(
            "❌ <b>Failed to generate account!</b>\n\n"
            "⚠️ API server might be down or busy.\n"
            "Please try again later.\n\n"
            "💰 <b>Credits have been refunded.</b>",
            parse_mode=ParseMode.HTML
        )
        return
    
    # Create file content with proper formatting
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    file_content = f"""
╔══════════════════════════╗
║     GUEST ACCOUNT INFO   ║
╚══════════════════════════╝

📅 Generated: {timestamp}
👤 Username: {username}
🎮 Server: {server.upper()}
🎯 Slot: {slot}

════════ ACCOUNT DETAILS ════════
{account_details}

═══════════════════════════
⚠️ Note: This is a guest account
🔗 Bot: @{context.bot.username}
"""
    
    try:
        # Create BytesIO object
        file_obj = BytesIO(file_content.encode('utf-8'))
        file_obj.name = f"{username}_account.txt"
        file_obj.seek(0)
        
        # Get updated user balance
        user = await get_user(user_id)
        
        # Prepare caption
        caption = f"✅ <b>Account Generated Successfully!</b>\n\n"
        caption += f"👤 Username: {username}\n"
        caption += f"🎮 Server: {server.upper()}\n"
        caption += f"⏰ Generated: {timestamp}\n"
        
        if await is_vip(user_id):
            caption += "💰 Credits deducted: 0 (VIP User)\n"
        else:
            caption += f"💰 Credits deducted: {GENERATE_COST}\n"
        
        caption += f"📊 Remaining credits: {user['credits']}\n\n"
        caption += "📎 File attached below"
        
        # Delete processing message
        await processing_msg.delete()
        
        # Send the file
        await context.bot.send_document(
            chat_id=update.effective_chat.id,
            document=file_obj,
            caption=caption,
            parse_mode=ParseMode.HTML
        )
        
    except Exception as e:
        # If file sending fails, send as text
        user = await get_user(user_id)
        await processing_msg.edit_text(
            f"✅ <b>Account Generated Successfully!</b>\n\n"
            f"👤 Username: {username}\n"
            f"🎮 Server: {server.upper()}\n"
            f"💰 Credits deducted: {0 if await is_vip(user_id) else GENERATE_COST}\n"
            f"📊 Remaining credits: {user['credits']}\n\n"
            f"📝 <b>Account Details:</b>\n"
            f"{account_details}",
            parse_mode=ParseMode.HTML
        )

async def visit_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    user = await get_user(user_id)
    if not user:
        await create_user(user_id)
        user = await get_user(user_id)
    
    if user["is_banned"]:
        await update.message.reply_text("❌ You are banned!")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "❌ <b>Wrong format!</b>\n\n"
            "👉 <b>Correct format:</b> <code>/visit UID server</code>\n"
            "📌 <b>Example:</b> <code>/visit 5513136279 ind</code>",
            parse_mode=ParseMode.HTML
        )
        return
    
    uid, server = context.args
    
    if server.upper() not in AVAILABLE_SERVERS:
        await update.message.reply_text(
            f"❌ <b>Invalid server!</b>\n"
            f"📌 <b>Available:</b> {', '.join(AVAILABLE_SERVERS)}",
            parse_mode=ParseMode.HTML
        )
        return
    
    if not await is_vip(user_id) and user["credits"] < VISIT_COST:
        await update.message.reply_text(
            f"❌ <b>Insufficient credits!</b>\n\n"
            f"💰 Your balance: {user['credits']} credits\n"
            f"💳 Required: {VISIT_COST} credits",
            parse_mode=ParseMode.HTML
        )
        return
    
    # DEDUCT CREDITS FIRST
    if not await is_vip(user_id):
        await update_credits(user_id, -VISIT_COST)
    
    processing_msg = await update.message.reply_text(
        f"👁️ <b>Visiting account...</b>\n\n"
        f"🆔 UID: {uid}\n"
        f"🌐 Server: {server.upper()}\n"
        f"⏳ Please wait...",
        parse_mode=ParseMode.HTML
    )
    
    visit_result = await visit_account(uid, server)
    
    if not visit_result:
        # REFUND CREDITS IF FAILED
        if not await is_vip(user_id):
            await update_credits(user_id, VISIT_COST)
        
        await processing_msg.edit_text(
            "❌ <b>Failed to visit account!</b>\n\n"
            "⚠️ Visit API server might be down or busy.\n"
            "Please try again later.\n\n"
            "💰 <b>Credits have been refunded.</b>",
            parse_mode=ParseMode.HTML
        )
        return
    
    user = await get_user(user_id)
    
    await processing_msg.edit_text(
        f"✅ <b>Visit Completed!</b>\n\n"
        f"🆔 UID: {uid}\n"
        f"🌐 Server: {server.upper()}\n"
        f"💰 Credits deducted: {0 if await is_vip(user_id) else VISIT_COST}\n"
        f"📊 Remaining credits: {user['credits']}\n\n"
        f"{visit_result}",
        parse_mode=ParseMode.HTML
    )

async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await get_user(user_id)
    
    if not user:
        await create_user(user_id)
        user = await get_user(user_id)
    
    vip_status = await is_vip(user_id)
    vip_text = ""
    if vip_status:
        vip_until = datetime.fromisoformat(user["vip_until"])
        days_left = (vip_until - datetime.now()).days
        vip_text = f"👑 VIP Status: Active ({days_left} days remaining)\n"
    
    await update.message.reply_text(
        f"💰 <b>Your Balance</b>\n\n"
        f"🆔 User ID: {user_id}\n"
        f"💳 Credits: {user['credits']}\n"
        f"{vip_text}\n"
        f"📊 Free credits available: {DAILY_FREE_CREDITS} daily\n"
        f"🎯 Referral bonus: {REFERRAL_CREDITS} credits per referral\n\n"
        f"💸 <b>Service Costs:</b>\n"
        f"• Generate account: {GENERATE_COST} credits\n"
        f"• Visit account: {VISIT_COST} credits",
        parse_mode=ParseMode.HTML
    )

async def free_credit_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await get_user(user_id)
    
    if not user:
        await create_user(user_id)
        user = await get_user(user_id)
    
    today = datetime.now().date().isoformat()
    if user["last_free"] == today:
        await update.message.reply_text(
            "❌ <b>Already claimed today!</b>\n\n"
            "⏰ Come back tomorrow for free credits.",
            parse_mode=ParseMode.HTML
        )
        return
    
    await update_credits(user_id, DAILY_FREE_CREDITS)
    await update_last_free(user_id)
    
    new_balance = (await get_user(user_id))["credits"]
    
    await update.message.reply_text(
        f"🎉 <b>Free Credits Claimed!</b>\n\n"
        f"💰 Added: {DAILY_FREE_CREDITS} credits\n"
        f"📊 New balance: {new_balance} credits\n\n"
        f"⏰ Next free credits: Tomorrow",
        parse_mode=ParseMode.HTML
    )

async def refer_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    bot_username = context.bot.username
    
    referral_link = f"https://t.me/{bot_username}?start={user_id}"
    
    await update.message.reply_text(
        f"📢 <b>Refer & Earn Program</b>\n\n"
        f"🔗 Your referral link:\n"
        f"<code>{referral_link}</code>\n\n"
        f"💰 <b>Earn {REFERRAL_CREDITS} credits</b> for each friend who joins using your link!",
        parse_mode=ParseMode.HTML
    )

async def bay_credit_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    username = f"@{user.username}" if user.username else user.first_name
    
    message = f"""
🙏 THANKS FOR BUYING CREDITS & VIP
👤 USER : {username} 😃

════════ VIP PRICE ════════
🔥 VIP – UNLIMITED CREDITS 🔥

1️⃣ 10 DAYS VIP  
💰 PRICE : ₹129

2️⃣ 30 DAYS VIP  
💰 PRICE : ₹219
═══════════════════════════

════════ CREDIT PRICE ═════
💎 CREDIT PACKS

🔹 100 CREDITS  → ₹20  
🔹 500 CREDITS  → ₹50  
🔹 999 CREDITS  → ₹99  
🔹 1999 CREDITS → ₹189
═══════════════════════════

💳 PAYMENT METHODS
✔️ UPI  
✔️ USDT

📩 BUY TO CONNECT 👇👇
👉 @NAJMI_ADMIN
👉 @NAJMI_ADMIN

═══════════════════════════
"""
    
    keyboard = [
        [InlineKeyboardButton("📱 Contact Admin", url="https://t.me/NAJMI_ADMIN")],
        [InlineKeyboardButton("💰 Check Balance", callback_data="check_balance")],
        [InlineKeyboardButton("👑 VIP Benefits", callback_data="vip_info")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        message,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML
    )

# ==================== ADMIN COMMAND HANDLERS ====================
async def add_vip_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Add VIP to user - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "❌ Wrong format!\n"
            "👉 /add_vip USER_ID DAYS\n"
            "📌 Example: /add_vip 123456789 30"
        )
        return
    
    try:
        target_user = int(context.args[0])
        days = int(context.args[1])
        
        await set_vip_status(target_user, days)
        
        await update.message.reply_text(
            f"✅ VIP added successfully!\n\n"
            f"👤 User: {target_user}\n"
            f"⏰ VIP for: {days} days\n"
            f"📅 Until: {(datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d')}"
        )
    except:
        await update.message.reply_text("❌ Invalid user ID or days!")

async def add_credits_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Add credits to user - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "❌ Wrong format!\n"
            "👉 /add_credits USER_ID AMOUNT\n"
            "📌 Example: /add_credits 123456789 100"
        )
        return
    
    try:
        target_user = int(context.args[0])
        amount = int(context.args[1])
        
        if amount <= 0:
            await update.message.reply_text("❌ Amount must be positive!")
            return
        
        await update_credits(target_user, amount)
        user = await get_user(target_user)
        
        await update.message.reply_text(
            f"✅ Credits added successfully!\n\n"
            f"👤 User: {target_user}\n"
            f"💰 Added: {amount} credits\n"
            f"📊 New balance: {user['credits']} credits"
        )
    except:
        await update.message.reply_text("❌ Invalid user ID or amount!")

async def remove_credits_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Remove credits from user - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "❌ Wrong format!\n"
            "👉 /remove_credits USER_ID AMOUNT\n"
            "📌 Example: /remove_credits 123456789 50"
        )
        return
    
    try:
        target_user = int(context.args[0])
        amount = int(context.args[1])
        
        if amount <= 0:
            await update.message.reply_text("❌ Amount must be positive!")
            return
        
        user = await get_user(target_user)
        if not user:
            await update.message.reply_text("❌ User not found!")
            return
        
        if user["credits"] < amount:
            await update.message.reply_text(
                f"❌ User doesn't have enough credits!\n"
                f"💰 Current balance: {user['credits']} credits"
            )
            return
        
        await update_credits(target_user, -amount)
        user = await get_user(target_user)
        
        await update.message.reply_text(
            f"✅ Credits removed successfully!\n\n"
            f"👤 User: {target_user}\n"
            f"💰 Removed: {amount} credits\n"
            f"📊 New balance: {user['credits']} credits"
        )
    except:
        await update.message.reply_text("❌ Invalid user ID or amount!")

async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ban a user - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    if len(context.args) != 1:
        await update.message.reply_text(
            "❌ Wrong format!\n"
            "👉 /ban USER_ID\n"
            "📌 Example: /ban 123456789"
        )
        return
    
    try:
        target_user = int(context.args[0])
        
        # Don't allow banning admin
        if target_user == ADMIN_ID:
            await update.message.reply_text("❌ Cannot ban admin!")
            return
        
        user = await get_user(target_user)
        if not user:
            await update.message.reply_text("❌ User not found!")
            return
        
        if user["is_banned"]:
            await update.message.reply_text("⚠️ User is already banned!")
            return
        
        await set_ban_status(target_user, True)
        
        await update.message.reply_text(
            f"✅ User banned successfully!\n\n"
            f"👤 User: {target_user}\n"
            f"⏰ Banned at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"📊 Credits: {user['credits']}\n"
            f"👑 VIP: {'Yes' if await is_vip(target_user) else 'No'}"
        )
    except:
        await update.message.reply_text("❌ Invalid user ID!")

async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Unban a user - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    if len(context.args) != 1:
        await update.message.reply_text(
            "❌ Wrong format!\n"
            "👉 /unban USER_ID\n"
            "📌 Example: /unban 123456789"
        )
        return
    
    try:
        target_user = int(context.args[0])
        
        user = await get_user(target_user)
        if not user:
            await update.message.reply_text("❌ User not found!")
            return
        
        if not user["is_banned"]:
            await update.message.reply_text("⚠️ User is not banned!")
            return
        
        await set_ban_status(target_user, False)
        
        await update.message.reply_text(
            f"✅ User unbanned successfully!\n\n"
            f"👤 User: {target_user}\n"
            f"⏰ Unbanned at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"📊 Credits: {user['credits']}"
        )
    except:
        await update.message.reply_text("❌ Invalid user ID!")

async def user_info_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get user information - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    if len(context.args) != 1:
        await update.message.reply_text(
            "❌ Wrong format!\n"
            "👉 /user_info USER_ID\n"
            "📌 Example: /user_info 123456789"
        )
        return
    
    try:
        target_user = int(context.args[0])
        
        user = await get_user(target_user)
        if not user:
            await update.message.reply_text("❌ User not found!")
            return
        
        # Format VIP status
        vip_status = "No VIP"
        if user["vip_until"]:
            vip_until = datetime.fromisoformat(user["vip_until"])
            if vip_until > datetime.now():
                days_left = (vip_until - datetime.now()).days
                vip_status = f"Active ({days_left} days left)"
            else:
                vip_status = "Expired"
        
        message = f"""
👤 <b>USER INFORMATION</b>

🆔 User ID: <code>{target_user}</code>
💰 Credits: {user['credits']}
🚫 Banned: {'Yes' if user['is_banned'] else 'No'}
👑 VIP Status: {vip_status}
📅 Join Date: {user['join_date']}
🎁 Last Free Credit: {user['last_free'] or 'Never'}
📢 Referred By: {user['referred_by'] or 'None'}
        """
        
        await update.message.reply_text(message, parse_mode=ParseMode.HTML)
    except:
        await update.message.reply_text("❌ Invalid user ID!")

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Broadcast message to all users - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    if not context.args:
        await update.message.reply_text(
            "❌ Please provide a message!\n"
            "👉 /broadcast YOUR MESSAGE HERE"
        )
        return
    
    message = " ".join(context.args)
    
    # Store broadcast data
    context.user_data['broadcast'] = {
        'message': message,
        'admin_id': user_id
    }
    
    await update.message.reply_text(
        f"⚠️ <b>BROADCAST CONFIRMATION</b>\n\n"
        f"📢 Message: {message}\n\n"
        f"Type 'CONFIRM' to send or 'CANCEL' to abort.",
        parse_mode=ParseMode.HTML
    )

async def handle_broadcast_response(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle broadcast confirmation response"""
    user_id = update.effective_user.id
    text = update.message.text.upper()
    
    if 'broadcast' not in context.user_data:
        return
    
    if context.user_data['broadcast']['admin_id'] != user_id:
        return
    
    if text == 'CONFIRM':
        message = context.user_data['broadcast']['message']
        users = await get_all_users()
        
        progress = await update.message.reply_text(f"📤 Sending to {len(users)} users...\n✅ 0/{len(users)}")
        
        success = 0
        failed = 0
        
        for i, user in enumerate(users, 1):
            try:
                if not user["is_banned"]:
                    await context.bot.send_message(
                        chat_id=user["user_id"],
                        text=f"📢 <b>ANNOUNCEMENT</b>\n\n{message}",
                        parse_mode=ParseMode.HTML
                    )
                    success += 1
                
                if i % 10 == 0:
                    await progress.edit_text(f"📤 Sending to {len(users)} users...\n✅ {i}/{len(users)}")
                
                await asyncio.sleep(0.1)
                
            except:
                failed += 1
        
        await progress.edit_text(
            f"✅ Broadcast completed!\n\n"
            f"📊 Stats:\n"
            f"• Total: {len(users)}\n"
            f"• Success: {success}\n"
            f"• Failed: {failed}"
        )
        
        del context.user_data['broadcast']
        
    elif text == 'CANCEL':
        await update.message.reply_text("❌ Broadcast cancelled.")
        del context.user_data['broadcast']

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show bot statistics - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    stats = await get_bot_stats()
    
    message = f"""
📊 <b>BOT STATISTICS</b>

👥 Users:
• Total Users: {stats['total_users']}
• Active Users: {stats['active_users']}
• Banned Users: {stats['banned_users']}
• New Today: {stats['new_today']}

💰 Credits:
• Total Credits in System: {stats['total_credits']}

👑 VIP:
• VIP Users: {stats['vip_users']}

📅 Server Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    """
    
    await update.message.reply_text(message, parse_mode=ParseMode.HTML)

async def admin_help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show admin help - Admin only"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ Admin only command!")
        return
    
    help_text = """
🔧 <b>ADMIN COMMANDS</b>

👤 User Management:
• /add_vip USER_ID DAYS - Add VIP
• /add_credits USER_ID AMOUNT - Add credits
• /remove_credits USER_ID AMOUNT - Remove credits
• /ban USER_ID - Ban user
• /unban USER_ID - Unban user
• /user_info USER_ID - User details

📢 Broadcast:
• /broadcast MESSAGE - Send to all users
   ↳ Reply with CONFIRM or CANCEL

📊 Statistics:
• /stats - Bot statistics

ℹ️ Help:
• /admin_help - This message

📌 <b>Examples:</b>
• /add_vip 123456789 30
• /add_credits 123456789 100
• /ban 123456789
• /broadcast Hello everyone!
    """
    
    await update.message.reply_text(help_text, parse_mode=ParseMode.HTML)

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle button callbacks."""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    if query.data == "check_balance":
        user = await get_user(user_id)
        if not user:
            await create_user(user_id)
            user = await get_user(user_id)
        
        vip_status = await is_vip(user_id)
        vip_text = ""
        if vip_status:
            vip_until = datetime.fromisoformat(user["vip_until"])
            days_left = (vip_until - datetime.now()).days
            vip_text = f"👑 VIP Status: Active ({days_left} days remaining)\n"
        
        await query.edit_message_text(
            f"💰 <b>Your Balance</b>\n\n"
            f"🆔 User ID: {user_id}\n"
            f"💳 Credits: {user['credits']}\n"
            f"{vip_text}\n"
            f"📊 Free credits available: {DAILY_FREE_CREDITS} daily",
            parse_mode=ParseMode.HTML
        )
    
    elif query.data == "vip_info":
        await query.edit_message_text(
            "👑 <b>VIP BENEFITS</b>\n\n"
            "✅ Unlimited account generation\n"
            "✅ Unlimited visits\n"
            "✅ No credit deduction\n"
            "✅ Priority support\n"
            "✅ Special features access\n\n"
            "💰 <b>Pricing:</b>\n"
            "• 10 Days VIP: ₹129\n"
            "• 30 Days VIP: ₹219\n\n"
            "📱 Contact: @NAJMI_ADMIN",
            parse_mode=ParseMode.HTML
        )

async def wrong_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle wrong commands."""
    commands = [
        "/start - Start bot",
        "/generate username 1 server - Generate account",
        "/visit UID server - Visit account",
        "/balance - Check balance",
        "/free_credit - Get daily credits",
        "/refer - Referral program",
        "/bay_credit - Buy credits/VIP"
    ]
    
    await update.message.reply_text(
        "❌ <b>Unknown command!</b>\n\n"
        "📋 <b>Available commands:</b>\n" +
        "\n".join([f"• {cmd}" for cmd in commands]) +
        "\n\n💡 <b>Examples:</b>\n"
        "<code>/generate player123 1 IND</code>\n"
        "<code>/visit 5513136279 ind</code>",
        parse_mode=ParseMode.HTML
    )

# ==================== MAIN FUNCTION ====================
async def main():
    print("="*50)
    print("🤖 NAJMI PREMIUM BOT WITH ADMIN PANEL")
    print("="*50)
    print(f"👑 Admin ID: {ADMIN_ID}")
    print("="*50)
    
    await init_database()
    
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Add user command handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("generate", generate_command))
    application.add_handler(CommandHandler("visit", visit_command))
    application.add_handler(CommandHandler("balance", balance_command))
    application.add_handler(CommandHandler("free_credit", free_credit_command))
    application.add_handler(CommandHandler("refer", refer_command))
    application.add_handler(CommandHandler("bay_credit", bay_credit_command))
    
    # Add admin command handlers
    application.add_handler(CommandHandler("add_vip", add_vip_command))
    application.add_handler(CommandHandler("add_credits", add_credits_command))
    application.add_handler(CommandHandler("remove_credits", remove_credits_command))
    application.add_handler(CommandHandler("ban", ban_command))
    application.add_handler(CommandHandler("unban", unban_command))
    application.add_handler(CommandHandler("user_info", user_info_command))
    application.add_handler(CommandHandler("broadcast", broadcast_command))
    application.add_handler(CommandHandler("stats", stats_command))
    application.add_handler(CommandHandler("admin_help", admin_help_command))
    
    # Add broadcast response handler
    application.add_handler(MessageHandler(
        filters.TEXT & filters.Regex(r'^(CONFIRM|CANCEL)$'),
        handle_broadcast_response
    ))
    
    # Add callback handler for buttons
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Add wrong command handler
    application.add_handler(MessageHandler(filters.COMMAND, wrong_command))
    
    await application.initialize()
    await application.start()
    await application.updater.start_polling()
    
    print("✅ Bot started successfully!")
    print("\n📱 USER COMMANDS:")
    print("  /start - Start bot")
    print("  /generate username 1 server - Generate account (10 credits)")
    print("  /visit UID server - Visit account (20 credits)")
    print("  /balance - Check credits")
    print("  /free_credit - Get daily credits")
    print("  /refer - Referral program")
    print("  /bay_credit - Buy credits/VIP")
    
    print("\n🔧 ADMIN COMMANDS:")
    print("  /add_vip USER_ID DAYS - Add VIP")
    print("  /add_credits USER_ID AMOUNT - Add credits")
    print("  /remove_credits USER_ID AMOUNT - Remove credits")
    print("  /ban USER_ID - Ban user")
    print("  /unban USER_ID - Unban user")
    print("  /user_info USER_ID - User details")
    print("  /broadcast MESSAGE - Broadcast to all users")
    print("  /stats - Bot statistics")
    print("  /admin_help - Admin help")
    print("="*50)
    
    await asyncio.Event().wait()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Bot stopped by user")
    except Exception as e:
        print(f"❌ Error: {e}")