import asyncio
from collections import Counter, defaultdict
from collections.abc import Iterable, MutableMapping
from typing import assert_type

import cachetools
import pytest

import pygoerrors


def some_function() -> int:
    raise RuntimeError("some error")


def generator() -> Iterable[int]:
    yield 1
    yield 2
    raise RuntimeError("some error")


def test_decorator() -> None:
    wrapped = pygoerrors.to_errors(some_function)

    result, err = assert_type(wrapped(), tuple[int | None, pygoerrors.Error])

    assert result is None
    assert err.error() == "some error"


def test_decorator_handles_unprintable_exception() -> None:
    class UnprintableError(Exception):
        def __str__(self) -> str:
            raise ValueError("cannot render message")

    @pygoerrors.to_errors
    def fail() -> int:
        raise UnprintableError

    value, err = fail()
    assert value is None
    assert err.error() == "UnprintableError"


def test_decorator_success() -> None:
    @pygoerrors.to_errors
    def add_one(value: int) -> int:
        return value + 1

    assert add_one(41) == (42, pygoerrors.Nil)


def test_async_decorator_converts_exceptions_after_await() -> None:
    @pygoerrors.to_errors_async
    async def lookup(key: str, *, missing: bool = False) -> int:
        await asyncio.sleep(0)
        if missing:
            raise LookupError(key)
        return len(key)

    assert asyncio.run(lookup("host")) == (4, pygoerrors.Nil)
    value, err = assert_type(asyncio.run(lookup("host", missing=True)), tuple[int | None, pygoerrors.Error])
    assert value is None
    assert err.error() == "host"


def test_async_decorator_propagates_cancellation() -> None:
    async def run() -> None:
        started = asyncio.Event()

        @pygoerrors.to_errors_async
        async def wait() -> None:
            started.set()
            await asyncio.Future[None]()

        task = asyncio.create_task(wait())
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run())


def test_async_decorator_can_return_cancellation_as_an_error() -> None:
    async def run() -> None:
        started = asyncio.Event()

        @pygoerrors.to_errors_async(cancel_as_error=True)
        async def wait(*, value: int) -> int:
            started.set()
            await asyncio.Future[None]()
            return value

        task = asyncio.create_task(wait(value=42))
        await started.wait()
        task.cancel()
        value, err = assert_type(await task, tuple[int | None, pygoerrors.Error])
        assert value is None
        assert err.error() == "task cancelled"

    asyncio.run(run())


def test_iterable_decorator():
    wrapped = pygoerrors.to_errors_iterable(generator)

    iterator = wrapped()
    assert not iterator.err()

    collected = list(iterator)

    assert len(collected) == 2
    assert iterator.err()
    assert iterator.err().error() == "some error"


@pytest.mark.parametrize("cache", [{}, cachetools.LRUCache(0)])
def test_cache_error_decorator(cache: MutableMapping[object, object]) -> None:
    calls = 0

    @pygoerrors.cache_ok(cache=cache)
    def other_function(test: int) -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return test, pygoerrors.new("error")

    _, err = other_function(10)
    _, err = other_function(10)
    _, err = other_function(10)
    _, err = other_function(10)

    assert err
    assert err.error() == "error"
    assert calls == 4


def test_cache_ok_decorator() -> None:
    calls = 0

    @pygoerrors.cache_ok(cache={})
    def other_function(test: int) -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return test, pygoerrors.Nil

    _, err = other_function(10)
    _, err = other_function(10)
    _, err = other_function(10)
    _, err = other_function(10)

    assert not err
    assert calls == 1


def test_cache_ok_returns_success_when_cache_rejects_write() -> None:
    cache: cachetools.LRUCache[object, object] = cachetools.LRUCache(0)
    calls = 0

    @pygoerrors.cache_ok(cache=cache)
    def lookup() -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return calls, pygoerrors.Nil

    assert lookup() == (1, pygoerrors.Nil)
    assert lookup() == (2, pygoerrors.Nil)
    assert not cache


