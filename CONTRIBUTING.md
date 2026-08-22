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

Every commit runs the fast lint, format, type, and unit-test checks. To run the commit gate without
creating a commit:

```bash
uv run pre-commit run --all-files
```

Pull-request CI also builds the package, builds and smoke-tests the Docker image, and runs the
end-to-end suite in Chromium and Firefox. These heavier checks stay out of pre-commit so commits do
not require a running Docker engine or open browser processes.

The fast individual commands are:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src/spanselector
uv run pytest
```

The package and Docker checks can still be run locally when relevant:

```bash
uv build
uv run python scripts/docker_smoke.py
```

The Docker smoke test requires a running Docker-compatible engine. It reports an actionable error
when the engine is unavailable and does not attempt any platform-specific startup command.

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
