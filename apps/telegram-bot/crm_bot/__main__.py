"""Entry point: `python -m crm_bot`.

Long polling, which needs no public address — the mode for local development and
for a deployment without an HTTPS ingress. Webhook mode with the secret-token
check arrives together with the reverse proxy (S6/S8).
"""

import asyncio
import logging
import os
import sys

import django

WIZARD_TTL_SECONDS = 30 * 60


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "crm.settings")
    django.setup()

    from aiogram.fsm.storage.redis import RedisStorage
    from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
    from django.conf import settings

    from crm.telegram import gateway, texts
    from crm.telegram.client import build_bot
    from crm_bot.app import ALLOWED_UPDATES, build_dispatcher

    logger = logging.getLogger("crm_bot")
    token: str = settings.TELEGRAM_BOT_TOKEN
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set: the bot has nothing to run with.")

    async def run() -> None:
        bot = build_bot(token)
        # An unfinished request dialogue is forgotten after half an hour.
        storage = RedisStorage.from_url(
            settings.REDIS_URL, state_ttl=WIZARD_TTL_SECONDS, data_ttl=WIZARD_TTL_SECONDS
        )
        dispatcher = build_dispatcher(storage)
        # Polling and a webhook cannot coexist; updates that queued up while the
        # bot was down are stale (a login prompt lives 3 minutes) and are dropped.
        await bot.delete_webhook(drop_pending_updates=True)
        # What Telegram shows behind the "Menu" button next to the input field.
        await bot.set_my_commands(
            [BotCommand(command=name, description=text) for name, text in texts.COMMANDS]
        )
        # D063: with an https address the button next to the input field opens
        # the CRM inside Telegram; the commands stay available by typing "/".
        if app_url := gateway.mini_app_url():
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text=texts.BUTTON_MINI_APP, web_app=WebAppInfo(url=app_url)
                )
            )
        logger.info("CRM bot is polling for updates")
        await dispatcher.start_polling(bot, allowed_updates=ALLOWED_UPDATES)

    asyncio.run(run())


if __name__ == "__main__":
    main()
