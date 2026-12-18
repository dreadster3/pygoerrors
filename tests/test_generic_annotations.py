from __future__ import annotations

import asyncio
from typing import assert_type

from pygoerrors import Result, to_errors, to_errors_async


def test_generic_container_defaults_use_type_parameter_scope() -> None:
    @to_errors
    def load[T](item: T) -> list[T]:
        raise ValueError("unavailable")

    @to_errors_async
    async def load_async[T](item: T) -> dict[str, T]:
        raise ValueError("unavailable")

    rows, err = assert_type(load(1), Result[list[int]])
    record, async_err = assert_type(asyncio.run(load_async(1)), Result[dict[str, int]])
    assert (rows, record) == ([], {})
    assert err.error() == async_err.error() == "unavailable"
