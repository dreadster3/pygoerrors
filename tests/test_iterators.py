from collections.abc import Iterable, Iterator

from pygoerrors import iterators, to_errors_iterable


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
