from __future__ import annotations

from pathlib import Path

from spanselector.configuration import Settings


def test_data_path_accepts_legacy_environment_name(monkeypatch, tmp_path: Path) -> None:
    legacy_path = tmp_path / "legacy.csv"
    monkeypatch.delenv("DATA_PATH", raising=False)
    monkeypatch.setenv("SAMPLE_CSV", str(legacy_path))

    configured = Settings(_env_file=None)

    assert configured.data_path == legacy_path


def test_browser_auto_open_can_be_disabled(monkeypatch) -> None:
    monkeypatch.setenv("SHOW", "false")

    configured = Settings(_env_file=None)

    assert configured.show is False
