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


def test_decorator_success() -> None:
    @pygoerrors.to_errors
    def add_one(value: int) -> int:
        return value + 1

    assert add_one(41) == (42, pygoerrors.Nil)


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


def test_cache_ok_default_cache_is_per_function() -> None:
    cache_ok = pygoerrors.cache_ok()

    @cache_ok
    def first() -> pygoerrors.Result[int]:
        return 1, pygoerrors.Nil

    @cache_ok
    def second() -> pygoerrors.Result[int]:
        return 2, pygoerrors.Nil

    assert first() == (1, pygoerrors.Nil)
    assert second() == (2, pygoerrors.Nil)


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
