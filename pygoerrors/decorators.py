import functools
from collections.abc import Awaitable, Callable, Coroutine, Iterable, MutableMapping
from contextlib import nullcontext
from threading import RLock
from typing import Any

from cachetools import LRUCache
from cachetools.keys import typedkey

from pygoerrors.errors import _from_exception
from pygoerrors.helpers import Nil, NilType
from pygoerrors.iterators import ErrorIterable
from pygoerrors.protocols import Error


def to_errors[T: object, **P](func: Callable[P, T]) -> Callable[P, tuple[T | None, Error]]:
    """
    Wraps a function to make sure exceptions are returned as errors

    Args:
        func: The function to wrap

    Returns:
        A wrapped function returning (value, Nil) on success or (None, error) on failure.
    """

    @functools.wraps(func)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> tuple[T | None, Error]:
        try:
            return func(*args, **kwargs), Nil
        except Exception as e:  # noqa: BLE001 - Translate exceptions into error values.
            return None, _from_exception(e)

    return wrapped


def to_errors_async[T: object, **P](
    func: Callable[P, Awaitable[T]],
) -> Callable[P, Coroutine[Any, Any, tuple[T | None, Error]]]:
    """Await a function and return ordinary exceptions as errors. Cancellation propagates."""

    @functools.wraps(func)
    async def wrapped(*args: P.args, **kwargs: P.kwargs) -> tuple[T | None, Error]:
        try:
            return await func(*args, **kwargs), Nil
        except Exception as e:  # noqa: BLE001 - Translate exceptions into error values.
            return None, _from_exception(e)

    return wrapped


def to_errors_iterable[T: object, **P](
    func: Callable[P, Iterable[T]],
) -> Callable[P, ErrorIterable[T]]:
    """
    Wraps a function that returns an iterable into a function that returns an error iterable so that no exceptions are raised

    Args:
        func: The function to wrap

    Returns:
        The wrapped function
    """

    @functools.wraps(func)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> ErrorIterable[T]:
        try:
            iterable = func(*args, **kwargs)
        except Exception as e:  # noqa: BLE001 - Expose iterator failures via err().
            return ErrorIterable((), error=_from_exception(e))
        return ErrorIterable(iterable)

    return wrapped


def cache_ok[T: object, **P](
    cache: MutableMapping[Any, Any] | None = None,
) -> Callable[[Callable[P, tuple[T, Error]]], Callable[P, tuple[T, Error]]]:
    """
    Cache the result of a function if the result is not an error.

    Args:
        cache: Optional mutable mapping. Defaults to a 128-entry LRU cache per function.
            Keys are scoped to each function and distinguish argument types.
            Only access to the default cache is synchronized.

    Returns:
        Wrapped function
    """

    def decorator(
        func: Callable[P, tuple[T, Error]],
    ) -> Callable[P, tuple[T, Error]]:
        mapping = cache if cache is not None else LRUCache(maxsize=128)
        guard = RLock() if cache is None else nullcontext()
        namespace = object()

        @functools.wraps(func)
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> tuple[T, Error]:
            key = typedkey(namespace, *args, **kwargs)  # type: ignore[arg-type]  # Cache arguments must be hashable.
            with guard:
                cached = mapping.get(key)
            if cached is not None:
                return cached

            result = func(*args, **kwargs)
            if isinstance(result[1], NilType):
                with guard:
                    try:
                        mapping[key] = result
                    except ValueError:
                        # Bounded caches may reject an item that does not fit.
                        pass
            return result

        return wrapped

    return decorator
