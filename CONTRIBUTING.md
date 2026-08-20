# Contributing

Thanks for helping improve spanselector. The project is intentionally small; contributions should
strengthen the local span-annotation loop before expanding its product surface.

## Set up

```bash
uv sync --extra dev
uv run spanselector
```

## Before opening a pull request

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src/spanselector
uv run pytest
```

Please include tests for data-model and import/export changes. UI changes should describe the user
workflow they improve and account for keyboard focus, contrast, responsive layout, and reduced
motion where relevant.

Use a focused pull request with a clear rationale. Do not include real or sensitive labeled data in
fixtures, screenshots, issues, or commits.
