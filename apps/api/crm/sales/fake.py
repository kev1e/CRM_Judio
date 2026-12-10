"""A stand-in for the Google spreadsheet in tests and local runs."""

from crm.sales.gateway import Cell


class FakeSalesGateway:
    table: list[list[Cell]] = []
    error: Exception | None = None

    @classmethod
    def clear(cls) -> None:
        cls.table = []
        cls.error = None

    def rows(self) -> list[list[Cell]]:
        if FakeSalesGateway.error is not None:
            raise FakeSalesGateway.error
        return [list(row) for row in FakeSalesGateway.table]
