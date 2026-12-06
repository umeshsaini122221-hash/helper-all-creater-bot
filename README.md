# HELPER All CREATER Telegram Bot (No-Stars build)

This build removes Telegram Stars and all payment handling.

## Behavior
- Member messaging is OFF by default.
- Only the owner can use `/free on` and `/free off`.
- When OFF, member messages are rejected with an OFF notice.
- When ON, member messages are saved privately for admin review.
- The owner chooses what to share with `/share <record_id>`.
- The bot does not read any member's other private Telegram chats.

## Admin commands
- `/myid`
- `/groupid`
- `/free on`
- `/free off`
- `/status`
- `/allusers`
- `/messages`
- `/user <telegram_user_id>`
- `/share <record_id>`

## Hosting environment variables
Set these privately in your hosting provider:
- `BOT_TOKEN` — Telegram bot token from BotFather (never commit or share it)
- `OWNER_ID` — your numeric Telegram user ID
- `OWNER_GROUP_ID` — target group ID
- `FREE_MESSAGING_DEFAULT` — `off` (recommended initial state)
- `DB_PATH` — optional path on persistent storage

Start command: `python bot.py`

A continuously running worker and persistent storage are needed for reliable 24/7 operation and message database retention. This ZIP has not been deployed or live-tested.
