import logging
import os
import sqlite3
import uuid
from datetime import datetime, timezone

from telegram import Update, LabeledPrice
from telegram.ext import (
    Application, CommandHandler, ContextTypes, MessageHandler,
    PreCheckoutQueryHandler, filters,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "0") or "0")
OWNER_GROUP_ID = int(os.getenv("OWNER_GROUP_ID", "0") or "0")
DB_PATH = os.getenv("DB_PATH", "bot_data.sqlite3")
FREE_MESSAGING_DEFAULT = os.getenv("FREE_MESSAGING_DEFAULT", "off").lower() == "on"
DEFAULT_STARS_PRICE = max(1, int(os.getenv("STARS_PRICE", "20") or "20"))

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("helper-all-creater")


def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect_db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, first_name TEXT NOT NULL,
            username TEXT, joined_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            telegram_message_id INTEGER NOT NULL, preview TEXT,
            created_at TEXT NOT NULL, shared INTEGER NOT NULL DEFAULT 0
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS payments (
            telegram_payment_charge_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL, total_amount INTEGER NOT NULL,
            currency TEXT NOT NULL, created_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS message_credits (
            user_id INTEGER PRIMARY KEY, credits INTEGER NOT NULL DEFAULT 0
        )""")
        conn.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES('free_messaging', ?)",
            ("on" if FREE_MESSAGING_DEFAULT else "off",),
        )
        conn.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES('stars_price', ?)",
            (str(DEFAULT_STARS_PRICE),),
        )


def is_owner(update: Update) -> bool:
    return bool(update.effective_user and OWNER_ID and update.effective_user.id == OWNER_ID)


def get_setting(key, default=""):
    with connect_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    with connect_db() as conn:
        conn.execute(
            """INSERT INTO settings(key, value) VALUES(?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (key, str(value)),
        )


def get_free_status():
    return get_setting("free_messaging", "off") == "on"


def get_stars_price():
    try:
        return max(1, int(get_setting("stars_price", str(DEFAULT_STARS_PRICE))))
    except ValueError:
        return DEFAULT_STARS_PRICE


def save_user(user):
    with connect_db() as conn:
        conn.execute(
            """INSERT INTO users(user_id, first_name, username, joined_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                first_name=excluded.first_name, username=excluded.username""",
            (user.id, user.first_name or "Member", user.username,
             datetime.now(timezone.utc).isoformat()),
        )


def get_credits(user_id):
    with connect_db() as conn:
        row = conn.execute(
            "SELECT credits FROM message_credits WHERE user_id=?", (user_id,)
        ).fetchone()
    return int(row["credits"]) if row else 0


def add_credit(user_id):
    with connect_db() as conn:
        conn.execute(
            """INSERT INTO message_credits(user_id, credits) VALUES(?, 1)
            ON CONFLICT(user_id) DO UPDATE SET credits=credits+1""",
            (user_id,),
        )


def consume_credit(user_id):
    with connect_db() as conn:
        row = conn.execute(
            "SELECT credits FROM message_credits WHERE user_id=?", (user_id,)
        ).fetchone()
        if not row or row["credits"] < 1:
            return False
        conn.execute(
            "UPDATE message_credits SET credits=credits-1 WHERE user_id=?",
            (user_id,),
        )
        return True


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    if is_owner(update):
        await msg.reply_text(
            "Admin panel ready. Use /help.\\n"
            f"Your Telegram ID: {user.id}"
        )
        return
    save_user(user)
    if get_free_status():
        status = "Free messaging is ON. You can send a message now."
    else:
        status = (
            f"Free messaging is OFF. Each accepted message costs "
            f"{get_stars_price()} Telegram Stars. Pay first, then send your message again."
        )
    await msg.reply_text(
        "Welcome to HELPER All CREATER!\\n\\n"
        "Your chat with this bot is separate from other members' chats. "
        "Messages sent while messaging is enabled are stored for admin review. "
        "The admin may share only messages they explicitly select into the group. "
        "Do not send passwords, OTPs, payment details, or sensitive information.\\n\\n"
        + status
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        text = (
            "ADMIN COMMANDS\\n"
            "/myid - show your Telegram user ID\\n"
            "/groupid - show this group's chat ID\\n"
            "/free on|off - switch free messaging\\n"
            "/setstars <amount> - set Stars price per accepted message\\n"
            "/status - show bot status and counts\\n"
            "/allusers - list registered members\\n"
            "/messages - list latest unshared message record IDs\\n"
            "/user <telegram_user_id> - view member's recent messages\\n"
            "/share <record_id> - share a selected message to the group"
        )
    else:
        text = (
            "Commands: /start, /help\\n"
            "When free messaging is ON, send a normal message. "
            "When it is OFF, pay the displayed Stars price first, then resend your message."
        )
    await update.effective_message.reply_text(text)


async def myid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        f"Your Telegram user ID: {update.effective_user.id}"
    )


async def groupid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await update.effective_message.reply_text(
        f"This group's chat ID is: {update.effective_chat.id}\\n"
        "Set this number as OWNER_GROUP_ID in hosting settings."
    )


async def free_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    if not context.args or context.args[0].lower() not in ("on", "off"):
        await update.effective_message.reply_text("Usage: /free on  or  /free off")
        return
    value = context.args[0].lower()
    set_setting("free_messaging", value)
    await update.effective_message.reply_text(f"Free messaging is now {value.upper()}.")


async def setstars_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Usage: /setstars 20")
        return
    amount = int(context.args[0])
    if amount < 1 or amount > 100000:
        await update.effective_message.reply_text("Choose a Stars amount from 1 to 100000.")
        return
    set_setting("stars_price", amount)
    await update.effective_message.reply_text(
        f"Price updated: {amount} Telegram Stars per accepted message."
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    with connect_db() as conn:
        users = conn.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        pending = conn.execute("SELECT COUNT(*) n FROM messages WHERE shared=0").fetchone()["n"]
    await update.effective_message.reply_text(
        f"Free messaging: {'ON' if get_free_status() else 'OFF'}\\n"
        f"Stars per message: {get_stars_price()}\\n"
        f"Registered members: {users}\\nUnshared message records: {pending}\\n"
        f"Owner group configured: {'Yes' if OWNER_GROUP_ID else 'No'}"
    )


async def allusers_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT user_id, first_name, username FROM users ORDER BY joined_at DESC LIMIT 50"
        ).fetchall()
    if not rows:
        await update.effective_message.reply_text("No registered members yet.")
        return
    lines = [
        f"{r['first_name']} | @{r['username'] or 'no username'} | ID: {r['user_id']}"
        for r in rows
    ]
    await update.effective_message.reply_text("\\n".join(lines))


async def messages_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT id, user_id, preview FROM messages WHERE shared=0 ORDER BY id DESC LIMIT 20"
        ).fetchall()
    if not rows:
        await update.effective_message.reply_text("No unshared messages.")
        return
    lines = [
        f"#{r['id']} | User {r['user_id']} | {(r['preview'] or '[media]')[:100]}"
        for r in rows
    ]
    await update.effective_message.reply_text("\\n".join(lines))


