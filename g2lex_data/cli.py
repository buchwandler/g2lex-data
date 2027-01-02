from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .build import build, build_espeak_pairs, build_noncanonical_candidate, build_static
from .candidate import (
    DEFAULT_INVENTORY_FILENAME,
    verify_candidate_inventory,
    write_candidate_inventory,
)
from .catalog import build_catalog
from .download import download_source, source_statuses
from .espeak_coverage import main as coverage_main
from .parity import BASELINE_PATH, compare_baseline
from .release import prepare_release
from .release_gates import migrate_approvals_v1_to_v2
from .validate import validate_all


def canonical_inventory_line(document: dict[str, object], output: Path) -> str:
    return (
        f"wrote candidate inventory {output}: {document['file_count']} files "
        f"content {document['content_sha256']} binding run {document['workflow_run_id']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="g2lex-data", description="Build and publish G2Lex data assets"
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build")
    p_build.add_argument("--id", action="append", dest="ids")
    p_build.add_argument("--data-version", default="unreleased")

    p_candidate = sub.add_parser("build-candidate")
    p_candidate.add_argument("--id", required=True)
    p_candidate.add_argument("--output-dir", type=Path, required=True)
    p_candidate.add_argument("--data-version", default="noncanonical-runtime-candidate")

    p_build_espeak = sub.add_parser("build-espeak")
    p_build_espeak.add_argument("--locale", action="append", required=True, dest="locales")
    p_build_espeak.add_argument("--data-version", default="unreleased")

    p_build_static = sub.add_parser("build-static")
    p_build_static.add_argument("--data-version", default="unreleased")

    p_coverage = sub.add_parser("espeak-coverage")
    p_coverage.add_argument("--json", action="store_true")
    p_coverage.add_argument("--config", type=Path)

    p_validate = sub.add_parser("validate")
    p_validate.add_argument("--catalog", action="store_true")
    p_validate.add_argument("--id", action="append", dest="ids")
    p_validate.add_argument("--from-build", action="store_true")

    p_catalog = sub.add_parser("catalog")
    p_catalog.add_argument("--data-version", required=True)
    p_catalog.add_argument("--base-url")

    p_release = sub.add_parser("release")
    p_release.add_argument("--data-version", required=True)
    p_release.add_argument("--from-build", action="store_true")

    p_candidate_inventory = sub.add_parser("candidate-inventory")
    p_candidate_inventory.add_argument("--data-version", required=True)
    p_candidate_inventory.add_argument("--source-commit", required=True)
    p_candidate_inventory.add_argument("--consumer-commit", required=True)
    p_candidate_inventory.add_argument("--workflow-run-id", required=True)
    p_candidate_inventory.add_argument("--artifact-name")
    p_candidate_inventory.add_argument("--root", type=Path)
    p_candidate_inventory.add_argument(
        "--output", type=Path, default=Path(DEFAULT_INVENTORY_FILENAME)
    )

    p_verify_candidate = sub.add_parser("verify-candidate")
    p_verify_candidate.add_argument(
        "--inventory", type=Path, default=Path(DEFAULT_INVENTORY_FILENAME)
    )
    p_verify_candidate.add_argument("--data-version")
    p_verify_candidate.add_argument("--workflow-run-id")
    p_verify_candidate.add_argument("--source-commit")
    p_verify_candidate.add_argument("--consumer-commit")
    p_verify_candidate.add_argument("--artifact-name")
    p_verify_candidate.add_argument("--root", type=Path)

    p_migrate_approvals = sub.add_parser("migrate-approvals")
    p_migrate_approvals.add_argument("--manifest", type=Path, required=True)
    p_migrate_approvals.add_argument("--asset", type=Path, required=True)
    p_migrate_approvals.add_argument("--root", type=Path, required=True)
    p_migrate_approvals.add_argument("--approvals", type=Path)

    p_download = sub.add_parser("download-source")
    p_download.add_argument("id")

    sub.add_parser("sources")

    p_parity = sub.add_parser("parity")
    p_parity.add_argument("--baseline", type=Path)
    p_parity.add_argument("--baseline-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "build":
        manifests = build(args.ids, data_version=args.data_version)
        for manifest in manifests:
            print(f"built {manifest['id']}")
    elif args.command == "build-candidate":
        manifest = build_noncanonical_candidate(
            args.id, args.output_dir, data_version=args.data_version
        )
        print(f"built noncanonical candidate {manifest['id']} at {args.output_dir}")
    elif args.command == "build-espeak":
        for manifest in build_espeak_pairs(args.locales, data_version=args.data_version):
            print(f"built {manifest['id']}")
    elif args.command == "build-static":
        for manifest in build_static(data_version=args.data_version):
            print(f"built {manifest['id']}")
    elif args.command == "espeak-coverage":

        coverage_args = ["--json"] if args.json else []
        if args.config is not None:
            coverage_args.extend(["--config", str(args.config)])
        return coverage_main(coverage_args)
    elif args.command == "validate":
        validate_all(
            catalog=args.catalog,
            ids=args.ids,
            verify_transform=not args.from_build,
            verify_source=not args.from_build,
        )
        print("validation OK")
    elif args.command == "catalog":
        catalog = build_catalog(args.data_version, base_url=args.base_url)
        print(f"catalog artifacts: {len(catalog['artifacts'])}")
    elif args.command == "release":
        print(prepare_release(args.data_version, from_build=args.from_build))
    elif args.command == "candidate-inventory":
        output = args.output if args.output.is_absolute() or args.root is None else args.root / args.output
        document = write_candidate_inventory(
            output,
            data_version=args.data_version,
            source_commit=args.source_commit,
            consumer_commit=args.consumer_commit,
            workflow_run_id=args.workflow_run_id,
            artifact_name=args.artifact_name,
            root=args.root,
        )
        print(canonical_inventory_line(document, output))
    elif args.command == "verify-candidate":
        document = verify_candidate_inventory(
            args.inventory,
            root=args.root,
            data_version=args.data_version,
            workflow_run_id=args.workflow_run_id,
            source_commit=args.source_commit,
            consumer_commit=args.consumer_commit,
            artifact_name=args.artifact_name,
        )
        print(f"candidate inventory OK: {document['file_count']} files {document['content_sha256']}")
    elif args.command == "migrate-approvals":
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        migrated = migrate_approvals_v1_to_v2(
            root=args.root,
            manifest=manifest,
            manifest_path=args.manifest,
            asset_path=args.asset,
            approvals_path=args.approvals,
        )
        print(
            "migrated approval schema "
            f"{migrated['migration']['from_schema_version']} -> {migrated['schema_version']}; "
            f"semantic identity {migrated['semantic_binding']['semantic_identity_sha256']}"
        )
    elif args.command == "download-source":
        download_source(args.id)
    elif args.command == "sources":
        for status in source_statuses():
            print(status["id"])
            print(f"  provider: {status['provider']}")
            if status["provider"] == "lexhint":
                print(f"  base-language: {status['base_language']}")
                print(f"  variant: {status['variant']}")
                print(f"  dataset-version: {status['dataset_version']}")
                print(f"  locale: {status['locale'] or 'none'}")
            print(f"  path: {status['path']}")
            print(f"  installed: {'yes' if status['installed'] else 'no'}")
            print(f"  sha256: {status['sha256']}")
    elif args.command == "parity":
        result = compare_baseline(
            args.baseline or BASELINE_PATH,
            baseline_dir=args.baseline_dir,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        if not result["ok"]:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
