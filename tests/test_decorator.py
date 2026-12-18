from __future__ import annotations

import asyncio
import pickle
from collections import Counter, defaultdict
from collections.abc import Awaitable, Coroutine, Iterable, MutableMapping
from inspect import markcoroutinefunction
from typing import TYPE_CHECKING, Annotated, Any, assert_type

import cachetools
import pytest

import pygoerrors


@pytest.mark.parametrize("compare_bytes", [False, True])
def test_cache_ok_namespace_survives_serialization(compare_bytes: bool) -> None:
    def roundtrip(key: object) -> object:
        encoded = pickle.dumps(key)
        return encoded if compare_bytes else pickle.loads(encoded)

    class SerializingCache(dict[object, object]):
        def get(self, key: object, default: Any = None) -> Any:
            return super().get(roundtrip(key), default)

        def __setitem__(self, key: object, value: object) -> None:
            super().__setitem__(roundtrip(key), value)

    cache = SerializingCache()
    calls = 0

    @pygoerrors.cache_ok(cache=cache)
    def first() -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return 1, pygoerrors.Nil

    @pygoerrors.cache_ok(cache=cache)
    def second() -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return 2, pygoerrors.Nil

    for _ in range(2):
        assert first() == (1, pygoerrors.Nil)
        assert second() == (2, pygoerrors.Nil)
    assert calls == 2


def some_function() -> int:
    raise RuntimeError("some error")


def generator() -> Iterable[int]:
    yield 1
    yield 2
    raise RuntimeError("some error")


def test_decorator() -> None:
    wrapped = pygoerrors.to_errors(some_function)

    result, err = assert_type(wrapped(), pygoerrors.Result[int])

    assert result == 0
    assert err.error() == "some error"


def test_decorator_accepts_empty_call_and_direct_overrides() -> None:
    @pygoerrors.to_errors()
    def fail() -> int:
        return some_function()

    assert assert_type(fail(), pygoerrors.Result[int])[0] == 0

    with_value = pygoerrors.to_errors(some_function, default=1)
    with_factory = pygoerrors.to_errors(some_function, default_factory=lambda: 2)
    assert assert_type(with_value(), pygoerrors.Result[int])[0] == 1
    assert assert_type(with_factory(), pygoerrors.Result[int])[0] == 2


def test_async_decorator_accepts_direct_options() -> None:
    async def cancel() -> int:
        raise asyncio.CancelledError

    automatic = pygoerrors.to_errors_async(cancel, cancel_as_error=True)
    with_factory = pygoerrors.to_errors_async(cancel, cancel_as_error=True, default_factory=lambda: 3)
    with_value = pygoerrors.to_errors_async(cancel, cancel_as_error=True, default=4)
    assert assert_type(asyncio.run(automatic()), pygoerrors.Result[int])[0] == 0
    assert assert_type(asyncio.run(with_factory()), pygoerrors.Result[int])[0] == 3
    assert assert_type(asyncio.run(with_value()), pygoerrors.Result[int])[0] == 4


def test_decorator_handles_unprintable_exception() -> None:
    class UnprintableError(Exception):
        def __str__(self) -> str:
            raise ValueError("cannot render message")

    @pygoerrors.to_errors
    def fail() -> int:
        raise UnprintableError

    value, err = fail()
    assert value == 0
    assert err.error() == "UnprintableError"


def test_decorator_scalar_result() -> None:
    @pygoerrors.to_errors
    def div(a: int, b: int) -> int:
        if b == 0:
            raise RuntimeError("division by zero")
        return a // b

    value, err = div(10, 2)
    assert assert_type(value, int) == 5
    assert err is pygoerrors.Nil

    value, err = div(10, 0)
    assert assert_type(value, int) == 0
    assert err.error() == "division by zero"


def test_decorator_uses_explicit_default() -> None:
    @pygoerrors.to_errors(default=1)
    def parse(text: str, *, base: int = 10) -> int:
        return int(text, base)

    assert assert_type(parse("ff", base=16), pygoerrors.Result[int]) == (255, pygoerrors.Nil)
    value, err = parse("not a number")
    assert value == 1
    assert err != pygoerrors.Nil


