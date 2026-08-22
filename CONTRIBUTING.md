# Contributing

Thanks for helping improve spanselector. The project is intentionally small; contributions should
strengthen the local span-annotation loop before expanding its product surface.

## Set up

```bash
uv sync --extra dev --extra e2e
uv run playwright install chromium firefox
uv run pre-commit install
uv run spanselector
```

## Before opening a pull request

Every commit runs the same lint, format, type, test, build, and browser checks as CI. To run the
complete gate without creating a commit:

```bash
uv run pre-commit run --all-files
```

The individual commands are:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src/spanselector
uv run pytest
```

For changes to browser interactions, install the optional end-to-end dependencies and run the same
pointer interaction in both supported browser engines:

```bash
uv sync --extra dev --extra e2e
uv run playwright install chromium firefox
uv run pytest tests/e2e --run-e2e --browser chromium --browser firefox --no-cov
```

Please include tests for data-model and import/export changes. UI changes should describe the user
workflow they improve and account for keyboard focus, contrast, responsive layout, and reduced
motion where relevant.

Use a focused pull request with a clear rationale. Do not include real or sensitive labeled data in
fixtures, screenshots, issues, or commits.
