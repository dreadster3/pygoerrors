# pygoerrors

Go-style error handling for Python. Return errors as values, wrap them with context, and inspect them without catching exceptions at each call site. Use the decorators to adapt code that already raises exceptions.

## Installation

Requires Python 3.12 or later.

```sh
pip install pygoerrors
```

## Usage

### Return a value or an error

`Result[T]` is a `(value, error)` tuple. Return `Nil` on success and check the error before using the value. `is_(err, Nil)` also recognizes the deprecated `NotSet` sentinel without treating other false-valued errors as success.

```python
from pygoerrors import Nil, Result, is_, new


def divide(numerator: float, denominator: float) -> Result[float | None]:
    if denominator == 0:
        return None, new("division by zero")
    return numerator / denominator, Nil


value, err = divide(10, 2)
assert is_(err, Nil)
assert value == 5.0

value, err = divide(10, 0)
assert not is_(err, Nil)
assert err.error() == "division by zero"
```

### Wrap, join, and inspect errors

Use `%w` to wrap a cause while adding context. Pass regular format arguments first and the error last. `join()` groups errors and skips `Nil`. Use `is_()` to look for an equal error and `as_()` to retrieve the first error of a given type (or `Nil` if none matches). The default equality for errors that inherit from `Error` compares message text.

```python
from pygoerrors import Error, Nil, as_, errorf, is_, join, new


class MissingSetting(Error):
    def __init__(self, key: str) -> None:
        self.key = key

    def error(self) -> str:
        return f"missing setting: {self.key}"


missing = MissingSetting("port")
wrapped = errorf("load %s: %w", "settings.toml", missing)
combined = join(wrapped, Nil, new("invalid hostname"))

assert combined.error() == "load settings.toml: missing setting: port\ninvalid hostname"
assert is_(combined, missing)
match = as_(combined, MissingSetting)
assert isinstance(match, MissingSetting)
assert match.key == "port"
```

### Define a custom wrapper

For standard wrapping, use `errorf()`. If you need a custom wrapper type, add a callable `unwrap(self) -> Error` method that returns the cause. You don't need to inherit from `WrappedError`. `is_()` and `as_()` follow the cause for you; `unwrap()` isn't required on every `Error` or exposed as a package-level function. Runtime protocol checks don't validate the method's signature or return value.

```python
from pygoerrors import Error, is_, new


class RetryFailed(Error):
    def __init__(self, cause: Error) -> None:
        self.cause = cause

    def error(self) -> str:
        return f"retry failed: {self.cause.error()}"

    def unwrap(self) -> Error:
        return self.cause


cause = new("connection timed out")
err = RetryFailed(cause)
assert err.error() == "retry failed: connection timed out"
assert is_(err, cause)
```

### Convert exceptions into error values

`@to_errors` returns `(value, Nil)` on success. On exception, it uses the zero value of a supported return annotation: `False` for `bool`, `0` for `int`, `0.0` for `float`, `0j` for `complex`, `""` for `str`, and `b""` for `bytes`. For `list`, `dict`, `set`, `frozenset`, `tuple`, and `bytearray`, it returns an empty container. Mutable automatic defaults are created fresh on each failure. Unsupported, optional, missing, or unresolvable annotations still give `(None, error)`.

```python
from pygoerrors import Nil, to_errors


@to_errors
def parse_port(text: str) -> int:
    port = int(text)
    if not 1 <= port <= 65535:
        raise ValueError("port out of range")
    return port


assert parse_port("8080") == (8080, Nil)
value, err = parse_port("0")
assert value == 0
assert err.error() == "port out of range"
```

For a function annotated with one of those built-in types, bare `@to_errors` is typed as `Result[T]`. This assumes the return annotation is available at runtime: if you pass a callable whose return type is known only to your type checker, use an explicit `default=` to guarantee the fallback. Container element types are preserved. A fixed-length tuple such as `tuple[int, str]` is typed as `tuple[int, str] | tuple[()]`, since the failure tuple is empty. Unsupported return types, including `T | None`, remain optional without an explicit default.

Use `default=` to override the automatic value, or `default=None` to force `(None, error)`. Always check the error, even when the value looks valid.

```python
from pygoerrors import Nil, Result, to_errors


@to_errors(default=1)
def parse_count(text: str) -> int:
    return int(text)


result: Result[int] = parse_count("3")
assert result == (3, Nil)
count, err = parse_count("invalid")
assert count == 1
assert err != Nil
```

A successful `None` is not replaced: a function returning `str | None` still has an optional result with `default=""`. Explicit `default=` values are reused, not copied. **For mutable collection overrides, use `default_factory=` instead of `default=`** so each failed call gets its own collection. If the automatic empty collection is what you want, no override is needed.

```python
from pygoerrors import Nil, to_errors


@to_errors(default_factory=lambda: [0])
def parse_numbers(text: str) -> list[int]:
    return [int(part) for part in text.split(",")]


assert parse_numbers("1,2") == ([1, 2], Nil)
numbers, err = parse_numbers("invalid")
assert err != Nil
numbers.append(1)
assert parse_numbers("invalid")[0] == [0]
```

A factory takes no arguments and runs only on failure. For a typed empty container, use `default_factory=list[int]` or `default_factory=dict[str, int]` so the checker knows the element types. `default=` and `default_factory=` cannot be combined. If the factory raises, its exception propagates.