def test_cache_ok_default_cache_is_per_function() -> None:
    cache_ok = pygoerrors.cache_ok()
    calls = 0

    @cache_ok
    def first(key: int) -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return key + 1, pygoerrors.Nil

    @cache_ok
    def second(key: int) -> pygoerrors.Result[int]:
        return key, pygoerrors.Nil

    assert first(0) == (1, pygoerrors.Nil)
    for key in range(128):
        assert second(key) == (key, pygoerrors.Nil)
    assert first(0) == (1, pygoerrors.Nil)
    assert calls == 1


@pytest.mark.parametrize("cache", [None, {}], ids=["default-lru", "custom-dict"])
def test_cache_ok_default_capacity_and_custom_override(cache: MutableMapping[object, object] | None) -> None:
    calls: list[int] = []

    @pygoerrors.cache_ok(cache=cache)
    def lookup(key: int) -> pygoerrors.Result[int]:
        calls.append(key)
        return key, pygoerrors.Nil

    for key in range(128):
        assert lookup(key) == (key, pygoerrors.Nil)
    assert lookup(0) == (0, pygoerrors.Nil)  # Refresh the oldest entry.
    assert lookup(128) == (128, pygoerrors.Nil)
    assert lookup(0) == (0, pygoerrors.Nil)
    assert lookup(1) == (1, pygoerrors.Nil)

    assert calls == list(range(129)) + ([1] if cache is None else [])


@pytest.mark.parametrize("cache", [{}, cachetools.LRUCache(4)])
def test_cache_ok_shared_cache_is_per_function(cache: MutableMapping[object, object]) -> None:
    calls = []

    @pygoerrors.cache_ok(cache=cache)
    def first() -> pygoerrors.Result[int]:
        calls.append("first")
        return 1, pygoerrors.Nil

    @pygoerrors.cache_ok(cache=cache)
    def second() -> pygoerrors.Result[int]:
        calls.append("second")
        return 2, pygoerrors.Nil

    for _ in range(2):
        assert first() == (1, pygoerrors.Nil)
        assert second() == (2, pygoerrors.Nil)

    assert calls == ["first", "second"]


def test_cache_failures_do_not_evict_successes() -> None:
    class FalseError(pygoerrors.Error):
        def error(self) -> str:
            return "failed"

        def __bool__(self) -> bool:
            return False

    calls = []
    error = FalseError()

    @pygoerrors.cache_ok(cache=cachetools.LRUCache(1))
    def work(key: int) -> pygoerrors.Result[int]:
        calls.append(key)
        return key, error if key == 2 else pygoerrors.Nil

    assert work(1)[1] is pygoerrors.Nil
    assert work(2)[1] is error
    assert work(1)[1] is pygoerrors.Nil
    assert work(2)[1] is error
    assert calls == [1, 2, 2]


@pytest.mark.parametrize("cache", [defaultdict(lambda: (0, pygoerrors.Nil)), Counter()])
def test_cache_lookup_ignores_mapping_defaults(cache: MutableMapping[object, object]) -> None:
    calls = 0

    @pygoerrors.cache_ok(cache=cache)
    def answer() -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return 42, pygoerrors.Nil

    assert answer() == (42, pygoerrors.Nil)
    assert answer() == (42, pygoerrors.Nil)
    assert calls == 1


def test_cache_keys_distinguish_argument_types() -> None:
    calls = 0

    @pygoerrors.cache_ok()
    def type_name(value: object, *, other: object) -> pygoerrors.Result[str]:
        nonlocal calls
        calls += 1
        return f"{type(value).__name__}, {type(other).__name__}", pygoerrors.Nil

    for _ in range(2):
        assert type_name(1, other=1) == ("int, int", pygoerrors.Nil)
        assert type_name(True, other=1) == ("bool, int", pygoerrors.Nil)
        assert type_name(1, other=1.0) == ("int, float", pygoerrors.Nil)
    assert calls == 3


def test_cache_ok_decorator_with_ttl() -> None:
    calls = 0
    now = 0

    @pygoerrors.cache_ok(cache=cachetools.TTLCache(128, 10, timer=lambda: now))
    def other_function(test: int) -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return test, pygoerrors.Nil

    assert other_function(10) == (10, pygoerrors.Nil)
    now = 9
    assert other_function(10) == (10, pygoerrors.Nil)
    assert calls == 1
    now = 10
    assert other_function(10) == (10, pygoerrors.Nil)
    assert calls == 2
