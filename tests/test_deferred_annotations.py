import asyncio
import sys
from typing import TYPE_CHECKING, assert_type

import pytest

from pygoerrors import Result, to_errors, to_errors_async

if TYPE_CHECKING:
    from pathlib import Path  # noqa: TC004 - The test requires an unresolved runtime name.


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Native deferred annotations require Python 3.14")
def test_automatic_defaults_ignore_deferred_parameter_annotations() -> None:
    @to_errors
    def load(path: Path | None) -> int:
        raise ValueError("unavailable")

    @to_errors_async
    async def load_async(path: Path | None) -> list[int]:
        raise ValueError("unavailable")

    value, err = assert_type(load(None), Result[int])
    rows, async_err = assert_type(asyncio.run(load_async(None)), Result[list[int]])
    assert (value, rows) == (0, [])
    assert err.error() == async_err.error() == "unavailable"
