from collections.abc import Iterable, Iterator
from typing import override

from pygoerrors.errors import _from_exception
from pygoerrors.helpers import Nil, NilType
from pygoerrors.protocols import Error


class ErrorIterable[T: object](Iterable[T]):
    def __init__(self, iterable: Iterable[T], *, error: Error = Nil):
        self.__error = error
        try:
            self.__iterator = iter(iterable)
        except Exception as e:  # noqa: BLE001 - Expose iterator failures via err().
            self.__iterator = iter(())
            self.__error = _from_exception(e)

    @override
    def __iter__(self) -> Iterator[T]:
        return self

    def __next__(self) -> T:
        if not isinstance(self.__error, NilType):
            raise StopIteration

        try:
            return self.__iterator.__next__()
        except StopIteration:
            raise
        except Exception as e:  # noqa: BLE001 - Expose iterator failures via err().
            self.__error = _from_exception(e)
            raise StopIteration

    def err(self) -> Error:
        return self.__error
