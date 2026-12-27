from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

LOCK_PATH = Path(__file__).with_name("upstream.lock.json")
DEFAULT_ASSETS_DIR = Path("build/kitten2/assets")
MODELS = ("pico", "nano", "mini")


class AssetError(Exception):
    pass


def load_lock(path: Path) -> dict:
    lock = json.loads(path.read_text(encoding="utf-8"))
    if lock.get("schema_version") != 1:
        raise AssetError(f"unsupported lock schema: {lock.get('schema_version')!r}")

    frontend = lock["reference_frontend"]
    requirements_path = path.parent / frontend["requirements_lock"]
    actual = hashlib.sha256(requirements_path.read_bytes()).hexdigest()
    if actual != frontend["requirements_lock_sha256"]:
        raise AssetError(f"dependency lock hash mismatch: {requirements_path}")

    license_review = lock["license_review"]
    notices_path = path.parent / license_review["notices_file"]
    notices_hash = hashlib.sha256(notices_path.read_bytes()).hexdigest()
    if notices_hash != license_review["notices_sha256"]:
        raise AssetError(f"license notice hash mismatch: {notices_path}")
    if set(lock["models"]) != set(MODELS):
        raise AssetError("lock must define exactly pico, nano, and mini")
    return lock


def checked_asset_path(root: Path, model: str, relative_path: str) -> Path:
    rel = PurePosixPath(relative_path)
    if rel.is_absolute() or not rel.parts or ".." in rel.parts:
        raise AssetError(f"unsafe asset path: {relative_path!r}")
    return root / model / Path(*rel.parts)


def file_digest(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def verify_file(path: Path, expected: dict) -> None:
    if not path.is_file():
        raise AssetError(f"missing asset: {path}")
    size, digest = file_digest(path)
    if size != expected["size"] or digest != expected["sha256"]:
        raise AssetError(f"asset integrity mismatch: {path} (size={size}, sha256={digest})")


def canonical_mapping_digest(mapping: dict) -> str:
    data = json.dumps(mapping, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(data).hexdigest()


def verify_assets(lock: dict, root: Path, models: tuple[str, ...]) -> None:
    vocabularies = {}
    for model in models:
        record = lock["models"][model]
        for relative_path, expected in record["files"].items():
            verify_file(checked_asset_path(root, model, relative_path), expected)

        config_path = checked_asset_path(root, model, "config.json")
        config = json.loads(config_path.read_text(encoding="utf-8"))
        if config.get("type") != "KITTEN2_TINY":
            raise AssetError(f"unexpected model type in {config_path}")
        if config.get("phonemizer") != record["phonemizer_version"]:
            raise AssetError(f"phonemizer version mismatch in {config_path}")

        vocab_path = checked_asset_path(root, model, "vocab.json")
        vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
        if len(vocab) != record["vocab_entries"]:
            raise AssetError(f"vocabulary size mismatch in {vocab_path}")
        if canonical_mapping_digest(vocab) != record["vocab_mapping_sha256"]:
            raise AssetError(f"vocabulary mapping mismatch in {vocab_path}")
        vocabularies[model] = vocab

    if (
        "pico" in vocabularies
        and "nano" in vocabularies
        and vocabularies["pico"] != vocabularies["nano"]
    ):
        raise AssetError("Pico and Nano v1 vocabulary mappings differ")


def verify_frontend_source(lock: dict) -> dict[str, object]:
    frontend = lock["reference_frontend"]
    package = frontend["package"]
    expected_version = frontend["package_version"]
    expected_python = frontend["python_version"]
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}"
    if python_version != expected_python:
        raise AssetError(f"frontend requires Python {expected_python}, got {python_version}")

    try:
        actual_version = importlib.metadata.version(package)
        spec = importlib.util.find_spec(package)
    except (importlib.metadata.PackageNotFoundError, ImportError, ValueError) as error:
        raise AssetError(f"installed frontend package is unavailable: {package}") from error
    if actual_version != expected_version:
        raise AssetError(
            f"frontend package version mismatch: expected {expected_version}, got {actual_version}"
        )
    if spec is None or spec.submodule_search_locations is None:
        raise AssetError(f"installed frontend package has no source directory: {package}")

    source_files = frontend.get("frontend_source_files")
    if not isinstance(source_files, dict) or not source_files:
        raise AssetError("upstream lock has no frontend source file inventory")
    package_root = Path(next(iter(spec.submodule_search_locations))).resolve()
    package_parent = package_root.parent
    verified_files = {}
    for relative_path, expected in source_files.items():
        relative = PurePosixPath(relative_path)
        if (
            relative.is_absolute()
            or not relative.parts
            or ".." in relative.parts
            or relative.parts[0] != package
        ):
            raise AssetError(f"unsafe frontend source path: {relative_path!r}")
        path = package_parent.joinpath(*relative.parts)
        size, digest = file_digest(path)
        if size != expected["size"] or digest != expected["sha256"]:
            raise AssetError(
                f"frontend source integrity mismatch: {path} (size={size}, sha256={digest})"
            )
        verified_files[relative_path] = {"size": size, "sha256": digest}

    return {
        "package": package,
        "version": actual_version,
        "python_version": python_version,
        "source_files": verified_files,
    }


def fetch_file(url: str, destination: Path, expected: dict) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    digest = hashlib.sha256()
    size = 0
    try:
        request = Request(url, headers={"User-Agent": "g2lex-data-kitten2-assets/1"})
        with (
            urlopen(request, timeout=120) as response,
            tempfile.NamedTemporaryFile(
                mode="wb", prefix=".download-", dir=destination.parent, delete=False
            ) as output,
        ):
            temp_path = Path(output.name)
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        actual_digest = digest.hexdigest()
        if size != expected["size"] or actual_digest != expected["sha256"]:
            raise AssetError(
                f"download integrity mismatch for {url} (size={size}, sha256={actual_digest})"
            )
        os.replace(temp_path, destination)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def fetch_assets(lock: dict, root: Path, models: tuple[str, ...]) -> None:
    for model in models:
        record = lock["models"][model]
        for relative_path, expected in record["files"].items():
            destination = checked_asset_path(root, model, relative_path)
            if destination.exists():
                verify_file(destination, expected)
                print(f"verified {destination}")
                continue
            encoded_path = quote(relative_path, safe="/")
            url = (
                f"https://huggingface.co/{record['repository']}/resolve/"
                f"{record['revision']}/{encoded_path}"
            )
            fetch_file(url, destination, expected)
            print(f"fetched {destination}")
    verify_assets(lock, root, models)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch or verify pinned KittenTTS 2 G2P assets.")
    parser.add_argument("--lock", type=Path, default=LOCK_PATH)
    parser.add_argument("--assets-dir", type=Path, default=DEFAULT_ASSETS_DIR)
    parser.add_argument("--model", choices=MODELS, action="append")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="verify cached assets only; do not make network requests",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    models = tuple(args.model or MODELS)
    try:
        lock = load_lock(args.lock)
        frontend = verify_frontend_source(lock)
        print(
            f"verified frontend {frontend['package']} {frontend['version']} "
            f"and {len(frontend['source_files'])} locked source file(s)"
        )
        if args.offline:
            verify_assets(lock, args.assets_dir, models)
            print(f"verified {len(models)} model asset set(s) offline")
        else:
            fetch_assets(lock, args.assets_dir, models)
    except (AssetError, OSError, URLError, json.JSONDecodeError, KeyError) as error:
        print(f"kitten2 assets: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
