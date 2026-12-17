import functools
from asyncio import CancelledError
from collections.abc import (
    Awaitable,
    Callable,
    Coroutine,
    Hashable,
    Iterable,
    MutableMapping,
)
from contextlib import nullcontext
from inspect import get_annotations, iscoroutinefunction, unwrap
from threading import RLock
from typing import Any, Protocol, cast, get_args, get_origin, get_type_hints, overload

from cachetools import LRUCache
from cachetools.keys import typedkey

from pygoerrors.errors import _from_exception, new
from pygoerrors.helpers import Nil, NilType
from pygoerrors.iterators import ErrorIterable
from pygoerrors.protocols import Error, Result

_AUTO_DEFAULT = object()
_ZERO_VALUES = (
    (bool, False),
    (int, 0),
    (float, 0.0),
    (complex, 0j),
    (str, ""),
    (bytes, b""),
)


def _resolve_default(
    func: Callable[..., object], default: object, *, awaiting: bool = False
) -> object:
    if default is not _AUTO_DEFAULT:
        return default

    try:
        annotation = get_annotations(func).get("return")
        if isinstance(annotation, str):
            annotation = get_type_hints(func).get("return")
        if awaiting and not iscoroutinefunction(unwrap(func)):
            if get_origin(annotation) not in (Awaitable, Coroutine):
                return None
            args = get_args(annotation)
            annotation = args[-1] if args else None
    except Exception:  # noqa: BLE001 - Unresolvable annotations must not prevent decorating the function.
        return None

    return next(
        (value for builtin, value in _ZERO_VALUES if annotation is builtin), None
    )


class _ErrorDecoratorWithDefault[T](Protocol):
    @overload
    def __call__[**P](self, func: Callable[P, T], /) -> Callable[P, Result[T]]: ...

    @overload
    def __call__[**P](
        self, func: Callable[P, T | None], /
    ) -> Callable[P, Result[T | None]]: ...


class _ErrorDecoratorWithNone(Protocol):
    def __call__[T, **P](
        self, func: Callable[P, T], /
    ) -> Callable[P, Result[T | None]]: ...


@overload
def to_errors[T: (bool, int, float, complex, str, bytes), **P](func: Callable[P, T]) -> Callable[P, Result[T]]: ...


@overload
def to_errors[T, **P](func: Callable[P, T]) -> Callable[P, Result[T | None]]: ...


@overload
def to_errors(*, default: None) -> _ErrorDecoratorWithNone: ...


@overload
def to_errors[T](*, default: T) -> _ErrorDecoratorWithDefault[T]: ...


def to_errors(
    func: Callable[..., object] | None = None,
    *,
    default: object = _AUTO_DEFAULT,
) -> Callable[..., object]:
    """Return (value, Nil) on success or (default, error) on exception.

    If omitted, default is the zero value for a supported scalar return annotation, or None.
    """

    def decorate[**P](fn: Callable[P, object], /) -> Callable[P, Result[object]]:
        fallback = _resolve_default(fn, default)

        @functools.wraps(fn)
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> Result[object]:
            try:
                return fn(*args, **kwargs), Nil
            except Exception as e:  # noqa: BLE001 - Translate exceptions into error values.
                return fallback, _from_exception(e)

        return wrapped

    return decorate if func is None else decorate(func)


type _AsyncResult[T, **P] = Callable[P, Coroutine[Any, Any, Result[T]]]


class _AsyncErrorDecorator(Protocol):
    @overload
    def __call__[T: (bool, int, float, complex, str, bytes), **P](
        self, func: Callable[P, Awaitable[T]], /
    ) -> _AsyncResult[T, P]: ...

    @overload
    def __call__[T, **P](self, func: Callable[P, Awaitable[T]], /) -> _AsyncResult[T | None, P]: ...


class _AsyncErrorDecoratorWithDefault[T](Protocol):
    @overload
    def __call__[**P](self, func: Callable[P, Awaitable[T]], /) -> _AsyncResult[T, P]: ...

    @overload
    def __call__[**P](self, func: Callable[P, Awaitable[T | None]], /) -> _AsyncResult[T | None, P]: ...


class _AsyncErrorDecoratorWithNone(Protocol):
    def __call__[T, **P](self, func: Callable[P, Awaitable[T]], /) -> _AsyncResult[T | None, P]: ...


@overload
def to_errors_async[T: (bool, int, float, complex, str, bytes), **P](
    func: Callable[P, Awaitable[T]],
) -> _AsyncResult[T, P]: ...


@overload
def to_errors_async[T, **P](func: Callable[P, Awaitable[T]]) -> _AsyncResult[T | None, P]: ...


@overload
def to_errors_async(*, cancel_as_error: bool = False) -> _AsyncErrorDecorator: ...


@overload
def to_errors_async(*, default: None, cancel_as_error: bool = False) -> _AsyncErrorDecoratorWithNone: ...


@overload
def to_errors_async[T](*, default: T, cancel_as_error: bool = False) -> _AsyncErrorDecoratorWithDefault[T]: ...


def to_errors_async(
    func: Callable[..., Awaitable[object]] | None = None,
    *,
    cancel_as_error: bool = False,
    default: object = _AUTO_DEFAULT,
) -> Callable[..., object]:
    """Return async failures with the same defaults as to_errors. Cancellation propagates unless opted in."""

    def decorate[**P](fn: Callable[P, Awaitable[object]], /) -> _AsyncResult[object, P]:
        fallback = _resolve_default(fn, default, awaiting=True)

        @functools.wraps(fn)
        async def wrapped(*args: P.args, **kwargs: P.kwargs) -> Result[object]:
            try:
                return await fn(*args, **kwargs), Nil
            except CancelledError:
                if not cancel_as_error:
                    raise
                return fallback, new("task cancelled")
            except Exception as e:  # noqa: BLE001 - Translate exceptions into error values.
                return fallback, _from_exception(e)

        return wrapped

    return decorate if func is None else decorate(func)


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
            Arguments must be hashable. Only access to the default cache is synchronized.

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
            key = typedkey(
                namespace,
                *cast(tuple[Hashable, ...], args),
                **cast(dict[str, Hashable], kwargs),
            )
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
