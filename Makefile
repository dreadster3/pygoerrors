lint:
	uv run --locked ruff check .
	uv run --locked mypy .

test:
	uv run --locked pytest
	uv run --locked python examples/simple/main.py
	uv run --locked python examples/wrap/main.py

all: lint test