async def user_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Usage: /user <telegram_user_id>")
        return
    target_id = int(context.args[0])
    with connect_db() as conn:
        user = conn.execute(
            "SELECT first_name, username FROM users WHERE user_id=?", (target_id,)
        ).fetchone()
        rows = conn.execute(
            "SELECT id, preview, shared FROM messages WHERE user_id=? ORDER BY id DESC LIMIT 15",
            (target_id,),
        ).fetchall()
    if not rows:
        await update.effective_message.reply_text("No message records found for this member.")
        return
    label = user["first_name"] if user else "Member"
    username = f"@{user['username']}" if user and user["username"] else "no username"
    lines = [f"Recent messages: {label} ({username}), ID {target_id}"]
    lines += [
        f"#{r['id']} [{'shared' if r['shared'] else 'not shared'}] {(r['preview'] or '[media]')[:140]}"
        for r in rows
    ]
    await update.effective_message.reply_text("\\n".join(lines))


async def share_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    if not OWNER_GROUP_ID:
        await update.effective_message.reply_text("OWNER_GROUP_ID is not configured.")
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Usage: /share <record_id>")
        return
    record_id = int(context.args[0])
    with connect_db() as conn:
        row = conn.execute(
            """SELECT m.user_id, m.telegram_message_id, m.shared,
            u.first_name, u.username FROM messages m LEFT JOIN users u
            ON u.user_id=m.user_id WHERE m.id=?""", (record_id,)
        ).fetchone()
    if not row:
        await update.effective_message.reply_text("Record ID not found.")
        return
    if row["shared"]:
        await update.effective_message.reply_text("This record has already been shared.")
        return
    first = row["first_name"] or "Member"
    username = f"@{row['username']}" if row["username"] else "no username"
    await context.bot.send_message(
        OWNER_GROUP_ID,
        f"Admin-selected member message\\nFrom: {first} ({username})\\n"
        f"Telegram user ID: {row['user_id']}\\nRecord ID: #{record_id}",
    )
    try:
        await context.bot.copy_message(
            chat_id=OWNER_GROUP_ID, from_chat_id=row["user_id"],
            message_id=row["telegram_message_id"],
        )
    except Exception:
        log.exception("Could not copy message record %s", record_id)
        await update.effective_message.reply_text(
            "Attribution sent, but Telegram could not copy the original message. Record remains unshared."
        )
        return
    with connect_db() as conn:
        conn.execute("UPDATE messages SET shared=1 WHERE id=?", (record_id,))
    await update.effective_message.reply_text(f"Selected message #{record_id} shared.")


