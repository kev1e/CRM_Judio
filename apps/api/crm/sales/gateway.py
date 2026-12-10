"""The only place that reads the company's Google spreadsheet.

`get_gateway()` returns the reader named by `settings.SALES_GATEWAY`; the default
asks the Google Sheets API with a service account. The account's key comes from
the environment and is never logged or stored in the database.
"""

import base64
import binascii
import json
from typing import Protocol, cast
from urllib.parse import quote

import requests
from django.conf import settings
from django.utils.module_loading import import_string
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

REQUEST_TIMEOUT_SECONDS = 30
_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
_API = "https://sheets.googleapis.com/v4/spreadsheets"

Cell = str | int | float | bool


class SheetNotConfiguredError(Exception):
    """No spreadsheet or no key is set, or the key cannot be read."""


class SheetUnavailableError(Exception):
    """Google could not be reached or answered with a temporary error."""


class SheetRefusedError(Exception):
    """Google refused: the account has no access to the spreadsheet, or there is
    no such spreadsheet or sheet. Retrying will not help."""


class SalesGateway(Protocol):
    def rows(self) -> list[list[Cell]]:
        """Every line of the sales sheet, the heading first; raw values."""
        ...


def is_configured() -> bool:
    return bool(settings.SALES_SPREADSHEET_ID and settings.GOOGLE_SERVICE_ACCOUNT_KEY)


class GoogleSheetsGateway:
    def rows(self) -> list[list[Cell]]:
        if not is_configured():
            raise SheetNotConfiguredError()
        try:
            info = json.loads(base64.b64decode(settings.GOOGLE_SERVICE_ACCOUNT_KEY, validate=True))
            credentials = service_account.Credentials.from_service_account_info(  # type: ignore[no-untyped-call]
                info, scopes=[_SCOPE]
            )
        except (binascii.Error, ValueError, KeyError, TypeError) as error:
            raise SheetNotConfiguredError() from error
        sheet = quote(settings.SALES_SHEET_NAME, safe="")
        url = f"{_API}/{settings.SALES_SPREADSHEET_ID}/values/{sheet}"
        params = {
            # Numbers and dates as numbers, not as the text the sheet shows.
            "valueRenderOption": "UNFORMATTED_VALUE",
            "dateTimeRenderOption": "SERIAL_NUMBER",
            "majorDimension": "ROWS",
        }
        try:
            response = AuthorizedSession(credentials).get(  # type: ignore[no-untyped-call]
                url, params=params, timeout=REQUEST_TIMEOUT_SECONDS
            )
        except (GoogleAuthError, requests.RequestException) as error:
            raise SheetUnavailableError() from error
        if response.status_code in {400, 401, 403, 404}:
            raise SheetRefusedError()
        if response.status_code != 200:
            raise SheetUnavailableError()
        try:
            values = response.json().get("values", [])
        except ValueError as error:
            raise SheetUnavailableError() from error
        return cast(list[list[Cell]], values)


def get_gateway() -> SalesGateway:
    return cast(SalesGateway, import_string(settings.SALES_GATEWAY)())
