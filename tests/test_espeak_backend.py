from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import espeakng_runtime
import pytest
from espeakng_runtime.errors import VoiceNotFoundError

from g2lex_data import espeak


@pytest.fixture

def fake_runtime(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    library_path = tmp_path / "libespeak-ng.so"
    library_path.write_bytes(b"fixture eSpeak library")
    data_path = tmp_path / "espeak-ng-data"
    data_path.mkdir()
    (data_path / "en_dict").write_bytes(b"fixture dictionary")
    runtimes = []

    class FakeRuntime:
        implementation = "native"
        version = "1.52.0"

        def __init__(self, *, mode: str, library: str | None, data: str | None) -> None:
            self.mode = mode
            self.library_argument = library
            self.data_argument = data
            self.closed = False
            self.calls = []
            self.info = SimpleNamespace(
                implementation=self.implementation,
                version=self.version,
                library=str(library_path),
                data=str(data_path),
                source="espeakng-loader",
                phoneme_output_api="native-trace",
                phoneme_parity="exact",
                exact_clause_api=False,
            )
            runtimes.append(self)

        def list_voices(self):
            return [SimpleNamespace(identifier="en-us"), SimpleNamespace(identifier="en-gb")]

        def resolve_voice(self, voice: str):
            if voice not in {"en-us", "en-gb"}:
                raise VoiceNotFoundError(f"unknown voice {voice}")
            return SimpleNamespace(identifier=voice)

        def phonemize(
            self,
            text: str,
            *,
            voice: str,
            separator: str | None = None,
            use_tie: bool = False,
            tie_char: str = "͡",
        ) -> str:
            self.calls.append((text, voice, separator, use_tie, tie_char))
            return "tʃ" + ("\u200d" if use_tie else "") + "æf"

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(espeakng_runtime, "EspeakRuntime", FakeRuntime)
    return FakeRuntime, runtimes, library_path, data_path


def _data_hash(path: Path) -> str:
    digest = sha256()
    for child in sorted(item for item in path.rglob("*") if item.is_file()):
        relative = child.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(sha256(child.read_bytes()).hexdigest().encode("ascii"))
    return digest.hexdigest()


def test_backend_uses_native_runtime_and_reports_identity(fake_runtime) -> None:
    _runtime, runtimes, library_path, data_path = fake_runtime
    library_hash = sha256(library_path.read_bytes()).hexdigest()
    data_hash = _data_hash(data_path)

    with espeak.EspeakBackend(
        git_revision="724808c",
        expected_version="1.52.0.1",
        expected_library_sha256=library_hash,
        expected_data_sha256=data_hash,
    ) as backend:
        backend.set_voice("en-us")
        assert backend.voices() == ("en-us", "en-gb")
        assert backend.phonemize_ipa("café") == "tʃæf"
        assert backend.phonemize_ipa3("café") == "tʃ\u200dæf"
        assert backend.identity.version == "1.52.0"
        assert backend.identity.git_revision == "724808c"
        assert backend.identity.provider == "espeakng-loader"
        assert backend.identity.library_sha256 == library_hash
        assert backend.identity.data_sha256 == data_hash
        assert backend.identity.native_mode is True
        assert backend.identity.phoneme_output_api == "native-trace"
        assert backend.identity.to_dict()["loader_package_version"] == "0.2.4"

    runtime = runtimes[0]
    assert runtime.mode == "native"
    assert runtime.calls == [
        ("café", "en-us", None, False, "\u200d"),
        ("café", "en-us", None, True, "\u200d"),
    ]
    assert runtime.closed


def test_backend_preserves_voice_and_text_errors(fake_runtime) -> None:
    _runtime, runtimes, _library_path, _data_path = fake_runtime
    backend = espeak.EspeakBackend()
    with pytest.raises(RuntimeError, match="set_voice"):
        backend.phonemize_ipa("word")
    with pytest.raises(ValueError, match="voice must be non-empty"):
        backend.set_voice("")
    with pytest.raises(ValueError, match="unsupported eSpeak-NG voice"):
        backend.set_voice("missing")
    backend.set_voice("en-us")
    with pytest.raises(ValueError, match="text must be non-empty"):
        backend.phonemize_ipa("")
    backend.close()
    backend.close()
    assert runtimes[0].closed
    with pytest.raises(RuntimeError, match="closed"):
        backend.voices()


def test_backend_enforces_library_and_data_hashes(fake_runtime) -> None:
    _runtime, runtimes, _library_path, data_path = fake_runtime
    with pytest.raises(RuntimeError, match="library SHA-256 mismatch"):
        espeak.EspeakBackend(expected_library_sha256="0" * 64)
    assert runtimes[-1].closed

    with pytest.raises(RuntimeError, match="data SHA-256 mismatch"):
        espeak.EspeakBackend(expected_data_sha256="0" * 64)
    assert runtimes[-1].closed
    assert _data_hash(data_path) != "0" * 64


def test_noncanonical_candidate_records_unpinned_library(fake_runtime) -> None:
    _runtime, _runtimes, library_path, data_path = fake_runtime
    backend = espeak.EspeakBackend(
        git_revision="724808c",
        expected_version="1.52.0.1",
        expected_library_sha256="0" * 64,
        expected_data_sha256=_data_hash(data_path),
        noncanonical_candidate=True,
    )
    assert backend.identity.library_sha256 == sha256(library_path.read_bytes()).hexdigest()
    assert backend.identity.expected_library_sha256 == "0" * 64
    assert backend.identity.git_revision is None
    backend.close()


def test_noncanonical_candidate_still_requires_pinned_data(fake_runtime) -> None:
    with pytest.raises(RuntimeError, match="data SHA-256 mismatch"):
        espeak.EspeakBackend(
            expected_library_sha256="0" * 64,
            expected_data_sha256="0" * 64,
            noncanonical_candidate=True,
        )


def test_explicit_paths_override_legacy_configuration(fake_runtime, monkeypatch) -> None:
    _runtime, runtimes, library_path, data_path = fake_runtime
    legacy_library = library_path.parent / "legacy.so"
    legacy_library.write_bytes(b"legacy")
    legacy_data = library_path.parent / "legacy-data"
    legacy_data.mkdir()
    explicit_library = library_path.parent / "explicit.so"
    explicit_library.write_bytes(b"explicit")
    explicit_data = library_path.parent / "explicit-data"
    explicit_data.mkdir()
    monkeypatch.setenv("ESPEAK_NG_LIBRARY", str(legacy_library))
    monkeypatch.setenv("ESPEAK_NG_DATA", str(legacy_data))

    backend = espeak.EspeakBackend(library_path=explicit_library, data_path=explicit_data)
    assert runtimes[0].library_argument == str(explicit_library.resolve())
    assert runtimes[0].data_argument == str(explicit_data.resolve())
    backend.close()

    backend = espeak.EspeakBackend()
    assert runtimes[1].library_argument == str(legacy_library)
    assert runtimes[1].data_argument == str(legacy_data)
    backend.close()
    assert data_path.is_dir()


def test_runtime_version_forms_are_compatible() -> None:
    assert espeak.versions_compatible("1.52.0", "1.52.0.1")
    assert espeak.versions_compatible("1.52.0.1", "1.52.0")
    assert espeak.versions_compatible("1.52.0", "1.52.0")
    assert not espeak.versions_compatible("1.52.1", "1.52.0.1")


def test_backend_rejects_cli_runtime(fake_runtime) -> None:
    runtime_type, runtimes, _library_path, _data_path = fake_runtime
    runtime_type.implementation = "cli"
    with pytest.raises(RuntimeError, match="did not select the native backend"):
        espeak.EspeakBackend()
    assert runtimes[0].mode == "native"
    assert runtimes[0].closed
