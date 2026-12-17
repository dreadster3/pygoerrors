from __future__ import annotations

from collections.abc import Iterator
from typing import override

from pygoerrors.helpers import Nil, NilType
from pygoerrors.protocols import Error, WrappedError


def new(message: str) -> Error:
    """
    Create a new error

    Args:
        message: The error message

    Returns:
        The new error
    """
    return stringError(message)


def _from_exception(exc: Exception) -> Error:
    try:
        message = str(exc)
    except Exception:  # noqa: BLE001 - Exception messages can fail to render.
        message = type(exc).__name__
    return new(message)


def _walk_errors(err: Error) -> Iterator[Error]:
    pending = [err]
    # Keep references so newly unwrapped objects cannot reuse a visited ID.
    seen: dict[int, Error] = {}
    while pending:
        current = pending.pop()
        if isinstance(current, NilType) or id(current) in seen:
            continue
        seen[id(current)] = current
        yield current

        if isinstance(current, jsonError):
            pending.extend(reversed(current.errors))
        elif isinstance(current, WrappedError):
            unwrap = current.unwrap
            if callable(unwrap):
                pending.append(unwrap())


def is_(err: Error, target: Error) -> bool:
    """
    Check whether an error or any of its wrapped or joined errors matches the target

    Args:
        err: The error to compare
        target: The target error to look for

    Returns:
        Whether the error is the same
    """
    if isinstance(err, NilType) or isinstance(target, NilType):
        return isinstance(err, NilType) and isinstance(target, NilType)

    return any(current == target for current in _walk_errors(err))


def as_[T: Error](err: Error, target: type[T]) -> T | NilType:
    """
    Return the first wrapped or joined error (including the root) of the target type

    Args:
        err: The error to convert as the target type
        target: The target type

    Returns:
        The error as the target type
    """
    for current in _walk_errors(err):
        if isinstance(current, target):
            return current
    return Nil


def join(*errs: Error) -> Error:
    """
    Returns an error that contains all the errors or Nil if all errors are Nil

    Args:
        errs: The errors to join

    Returns:
        The joined errors
    """
    errors = [err for err in errs if not isinstance(err, NilType)]

    if not errors:
        return Nil

    return jsonError(errors)


class stringError(Error):
    def __init__(self, error: str):
        self.__error = error

    @override
    def error(self) -> str:
        return self.__error


class jsonError(Error):
    def __init__(self, errs: list[Error]):
        self.errors = errs

    @override
    def error(self) -> str:
        pending = list(reversed(self.errors))
        messages: list[str] = []
        while pending:
            current = pending.pop()
            if type(current) is jsonError:
                pending.extend(reversed(current.errors))
            else:
                messages.append(current.error())
        return "\n".join(messages)


class wrappedError(Error, WrappedError):
    def __init__(self, msg: str, error: Error):
        self.__message = msg
        self.__error = error

    @override
    def unwrap(self) -> Error:
        return self.__error

    @override
    def error(self) -> str:
        return self.__message
