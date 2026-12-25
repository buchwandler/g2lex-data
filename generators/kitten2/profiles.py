from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Profile:
    name: str
    dataset_id: str
    phonemizer_version: str
    model_keys: tuple[str, ...]


PROFILES = MappingProxyType(
    {
        "v1": Profile(
            name="v1",
            dataset_id="en-us:kitten2-v1",
            phonemizer_version="v1",
            model_keys=("pico", "nano"),
        ),
        "v2": Profile(
            name="v2",
            dataset_id="en-us:kitten2-v2",
            phonemizer_version="v2",
            model_keys=("mini",),
        ),
    }
)


def get_profile(name: str) -> Profile:
    try:
        return PROFILES[name]
    except KeyError as error:
        raise ValueError(f"unsupported KittenTTS 2 profile: {name}") from error
