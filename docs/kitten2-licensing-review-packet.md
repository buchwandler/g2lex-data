# KittenTTS 2 licensing review packet

Status: maintainer decision recorded. The pinned KittenTTS model materials are accepted as Apache-2.0-compatible with g2lex-data, and a standalone CMUdict notice is required. Generated-output terms and LexHint source obligations are not resolved by that decision. `publication_authorized: false`.

## Approved scope

Review only the proposed local candidate outputs for `en-us:kitten2-v1` and `en-us:kitten2-v2`, generated from the direct LexHint inventory through the locked KittenTTS 2 frontends. Do not include or publish `en-us:gold-expanded`. Do not use `en-us:gold-extended` as an asset ID. The proposed candidate package must not include source databases, model weights, runtime caches, credentials, or downloaded build products.

No complete production run or final asset exists. There are no output byte hashes, logical hashes, final manifests, or exact distribution files to approve.

## Local evidence and recorded provenance

| Evidence | Recorded identity | Review significance |
| --- | --- | --- |
| Direct LexHint inventory | Inventory SHA-256 `c27ade1caccc2e7a76e83e5e8c933bd1100152ea0dc7583a5d7d001779913ebc`; source archive SHA-256 `99109e256c4582ffe9572dee05e2910927169303f0ed42d9f76eabd86f582a43`; extracted SQLite SHA-256 `a6e46be80ddf60e8d4e2fcf1e8649a63631700ddca165ab8330d0bf2a5e7afa3`; 1,491,927 source rows, 1,389,991 literal spellings, 1,355,419 normalized groups | Proposed generation input, recorded as LexHint native English dictionary release `data-en-native-2026.09.09` under CC-BY-SA-4.0. Confirm attribution and applicable share-alike/database obligations for generated assets. |
| Kitten2 upstream lock | `generators/kitten2/upstream.lock.json`, SHA-256 `824a777ae362b1b3d91db49bd85277bd59a6797df1bf855a32e715e2493a2919` | Pins frontend/model material and records upstream revisions and license evidence. |
| Python requirements lock | `generators/kitten2/requirements.lock`, SHA-256 `88261a88530301fb4f3f03ad3a2571f6b7aa8516014d5def9b526f570a511929` | Reproducibility dependency identity, not a complete license clearance. Transitive dependency licensing still needs an inventory if dependencies are distributed. |
| Kitten2 notices | `generators/kitten2/NOTICES.md`, SHA-256 `232bd8f72846a07f77ec164dc7168e2fa9804c388ad0a7fab21fd79312728dbe` | Local notice records Apache-2.0 notices for pinned KittenML/model material and a required CMUdict-derived pronunciation notice. Review the exact notice text and required distribution form. |
| Pinned upstream license evidence | Upstream lock records SHA-256 `787aa312b93eee80b636f35652469df29efdb7582239d6a9c088467555a3c7fd` for the upstream license document and `bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a` for the CMU-derived notice | The hashes are confirmed against the local lock and standalone CMUdict file. The pinned upstream/model notice texts remain review evidence, not a conclusion about generated-output terms. |
| Typed candidate format | `generators/kitten2/package.py` and its provenance manifest | Format/reader and manifest verification exist. Their presence does not determine the legal status or license of generated pronunciations. |
| Standalone CMUdict notice | `generators/kitten2/CMUDICT-LICENSE.txt`, SHA-256 `bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a` | Exact text from the CMUdict `LICENSE` at the locked commit. Candidate packages now include this file under `notices/` and bind its hash in the package report and both manifests. |

Locked materials reviewed by the maintainer: KittenML/KittenTTS frontend commit `7dbd28f8d5183a2c1657675977813c91fb6d2c0c` (package `kittenml` 0.9.9); Pico revision `a5632deac7d92f6178db814d933eba746a97f2dc`; Nano revision `0843ae614780b04e4260c91b601e374c4b81250d`; Mini revision `8e89ae2a718ee4bb893c67d67657e520e6112faf`. The maintainer states the three model materials are Apache-2.0 and compatible with g2lex-data. This does not assign a license to generated outputs.

The upstream lock has a `source_dataset` record naming `en-us:gold-expanded`. This review is scoped to the direct LexHint inventory and the two Kitten2 candidate profiles only. The lock metadata does not authorize creating, modifying, or distributing a gold-expanded asset in this task.
The candidate is not the canonical eSpeak-pinned asset and must not be relabeled as canonical. The earlier candidate comparison is diagnostic only and does not establish a license basis for importing or merging candidate-only entries.

## Maintainer decisions and remaining review

- **Approved:** use the direct LexHint inventory and predeclared eligibility/coverage accounting. Do not merge or relabel the old eSpeak candidate.
- **Approved:** the maintainer accepts the pinned KittenTTS upstream/model materials, whose locked notices identify Apache-2.0, as compatible with g2lex-data.
- **Approved and implemented:** include the standalone CMUdict notice from the exact locked CMUdict commit. Its SHA-256 is `bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a`.
- **Still requiring explicit artifact-bound resolution:** LexHint source data is recorded as CC-BY-SA-4.0. The maintainer's model-license decision does not by itself determine obligations for generated pronunciation records or their source compilation. Do not infer an Apache-2.0 output license or treat the CMU notice as resolving LexHint obligations.
- **Approved scope:** only `en-us:kitten2-v1` and `en-us:kitten2-v2`; no gold asset or source/model-weight distribution is authorized.

## Decision record required before publication

Before publication, bind the decision to exact profiles and asset IDs, source inventory and run fingerprints, byte/logical asset hashes, manifest and notice hashes, reviewed license texts, attribution/notice requirements, and permitted release scope. Record any qualified review, unresolved legal question, and explicit release authorization. No complete generated asset exists yet, and publication remains unauthorized.
Keep all candidate packages local and preserve `publication_authorized: false` until exact artifact identities and approved distribution terms are bound.
