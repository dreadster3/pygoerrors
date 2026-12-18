import asyncio
from collections.abc import Awaitable
from typing import Annotated, assert_type

from pygoerrors import Result, to_errors, to_errors_async


def test_automatic_defaults_resolve_quoted_types_inside_wrappers() -> None:
    @to_errors
    def load() -> Annotated["int", "marker"]:
        raise ValueError("unavailable")

    async def fail() -> str:
        raise ValueError("unavailable")

    @to_errors_async
    def lookup() -> Awaitable["str"]:
        return fail()

    number, err = assert_type(load(), Result[int])
    text, async_err = assert_type(asyncio.run(lookup()), Result[str])
    assert (number, text) == (0, "")
    assert err.error() == async_err.error() == "unavailable"