async def send_stars_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    amount = get_stars_price()
    payload = f"msg:{user.id}:{uuid.uuid4().hex}"
    await context.bot.send_invoice(
        chat_id=update.effective_chat.id,
        title="Message access",
        description="Payment allows you to send one message to HELPER All CREATER bot.",
        payload=payload,
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice("One message", amount)],
    )
    await update.effective_message.reply_text(
        "Please complete the Stars payment. After successful payment, send your message again."
    )


async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    if not query:
        return
    expected_prefix = f"msg:{query.from_user.id}:"
    if not query.invoice_payload.startswith(expected_prefix):
        await query.answer(ok=False, error_message="This payment request is not valid.")
        return
    if query.currency != "XTR" or query.total_amount != get_stars_price():
        await query.answer(
            ok=False,
            error_message="The price has changed. Please request a new invoice.",
        )
        return
    await query.answer(ok=True)


async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    user = update.effective_user
    payment = msg.successful_payment if msg else None
    if not user or not payment:
        return
    if payment.currency != "XTR":
        await msg.reply_text("Payment currency was not recognized. Contact the bot admin.")
        return
    try:
        with connect_db() as conn:
            conn.execute(
                """INSERT INTO payments(telegram_payment_charge_id, user_id,
                total_amount, currency, created_at) VALUES (?, ?, ?, ?, ?)""",
                (payment.telegram_payment_charge_id, user.id, payment.total_amount,
                 payment.currency, datetime.now(timezone.utc).isoformat()),
            )
        add_credit(user.id)
    except sqlite3.IntegrityError:
        log.warning("Duplicate successful payment update ignored for user %s", user.id)
        await msg.reply_text("This payment was already processed. Send your message if you have a remaining credit.")
        return
    await msg.reply_text(
        f"Payment received: {payment.total_amount} Stars. "
        "You can now send ONE message. Please send it as a new message."
    )


async def receive_private_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, msg = update.effective_user, update.effective_message
    if not user or not msg or user.id == OWNER_ID:
        return
    save_user(user)

    if not get_free_status():
        if not consume_credit(user.id):
            await send_stars_invoice(update, context)
            return

    preview = msg.text or msg.caption or ""
    if not preview:
        preview = f"[{msg.effective_attachment.__class__.__name__}]" if msg.effective_attachment else "[message]"
    with connect_db() as conn:
        conn.execute(
            """INSERT INTO messages(user_id, telegram_message_id, preview, created_at)
            VALUES (?, ?, ?, ?)""",
            (user.id, msg.message_id, preview[:1000], datetime.now(timezone.utc).isoformat()),
        )
        record_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    await msg.reply_text(
        f"Your message was received privately. Reference: #{record_id}. "
        "The admin may choose whether to share it with the group."
    )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("Set BOT_TOKEN in your hosting environment.")
    if not OWNER_ID:
        raise RuntimeError("Set OWNER_ID in your hosting environment.")
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("myid", myid_command))
    app.add_handler(CommandHandler("groupid", groupid_command))
    app.add_handler(CommandHandler("free", free_command))
    app.add_handler(CommandHandler("setstars", setstars_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("allusers", allusers_command))
    app.add_handler(CommandHandler("messages", messages_command))
    app.add_handler(CommandHandler("user", user_command))
    app.add_handler(CommandHandler("share", share_command))
    app.add_handler(PreCheckoutQueryHandler(precheckout_callback))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))
    app.add_handler(
        MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, receive_private_message)
    )

    log.info("Starting HELPER All CREATER bot with long polling and Stars payments.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
