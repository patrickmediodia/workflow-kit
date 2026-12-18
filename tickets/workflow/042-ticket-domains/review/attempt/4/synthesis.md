# Issue #42 review · Revision 4, attempt 4

All three council reviewers passed all 16 criteria. Migration integrity
passed eight and security passed twelve, covering all 16 between them.
All [12 checks](../../../implement/attempt/4/checks.json) passed. No
reviewer raised a finding or dissented. The [synthesis](synthesis.json)
recommends merge subject to classification, review preparation and
separate human approval.

The [brief](brief.json) binds source
`ceaa457f616c4815fee70047b7f0a32ae9c9d592` against trusted main
`602fbf74b5473132da468b89ccc28b386724b750`. Its SHA-256 is
`4b4bc521f44ca9f2a48dd32518f0cad4110d7ad48aef60914dc5446531da170e`.

## Independent reports

| Original | OpenAI session | Host tokens including cached input | Seconds |
| --- | --- | ---: | ---: |
| [council-a](council-a.json) | `01a286f9-e9b2-7631-8765-e4a3691a2ada` | 1,562,415 | 344 |
| [council-b](council-b.json) | `01a286fa-0cab-7353-9567-e7dea61d1701` | 2,146,249 | unavailable |
| [council-c](council-c.json) | `01a286fc-112b-7792-82fa-abfc59073b1e` | 1,641,458 | 344.7 |
| [migration-integrity](specialist-migration-integrity.json) | `01a28701-8840-7fa3-b417-944b955b7436` | 1,583,074 | unavailable |
| [security](specialist-security.json) | `01a28700-894e-7e20-8231-41e0673a94ff` | 507,920 | unavailable |

The host verified OpenAI `gpt-6.2-sol` at high effort for all five
reviewers and OpenAI `gpt-6.3-astra` at medium effort for synthesis
session `01a28702-41b7-7463-8110-42b0aa44a01c`. Council A's duration
includes waiting. Costs and synthesis usage and duration were unavailable.

## Evidence and limits

The approved rename moved 100 paths with unchanged modes. The 99
identical blobs, two live metadata substitutions and new
[companion](../../../implement/attempt/4/rename-links.md) reconcile
with the original 407-path cutover. The decisions and issue binding
survive. The map still authorizes only #38 and #40. Both grouped files
match their literal flat-source digests. The original #31 archive and
four older #40 destinations remain unavailable as documented in the
[original companion](../../../implement/attempt/3/migration-links.md).

The targeted review reused [revision 3](../3/synthesis.md) coverage of
unchanged code. The [current verification](../../../implement/attempt/4/verification.md)
covers negative cases, inverse rehearsals, the locked suite and installed
wheel. [Hosted checks](../../../implement/attempt/4/hosted-ci.md) include
native Windows. Council B could not query GitHub directly. The host
confirmed issue synchronization before implementation.

## Publication still pending

Recheck main, inventory and merge strategy before publication. After
human approval and a merge commit for PR #43, the publication worker
must [verify a fresh full canonical clone](../../../plan.md#verify-the-published-history-after-merge).
Record the canonical remote, merge commit, main tip, exact flat source,
ancestry and both original digests. Keep completion pending and escalate
missing or failed evidence to the maintainer until repaired and verified.
