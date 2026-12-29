# Replacement v2 eSpeak runtime identity

Taskledger task-0025, todo-0002. Checked 2026-12-28.

The user approved pinning the eSpeak-NG version and configured voice while treating platform-specific library and data hashes as provenance, not cross-system equality gates. This deviation is recorded in Taskledger run-0002. The exact configured version `1.52.0.1` is accepted through the existing eSpeak compatibility rule; the runtime reports `1.52.0`.

| Runtime field | Observed |
| --- | --- |
| eSpeak-NG reported version | `1.52.0` |
| Configured version | `1.52.0.1` |
| Voice | `en-us` |
| Platform | `linux-x86_64` |
| Library SHA-256 | `b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf` |
| Data SHA-256 | `4a02d358685aed4ac898f32c207f55499b3435fe94fa2932855225dad27e39af` |

Version-pinned sample phonemization and Kokoro conversion succeeded:

| Spelling | eSpeak IPA | Stored Kokoro value | Model-facing value |
| --- | --- | --- | --- |
| `interfered` | `ˌɪntəfˈɪɹd` | `ˌɪntəfˈɪɹd` | `ˌɪntəfˈɪɹd` |
| `decisions` | `dᵻsˈɪʒənz` | `dᵻsˈɪʒənz` | `dᵻsˈɪʒənz` |
| `unlived` | `ʌnlˈɪvd` | `ʌnlˈɪvd` | `ʌnlˈɪvd` |

The differing binary hashes are no longer an environment blocker under the approved policy. This is only a three-word runtime check, not a full dataset build or release. Quality, licensing, exact-artifact listening, and owner publication approvals remain separate pending gates.
