# pygoerrors

A Python library that brings Go-style error handling to Python, enabling error values, wrapping, and inspection without relying on exceptions.​

## 🚀 Features

- Error Values: Return errors as values instead of raising exceptions.
- Error Wrapping: Wrap errors with contextual messages, similar to Go's fmt.Errorf("...: %w", err).
- Error Inspection: Search wrapped and joined errors with `is_()` and `as_()`. `unwrap()` is an optional method on wrapper types, not part of the general `Error` interface.
- Protocol-Based Design: Utilize Python's Protocol to define error interfaces.
- No Exceptions: Emphasize functional programming by avoiding exceptions entirely.​

## 📦 Installation

Install the package using pip:

```sh
pip install pygoerrors
```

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
2. In **Settings → Environments → publish**, allow deployments from the `main` branch and keep the required reviewer. The workflow runs on `main` even though the package is built from the release tag. Keep the PyPI trusted publisher set to `release.yaml` and the `publish` environment.

If publishing fails after the GitHub release is created, re-run the failed jobs in that release run instead of starting a new workflow run.

## 🧑‍💻 Usage

### Defining Custom Errors

```python
import pygoerrors

MyOtherError = pygoerrors.new("some error")

class MyErrorClass(pygoerrors.Error):
    def error(self) -> str:
        return "some error"
```

### Wrapping Errors

```python
import pygoerrors

class MyErrorClass(pygoerrors.Error):
    def error(self) -> str:
        return "base error"

base_err = MyErrorClass()
assert base_err.error() == "base error"

wrapped_err = pygoerrors.errorf("wrapped: %w", base_err)
assert wrapped_err.error() == "wrapped: base error"
```

### Inspecting Errors

```python
import pygoerrors

class MyErrorClass(pygoerrors.Error):
    def error(self) -> str:
        return "base error"

base_err = MyErrorClass()
assert base_err.error() == "base error"

wrapped_err = pygoerrors.errorf("wrapped: %w", base_err)
assert wrapped_err.error() == "wrapped: base error"

assert pygoerrors.is_(wrapped_err, MyErrorClass())

instance = pygoerrors.as_(wrapped_err, MyErrorClass)
assert instance.error() == "base error"
```
