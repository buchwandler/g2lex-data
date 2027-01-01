from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .config import ROOT

BUILD_DIR = ROOT / "build"
ASSET_DIR = BUILD_DIR / "assets"
MANIFEST_DIR = BUILD_DIR / "manifests"
CATALOG_PATH = ROOT / "catalog" / "catalog.json"
DIST_DIR = ROOT / "dist"

REPORT_DIR = BUILD_DIR / "reports"

AUDIT_REPORT_FILENAME = "en-us-gold-expanded-v2-dataset-audit.json"
AUDIT_REPORT_RELATIVE_PATH = Path("build/reports") / AUDIT_REPORT_FILENAME


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"expected JSON object in {path}")
    return value



def require_canonical_manifest(
    manifest: dict[str, Any], artifact_id: str, consumer: str
) -> None:
    if (
        manifest.get("artifact_class") == "noncanonical-runtime-candidate"
        or manifest.get("canonical_publication") is False
        or manifest.get("publication_authorized") is False
    ):
        raise ValueError(f"{consumer} refuses noncanonical candidate artifact for {artifact_id}")