@pytest.mark.parametrize(
    ("annotation", "expected"),
    [
        (bool, False),
        (int, 0),
        (Annotated[int, "marker"], 0),
        (float, 0.0),
        (complex, 0j),
        (str, ""),
        (bytes, b""),
        (list[str], []),
        (dict[str, int], {}),
        (set[str], set()),
        (frozenset[str], frozenset()),
        (tuple[int, str], ()),
        (bytearray, bytearray()),
        (int | None, None),
        ("MissingType", None),
    ],
)
def test_decorator_builtin_defaults(annotation: object, expected: object) -> None:
    def fail() -> object:
        raise ValueError("unavailable")

    fail.__annotations__["return"] = annotation
    value, err = pygoerrors.to_errors(fail)()
    assert value == expected
    assert type(value) is type(expected)
    assert err.error() == "unavailable"


class Rows(list[int]):
    pass


def test_decorator_does_not_invent_defaults_for_subclasses() -> None:
    @pygoerrors.to_errors
    def load() -> Rows:
        raise ValueError("unavailable")

    value, err = load()
    assert value is None
    assert err.error() == "unavailable"


if TYPE_CHECKING:
    from pathlib import Path


def test_automatic_defaults_ignore_unresolved_parameter_annotations() -> None:
    @pygoerrors.to_errors
    def load(path: Path | None) -> int:
        raise ValueError("unavailable")

    @pygoerrors.to_errors_async
    async def load_async(path: Path | None) -> int:
        raise ValueError("unavailable")

    assert load(None)[0] == 0
    assert asyncio.run(load_async(None))[0] == 0


def test_decorator_creates_a_fresh_list_for_each_failure() -> None:
    @pygoerrors.to_errors
    def load() -> list[int]:
        raise ValueError("unavailable")

    first, _ = assert_type(load(), pygoerrors.Result[list[int]])
    first.append(1)
    second, err = load()
    assert second == []
    assert err.error() == "unavailable"


def test_decorator_preserves_fixed_tuple_or_returns_empty_tuple() -> None:
    @pygoerrors.to_errors
    def load(*, fail: bool) -> tuple[int, str]:
        if fail:
            raise ValueError("unavailable")
        return 1, "ok"

    assert load(fail=False) == ((1, "ok"), pygoerrors.Nil)
    value, err = assert_type(load(fail=True), pygoerrors.Result[tuple[int, str] | tuple[()]])
    assert value == ()
    assert err.error() == "unavailable"


def test_decorator_explicit_none_disables_scalar_default() -> None:
    @pygoerrors.to_errors(default=None)
    def fail() -> int:
        raise ValueError("unavailable")

    value, err = assert_type(fail(), pygoerrors.Result[int | None])
    assert value is None
    assert err.error() == "unavailable"


def test_decorator_preserves_successful_none_with_default() -> None:
    @pygoerrors.to_errors(default="")
    def lookup(*, fail: bool) -> str | None:
        if fail:
            raise LookupError("not available")
        return None

    assert assert_type(lookup(fail=False), pygoerrors.Result[str | None]) == (None, pygoerrors.Nil)
    value, err = lookup(fail=True)
    assert value == ""
    assert err.error() == "not available"


def test_decorator_reuses_default_object() -> None:
    default: list[str] = []

    @pygoerrors.to_errors(default=default)
    def fail() -> list[str]:
        raise ValueError("unavailable")

    assert fail()[0] is fail()[0] is default


def test_decorator_default_factory_runs_only_on_failure() -> None:
    calls = 0

    def fallback() -> list[int]:
        nonlocal calls
        calls += 1
        return [0]

    @pygoerrors.to_errors(default_factory=fallback)
    def load(*, fail: bool) -> list[int]:
        if fail:
            raise ValueError("unavailable")
        return [1]

    assert load(fail=False) == ([1], pygoerrors.Nil)
    assert calls == 0
    first, err = assert_type(load(fail=True), pygoerrors.Result[list[int]])
    assert err.error() == "unavailable"
    first.append(2)
    second, _ = load(fail=True)
    assert second == [0]
    assert calls == 2


@pytest.mark.parametrize("decorate", [pygoerrors.to_errors, pygoerrors.to_errors_async])
def test_decorator_rejects_both_default_options(decorate: Any) -> None:
    with pytest.raises(TypeError, match="mutually exclusive"):
        decorate(default=None, default_factory=list)


def test_async_decorator_default_factory_handles_converted_cancellation() -> None:
    @pygoerrors.to_errors_async(default_factory=dict[str, int], cancel_as_error=True)
    async def load() -> dict[str, int]:
        await asyncio.sleep(0)
        raise asyncio.CancelledError

    first, err = assert_type(asyncio.run(load()), pygoerrors.Result[dict[str, int]])
    assert err.error() == "task cancelled"
    first["changed"] = 1
    assert asyncio.run(load())[0] == {}


