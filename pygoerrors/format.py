import re

from pygoerrors.errors import stringError, wrappedError
from pygoerrors.protocols import Error


def errorf(format_str: str, *args: object) -> Error:
    """
    Format a string and an error. Use `%w` to wrap an error

    Args:
        format_str: The string to format
        args: The arguments to format, followed by the error if using `%w`

    Returns:
        A new error with the formatted string and wrapped error.

    Raises:
        ValueError: When no argument is provided for `%w`
        TypeError: When the argument for `%w` doesn't implement the Error protocol
    """
    wrap_positions = [match.start() for match in re.finditer(r"%%|%w", format_str) if match[0] == "%w"]
    if not wrap_positions:
        return stringError(format_str % args)
    if len(wrap_positions) > 1:
        raise ValueError("Only one '%w' verb is allowed in format string")
    if not args:
        raise ValueError("No arguments provided for '%w'")

    err = args[-1]
    if not isinstance(err, Error):
        raise TypeError("The argument for '%w' must implement the Error protocol")

    idx = wrap_positions[0]
    message = err.error().replace("%", "%%")
    fmt = format_str[:idx] + message + format_str[idx + 2 :]
    return wrappedError(fmt % args[:-1], err)
