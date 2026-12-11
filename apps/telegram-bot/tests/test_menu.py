"""`/menu`: the bot's actions as buttons."""

from typing import Any

import pytest
from pytest_django.fixtures import Settings as SettingsWrapper

from crm.common.actors import Actor
from crm.conftest import Employee
from crm.tasks.models import Task
from crm.telegram import texts

from .test_request_wizard import Dialogue, name_of, publish, staff  # noqa: F401

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def links(dialogue: Dialogue) -> dict[str, str]:
    return {
        button.text: button.url
        for row in dialogue.keyboard.inline_keyboard
        for button in row
        if button.url
    }


def test_manager_gets_the_three_choices(
    staff: dict[str, Any],  # noqa: F811
    admin_actor: Actor,
    settings: SettingsWrapper,
) -> None:
    settings.WEB_ORIGINS = ["https://crm.example.com"]
    settings.WEB_PUBLIC_URL = "https://crm.example.com"
    publish(admin_actor, [staff["sales"]])
    olga = Dialogue(staff["olga"])

    assert olga.say("/menu") == ["Что хотите сделать?"]
    assert olga.buttons() == [
        texts.BUTTON_MENU_TASK,
        texts.BUTTON_MENU_REQUEST,
        texts.BUTTON_OPEN_CRM,
    ]
    # D063: over https the CRM opens inside Telegram, as a Mini App.
    assert links(olga) == {}
    opened = {
        button.text: button.web_app.url
        for row in olga.keyboard.inline_keyboard
        for button in row
        if button.web_app
    }
    assert opened == {texts.BUTTON_OPEN_CRM: "https://crm.example.com/tg"}


def test_new_task_from_the_menu_runs_the_task_dialogue(staff: dict[str, Any]) -> None:  # noqa: F811
    olga = Dialogue(staff["olga"])
    olga.say("/menu")

    # The same dialogue as /task, started for the person who pressed the button.
    assert olga.press(texts.BUTTON_MENU_TASK) == [texts.TASK_CHOOSE_ASSIGNEE]
    olga.press(name_of(staff["anna"]))
    olga.say("Позвонить клиенту")
    olga.press(texts.BUTTON_SKIP)
    olga.press(texts.BUTTON_NO_DUE)
    olga.press("Обычный")
    olga.press(texts.BUTTON_CREATE_TASK)

    task = Task.objects.get()
    assert (task.title, task.author_id) == ("Позвонить клиенту", staff["olga"].user.pk)
    assert task.assignee_id == staff["anna"].user.pk


def test_request_from_the_menu_runs_the_request_dialogue(
    staff: dict[str, Any],  # noqa: F811
    admin_actor: Actor,
) -> None:
    publish(admin_actor, [staff["sales"]])
    olga = Dialogue(staff["olga"])
    olga.say("/menu")

    replies = olga.press(texts.BUTTON_MENU_REQUEST)

    # What /request answers for the same person.
    assert replies == Dialogue(staff["olga"]).say("/request")


def test_employee_is_offered_only_what_they_may_do(
    staff: dict[str, Any],  # noqa: F811
    admin_actor: Actor,
    settings: SettingsWrapper,
) -> None:
    publish(admin_actor, [staff["sales"]])
    anna = Dialogue(staff["anna"])

    # An employee creates neither tasks nor requests: only the way into the CRM.
    assert anna.say("/menu") == ["Что хотите сделать?"]
    assert anna.buttons() == [texts.BUTTON_OPEN_CRM]

    # `localhost` is not accepted by Telegram on a button: it goes into the text.
    settings.WEB_PUBLIC_URL = "http://localhost:3000"
    assert anna.say("/menu") == ["Что хотите сделать?\n\nCRM: http://localhost:3000"]
    assert anna.buttons() == []

    # A button kept from somebody else's menu does nothing for her.
    olga = Dialogue(staff["olga"])
    olga.say("/menu")
    assert anna.press_data(olga.data_of(texts.BUTTON_MENU_TASK)) == [texts.TASK_NOT_ALLOWED]
    assert not Task.objects.exists()


def test_start_shows_the_menu_to_an_employee_and_help_to_a_stranger(
    staff: dict[str, Any],  # noqa: F811
) -> None:
    assert Dialogue(staff["olga"]).say("/start")[0].startswith("Что хотите сделать?")

    # A Telegram account that no CRM account is bound to.
    visitor = Dialogue(Employee(staff["anna"].user, "", 999_000_111))
    assert visitor.say("/start") == [texts.START_HELP]
    assert visitor.say("/menu") == [texts.REQUEST_NOT_LINKED]


def test_menu_leaves_an_unfinished_dialogue(staff: dict[str, Any]) -> None:  # noqa: F811
    olga = Dialogue(staff["olga"])
    olga.say("/task")
    olga.press(name_of(staff["anna"]))  # the bot now waits for a title

    assert olga.say("/menu")[0].startswith("Что хотите сделать?")
    # The next text is not taken for the title of that task.
    olga.say("Позвонить клиенту")
    assert not Task.objects.exists()
