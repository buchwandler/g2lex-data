# eSpeak provenance findings for Taskledger task-0027

Status: user licensing review recorded for the current runtime identity; final candidate binding is still required. This is not a legal opinion.

## Candidate and runtime identity

The current task-0026-v2 candidate asset SHA-256 is `68ee4e8f7de0b885749451a8553125bfcd0ef04a9e022c1ece2b2ce344f7d303`.

Its transform report, `build/reports/en-us-gold-expanded.transform-report.json`, records eSpeak-NG configured version `1.52.0.1`, reported runtime version `1.52.0`, voice `en-us`, loader `espeakng-loader` 0.2.4, runtime package `espeakng-runtime` 0.1.6, library SHA-256 `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`, and data-tree SHA-256 `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`. The report records both `source_revision` and `upstream_revision` as null.

The existing candidate notice accurately avoids claiming an exact source commit for this installed runtime. A local eSpeak source tree named for revision `724808c5a83f9ef95fdd0db886ba7ba537ff224a` exists, but the available records do not bind the installed library and data hashes above to a build from that tree. Its presence is not proof of the candidate runtime's source.

## Review records found

`licensing-attribution-review-v2.md` and `release-approvals-v2.json` bind asset SHA-256 `36d0f8eec05bde6e14f45d3d3ec963b6802d134f48883a52911de3ac6d6f2099`, not this candidate. Their licensing status is `NOT RUN`, with no reviewer or evidence. They cannot approve this candidate.

The current notice describes the eSpeak-NG program and English rules license information, states that compiled dictionary data does not have a separately established file-level license in this record, and leaves the output-license question conditional. No exact-artifact licensing reviewer decision was found for this candidate or for the two runtime hashes above.

## Required follow-up

The user has now reviewed the Apache 2.0 license at the eSpeak-NG 1.52.0 tag and approved its use for the current runtime identity. Before publication, bind that decision to the completed final candidate and sidecar, record the reviewer name, and preserve the null runtime source-revision fields as a limitation. Do not infer a source revision from the local source-tree name or version string.


## User licensing review evidence for Task-0027

At 2026-12-30T20:03:31Z, the user confirmed that the generator runtime is eSpeak-NG 1.52, stated they reviewed the Apache license, and approved its use for this candidate. The cited license file is `https://github.com/espeak-ng/espeak-ng/blob/1.52.0/COPYING.APACHE`; it identifies Apache License 2.0. The upstream `1.52.0` tag resolves to commit `4870adfa25b1a32b4361592f1be8a40337c58d6c`.

The review is recorded against the candidate runtime identity: engine version 1.52.0, runtime package 0.1.6, loader 0.2.4, library SHA-256 `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`, data SHA-256 `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`, and stable identity SHA-256 `f02c6b66ed97c68ee706c4dd2fd2269b4c91dc289458e0a64b7200df2db90f1b`. The rebuilt transform report still has null `source_revision` and `upstream_revision`; the upstream tag reference is recorded as the user's provenance attestation, not as an independently verified binary build mapping. The runtime identity is unchanged from the current candidate. Rebind this decision to the completed final candidate manifest and sidecar before publication. Reviewer name was not provided in the conversation.


## Final nonpublishing candidate binding

The completed 0.9.22-minimum candidate has asset SHA-256 `812939ef6b3305cc33843c4353e15314c29627da1a798597d1f7de72bc4ccbda`, manifest SHA-256 `f0964a3e7546fa5b627ad8e35b1c4e66372d09eb5ff3c9374001f8ee8899f085`, and provenance sidecar SHA-256 `1af5d9c3154303df08fcb91fa71e404061fc73522e2bf002d4aa9a09b749b908`. The eSpeak runtime identity hashes remain the same as those approved above. The licensing decision is therefore applicable to the same runtime identity; the final approval record still needs these new candidate hashes and the reviewer name.
