from collections.abc import Iterable, Iterator

import pytest

from pygoerrors import Error, NotSet, iterators, to_errors_iterable


def test_error_iterable_accepts_not_set() -> None:
    result = iterators.ErrorIterable([1, 2], error=NotSet)
    assert list(result) == [1, 2]
    assert result.err() is NotSet


def test_error_iterable_stops_on_false_valued_error() -> None:
    class FalseError(Error):
        def error(self) -> str:
            return "failure"

        def __bool__(self) -> bool:
            return False

    error = FalseError()
    result = iterators.ErrorIterable([1, 2], error=error)
    assert list(result) == []
    assert result.err() is error


def test_error_iterable_decorator_with_factory_failure() -> None:
    @to_errors_iterable
    def make_iterable() -> Iterable[int]:
        raise RuntimeError("factory failed")

    result = make_iterable()
    assert list(result) == []
    assert result.err().error() == "factory failed"


def test_error_iterable_with_iterator_initialization_failure() -> None:
    class FailingIterable:
        def __iter__(self) -> Iterator[int]:
            raise RuntimeError("iterator failed")

    result = iterators.ErrorIterable(FailingIterable())
    assert list(result) == []
    assert result.err().error() == "iterator failed"


@pytest.mark.parametrize("stage", ["factory", "iter", "next"])
def test_error_iterable_handles_unprintable_exception(stage: str) -> None:
    class UnprintableError(Exception):
        def __str__(self) -> str:
            raise ValueError("cannot render message")

    class Source:
        def __iter__(self) -> Iterator[int]:
            if stage == "iter":
                raise UnprintableError
            return stream()

    def stream() -> Iterator[int]:
        yield 1
        raise UnprintableError

    @to_errors_iterable
    def make_iterable() -> Iterable[int]:
        if stage == "factory":
            raise UnprintableError
        return Source()

    result = make_iterable()
    assert list(result) == ([1] if stage == "next" else [])
    assert result.err().error() == "UnprintableError"


def test_error_iterable_with_error():
    def generator():
        yield 1
        yield 2
        raise ValueError("error")

    iterator = iterators.ErrorIterable(generator())
    collected = list(iterator)

    assert len(collected) == 2
    assert iterator.err().error() == "error"


def test_error_iterable_with_early_error():
    def generator():
        yield 1
        yield 2
        raise ValueError("error")
        yield 3

    iterator = iterators.ErrorIterable(generator())
    collected = list(iterator)

    assert len(collected) == 2
    assert iterator.err().error() == "error"
