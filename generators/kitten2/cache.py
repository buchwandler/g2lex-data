from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from .profiles import Profile

CACHE_SCHEMA_VERSION = 1


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def cache_key(
    *,
    lock: dict[str, Any],
    profile: Profile,
    input_text: str,
    source_inventory_sha256: str,
) -> str:
    frontend = lock["reference_frontend"]
    models = lock["models"]
    assets = {}
    for model_key in profile.model_keys:
        model = models[model_key]
        assets[model_key] = {
            "phonemizer_version": model["phonemizer_version"],
            "vocab_mapping_sha256": model["vocab_mapping_sha256"],
            "g2p_files": {
                path: expected["sha256"]
                for path, expected in sorted(model["files"].items())
                if path.startswith("g2p/")
            },
        }
    identity = {
        "cache_schema_version": CACHE_SCHEMA_VERSION,
        "generator_schema_version": lock["generator_schema_version"],
        "input_utf8_hex": input_text.encode("utf-8").hex(),
        "profile": profile.name,
        "source_inventory_sha256": source_inventory_sha256,
        "frontend_commit": frontend["commit"],
        "requirements_lock_sha256": frontend["requirements_lock_sha256"],
        "assets": assets,
    }
    return hashlib.sha256(_canonical_json(identity).encode("utf-8")).hexdigest()


class GenerationCache:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=FULL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS generation_cache (
                    cache_key TEXT PRIMARY KEY,
                    profile TEXT NOT NULL,
                    input_text TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            connection.commit()

    def get(self, key: str, input_text: str) -> dict[str, Any] | None:
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT input_text, payload_json FROM generation_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return None
        if row[0] != input_text:
            raise ValueError("generation cache key collision for distinct input bytes")
        return json.loads(row[1])

    def put(self, key: str, profile: str, input_text: str, payload: dict[str, Any]) -> None:
        payload_json = _canonical_json(payload)
        with sqlite3.connect(self.path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT input_text, payload_json FROM generation_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
            if row is not None:
                if row != (input_text, payload_json):
                    raise ValueError("generation cache contains a conflicting result for its key")
                connection.commit()
                return
            connection.execute(
                """
                INSERT INTO generation_cache (cache_key, profile, input_text, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (key, profile, input_text, payload_json),
            )
            connection.commit()
