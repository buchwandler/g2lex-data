from __future__ import annotations

import json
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
                library=str(library or library_path),
                data=str(data or data_path),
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


def _engine_inputs(root: Path, *, library: bytes, dictionary: bytes) -> tuple[Path, Path]:
    root.mkdir(parents=True)
    library_path = root / "libespeak-ng.so"
    library_path.write_bytes(library)
    data_path = root / "espeak-ng-data"
    data_path.mkdir()
    (data_path / "en_dict").write_bytes(dictionary)
    return library_path, data_path


def _identity_at(library_path: Path, data_path: Path) -> espeak.EspeakIdentity:
    with espeak.EspeakBackend(library_path=library_path, data_path=data_path) as backend:
        return backend.identity


def test_stable_identity_fingerprint_ignores_input_relocation(fake_runtime, tmp_path: Path) -> None:
    first = _engine_inputs(
        tmp_path / "first", library=b"same library", dictionary=b"same dictionary"
    )
    second = _engine_inputs(
        tmp_path / "second", library=b"same library", dictionary=b"same dictionary"
    )

    first_identity = _identity_at(*first)
    second_identity = _identity_at(*second)

    assert first_identity.stable_dict() == second_identity.stable_dict()
    assert first_identity.stable_fingerprint == second_identity.stable_fingerprint
    assert first_identity.to_dict() != second_identity.to_dict()
    assert first_identity.execution_diagnostics_dict() != second_identity.execution_diagnostics_dict()


def test_stable_identity_fingerprint_changes_with_library_or_data_bytes(fake_runtime, tmp_path: Path) -> None:
    same = _identity_at(
        *_engine_inputs(tmp_path / "same", library=b"library", dictionary=b"dictionary")
    )
    changed_library = _identity_at(
        *_engine_inputs(
            tmp_path / "changed-library", library=b"changed library", dictionary=b"dictionary"
        )
    )
    changed_data = _identity_at(
        *_engine_inputs(
            tmp_path / "changed-data", library=b"library", dictionary=b"changed dictionary"
        )
    )

    assert same.stable_fingerprint != changed_library.stable_fingerprint
    assert same.stable_fingerprint != changed_data.stable_fingerprint
    assert same.library_sha256 != changed_library.library_sha256
    assert same.data_sha256 != changed_data.data_sha256


def test_observed_golden_corpus_hash_for_bound_runtime() -> None:
    fixture_path = Path(__file__).parent / "data" / "espeak-observed-golden.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    try:
        backend = espeak.EspeakBackend()
    except RuntimeError as error:
        pytest.skip(str(error))
    with backend:
        if backend.identity.stable_dict() != fixture["stable_identity"]:
            pytest.skip("runtime identity differs from the noncanonical observed golden")
        backend.set_voice(fixture["voice"])
        corpus = {
            word: {
                "ipa": backend.phonemize_ipa(word),
                "ipa3": backend.phonemize_ipa3(word),
            }
            for word in fixture["entries"]
        }
    assert corpus == fixture["entries"]
    payload = json.dumps(corpus, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert sha256(payload.encode("utf-8")).hexdigest() == fixture["canonical_json_sha256"]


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
        legacy_identity = backend.identity.to_dict()
        assert "library_path" in legacy_identity and "stable_identity" not in legacy_identity
        assert backend.identity.stable_dict()["library_sha256"] == library_hash
        assert backend.identity.execution_diagnostics_dict()["library_path"] == str(
            library_path.resolve()
        )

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


def test_noncanonical_candidate_records_actual_library_and_data_hashes(fake_runtime) -> None:
    _runtime, _runtimes, library_path, data_path = fake_runtime
    library_hash = sha256(library_path.read_bytes()).hexdigest()
    data_hash = _data_hash(data_path)

    with espeak.EspeakBackend(
        git_revision="724808c",
        expected_version="1.52.0.1",
        expected_library_sha256="0" * 64,
        expected_data_sha256="0" * 64,
        noncanonical_candidate=True,
    ) as backend:
        identity = backend.identity
        assert identity.library_sha256 == library_hash
        assert identity.data_sha256 == data_hash
        assert identity.expected_library_sha256 == "0" * 64
        assert identity.expected_data_sha256 == "0" * 64
        assert identity.git_revision is None
        assert identity.stable_dict()["library_sha256"] == library_hash
        assert identity.stable_dict()["data_sha256"] == data_hash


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
