import functools
import sys
from asyncio import CancelledError, Future, Task
from collections.abc import (
    Awaitable,
    Callable,
    Coroutine,
    Hashable,
    Iterable,
    MutableMapping,
)
from contextlib import nullcontext
from inspect import CO_COROUTINE, get_annotations, iscoroutinefunction, unwrap
from threading import RLock
from types import FunctionType, MethodType, SimpleNamespace
from typing import (
    Annotated,
    Any,
    ForwardRef,
    Protocol,
    cast,
    get_args,
    get_origin,
    get_type_hints,
    overload,
)
from uuid import uuid4

from cachetools import LRUCache
from cachetools.keys import typedkey

from pygoerrors.errors import _from_exception, new
from pygoerrors.helpers import Nil, NilType
from pygoerrors.iterators import ErrorIterable
from pygoerrors.protocols import Error, Result

if sys.version_info >= (3, 14):
    from annotationlib import Format

_AUTO_DEFAULT = object()
_DEFAULT_FACTORIES = (bool, int, float, complex, str, bytes, list, dict, set, frozenset, tuple, bytearray)


def _validate_defaults(default: object, default_factory: Callable[[], object] | None) -> None:
    if default_factory is not None and default is not _AUTO_DEFAULT:
        raise TypeError("default and default_factory are mutually exclusive")


def _resolve_default(
    func: Callable[..., object],
    default: object,
    default_factory: Callable[[], object] | None,
    *,
    awaiting: bool = False,
) -> Callable[[], object]:
    if default_factory is not None:
        return default_factory
    if default is not _AUTO_DEFAULT:
        return lambda: default

    try:
        if sys.version_info >= (3, 14):
            annotations = get_annotations(func, format=Format.FORWARDREF)
        else:
            annotations = get_annotations(func)
        annotation = annotations.get("return")
        original = unwrap(func)
        needs_awaited_type = False
        if awaiting:
            if isinstance(original, (FunctionType, MethodType)):
                # markcoroutinefunction changes the predicate, not what the annotation describes.
                needs_awaited_type = not (original.__code__.co_flags & CO_COROUTINE)
            else:
                needs_awaited_type = not iscoroutinefunction(original)
        while True:
            if isinstance(annotation, (str, ForwardRef)):
                # Other annotations may refer to names imported only for type checking.
                annotation = get_type_hints(
                    SimpleNamespace(__annotations__={"return": annotation}),
                    getattr(original, "__globals__", None),
                    {param.__name__: param for param in getattr(original, "__type_params__", ())},
                )["return"]
            origin = get_origin(annotation) or annotation
            if origin is Annotated:
                annotation = get_args(annotation)[0]
            elif needs_awaited_type:
                args = get_args(annotation) if origin in (Awaitable, Coroutine, Future, Task) else ()
                annotation = args[-1] if args else None
                needs_awaited_type = False
            else:
                break
    except Exception:  # noqa: BLE001 - Unresolvable annotations must not prevent decorating the function.
        origin = None

    return next((factory for factory in _DEFAULT_FACTORIES if origin is factory), lambda: None)


class _ErrorDecorator(Protocol):
    @overload
    def __call__[T: (bool, int, float, complex, str, bytes, bytearray), **P](
        self, func: Callable[P, T], /
    ) -> Callable[P, Result[T]]: ...

    @overload
    def __call__[E, **P](self, func: Callable[P, list[E]], /) -> Callable[P, Result[list[E]]]: ...

    @overload
    def __call__[K, V, **P](self, func: Callable[P, dict[K, V]], /) -> Callable[P, Result[dict[K, V]]]: ...

    @overload
    def __call__[E, **P](self, func: Callable[P, set[E]], /) -> Callable[P, Result[set[E]]]: ...

    @overload
    def __call__[E, **P](self, func: Callable[P, frozenset[E]], /) -> Callable[P, Result[frozenset[E]]]: ...

    @overload
    def __call__[*Ts, **P](
        self, func: Callable[P, tuple[*Ts]], /
    ) -> Callable[P, Result[tuple[*Ts] | tuple[()]]]: ...

    @overload
    def __call__[T, **P](self, func: Callable[P, T], /) -> Callable[P, Result[T | None]]: ...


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
def to_errors[T: (bool, int, float, complex, str, bytes, bytearray), **P](func: Callable[P, T]) -> Callable[P, Result[T]]: ...


