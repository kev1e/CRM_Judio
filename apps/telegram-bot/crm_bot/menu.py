"""`/menu`: what the bot can do for this person, as buttons.

The menu only leads to the same dialogues as the commands: `/task`, `/request`,
and a link to the CRM. A button is offered only for what the person may do, and
the dialogue it starts checks everything again.
"""

from contextlib import suppress
from functools import partial

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from django.conf import settings

from crm.common.exceptions import DomainError
from crm.request_templates import submissions
from crm.tasks import services as tasks
from crm.telegram import gateway, texts
from crm_bot import domain, request_wizard, task_wizard
from crm_bot.request_wizard import _actor

PREFIX = "mn"


async def show(message: Message, sender_id: int) -> bool:
    """Send the menu. False when the sender has no CRM account: nothing is sent."""
    actor = await domain.call(partial(_actor, sender_id))
    if actor is None:
        return False

    def abilities() -> tuple[bool, bool]:
        can_task = False
        with suppress(DomainError):
            can_task = tasks.assignable_departments(actor).exists()
        return can_task, bool(submissions.offers(actor))

    can_task, can_request = await domain.call(abilities)
    rows: list[list[InlineKeyboardButton]] = []
    if can_task:
        rows.append(
            [InlineKeyboardButton(text=texts.BUTTON_MENU_TASK, callback_data=f"{PREFIX}:task")]
        )
    if can_request:
        rows.append(
            [
                InlineKeyboardButton(
                    text=texts.BUTTON_MENU_REQUEST, callback_data=f"{PREFIX}:request"
                )
            ]
        )
    url = settings.WEB_PUBLIC_URL
    linkable = gateway.is_linkable(url)
    if linkable:
        # The menu is shown in a private chat only.
        rows.append([gateway.open_button(text=texts.BUTTON_OPEN_CRM, url=url, private=True)])
    await message.answer(
        texts.menu(url=None if linkable else url),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows) if rows else None,
    )
    return True


async def menu(message: Message, state: FSMContext) -> None:
    sender = message.from_user
    if sender is None or sender.is_bot or message.chat.type != ChatType.PRIVATE:
        return
    # Asking for the menu leaves whatever dialogue was going on.
    await state.clear()
    if not await show(message, sender.id):
        await message.answer(texts.REQUEST_NOT_LINKED)


async def pressed(callback: CallbackQuery, state: FSMContext) -> None:
    message = callback.message
    if not isinstance(message, Message) or message.chat.type != ChatType.PRIVATE:
        await callback.answer(texts.REQUEST_STALE, show_alert=True)
        return
    await callback.answer()
    action = (callback.data or "").partition(":")[2]
    # The dialogue identifies the person and their rights itself, from this ID.
    if action == "task":
        await task_wizard.begin_for(message, state, callback.from_user.id)
    elif action == "request":
        await request_wizard.begin_for(message, state, callback.from_user.id)


def build_router() -> Router:
    router = Router(name="menu")
    router.message.register(menu, Command("menu"))
    router.callback_query.register(pressed, F.data.startswith(f"{PREFIX}:"))
    return router
