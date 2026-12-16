"""The Telethon reader (D069), as far as it can be checked without Telegram:
what is refused before any connection, and how a message is read."""

from datetime import UTC, datetime

import pytest
from pytest_django.fixtures import Settings as SettingsWrapper
from telethon import types  # type: ignore[import-untyped]

from crm.adsearch import gateway
from crm.adsearch.gateway import NotConfiguredError
from crm.adsearch.telethon_gateway import TelethonGateway, convert_message

WHEN = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def test_nothing_is_connected_without_the_account(settings: SettingsWrapper) -> None:
    settings.ADSEARCH_TELEGRAM_API_ID = 0
    settings.ADSEARCH_TELEGRAM_API_HASH = ""
    settings.ADSEARCH_TELEGRAM_SESSION = ""
    assert not gateway.is_configured()
    with pytest.raises(NotConfiguredError):
        TelethonGateway().open()

    # A session text that is not one: refused before any connection is made.
    settings.ADSEARCH_TELEGRAM_API_ID = 1
    settings.ADSEARCH_TELEGRAM_API_HASH = "hash"
    settings.ADSEARCH_TELEGRAM_SESSION = "not a session"
    assert gateway.is_configured()
    reader = TelethonGateway()
    with pytest.raises(NotConfiguredError):
        reader.open()
    reader.close()  # closing what was never opened is harmless


def test_a_message_is_read_into_what_the_search_needs() -> None:
    message = types.Message(
        id=7,
        peer_id=types.PeerChannel(111),
        date=WHEN,
        message="Купить со скидкой",
        views=1500,
        grouped_id=42,
        entities=[
            types.MessageEntityTextUrl(offset=0, length=6, url="https://shop.example/?ref=1")
        ],
        reply_markup=types.ReplyInlineMarkup(
            rows=[
                types.KeyboardInlineButtonRow(
                    buttons=[
                        types.KeyboardInlineButton(
                            text="Перейти", type=types.InlineButtonTypeUrl("https://shop.example/")
                        ),
                        # A button without an address is of no interest to the search.
                        types.KeyboardInlineButton(
                            text="Позже", type=types.InlineButtonTypeCallback(data=b"x")
                        ),
                    ]
                )
            ]
        ),
    )
    read = convert_message(message)
    assert (read.id, read.date, read.text, read.views, read.grouped_id) == (
        7,
        WHEN,
        "Купить со скидкой",
        1500,
        42,
    )
    assert read.links == ["https://shop.example/?ref=1"]
    assert read.buttons == [("Перейти", "https://shop.example/")]
    assert (read.media_type, read.is_service) == (None, False)


def test_a_service_message_is_marked() -> None:
    service = types.MessageService(
        id=8,
        peer_id=types.PeerChannel(111),
        date=WHEN.replace(tzinfo=None),
        action=types.MessageActionPinMessage(),
    )
    read = convert_message(service)
    assert read.is_service
    # A time without a zone is taken for UTC.
    assert read.date == WHEN