@overload
def to_errors[E, **P](func: Callable[P, list[E]]) -> Callable[P, Result[list[E]]]: ...


@overload
def to_errors[K, V, **P](func: Callable[P, dict[K, V]]) -> Callable[P, Result[dict[K, V]]]: ...


@overload
def to_errors[E, **P](func: Callable[P, set[E]]) -> Callable[P, Result[set[E]]]: ...


@overload
def to_errors[E, **P](func: Callable[P, frozenset[E]]) -> Callable[P, Result[frozenset[E]]]: ...


@overload
def to_errors[*Ts, **P](func: Callable[P, tuple[*Ts]]) -> Callable[P, Result[tuple[*Ts] | tuple[()]]]: ...


@overload
def to_errors[T, **P](func: Callable[P, T]) -> Callable[P, Result[T | None]]: ...


@overload
def to_errors(*, default: None) -> _ErrorDecoratorWithNone: ...


@overload
def to_errors[T](*, default: T) -> _ErrorDecoratorWithDefault[T]: ...


@overload
def to_errors[T](*, default_factory: Callable[[], T]) -> _ErrorDecoratorWithDefault[T]: ...


@overload
def to_errors() -> _ErrorDecorator: ...


@overload
def to_errors[T, D, **P](func: Callable[P, T], *, default: D) -> Callable[P, Result[T | D]]: ...


@overload
def to_errors[T, D, **P](
    func: Callable[P, T], *, default_factory: Callable[[], D]
) -> Callable[P, Result[T | D]]: ...


def to_errors(
    func: Callable[..., object] | None = None,
    *,
    default: object = _AUTO_DEFAULT,
    default_factory: Callable[[], object] | None = None,
) -> Callable[..., object]:
    """Return (value, Nil) on success or (fallback, error) on exception.

    Use default_factory for a fresh fallback on each failure. Without an override,
    the fallback is a zero or empty value for a supported built-in annotation, or None.
    """
    _validate_defaults(default, default_factory)

    def decorate[**P](fn: Callable[P, object], /) -> Callable[P, Result[object]]:
        fallback = _resolve_default(fn, default, default_factory)

        @functools.wraps(fn)
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> Result[object]:
            try:
                return fn(*args, **kwargs), Nil
            except Exception as e:  # noqa: BLE001 - Translate exceptions into error values.
                return fallback(), _from_exception(e)

        return wrapped

    return decorate if func is None else decorate(func)


type _AsyncResult[T, **P] = Callable[P, Coroutine[Any, Any, Result[T]]]


class _AsyncErrorDecorator(Protocol):
    @overload
    def __call__[T: (bool, int, float, complex, str, bytes, bytearray), **P](
        self, func: Callable[P, Awaitable[T]], /
    ) -> _AsyncResult[T, P]: ...

    @overload
    def __call__[E, **P](self, func: Callable[P, Awaitable[list[E]]], /) -> _AsyncResult[list[E], P]: ...

    @overload
    def __call__[K, V, **P](self, func: Callable[P, Awaitable[dict[K, V]]], /) -> _AsyncResult[dict[K, V], P]: ...

    @overload
    def __call__[E, **P](self, func: Callable[P, Awaitable[set[E]]], /) -> _AsyncResult[set[E], P]: ...

    @overload
    def __call__[E, **P](self, func: Callable[P, Awaitable[frozenset[E]]], /) -> _AsyncResult[frozenset[E], P]: ...

    @overload
    def __call__[*Ts, **P](self, func: Callable[P, Awaitable[tuple[*Ts]]], /) -> _AsyncResult[tuple[*Ts] | tuple[()], P]: ...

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
def to_errors_async[T: (bool, int, float, complex, str, bytes, bytearray), **P](
    func: Callable[P, Awaitable[T]], *, cancel_as_error: bool = False
) -> _AsyncResult[T, P]: ...