def test_async_decorator_converts_exceptions_after_await() -> None:
    @pygoerrors.to_errors_async
    async def lookup(key: str, *, missing: bool = False) -> int:
        await asyncio.sleep(0)
        if missing:
            raise LookupError(key)
        return len(key)

    assert asyncio.run(lookup("host")) == (4, pygoerrors.Nil)
    value, err = assert_type(asyncio.run(lookup("host", missing=True)), pygoerrors.Result[int])
    assert value == 0
    assert err.error() == "host"


def test_async_decorator_defaults_use_the_awaited_type() -> None:
    async def fail() -> str:
        raise ValueError("unavailable")

    @pygoerrors.to_errors_async
    def lookup() -> Awaitable[str]:
        return fail()

    value, err = assert_type(asyncio.run(lookup()), pygoerrors.Result[str])
    assert value == ""
    assert err.error() == "unavailable"


def test_async_decorator_uses_the_future_result_annotation() -> None:
    @pygoerrors.to_errors_async
    def lookup() -> asyncio.Future[int]:
        future: asyncio.Future[int] = asyncio.get_running_loop().create_future()
        future.set_exception(ValueError("unavailable"))
        return future

    value, err = assert_type(asyncio.run(lookup()), pygoerrors.Result[int])
    assert value == 0
    assert err.error() == "unavailable"


def test_async_decorator_defaults_use_the_marked_coroutine_result_type() -> None:
    async def fail() -> str:
        raise ValueError("unavailable")

    @pygoerrors.to_errors_async
    @markcoroutinefunction
    def lookup() -> Coroutine[Any, Any, str]:
        return fail()

    value, err = assert_type(asyncio.run(lookup()), pygoerrors.Result[str])
    assert value == ""
    assert err.error() == "unavailable"


def test_async_decorator_does_not_unwrap_native_async_return_annotations() -> None:
    @pygoerrors.to_errors_async
    async def lookup() -> Awaitable[str]:
        raise ValueError("unavailable")

    value, err = assert_type(asyncio.run(lookup()), pygoerrors.Result[Awaitable[str] | None])
    assert value is None
    assert err.error() == "unavailable"


def test_async_decorator_creates_a_fresh_dict_for_each_failure() -> None:
    @pygoerrors.to_errors_async()
    async def load() -> dict[str, int]:
        raise ValueError("unavailable")

    first, _ = assert_type(asyncio.run(load()), pygoerrors.Result[dict[str, int]])
    first["changed"] = 1
    second, err = asyncio.run(load())
    assert second == {}
    assert err.error() == "unavailable"


def test_async_decorator_explicit_none_disables_scalar_default() -> None:
    @pygoerrors.to_errors_async(default=None)
    async def fail() -> int:
        raise ValueError("unavailable")

    value, err = assert_type(asyncio.run(fail()), pygoerrors.Result[int | None])
    assert value is None
    assert err.error() == "unavailable"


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


@pytest.mark.parametrize("default", [0, 1])
def test_async_decorator_can_return_cancellation_as_an_error(default: int) -> None:
    async def run() -> None:
        started = asyncio.Event()
        decorate = (
            pygoerrors.to_errors_async(cancel_as_error=True, default=default)
            if default
            else pygoerrors.to_errors_async(cancel_as_error=True)
        )

        @decorate
        async def wait(*, value: int) -> int:
            started.set()
            await asyncio.Future[None]()
            return value

        task = asyncio.create_task(wait(value=42))
        await started.wait()
        task.cancel()
        value, err = assert_type(await task, pygoerrors.Result[int])
        assert value == default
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


@pytest.mark.parametrize("cache", [None, {}])
def test_cache_ok_distinguishes_keyword_order(cache: MutableMapping[object, object] | None) -> None:
    calls = 0

    @pygoerrors.cache_ok(cache=cache)
    def names(**fields: int) -> pygoerrors.Result[tuple[str, ...]]:
        nonlocal calls
        calls += 1
        return tuple(fields), pygoerrors.Nil

    for _ in range(2):
        assert names(a=1, b=2) == (("a", "b"), pygoerrors.Nil)
        assert names(b=2, a=1) == (("b", "a"), pygoerrors.Nil)
    assert calls == 2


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
