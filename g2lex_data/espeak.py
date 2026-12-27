from __future__ import annotations

import hashlib
import json
import os
import platform
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    from typing import Self
except ImportError:
    from typing_extensions import Self


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _sha256_tree(path: Path) -> str:
    digest = hashlib.sha256()
    for child in sorted(item for item in path.rglob("*") if item.is_file()):
        relative = child.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(_sha256_file(child).encode("ascii"))
    return digest.hexdigest()


def _distribution_version(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _configured_path(explicit: Path | None, legacy_variable: str) -> str | None:
    if explicit is not None:
        return str(explicit.expanduser().resolve())
    return os.environ.get(legacy_variable) or None


def versions_compatible(actual: str, expected: str) -> bool:
    return actual == expected or actual == f"{expected}.1" or expected == f"{actual}.1"


def stable_identity_fingerprint(stable_identity: dict[str, object]) -> str:
    encoded = json.dumps(
        stable_identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class EspeakIdentity:
    version: str
    git_revision: str | None
    library_path: Path
    library_sha256: str
    data_path: Path
    data_sha256: str
    provider: str
    runtime_package_version: str
    loader_package_version: str | None
    platform: str
    native_mode: bool
    phoneme_output_api: str | None
    phoneme_parity: str | None
    exact_clause_api: bool
    expected_library_sha256: str | None
    expected_data_sha256: str | None

    def to_dict(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "runtime_package_version": self.runtime_package_version,
            "loader_package_version": self.loader_package_version,
            "engine_version": self.version,
            "upstream_revision": self.git_revision,
            "platform": self.platform,
            "library_path": str(self.library_path),
            "library_sha256": self.library_sha256,
            "data_path": str(self.data_path),
            "data_sha256": self.data_sha256,
            "native_mode": self.native_mode,
            "phoneme_output_api": self.phoneme_output_api,
            "phoneme_parity": self.phoneme_parity,
            "exact_clause_api": self.exact_clause_api,
            "expected_library_sha256": self.expected_library_sha256,
            "expected_data_sha256": self.expected_data_sha256,
        }

    def stable_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "engine": "espeak-ng",
            "engine_version": self.version,
            "upstream_revision": self.git_revision,
            "library_sha256": self.library_sha256,
            "data_sha256": self.data_sha256,
            "provider": self.provider,
            "runtime_package_version": self.runtime_package_version,
            "loader_package_version": self.loader_package_version,
            "platform": self.platform,
            "native_mode": self.native_mode,
            "phoneme_output_api": self.phoneme_output_api,
            "phoneme_parity": self.phoneme_parity,
            "exact_clause_api": self.exact_clause_api,
        }

    @property
    def stable_fingerprint(self) -> str:
        return stable_identity_fingerprint(self.stable_dict())

    def execution_diagnostics_dict(self) -> dict[str, object]:
        return {
            "library_path": str(self.library_path),
            "data_path": str(self.data_path),
            "provider": self.provider,
            "platform": self.platform,
            "expected_library_sha256": self.expected_library_sha256,
            "expected_data_sha256": self.expected_data_sha256,
        }


class EspeakBackend:
    def __init__(
        self,
        *,
        library_path: Path | None = None,
        data_path: Path | None = None,
        git_revision: str = "unknown",
        expected_version: str | None = None,
        expected_library_sha256: str | None = None,
        expected_data_sha256: str | None = None,
        noncanonical_candidate: bool = False,
    ) -> None:
        try:
            from espeakng_runtime import EspeakRuntime
        except ModuleNotFoundError as error:
            raise RuntimeError(
                "eSpeak generation requires the optional g2lex-data espeak dependency"
            ) from error

        library = _configured_path(library_path, "ESPEAK_NG_LIBRARY")
        data = _configured_path(data_path, "ESPEAK_NG_DATA")
        self._runtime = EspeakRuntime(mode="native", library=library, data=data)
        self._closed = False
        self._voice: str | None = None

        try:
            info = self._runtime.info
            if info.implementation != "native":
                raise RuntimeError("eSpeak-NG runtime did not select the native backend")
            if not info.version or not info.library or not info.data:
                raise RuntimeError("native eSpeak-NG runtime identity is incomplete")

            actual_library_path = Path(info.library).expanduser().resolve()
            actual_data_path = Path(info.data).expanduser().resolve()
            actual_library_sha256 = _sha256_file(actual_library_path)
            actual_data_sha256 = _sha256_tree(actual_data_path)

            if expected_version is not None and not versions_compatible(info.version, expected_version):
                raise RuntimeError(
                    f"eSpeak-NG version mismatch: expected {expected_version}, got {info.version}"
                )
            if (
                expected_library_sha256 is not None
                and actual_library_sha256 != expected_library_sha256
                and not noncanonical_candidate
            ):
                raise RuntimeError(
                    "eSpeak-NG library SHA-256 mismatch: "
                    f"expected {expected_library_sha256}, got {actual_library_sha256}"
                )
            if (
                expected_data_sha256 is not None
                and actual_data_sha256 != expected_data_sha256
                and not noncanonical_candidate
            ):
                raise RuntimeError(
                    "eSpeak-NG data SHA-256 mismatch: "
                    f"expected {expected_data_sha256}, got {actual_data_sha256}"
                )

            runtime_package_version = _distribution_version("espeakng-runtime")
            if runtime_package_version is None:
                raise RuntimeError("espeakng-runtime package version is unavailable")
            pinned_revision = (
                git_revision
                if expected_library_sha256 is not None
                and actual_library_sha256 == expected_library_sha256
                else None
            )
            self._identity = EspeakIdentity(
                version=info.version,
                git_revision=pinned_revision,
                library_path=actual_library_path,
                library_sha256=actual_library_sha256,
                data_path=actual_data_path,
                data_sha256=actual_data_sha256,
                provider=info.source or "unknown",
                runtime_package_version=runtime_package_version,
                loader_package_version=_distribution_version("espeakng-loader"),
                platform=f"{platform.system().lower()}-{platform.machine().lower()}",
                native_mode=True,
                phoneme_output_api=info.phoneme_output_api,
                phoneme_parity=info.phoneme_parity,
                exact_clause_api=info.exact_clause_api,
                expected_library_sha256=expected_library_sha256,
                expected_data_sha256=expected_data_sha256,
            )
        except Exception:
            self._runtime.close()
            self._closed = True
            raise

    @property
    def identity(self) -> EspeakIdentity:
        return self._identity

    def voices(self) -> tuple[str, ...]:
        self._ensure_open()
        return tuple(voice.identifier for voice in self._runtime.list_voices())

    def set_voice(self, voice: str) -> None:
        from espeakng_runtime.errors import VoiceNotFoundError

        self._ensure_open()
        if not voice:
            raise ValueError("voice must be non-empty")
        try:
            self._voice = self._runtime.resolve_voice(voice).identifier
        except VoiceNotFoundError as error:
            raise ValueError(f"unsupported eSpeak-NG voice: {voice}") from error

    def _phonemize(self, text: str, *, use_tie: bool) -> str:
        self._ensure_open()
        if self._voice is None:
            raise RuntimeError("set_voice must be called before phonemizing")
        if not isinstance(text, str) or not text:
            raise ValueError("text must be non-empty")
        return self._runtime.phonemize(
            text,
            voice=self._voice,
            use_tie=use_tie,
            tie_char="\u200d",
        )

    def phonemize_ipa(self, text: str) -> str:
        return self._phonemize(text, use_tie=False)

    def phonemize_ipa3(self, text: str) -> str:
        return self._phonemize(text, use_tie=True)

    def close(self) -> None:
        if not self._closed:
            self._runtime.close()
            self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("eSpeak-NG backend is closed")

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()


__all__ = [
    "EspeakBackend",
    "EspeakIdentity",
    "stable_identity_fingerprint",
    "versions_compatible",
]
