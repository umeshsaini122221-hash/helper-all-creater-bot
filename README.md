# HELPER All CREATER Telegram Bot

Initial Python bot project for `@helper_all_createrbot`.

## Included features

- `/start` and `/help`
- Separate private bot chats for each member
- Admin-controlled free messaging: `/free on` and `/free off`
- Member registration and message records in SQLite
- Admin review commands: `/allusers`, `/messages`, `/user <telegram_user_id>`
- Explicit sharing only: `/share <record_id>` copies the selected original message to the configured group with sender details
- `/myid` and `/groupid` setup helpers

**Important:** This version does not include Telegram Stars payments, AI replies, automatic link forwarding, or a web dashboard. Messages are recorded only while free messaging is ON. The bot does not read members' other Telegram chats. The `/start` notice explains that messages may be reviewed and selectively shared by the admin.

## Required environment variables

Set these privately in your hosting provider's environment-variable settings. Do not put real values in this repository.

- `BOT_TOKEN`: token from BotFather
- `OWNER_ID`: your numeric Telegram user ID (send `/myid` to the bot after deployment)
- `OWNER_GROUP_ID`: your group's chat ID (send `/groupid` in the group after deployment)
- `FREE_MESSAGING_DEFAULT`: `off` by default; set `on` only if you want messaging enabled at first launch
- `DB_PATH`: optional SQLite path; default `bot_data.sqlite3`

The bot needs permission to send messages in the owner group. Avoid granting unrelated admin permissions.

## Deploy overview

This bot uses long polling and must run continuously as a Python worker/container.

1. Upload these project files to your GitHub repository.
2. Create a Python worker/container on a hosting provider that supports a continuously running process.
3. Set the environment variables above in the host dashboard.
4. Use `python bot.py` as the start command (or build from the included Dockerfile).
5. After it starts, open the bot and send `/myid`. Put that numeric ID in `OWNER_ID`, then restart.
6. In your Telegram group, send `/groupid` as the owner. Put the returned ID in `OWNER_GROUP_ID`, then restart.
7. Test `/start`, `/free on`, send a test message from a separate Telegram account, check `/messages`, then choose `/share <record_id>`.

Hosting free tiers and persistent-disk rules change. A sleeping service can stop the bot from responding, and SQLite data can be lost if the host does not provide persistent storage. Check the host's current pricing and disk policy before deployment. Do not assume 24/7 free hosting.

## Admin commands

- `/myid`
- `/groupid` (run in the target group)
- `/free on`
- `/free off`
- `/status`
- `/allusers`
- `/messages`
- `/user <telegram_user_id>`
- `/share <record_id>`

## Security

- Never share the BotFather token or any access token in chat.
- Keep the repository free of `.env` files and secrets.
- If a bot token is exposed, revoke it with BotFather and update the host's secret.
- Do not ask members to send passwords, OTPs, payment details, or other sensitive information.
