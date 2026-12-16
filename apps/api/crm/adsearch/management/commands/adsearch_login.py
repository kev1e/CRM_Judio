"""Sign the working Telegram account in, once, in the server's terminal (D069).

    python manage.py adsearch_login

Asks for the phone number, the code Telegram sends and, if set, the two-step
password — in the terminal only; none of them is stored or logged. Prints the
session text to put into `.env` as ADSEARCH_TELEGRAM_SESSION. That text is full
access to the account: treat it as a password.
"""

import asyncio
from getpass import getpass
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Sign the working Telegram account of «Поиск рекламы» in and print its session."

    def handle(self, *args: Any, **options: Any) -> None:
        from telethon import TelegramClient  # type: ignore[import-untyped]
        from telethon.sessions import StringSession  # type: ignore[import-untyped]

        if not (settings.ADSEARCH_TELEGRAM_API_ID and settings.ADSEARCH_TELEGRAM_API_HASH):
            raise CommandError(
                "Set ADSEARCH_TELEGRAM_API_ID and ADSEARCH_TELEGRAM_API_HASH in .env first "
                "(https://my.telegram.org → API development tools)."
            )

        async def sign_in() -> tuple[str, str]:
            client = TelegramClient(
                StringSession(),
                settings.ADSEARCH_TELEGRAM_API_ID,
                settings.ADSEARCH_TELEGRAM_API_HASH,
                device_model="Judio CRM",
                app_version="1",
            )
            await client.start(
                phone=lambda: input("Номер телефона рабочего аккаунта (+7…): ").strip(),
                code_callback=lambda: input("Код из Telegram: ").strip(),
                password=lambda: getpass("Пароль двухэтапной проверки (если есть): "),
            )
            me = await client.get_me()
            session = client.session.save()
            await client.disconnect()
            return session, (me.username or str(me.id))

        session, who = asyncio.run(sign_in())
        self.stdout.write(self.style.SUCCESS(f"Вход выполнен: {who}"))
        self.stdout.write(
            "Добавьте в .env одну строку (это полный доступ к аккаунту — никому не показывайте):\n"
        )
        self.stdout.write(f"ADSEARCH_TELEGRAM_SESSION={session}")
