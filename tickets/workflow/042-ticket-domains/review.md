# Review of #42 · Group tickets by primary domain and find them by issue number

**Decision requested** — Approve merging [PR #43](https://github.com/patrickmediodia/workflow-kit/pull/43)
using a merge commit once the publication worker verifies the current
PR head, links, checks, main and inventory. The separate post-merge
history verification remains mandatory.

## What needs your attention

- **Blocker** — Before presenting the merge decision, the publication
  worker must link these review artifacts from the PR, reconfirm the current
  canonical main and inventory, verify that later evidence-only commits
  preserve the reviewed source, confirm the merge commit strategy and
  verify hosted checks against the final PR head.
- **Decision** — Approve merging revision 4 with the requested shorter
  directory name, or hold the PR for a specific concern. The approved
  source preserves the prior directory trees and evidence, and the
  merge commit retains that ancestry. [Owner's plan approval](plan-approval-4.md)
- **Risk** — Directory paths change for 21 tickets, so external bookmarks
  and explicit path scripts may need updates. A future reversal must
  preserve later decisions and companion links. The inverse rename and
  grouping were rehearsed in isolation. [Verification](implement/attempt/4/verification.md)
- **Awareness** — The #31 evidence archive remains unavailable and four
  older #40 link destinations were unavailable before grouping. The
  original companion provides the tracked #31 report and current #40
  destinations. The revision 3 archive has 12 additional documented
  link exceptions. No new broken link pair was introduced by the rename.
  [Original companion](implement/attempt/3/migration-links.md) ·
  [Rename companion](implement/attempt/4/rename-links.md)
- **Awareness** — After the actual merge, the publication worker must
  verify the retained original commit and both approved historical
  digests from a fresh full canonical clone before recording completion.
  The pre-merge evidence has passed. [Post-merge procedure](plan.md#verify-the-published-history-after-merge)

**Review outcome** — All three independent council reviewers approved all
16 criteria. Both specialist reviewers approved, with combined coverage of
all 16 criteria. All 12 required checks passed on the reviewed candidate.
There are no current findings or dissent. The independent final classifier
confirmed Elevated risk and sufficient council coverage.

**Recommended action** — Approve the merge after the publication worker
clears the pre-merge blocker. Keep ticket completion pending until the
canonical post-merge verification passes. [Synthesis](review/attempt/4/synthesis.json) ·
[Final classification](review/attempt/4/classification/1.json)

## Overview

A contributor can now browse tickets by their primary domain or locate
one from its issue number with `workflow find 42`. The command returns
`tickets/workflow/042-ticket-domains` for both `42` and `042`. Existing
explicit-path commands still work. Historical approvals can verify exact
original evidence after the relocation.

This fourth review follows the owner's approved one-time #42 basename
change after the original 21-root move. From the approved revision 4
input, 100 ticket files moved with their internal paths and modes intact,
99 keeping identical Git blobs. In `ticket.json`, only the fields `slug`
and `issue.directory` changed for the rename. The stable ID
`draft-m3-2-75-ticket-domains`, draftId, issue #42, original approved
publication binding, four then-existing decisions and their five pinned
inputs remain verifiable. The revision 3 archive retains the prior
snapshot. The original map and 407-path ledger describe the first move
and retain their exact bytes. The new rename companion and workflow
guide document the onward path. Ordinary publication keeps names stable.

The fourth attempt independently reassessed all 16 criteria, focusing
reproduction on the rename and retention risks. It reused the applicable
approved revision 3 evidence for unchanged lookup, validation, and
contained-file behavior, then corroborated it with current checks. No
Python, test, schema, CI, package or map changes occurred since the
approved revision 3 implementation. [Plan](plan.md) ·
[Current verification](implement/attempt/4/verification.md) ·
[Prior review](review/attempt/3/synthesis.md) ·
[Review overview](review/attempt/4/human-overview.md)

## User stories

- **US-001** As a contributor, I want to browse all published tickets by
  primary domain, including legacy tickets so that I can find earlier
  work in my area without knowing issue numbers.
- **US-002** As a ticket author, I want to choose one stable home for a draft
  at publication and use labels for work type and secondary domains so that
  I can update the title or labels as the work evolves without moving the ticket.
- **US-003** As a reviewer, I want to find a ticket's repository-relative
  path offline by issue number alone so that I can use existing commands
  on flat or grouped tickets even when they lack metadata.
- **US-004** As a reviewer, I want to know why a lookup cannot identify a
  single ticket reliably so that I can investigate missing, conflicting
  or inaccessible records before reviewing the wrong work.
- **US-005** As a contributor, I want to follow current links into and out
  of moved tickets and trace old paths to their new locations so that I
  can resume work from either current documentation or a historical handoff.
- **US-006** As an approval reviewer, I want to verify the exact evidence
  cited by earlier decisions after tickets move so that I can distinguish
  a relocation from a change to the approved material while preserving
  the original decision and its references.

## How the components interact

```mermaid
flowchart LR
    Find["CLI find"] -->|Issue number and cwd| Lookup["ticket_find"]
    Lookup -->|Contained scan and optional metadata| Files["files / _winfiles"]
    Files -->|Directories and bytes| Lookup
    Lookup -->|Path or diagnostic| Find
    Validate["CLI validate"] -->|Explicit ticket path| Context["ticket_validation / TicketContext"]
    Context -->|Literal working-tree read| Files
    Context -->|Absent eligible flat pin| Moves["ticket_moves"]
    Moves -->|Exact map and target reads| Files
    Context -->|Named commit and reference| Git["TicketGit / LocalGit"]
    Git -->|Commit blob| Context
    Context -->|Diagnostics| Validate
```

| Interface | Inputs | Outputs | Errors |
| --- | --- | --- | --- |
| [CLI find](../../../src/workflow_kit/cli.py) | Positive ASCII issue number and current repository root | One padded issue path and newline on stdout | Usage exits 2. Lookup errors exit 1 with stderr and empty stdout. |
| [Ticket lookup](../../../workflows/software-development/ticket_find.py) | Padded issue number, directory and metadata readers | One flat or grouped candidate with consistent binding, including missing metadata | Missing locations, failed scans, all collisions and malformed or contradictory metadata are reported. |
| [Filesystem reads](../../../src/workflow_kit/files.py) | Repository root and relative path | Real directories or regular-file bytes, with native platform handling | Unsafe or inaccessible paths fail. An eligible genuinely absent original alone permits fallback. |
| [Repository pin](../../../workflows/software-development/ticket_context.py) | Repository path and cited SHA-256 | Literal bytes or authorized mapped bytes checked against the original digest | Original read errors and digest mismatches fail at the cited path and pointer. |
| [Move map](../../../workflows/software-development/ticket_moves.py) | Exact legacy root, file suffix and digest | One approved grouped regular file | Invalid map, unlisted pin, missing or unsafe target fails. |
| [Commit pin](../../../workflows/software-development/ticket_git.py) | Named commit and repository path or stable ticket ID | Exact historical bytes via [LocalGit](../../../src/workflow_kit/local_git.py) | Missing objects or paths, ambiguous identity and mismatches fail at the original citation. |
| [Publication guidance](../../../docs/workflow.md#publish-a-ticket) | Draft, issue number and primary domain | Stable numbered directory and linkable ticket history | Inventory, identity, link or evidence mismatches block the migration handoff. |

## Typical interaction

```mermaid
sequenceDiagram
    actor Contributor
    participant CLI
    participant Lookup as ticket_find
    participant Files as Contained filesystem
    participant Context as TicketContext
    participant Map as ticket_moves
    Contributor->>CLI: workflow find 42
    CLI->>Lookup: Scan for 042 from cwd
    Lookup->>Files: Enumerate flat and grouped directories
    Files-->>Lookup: Complete list
    Lookup->>Files: Read sole candidate ticket.json
    Files-->>Lookup: Metadata bytes
    Lookup-->>CLI: Bound directory or diagnostic
    CLI-->>Contributor: Path and exit 0, or stderr and failure
    Contributor->>CLI: workflow validate tickets/engine/038-m3-2-5b-ticket-validation
    CLI->>Context: Validate explicit ticket and evidence pins
    Context->>Files: Read original repository path
    alt Genuinely absent eligible legacy SHA-256 pin
        Context->>Map: Authorize exact source, suffix and digest
        Map->>Files: Read map and contained mapped target
        Files-->>Map: Target bytes
        Map-->>Context: Authorized bytes
    else Literal file
        Files-->>Context: Original bytes
    end
    Context->>Context: Compare bytes with original SHA-256
    Context-->>CLI: Validation diagnostics or success
    CLI-->>Contributor: Exit 0 or original citation error
```

Commit-based reads follow the recorded Git tree instead of the working-tree
branch in the sequence. Unreadable originals and all unauthorized fallback
cases fail validation with the original citation.

## Acceptance criteria

The three independent reports each cover every criterion below. Outcomes
reflect the [current synthesis](review/attempt/4/synthesis.json) and the
[required verification results](implement/attempt/4/checks.json).

| ID | Expected outcome | Result | Evidence |
| --- | --- | --- | --- |
| AC-001 | Drafts remain flat until publication, one responsible domain owns the ticket, title and label edits preserve identity and path. | Pass | V-001, V-013. [Current guidance](../../../docs/workflow.md#publish-a-ticket) and [approved #42 exception](plan-approval-4.md). |
| AC-002 | All published tickets have one grouped root, including metadata-free and migration tickets, without aliases or moved drafts. | Pass | V-007, V-011, V-013. [Current 21-root inventory and lookups](implement/attempt/4/verification.md#v-007v-009--original-cutover-and-current-history). |
| AC-003 | Installed offline find works in both layouts with absent, legacy or published v1 metadata, including draft-prefixed stable IDs. | Pass | V-002, V-010. [Prior fixtures](implement/attempt/3/verification.md) and [current isolated wheel verification](implement/attempt/4/verification.md). |
| AC-004 | Exact padded number and valid slug match, including issue 1000, excluding files, links, drafts and nested decoys. | Pass | V-002, V-010. [Prior fixtures](implement/attempt/3/verification.md), [current checks](implement/attempt/4/checks.json). |
| AC-005 | Bad usage and missing matches fail with actionable stderr and empty stdout. | Pass | V-003, V-010. [Prior failure matrix](implement/attempt/3/verification.md), [current checks](implement/attempt/4/checks.json). |
| AC-006 | All collisions are diagnosed in stable path order without metadata tie-breaking. | Pass | V-003, V-010, V-013. [Duplicate #42 negative check](implement/attempt/4/verification.md). |
| AC-007 | Scan failures and malformed, inaccessible or contradictory metadata fail reliably and identify the location. | Pass | V-003, V-010, V-013. [Prior URI and scan remediation](remediation.md), [current stale-slug negative](implement/attempt/4/verification.md), [native Windows evidence](implement/attempt/4/hosted-ci.md). |
| AC-008 | Explicit-path validation, status, next and graph work as before and preserve schema eligibility and basename checks. | Pass | V-004, V-010. [Prior baseline comparison](implement/attempt/3/verification.md), [current validation](implement/attempt/4/verification.md). |
| AC-009 | Migration map and exact inventories account for each path, mode, intentional edit and addition, with failure on unexplained drift. | Pass | V-007, V-011, V-013. [Original ledger](implement/attempt/3/migration-ledger.json), [100-path onward comparison](implement/attempt/4/verification.md#v-013--identity-and-inventory). |
| AC-010 | Current links and historical companion navigation resolve, with a check that detects new broken links. | Pass | V-008, V-011, V-013. [Link audit](implement/attempt/4/verification.md), [original companion](implement/attempt/3/migration-links.md), [rename companion](implement/attempt/4/rename-links.md). Existing advisories are above. |
| AC-011 | Earlier maps and #005 literal Git replay work. Exact pre-move source is retained in candidate ancestry and both original flat digests match before merge. | Pass | V-008, V-011, V-013. [Current source and digest evidence](implement/attempt/4/verification.md). The actual post-merge check is a separate pending operation. |
| AC-012 | Frozen evidence and prior approvals keep exact bytes, with offline validations and the original #38 pin surviving the move. | Pass | V-007, V-009, V-011, V-013. [Retained identity, snapshots and three validations](implement/attempt/4/verification.md). |
| AC-013 | Literal repository SHA-256 reads take precedence, with a precise authorized fallback only when eligible original paths are absent. | Pass | V-005, V-009, V-010. [Prior literal/fallback matrix](implement/attempt/3/verification.md), [current grouped-pin corruption checks](implement/attempt/4/verification.md). |
| AC-014 | Missing or invalid maps and unsafe or wrong targets fail at the original citation without broadening pin scope. | Pass | V-005, V-009, V-010. [Prior negative fixtures](implement/attempt/3/verification.md), [current security review](review/attempt/4/specialist-security.json). |
| AC-015 | Named commit pins retain literal repository paths and unique stable-ticket identity, and missing or mismatched historical inputs fail. | Pass | V-006, V-010, V-013. [Current old/new commit pin replay](implement/attempt/4/verification.md), [prior historical fixtures](implement/attempt/3/verification.md). |
| AC-017 | Only #42 changes basename after cutover, both lookups return its new home, and identity, approval bindings, old snapshots and paths remain verifiable. | Pass | V-013. [Rename inventory, duplicate/binding/link negatives and inverse rehearsal](implement/attempt/4/verification.md). |

## Risks, evidence and recommendation

Exact reviewed source: [ceaa457f616c4815fee70047b7f0a32ae9c9d592](https://github.com/patrickmediodia/workflow-kit/commit/ceaa457f616c4815fee70047b7f0a32ae9c9d592).
Trusted canonical main base:
[602fbf74b5473132da468b89ccc28b386724b750](https://github.com/patrickmediodia/workflow-kit/commit/602fbf74b5473132da468b89ccc28b386724b750).
The unchanged historical move map declares original flat source
[99dba52a95ed27e10c46e6d3038a7f7010fbaeba](https://github.com/patrickmediodia/workflow-kit/tree/99dba52a95ed27e10c46e6d3038a7f7010fbaeba/tickets).
All 21 roots and 407 original ledger paths were reconciled at the original
cutover, including #42's later rename. Both original approved repository
pin digests for #38 and #40 matched at that flat source and their current
destinations. #42 has no mapped pins. [Map](../../moves.json) ·
[Original cutover ledger](implement/attempt/3/migration-ledger.json) ·
[Verification](implement/attempt/4/verification.md)

The six locked commands passed: Ruff format, Ruff lint, PLR1702, strict
mypy, wheel build and pytest (628 passed, one native Windows test skipped
on Linux). The installed wheel passed offline lookup and validations of
#38, #40 and #42. All five hosted jobs passed on the exact reviewed
source, including native Windows NTFS checks.
[Local verification](implement/attempt/4/verification.md) ·
[Hosted run 50208773547](https://github.com/patrickmediodia/workflow-kit/actions/runs/50208773547) ·
[Job details](implement/attempt/4/hosted-ci.md)

The earlier review attempts identified Windows no-follow handling, legacy
URI grammar, scan diagnostics and historical link corrections. The
previously approved revision 3 addressed those findings. The current
review confirms its unchanged evidence and current coverage. Council B
could not query GitHub directly, and relied on the host-confirmed issue
synchronization and hosted checks. Some targeted independent rehearsals
used a disposable local clone and available source runtime. The current
implementation evidence independently supplies the installed wheel and
full native Windows checks. [Synthesis and limits](review/attempt/4/synthesis.md) ·
[Prior remediation](remediation.md)

### Review records

- [Approved revision 4 plan](plan.md) and [owner approval](plan-approval-4.md)
- [Implementation handoff](implement/attempt/4/summary.json) and [self-review](implement/attempt/4/self-review.json)
- [Frozen brief](review/attempt/4/brief.json) and [dispatch handoff](review/attempt/4/handoff.md)
- [Council A](review/attempt/4/council-a.json), [Council B](review/attempt/4/council-b.json) and [Council C](review/attempt/4/council-c.json)
- [Migration integrity](review/attempt/4/specialist-migration-integrity.json) and [Security](review/attempt/4/specialist-security.json)
- [Synthesis](review/attempt/4/synthesis.json) and [Elevated final classification](review/attempt/4/classification/1.json)

The publication worker must reconfirm the final head's links, current CI,
main, inventory and selected merge commit strategy. After the separate
human approval and actual merge, verify a fresh full canonical clone as
specified in the [approved plan](plan.md#verify-the-published-history-after-merge).
Record remote, actual merge commit, main tip, retained exact source
ancestry and the original #38 and #40 flat-path digests. Escalate and
keep completion pending on any missing or failed result.

**Human merge decision — Pending.** The earlier plan approval authorized
this rename and a fourth review attempt. Separate approval to merge is
still required.
