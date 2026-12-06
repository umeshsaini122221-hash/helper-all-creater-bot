# HELPER All CREATER Telegram Bot — Stars test build

This build supports:
- `/free on` and `/free off` (owner only)
- `/setstars 20` (owner only; sets the price for one accepted message)
- Telegram Stars invoices (`XTR`) when free messaging is OFF
- One successful Stars payment grants one message credit
- The member must send their message again after payment
- Admin-selected sharing only via `/share <record_id>`

## Important limitations
- This is a test build, not yet deployed or live-tested.
- Stars payments are real payments. Test carefully and involve a parent/guardian before enabling payments or accepting Stars.
- No automatic refund flow is included.
- This uses long polling and needs a continuously running Python worker.
- SQLite data can be lost if the hosting platform has no persistent disk.
- AI replies and automatic link forwarding are not included.

## Environment variables
- `BOT_TOKEN`: BotFather token (keep private)
- `OWNER_ID`: your numeric Telegram user ID
- `OWNER_GROUP_ID`: target group chat ID
- `FREE_MESSAGING_DEFAULT`: `off` or `on` (default `off`)
- `STARS_PRICE`: initial price (default `20`)
- `DB_PATH`: optional SQLite database path

## Start
Install dependencies:
`pip install -r requirements.txt`

Run:
`python bot.py`

## First setup
1. Set `BOT_TOKEN` and `OWNER_ID` privately in your host's environment settings.
2. Start the worker and message the bot with `/myid`.
3. In the target group, send `/groupid` as the owner, then set the returned number as `OWNER_GROUP_ID` and restart.
4. In the bot chat, use `/setstars 20`.
5. Test free mode with `/free on`, then paid mode with `/free off`.
6. Only after reviewing Telegram's current Stars payment rules and testing should you enable real payments.

Never commit `.env` files, bot tokens, or payment credentials.
