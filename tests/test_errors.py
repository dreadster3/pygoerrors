from typing import override

import pygoerrors


def test_error_representation():
    err = pygoerrors.new("test")

    assert repr(err) == "test", err


def test_error_str():
    err = pygoerrors.new("test")

    assert str(err) == "test", err


def test_error_bool():
    err = pygoerrors.new("test")

    assert bool(err)


def test_error_bool_false():
    err = pygoerrors.Nil

    assert not bool(err)


def test_empty_error_is_distinct_from_nil() -> None:
    @pygoerrors.to_errors
    def fail() -> int:
        raise TimeoutError

    for error in (pygoerrors.new(""), fail()[1]):
        assert error
        for sentinel in (pygoerrors.Nil, pygoerrors.NotSet):
            assert not error.__eq__(sentinel)
            assert not sentinel.__eq__(error)
            assert not pygoerrors.is_(error, sentinel)
            assert not pygoerrors.is_(sentinel, error)
    assert pygoerrors.is_(pygoerrors.Nil, pygoerrors.NotSet)


def test_false_valued_error_is_not_treated_as_nil() -> None:
    class FalseError(pygoerrors.Error):
        def error(self) -> str:
            return "failed"

        def __bool__(self) -> bool:
            return False

    error = FalseError()
    wrapped = pygoerrors.errorf("wrapped: %w", error)
    assert pygoerrors.is_(wrapped, error)
    assert pygoerrors.as_(wrapped, FalseError) is error
    assert pygoerrors.as_(error, FalseError) is error
    assert pygoerrors.join(pygoerrors.Nil, error, pygoerrors.NotSet).error() == "failed"


def test_error_is():
    err = pygoerrors.new("test")
    err2 = pygoerrors.new("test")

    assert pygoerrors.is_(err, err2)


def test_error_is_different():
    err = pygoerrors.new("test")
    err2 = pygoerrors.new("test2")

    assert not pygoerrors.is_(err, err2)


def test_error_as():
    class SpecialError(pygoerrors.Error):
        def __init__(self, some_prop: int):
            self.__some_prop = some_prop

        @override
        def error(self) -> str:
            return f"special(some_prop={self.__some_prop})"

    def work() -> tuple[int, pygoerrors.Error]:
        return 0, SpecialError(1)

    _, err = work()
    err2 = pygoerrors.as_(err, SpecialError)

    assert err == err2
    assert type(err2) is SpecialError


def test_error_as_none():
    class SpecialError(pygoerrors.Error):
        def __init__(self, some_prop: int):
            self.__some_prop = some_prop

        @override
        def error(self) -> str:
            return f"special(some_prop={self.__some_prop})"

    def work() -> tuple[int, pygoerrors.Error]:
        return 10, pygoerrors.Nil

    _, err = work()
    err2 = pygoerrors.as_(err, SpecialError)

    assert err == err2
    assert err2 == pygoerrors.Nil


def test_error_join():
    err1 = pygoerrors.new("test1")
    err2 = pygoerrors.new("test2")

    actual = pygoerrors.join(err1, err2)
    expected = pygoerrors.new("test1\ntest2")

    assert actual == expected


def test_deep_join_renders_and_can_be_inspected() -> None:
    leaf = pygoerrors.new("leaf")
    wrapped = pygoerrors.errorf("context: %w", leaf)
    joined = pygoerrors.join(leaf, wrapped, leaf)
    for _ in range(1_500):
        joined = pygoerrors.join(joined)

    assert joined.error() == "leaf\ncontext: leaf\nleaf"
    assert pygoerrors.is_(joined, leaf)


def test_inspect_nested_joined_errors_in_order() -> None:
    class SpecialError(pygoerrors.Error):
        def error(self) -> str:
            return "special"

    first, second = SpecialError(), SpecialError()
    other = pygoerrors.new("other")
    joined = pygoerrors.join(other, pygoerrors.join(first, second))
    wrapped = pygoerrors.errorf("outer: %w", joined)

    assert wrapped.error() == "outer: other\nspecial\nspecial"
    assert pygoerrors.is_(wrapped, other)
    assert pygoerrors.is_(wrapped, first)
    assert not pygoerrors.is_(wrapped, pygoerrors.new("missing"))
    assert pygoerrors.as_(wrapped, SpecialError) is first


def test_inspection_ignores_noncallable_unwrap() -> None:
    class FieldError(pygoerrors.Error):
        unwrap = False

        def error(self) -> str:
            return "field error"

    class OtherError(pygoerrors.Error):
        def error(self) -> str:
            return "other"

    error = FieldError()
    assert not pygoerrors.is_(error, OtherError())
    assert pygoerrors.as_(error, OtherError) is pygoerrors.Nil


def test_inspect_cyclic_and_equal_message_wrappers() -> None:
    class Wrapper(pygoerrors.Error):
        def __init__(self, cause: pygoerrors.Error):
            self.cause = cause

        def error(self) -> str:
            return "wrapper"

        def unwrap(self) -> pygoerrors.Error:
            return self.cause

    class MissingError(pygoerrors.Error):
        def error(self) -> str:
            return "missing"

    leaf = pygoerrors.new("leaf")
    inner = Wrapper(leaf)
    outer = Wrapper(inner)
    assert pygoerrors.is_(outer, leaf)

    inner.cause = outer
    assert not pygoerrors.is_(outer, leaf)
    assert pygoerrors.as_(outer, MissingError) is pygoerrors.Nil
    assert pygoerrors.is_(pygoerrors.join(outer, leaf), leaf)

    outer.cause = outer
    assert not pygoerrors.is_(outer, leaf)
    assert pygoerrors.as_(outer, MissingError) is pygoerrors.Nil


def test_error_join_some_Nil():
    err1 = pygoerrors.new("test1")
    err2 = pygoerrors.new("test2")
    err3 = pygoerrors.Nil

    actual = pygoerrors.join(err1, err2, err3)
    expected = pygoerrors.new("test1\ntest2")

    assert actual == expected


def test_error_join_all_not_set():
    err1 = pygoerrors.Nil
    err2 = pygoerrors.Nil
    err3 = pygoerrors.Nil

    actual = pygoerrors.join(err1, err2, err3)
    expected = pygoerrors.Nil

    assert actual == expected


def test_error_join_empty():
    actual = pygoerrors.join()
    expected = pygoerrors.Nil

    assert actual == expected
