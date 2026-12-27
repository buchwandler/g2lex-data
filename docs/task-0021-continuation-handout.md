# Task-0021 Continuation Handout

## Current state

Task `task-0021` remains in implementation run `run-0002`. Two of nine todos are complete. `todo-0003` is next, and seven todos remain open. The implementation lock is expired. `taskledger implement finish` is blocked while todos remain open, so the task must not be marked complete yet.

The eSpeak adapter now uses `espeakng-runtime` native mode. The eSpeak and expansion extras pin `espeakng-runtime==0.1.6` and `espeakng-loader==0.2.4`. Runtime identity includes the selected library and data hashes. The KittenTTS preparation script verifies the canonical source before fetching model assets or starting the frontend. It does not initialize eSpeak.

## Blocking source artifact

The verified canonical release asset and manifest are present under `build/assets/` and `build/manifests/`:

- Asset SHA-256: `044648fb11751b4a80b91831746d545ebf5e89bf76ad0cfa59bc53464b646592`
- Manifest SHA-256: `bc7782c2d8e851f6ac1b51cd19f239e249886ea8a844f26dc56b19d624f89422`
- Required report: `build/reports/en-us-gold-expanded.transform-report.json`
- Required report SHA-256: `974f45e6778a685fe654866ec1063c3a7caa4bab82067fc24139616825c65725`

The matching transform report is missing locally. A prior GitHub Actions artifact download returned HTTP 401. The report is not part of the downloaded release assets. Do not substitute the noncanonical candidate report.

## Continue the pilot

1. Reacquire the expired Taskledger implementation lock when continuing:

   ```bash
   taskledger implement resume --task task-0021 --repair-expired-lock \
     --reason "Continue todo-0003 after recovering the canonical transform report."
   ```

2. Check GitHub access and locate the producer artifact for the run that produced `data-2026.12.20`:

   ```bash
   gh auth status
   gh run list --repo buchwandler/g2lex-data
   gh run download RUN_ID --repo buchwandler/g2lex-data \
     --name PRODUCER_ARTIFACT --dir /tmp/g2lex-data-release
   ```

   Locate `en-us-gold-expanded.transform-report.json` in the downloaded artifact. Confirm the exact SHA-256 above before copying it to `build/reports/`. If it cannot be recovered, stop. A canonical rebuild requires the original pinned runtime identity.

3. Verify the source and run the pilot:

   ```bash
   python -m generators.kitten2.generate --verify-source-only
   nu scripts/prepare_kitten2_pilot.nu
   ```

   The Nushell script performs source verification first. Only after it passes does it fetch and verify pinned frontend assets and generate the v1 and v2 pilot outputs under `build/kitten2/pilot/`.

4. Review the pilot accounting, acceptance and rejection reasons, fallback rates, profile comparisons, and performance. Obtain the user’s agreement on the coverage gate before full generation. Publication remains blocked pending generated-output license review.

## Noncanonical runtime evidence

The isolated candidate is under `build/candidates/espeakng-runtime-loader/`. Its actual runtime identity was:

- Provider: `espeakng-loader`
- Runtime and loader versions: `0.1.6` and `0.2.4`
- Engine version: `1.52.0`
- Library SHA-256: `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`
- Expected canonical library SHA-256: `f2fa91c2b3c5d5e3d55e9f24b46abe4be21ca2bb4e6d3c3538622b797e7f0815`
- Data SHA-256: `9fc76c65d2fc8ffed4d288babaf4da0732417e9bf9d71e09bf9b2e38324d397c`
- Upstream revision: unavailable

The candidate is marked `noncanonical-runtime-candidate` and `canonical_publication: false`. Compared with the canonical release asset, it has 771,121 entries versus 752,041, 19,082 candidate-only keys, two reference-only keys, and 639 shared-key pronunciation differences. Ordering and serialized hashes differ. This is not equivalent and must not be promoted as canonical. The earlier exact match on 17 sample words is limited evidence only.

## Validation and workspace cautions

`ruff check .` passed. The full pytest suite passed before the final source-first CLI addition; the final focused suite passed 26 tests. A full pytest run deletes the repository `build/` tree through test cleanup fixtures, including local release artifacts and candidate outputs. This risk is recorded as RepairLedger `repair-0001`. Avoid running the full suite after restoring artifacts unless they are backed up or can be rebuilt.

`catalog/catalog.json` is currently shown as a staged deletion and was left untouched. If that deletion was unintended, restore it only after confirming that is the desired worktree state:

```bash
git restore --source=HEAD --staged --worktree catalog/catalog.json
```

## Closing the task

Do not use `taskledger implement finish` while the seven todos are open. If “close” means abandon the task rather than complete it, use Taskledger’s cancellation flow with an explicit reason. Cancellation is different from successful completion and does not satisfy the remaining release gates.
