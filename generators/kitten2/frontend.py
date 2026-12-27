from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .fetch_assets import load_lock, verify_assets, verify_frontend_source
from .profiles import Profile, get_profile


def evaluate_frontend_result(
    input_text: str, chunks: list[str], report: Any, vocabulary: dict[str, int]
) -> dict[str, object]:
    fallback = list(getattr(report, "fallback", []))
    skipped = list(getattr(report, "skipped", []))
    dropped = list(getattr(report, "dropped", []))
    reasons: list[str] = []
    if not chunks or (len(chunks) == 1 and not chunks[0]):
        reasons.append("empty_output")
    elif len(chunks) != 1:
        reasons.append("multi_chunk")
    if skipped:
        reasons.append("skipped_input")
    if dropped:
        reasons.append("dropped_symbol")

    unsupported = sorted({char for chunk in chunks for char in chunk if char not in vocabulary})
    if unsupported:
        reasons.append("unsupported_symbol")

    return {
        "input": input_text,
        "status": "rejected" if reasons else "accepted",
        "reason": reasons[0] if reasons else None,
        "reasons": reasons,
        "phonemes": chunks[0] if len(chunks) == 1 and not reasons else None,
        "token_ids": (
            [vocabulary[char] for char in chunks[0]] if len(chunks) == 1 and not reasons else None
        ),
        "chunks": chunks,
        "fallback": fallback,
        "skipped": skipped,
        "dropped": dropped,
        "unsupported_symbols": unsupported,
    }


class NativeFrontend:
    def __init__(
        self,
        profile: Profile | str,
        assets_dir: Path,
        lock_path: Path | None = None,
    ) -> None:
        self.profile = get_profile(profile) if isinstance(profile, str) else profile
        self.assets_dir = Path(assets_dir)
        self.lock_path = lock_path or Path(__file__).with_name("upstream.lock.json")
        self.lock = load_lock(self.lock_path)
        verify_frontend_source(self.lock)
        verify_assets(self.lock, self.assets_dir, self.profile.model_keys)

        for model_key in self.profile.model_keys:
            if (
                self.lock["models"][model_key]["phonemizer_version"]
                != self.profile.phonemizer_version
            ):
                raise ValueError(f"model {model_key} does not match profile {self.profile.name}")

        reference_model = self.profile.model_keys[0]
        model_dir = self.assets_dir / reference_model
        vocabulary = json.loads((model_dir / "vocab.json").read_text(encoding="utf-8"))

        from kittenml.kittentts2_tiny.frontend import Frontend

        self.vocabulary: dict[str, int] = vocabulary
        self._frontend = Frontend(
            phonemizer_version=self.profile.phonemizer_version,
            vocab=self.vocabulary,
            g2p_dir=str(model_dir / "g2p"),
        )

    def generate(self, input_text: str) -> dict[str, object]:
        chunks, report = self._frontend(input_text, "en")
        return evaluate_frontend_result(input_text, list(chunks), report, self.vocabulary)
