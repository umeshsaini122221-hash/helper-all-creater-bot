import logging
import os
import sqlite3
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "0") or "0")
OWNER_GROUP_ID = int(os.getenv("OWNER_GROUP_ID", "0") or "0")
DB_PATH = os.getenv("DB_PATH", "bot_data.sqlite3")
FREE_MESSAGING_DEFAULT = os.getenv("FREE_MESSAGING_DEFAULT", "off").lower() == "on"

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
        conn.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES('free_messaging', ?)",
            ("on" if FREE_MESSAGING_DEFAULT else "off",),
        )


def is_owner(update: Update) -> bool:
    return bool(update.effective_user and OWNER_ID and update.effective_user.id == OWNER_ID)


def get_free_status():
    with connect_db() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key='free_messaging'"
        ).fetchone()
    return row["value"] == "on" if row else False


def set_free_status(value):
    with connect_db() as conn:
        conn.execute(
            """INSERT INTO settings(key, value) VALUES('free_messaging', ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (value,),
        )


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


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, msg = update.effective_user, update.effective_message
    if not user or not msg:
        return
    if is_owner(update):
        await msg.reply_text(f"Admin panel ready. Use /help.\nYour Telegram ID: {user.id}")
        return
    save_user(user)
    status = (
        "Messaging is ON. You can send a message now."
        if get_free_status()
        else "Messaging is currently OFF. Please try again later."
    )
    await msg.reply_text(
        "Welcome to HELPER All CREATER!\n\n"
        "Your chat with this bot is separate from other members' chats. "
        "Messages sent while messaging is enabled are stored for admin review. "
        "The admin may share only messages they explicitly select into the group. "
        "Do not send passwords, OTPs, or sensitive information.\n\n" + status
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        text = (
            "ADMIN COMMANDS\n"
            "/myid - show your Telegram user ID\n"
            "/groupid - show this group's chat ID\n"
            "/free on|off - switch member messaging\n"
            "/status - show bot status and counts\n"
            "/allusers - list registered members\n"
            "/messages - list latest unshared message record IDs\n"
            "/user <id> - view a member's recent messages\n"
            "/share <record_id> - share a selected message to the group"
        )
    else:
        text = (
            "Commands: /start, /help\n"
            "You can send a message only while the admin has turned messaging ON."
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
        f"This group's chat ID is: {update.effective_chat.id}\n"
        "Set this number as OWNER_GROUP_ID in hosting settings."
    )


async def free_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    if not context.args or context.args[0].lower() not in ("on", "off"):
        await update.effective_message.reply_text("Usage: /free on  or  /free off")
        return
    value = context.args[0].lower()
    set_free_status(value)
    await update.effective_message.reply_text(
        f"Member messaging is now {value.upper()}."
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    with connect_db() as conn:
        users = conn.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        pending = conn.execute(
            "SELECT COUNT(*) n FROM messages WHERE shared=0"
        ).fetchone()["n"]
    await update.effective_message.reply_text(
        f"Member messaging: {'ON' if get_free_status() else 'OFF'}\n"
        f"Registered members: {users}\n"
        f"Unshared message records: {pending}\n"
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
    await update.effective_message.reply_text("\n".join(lines))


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
    await update.effective_message.reply_text("\n".join(lines))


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
    await update.effective_message.reply_text("\n".join(lines))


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
        f"Admin-selected member message\nFrom: {first} ({username})\n"
        f"Telegram user ID: {row['user_id']}\nRecord ID: #{record_id}",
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


async def receive_private_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, msg = update.effective_user, update.effective_message
    if not user or not msg or user.id == OWNER_ID:
        return
    save_user(user)
    if not get_free_status():
        await msg.reply_text("Messaging is currently OFF. Please try again later.")
        return

    preview = msg.text or msg.caption or ""
    if not preview:
        preview = (
            f"[{msg.effective_attachment.__class__.__name__}]"
            if msg.effective_attachment else "[message]"
        )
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
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("allusers", allusers_command))
    app.add_handler(CommandHandler("messages", messages_command))
    app.add_handler(CommandHandler("user", user_command))
    app.add_handler(CommandHandler("share", share_command))
    app.add_handler(
        MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, receive_private_message)
    )
    log.info("Starting HELPER All CREATER bot with long polling.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
