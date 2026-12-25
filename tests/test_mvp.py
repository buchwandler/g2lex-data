from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import g2lex
import pytest

import g2lex_data.build as build_module
import g2lex_data.catalog as catalog_module
import g2lex_data.common as common_module
import g2lex_data.release as release_module
import g2lex_data.validate as validate_module
from g2lex_data import __version__
from g2lex_data.build import build_one
from g2lex_data.catalog import build_catalog
from g2lex_data.common import ASSET_DIR
from g2lex_data.config import load_config
from g2lex_data.release import prepare_release
from g2lex_data.validate import validate_all, validate_one


@pytest.fixture(autouse=True)
def isolate_output_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    build_dir = tmp_path / "build"
    paths = {
        "BUILD_DIR": build_dir,
        "ASSET_DIR": build_dir / "assets",
        "MANIFEST_DIR": build_dir / "manifests",
        "REPORT_DIR": build_dir / "reports",
        "CATALOG_PATH": tmp_path / "catalog.json",
        "DIST_DIR": tmp_path / "dist",
    }
    for module in (common_module, build_module, catalog_module, release_module, validate_module):
        for name, value in paths.items():
            if hasattr(module, name):
                monkeypatch.setattr(module, name, value)
    build_catalog_original = build_catalog
    validate_catalog_original = validate_module.validate_catalog

    def build_catalog_to_temp(*args, **kwargs):
        kwargs.setdefault("output", paths["CATALOG_PATH"])
        return build_catalog_original(*args, **kwargs)

    def validate_catalog_in_temp(path=None, *, ids=None):
        catalog_path = paths["CATALOG_PATH"] if path is None else path
        return validate_catalog_original(catalog_path, ids=ids)

    monkeypatch.setattr(catalog_module, "build_catalog", build_catalog_to_temp)
    monkeypatch.setattr(release_module, "build_catalog", build_catalog_to_temp)
    monkeypatch.setattr(validate_module, "validate_catalog", validate_catalog_in_temp)
    test_module = sys.modules[__name__]
    monkeypatch.setattr(test_module, "ASSET_DIR", paths["ASSET_DIR"])
    monkeypatch.setattr(test_module, "build_catalog", build_catalog_to_temp)


def test_dynamic_version_is_exposed() -> None:
    assert isinstance(__version__, str) and __version__


def test_typed_asset_is_lossless_and_deterministic() -> None:
    record = load_config().asset("de-de:demo")
    build_one(record)
    first = (ASSET_DIR / record.asset_name).read_bytes()
    validate_one(record)
    build_one(record)
    second = (ASSET_DIR / record.asset_name).read_bytes()
    assert hashlib.sha256(first).digest() == hashlib.sha256(second).digest()
    with g2lex.open(ASSET_DIR / record.asset_name) as lexicon:
        assert lexicon["Haus"] == "haʊ̯s"
        assert lexicon.lookup("die", tag="DET") == "diː"
        assert lexicon.lookup_all("führen") == ("ˈfyːʁən", "ˈfyːɐ̯n")


def test_arpabet_variants_are_preserved() -> None:
    record = load_config().asset("en-us:demo-cmu")
    manifest = build_one(record)
    expected_capability = {
        "status": "unavailable",
        "reason": "source_has_no_sense_linked_pronunciation_mapping",
    }
    assert manifest["capabilities"]["pronunciation_resolution"] == expected_capability
    with g2lex.open(ASSET_DIR / record.asset_name) as lexicon:
        assert lexicon.metadata["capabilities"]["pronunciation_resolution"] == expected_capability
        assert lexicon.lookup_all("read") == ("R IY1 D", "R EH1 D")


def test_membership_asset_round_trips() -> None:
    record = load_config().asset("ja-jp:demo-words")
    build_one(record)
    with g2lex.open(ASSET_DIR / record.asset_name) as lexicon:
        assert "東京" in lexicon
        assert lexicon["東京"] is g2lex.WORD_ONLY


def test_catalog_supports_production_and_local_release_roots(tmp_path: Path) -> None:
    demo_ids = ["de-de:demo", "en-us:demo-cmu", "ja-jp:demo-words"]
    for identifier in demo_ids:
        build_one(load_config().asset(identifier), data_version="0.1.0")
    catalog = build_catalog("0.1.0", ids=demo_ids)
    assert catalog["release_tag"] == "data-0.1.0"
    for artifact in catalog["artifacts"]:
        assert "/releases/download/data-0.1.0/" in artifact["asset"]["url"]

    assert all("resolver_index" not in item for item in catalog["artifacts"])
    local = build_catalog(
        "0.1.0", base_url=tmp_path.as_uri(), output=tmp_path / "catalog.json", ids=demo_ids
    )
    assert all(item["asset"]["url"].startswith("file://") for item in local["artifacts"])


def test_release_is_self_contained() -> None:
    demo_ids = ["de-de:demo", "en-us:demo-cmu", "ja-jp:demo-words"]
    release_dir = prepare_release("0.1.0", ids=demo_ids)
    release = json.loads((release_dir / "release.json").read_text(encoding="utf-8"))
    assert release["asset_count"] == 3
    assert (release_dir / "catalog.json").is_file()
    assert release["resolver_index_count"] == 0
    assert release["pronunciation_resolution_available_assets"] == 0
    assert release["pronunciation_resolution_unnecessary_assets"] == 0
    assert release["pronunciation_resolution_unavailable_assets"] == 2
    assert release["resolver_index_total_size"] == 0
    assert release["resolver_index_total_profiles"] == 0
    assert release["resolver_index_total_cues"] == 0
    validate_all(catalog=True, ids=demo_ids)
    for identifier in demo_ids:
        record = load_config().asset(identifier)
        assert (release_dir / record.asset_name).is_file()
        assert (release_dir / record.manifest_name).is_file()