#### Convert exceptions from async functions

Use `@to_errors_async` on an async function, then await the result. It uses the same automatic defaults, `default=`, and `default_factory=` as `@to_errors`. It converts ordinary exceptions into errors and lets task cancellation propagate by default. `@to_errors`, `@to_errors_iterable`, and `@cache_ok()` are synchronous adapters.

```python
import asyncio

from pygoerrors import Nil, to_errors_async


@to_errors_async
async def fetch_setting(key: str) -> str:
    await asyncio.sleep(0)
    if key != "host":
        raise LookupError(f"unknown setting: {key}")
    return "localhost"


async def main() -> None:
    assert await fetch_setting("host") == ("localhost", Nil)
    value, err = await fetch_setting("port")
    assert value == ""
    assert err.error() == "unknown setting: port"


asyncio.run(main())
```

Use `@to_errors_async(cancel_as_error=True)` only when the caller expects cancellation as a result. It converts an `asyncio.CancelledError` caught by the running wrapper into an error result with the same fallback value as an ordinary exception. It cannot convert cancellation that occurs before the wrapper starts. Avoid this option with an enclosing `asyncio.timeout()` or `TaskGroup` if they need cancellation to propagate. The option does not clear the task's cancellation request count.

### Keep items yielded before an error

`@to_errors_iterable` stops iteration on failure. Check `.err()` **after consuming the iterator** to distinguish normal completion from an error. Items yielded before the failure are still available.

```python
from collections.abc import Iterator

from pygoerrors import to_errors_iterable


@to_errors_iterable
def read_numbers(lines: list[str]) -> Iterator[int]:
    for line in lines:
        if not line.isdecimal():
            raise ValueError(f"not a number: {line}")
        yield int(line)


numbers = read_numbers(["10", "20", "oops", "30"])
assert list(numbers) == [10, 20]
assert numbers.err().error() == "not a number: oops"
```

### Cache successful results only

`@cache_ok()` caches successful `(value, Nil)` results. Failures aren't cached, so a later call with the same arguments can retry. Arguments must be hashable. By default, each decorated function keeps up to 128 successful results and evicts the least recently used entry when full.

```python
from pygoerrors import Nil, Result, cache_ok, new

attempts: list[str] = []


@cache_ok()
def load_setting(key: str) -> Result[str | None]:
    attempts.append(key)
    if len(attempts) == 1:
        return None, new("settings temporarily unavailable")
    return "localhost", Nil


assert load_setting("host")[1].error() == "settings temporarily unavailable"
assert load_setting("host") == ("localhost", Nil)
assert load_setting("host") == ("localhost", Nil)
assert attempts == ["host", "host"]
```

#### Use a custom cache with expiration

Pass any mutable mapping with `cache=`. Here, `TTLCache` stores up to 128 results and expires each entry 60 seconds after insertion. A call after expiration recomputes the result.

```python
from cachetools import TTLCache

from pygoerrors import Nil, Result, cache_ok, new


port_cache: TTLCache[object, object] = TTLCache(maxsize=128, ttl=60)


@cache_ok(cache=port_cache)
def lookup_port(service: str) -> Result[int | None]:
    port = {"http": 80, "https": 443}.get(service)
    if port is None:
        return None, new(f"unknown service: {service}")
    return port, Nil


assert lookup_port("https") == (443, Nil)
assert len(port_cache) == 1
port_cache.clear()
assert not port_cache
```

Keep a reference to the mapping to invalidate entries on demand. Call `port_cache.clear()` to discard all cached results in that mapping; the next lookup recomputes the result. If multiple functions share the mapping, clearing it affects all of them.

Use `cache={}` for an unbounded cache. Access to the default cache is synchronized, but concurrent misses can still run the function more than once. If threads share a custom cache, synchronize both calls to the decorated functions and direct changes to the mapping.

See [`examples/`](examples/) for additional runnable scripts.

## Development

Install [uv](https://docs.astral.sh/uv/) and [Task](https://taskfile.dev/), then run:

```sh
task install  # Sync dependencies from uv.lock
task check    # Run Ruff, mypy, and pytest
task build    # Build the wheel and source distribution
```

Run `task` to list all available tasks.

## Releasing

Release Please opens a release PR from Conventional Commits on `main`. Use Conventional Commit PR titles when squash-merging. Approve the release PR’s workflow runs if GitHub asks.

Release Please is configured to update the project version in both `pyproject.toml` and `uv.lock`. Before merging, run `uv lock --check` on the release PR branch. If the lockfile is out of date, run `uv lock` and commit the updated lockfile to that branch.

Merging the release PR creates the version tag and GitHub release, then builds from that tag and waits for approval in the `publish` environment before uploading to PyPI.

One-time GitHub setup:

1. In **Settings → Actions → General**, enable **Allow GitHub Actions to create and approve pull requests**.
2. In **Settings → Environments → publish**, allow deployments from the `main` branch and keep the required reviewer. The workflow runs on `main`, checks out the release tag, and runs the locked tests before building and uploading the package. Keep the PyPI trusted publisher set to `release.yaml` and the `publish` environment.

If publishing fails after the GitHub release is created, re-run the failed jobs in that release run instead of starting a new workflow run.