@overload
def to_errors_async[E, **P](
    func: Callable[P, Awaitable[list[E]]], *, cancel_as_error: bool = False
) -> _AsyncResult[list[E], P]: ...


@overload
def to_errors_async[K, V, **P](
    func: Callable[P, Awaitable[dict[K, V]]], *, cancel_as_error: bool = False
) -> _AsyncResult[dict[K, V], P]: ...


@overload
def to_errors_async[E, **P](
    func: Callable[P, Awaitable[set[E]]], *, cancel_as_error: bool = False
) -> _AsyncResult[set[E], P]: ...


@overload
def to_errors_async[E, **P](
    func: Callable[P, Awaitable[frozenset[E]]], *, cancel_as_error: bool = False
) -> _AsyncResult[frozenset[E], P]: ...


@overload
def to_errors_async[*Ts, **P](
    func: Callable[P, Awaitable[tuple[*Ts]]], *, cancel_as_error: bool = False
) -> _AsyncResult[tuple[*Ts] | tuple[()], P]: ...


@overload
def to_errors_async[T, **P](
    func: Callable[P, Awaitable[T]], *, cancel_as_error: bool = False
) -> _AsyncResult[T | None, P]: ...


@overload
def to_errors_async(*, cancel_as_error: bool = False) -> _AsyncErrorDecorator: ...


@overload
def to_errors_async(*, default: None, cancel_as_error: bool = False) -> _AsyncErrorDecoratorWithNone: ...


@overload
def to_errors_async[T](*, default: T, cancel_as_error: bool = False) -> _AsyncErrorDecoratorWithDefault[T]: ...


@overload
def to_errors_async[T](
    *, default_factory: Callable[[], T], cancel_as_error: bool = False
) -> _AsyncErrorDecoratorWithDefault[T]: ...


@overload
def to_errors_async[T, D, **P](
    func: Callable[P, Awaitable[T]], *, default: D, cancel_as_error: bool = False
) -> _AsyncResult[T | D, P]: ...


@overload
def to_errors_async[T, D, **P](
    func: Callable[P, Awaitable[T]], *, default_factory: Callable[[], D], cancel_as_error: bool = False
) -> _AsyncResult[T | D, P]: ...


def to_errors_async(
    func: Callable[..., Awaitable[object]] | None = None,
    *,
    cancel_as_error: bool = False,
    default: object = _AUTO_DEFAULT,
    default_factory: Callable[[], object] | None = None,
) -> Callable[..., object]:
    """Return async failures with the same defaults as to_errors. Cancellation propagates unless opted in."""
    _validate_defaults(default, default_factory)

    def decorate[**P](fn: Callable[P, Awaitable[object]], /) -> _AsyncResult[object, P]:
        fallback = _resolve_default(fn, default, default_factory, awaiting=True)

        @functools.wraps(fn)
        async def wrapped(*args: P.args, **kwargs: P.kwargs) -> Result[object]:
            try:
                return await fn(*args, **kwargs), Nil
            except CancelledError:
                if not cancel_as_error:
                    raise
                return fallback(), new("task cancelled")
            except Exception as e:  # noqa: BLE001 - Translate exceptions into error values.
                return fallback(), _from_exception(e)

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
            Keys are scoped to each function and distinguish argument types and keyword order.
            Arguments must be hashable. Only access to the default cache is synchronized.

    Returns:
        Wrapped function
    """

    def decorator(
        func: Callable[P, tuple[T, Error]],
    ) -> Callable[P, tuple[T, Error]]:
        mapping = cache if cache is not None else LRUCache(maxsize=128)
        guard = RLock() if cache is None else nullcontext()
        namespace = uuid4().hex

        @functools.wraps(func)
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> tuple[T, Error]:
            key = typedkey(
                namespace,
                tuple(kwargs),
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
