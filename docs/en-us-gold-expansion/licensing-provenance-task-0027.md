# eSpeak provenance findings for Taskledger task-0027

Status: evidence collection only. This is not a licensing approval or legal opinion.

## Candidate and runtime identity

The current task-0026-v2 candidate asset SHA-256 is `68ee4e8f7de0b885749451a8553125bfcd0ef04a9e022c1ece2b2ce344f7d303`.

Its transform report, `build/reports/en-us-gold-expanded.transform-report.json`, records eSpeak-NG configured version `1.52.0.1`, reported runtime version `1.52.0`, voice `en-us`, loader `espeakng-loader` 0.2.4, runtime package `espeakng-runtime` 0.1.6, library SHA-256 `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf`, and data-tree SHA-256 `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af`. The report records both `source_revision` and `upstream_revision` as null.

The existing candidate notice accurately avoids claiming an exact source commit for this installed runtime. A local eSpeak source tree named for revision `724808c5a83f9ef95fdd0db886ba7ba537ff224a` exists, but the available records do not bind the installed library and data hashes above to a build from that tree. Its presence is not proof of the candidate runtime's source.

## Review records found

`licensing-attribution-review-v2.md` and `release-approvals-v2.json` bind asset SHA-256 `36d0f8eec05bde6e14f45d3d3ec963b6802d134f48883a52911de3ac6d6f2099`, not this candidate. Their licensing status is `NOT RUN`, with no reviewer or evidence. They cannot approve this candidate.

The current notice describes the eSpeak-NG program and English rules license information, states that compiled dictionary data does not have a separately established file-level license in this record, and leaves the output-license question conditional. No exact-artifact licensing reviewer decision was found for this candidate or for the two runtime hashes above.

## Required follow-up

Before candidate freeze, the licensing reviewer must either provide the authoritative source/build provenance that maps the exact library and data hashes to their source and licensing notices, or determine that the current documented provenance and conditional attribution treatment are sufficient for review. Record the reviewer, date, exact artifact hashes, evidence, and disposition in a fresh candidate-specific approval record. Do not infer a source revision from the local source-tree name or version string.
