import time
from collections.abc import Iterable, MutableMapping

import cachetools
import pytest

import pygoerrors


def some_function() -> int:
    raise RuntimeError("some error")


def generator() -> Iterable[int]:
    yield 1
    yield 2
    raise RuntimeError("some error")


def test_decorator():
    wrapped = pygoerrors.to_errors(some_function)

    _, err = wrapped()

    assert err
    assert err.error() == "some error"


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


def test_cache_ok_decorator_with_ttl() -> None:
    calls = 0

    @pygoerrors.cache_ok(cache=cachetools.TTLCache(128, 0.1))
    def other_function(test: int) -> pygoerrors.Result[int]:
        nonlocal calls
        calls += 1
        return test, pygoerrors.Nil

    _, err = other_function(10)
    _, err = other_function(10)
    time.sleep(0.1)
    _, err = other_function(10)
    _, err = other_function(10)

    assert not err
    assert calls == 2
