from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from g2lex_data import cli, espeak_coverage
from g2lex_data.config import load_config


def _write_config(path: Path) -> Path:
    path.write_text(
        '''schema_version = 1
contract_version = 1
repository = "fixture"
catalog_version = 1
runtime_contract = "fixture.v1"
release_tag_prefix = "data-"

[espeak_generation]
enabled = true
piper_version = "fixture"
espeak_git_revision = "fixture-revision"
expected_espeak_version = "1.52.0"

[espeak_generation.voice_overrides]
aa = "aa"

[[asset]]
id = "aa:lexhint"
language = "aa"
name = "lexhint"
display_name = "Fixture LexHint"
kind = "pronunciation"
source = "lexhint:aa:english:dictionary:s10"
source_provider = "lexhint"
source_format = "lexhint-dictionary"
source_id = "lexhint:aa:english:dictionary"
phoneme_encoding = "ipa"
provider = "fixture"
revision = "fixture"
license_expression = "CC0-1.0"
license_url = "https://example.test/license"
attribution = "fixture"
''',
        encoding="utf-8",
    )
    return path


def test_coverage_accepts_explicit_config_and_reports_pair(monkeypatch, tmp_path: Path) -> None:
    config_path = _write_config(tmp_path / "datasets.toml")
    calls: list[str] = []

    class FakeBackend:
        def __init__(self, *, git_revision: str, expected_version: str | None) -> None:
            assert git_revision == "fixture-revision"
            assert expected_version == "1.52.0"
            self.closed = False

        def set_voice(self, voice: str) -> None:
            calls.append(voice)

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(espeak_coverage, "EspeakBackend", FakeBackend)

    result = espeak_coverage.coverage(config_path)

    assert result["locales"] == [
        {
            "locale": "aa",
            "sources": ["aa:lexhint"],
            "voice": "aa",
            "normal": True,
            "piper": True,
            "reason": None,
        }
    ]
    assert calls == ["aa"]


def test_cli_coverage_uses_explicit_config(monkeypatch, tmp_path: Path, capsys) -> None:
    config_path = _write_config(tmp_path / "datasets.toml")

    class FakeBackend:
        def __init__(self, **_kwargs) -> None:
            pass

        def set_voice(self, _voice: str) -> None:
            pass

        def close(self) -> None:
            pass

    monkeypatch.setattr(espeak_coverage, "EspeakBackend", FakeBackend)

    assert cli.main(["espeak-coverage", "--config", str(config_path), "--json"]) == 0

    result = json.loads(capsys.readouterr().out)
    assert result["locales"][0]["locale"] == "aa"
    assert result["locales"][0]["normal"] is True
    assert result["locales"][0]["piper"] is True


def test_missing_config_error_explains_source_checkout_requirement(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="source checkout"):
        load_config(tmp_path / "missing.toml")


def test_legacy_script_still_runs_from_outside_checkout(tmp_path: Path) -> None:
    script = Path(__file__).parents[1] / "scripts" / "check_espeak_coverage.py"
    result = subprocess.run(
        [sys.executable, str(script), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "Check generated eSpeak locale coverage" in result.stdout
    assert "--config" in result.stdout
