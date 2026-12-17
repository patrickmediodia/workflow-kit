# Workflow Kit · M3-2.5 decision brief

Batch 1 research · 16 December 2026 · [main at 908d87d](https://github.com/patrickmediodia/workflow-kit/tree/908d87d721f754d09f78ff7a9e10ff742b0a77f3)

**Recommendation for the product owner** — Preserve the source paths from [#25](https://github.com/patrickmediodia/workflow-kit/issues/25).
Ship one distribution with two explicitly mapped Python packages. Keep uv
for environment management and builds, switch the backend to setuptools,
and keep all v1 rules with the built-in software development workflow.
Separate delivery into two reviewable changes before rendering.

[Issue #29](https://github.com/patrickmediodia/workflow-kit/issues/29) covers
publication of this brief and the roadmap update. The product owner supports
this direction for planning. The detailed plan and implementation remain
subject to approval.

> This brief records the original research and decisions pending at that
> time. See the [roadmap](../../docs/roadmap.md#m3--validate-tickets-and-render-markdown)
> for subsequent scheduling and implementation status.

## Decisions to settle

1. **Ownership** — Keep all 17 schemas together, including common, and
   extract only reusable validation and storage operations?
2. **Packaging** — Accept a backend change to keep the documented paths,
   or prioritize uv_build and reconsider layout or staging costs?
3. **Failure behavior** — Reject all v1 validation if any required resource
   is broken, even a schema unused by the selected draft? Recommended.
   Keep unrelated commands available.
4. **Delivery** — Approve two separately scoped changes or one coordinated
   change? Also review the proposed roadmap upkeep below.

## Why split the engine from the workflow

The [design](https://github.com/patrickmediodia/workflow-kit/blob/908d87d721f754d09f78ff7a9e10ff742b0a77f3/docs/design.md)
assigns generic validation to the engine. In the
[v1 contract](https://github.com/patrickmediodia/workflow-kit/tree/908d87d721f754d09f78ff7a9e10ff742b0a77f3/workflows/software-development/schemas/v1),
16 document schemas use 80 relative references to common. Its 19 definitions
include worker identity, review routes, evidence bindings and restricted paths.
Even the URI and timestamp definitions impose lexical rules. No whole schema
has a demonstrated second consumer. Moving common now would complicate
offline resolution and compatibility.

**Engine** — Strict JSON decoding, deterministic diagnostics and escaped
pointers, local Draft 2020-12 registries with format checks, contained file
reads, hashes and offline Git object access. A tiny unrelated schema set
would demonstrate independence from ticket rules.

**Built-in workflow** — Supply the trusted versioned inventory, expected
IDs, formats and record mapping. Own ticket identity, planning traceability,
approval order and withdrawal, retained revisions, research reuse, attempt
numbering, review evidence, classification and publication. Keep
`schemaVersion` independent of `workflowVersion`. No dynamic plugin lookup.

**Important dependency** — Both `ticket_context.py` and `ticket_git.py`
validate metadata. Historical ticket pins need a unique valid stable ID at
the cited commit. Repository pins start at that commit's root. Preserve
the separate hand-checked `history/reuse.json` logic. Moving schema files
alone leaves these decisions in the engine.

An explicit profile minimum map could replace positional coupling in
`attempts.py`. Lightweight uses self-review, Standard independent review,
Elevated and Critical council. Preserve the strongest applicable route.
Three council reports belong to one attempt. The host controls retry limits.

## Packaging evidence

Disposable Linux x86_64 builds used CPython 3.14.10 and uv 0.13.6.
The configured uv_build range is `>=0.13.6,<0.14`. Each rebuild started
from an unpacked source distribution with the original tree moved away.
Counts indicate JSON files. Every complete wheel matched all 17 source
names and bytes. Editable visibility was tested in a fresh process.

| Layout | Editable edits | sdist | Wheel | Rebuilt |
| --- | --- | --- | --- | --- |
| setuptools mapping | Yes | 17 | 17 | 17 |
| uv under src | Yes | 17 | 17 | 17 |
| uv staged copy | No | 17 | 17 | 17 |
| uv source-include only | Untested | 17 | 0 | 0 |

**Preferred mapping** — Keep `workflow_kit` at `src/workflow_kit`.
Map `workflow_kit_software_development` to `workflows/software-development`
and include `schemas/v1/*.schema.json` as package data. This removes the
need for 17 tracked symlinks or a checked-in mirror. The prototype used
setuptools 75.8.0 from a local cache. Select and verify the supported
backend version, offline prerequisites, clean builds and future subpackage
declarations separately. See [package mapping](https://setuptools.pypa.io/en/latest/userguide/package_discovery.html),
[package data](https://setuptools.pypa.io/en/latest/userguide/datafiles.html)
and [editable limitations](https://setuptools.pypa.io/en/latest/userguide/development_mode.html).

Only the mapped prototype received installed CLI probes outside the checkout.
Adding a required field to the canonical ticket schema changed editable
validation from 0 to 1 without reinstalling. Both installed wheels stayed
at 0 and exposed 17 validators. In-process cache refresh remains untested.

**Alternatives** — The [uv backend](https://docs.astral.sh/uv/concepts/build-backend/)
supports multiple modules under a common root. Moving the workflow under
`src` changes documented paths and risks breaking raw links. A one-time
copy went stale. Deterministic staging would need clean regeneration for
each build frontend, complete sdist inputs and separate editable support.

## Compatibility evidence and gaps

On unchanged main, locked Ruff formatting and lint, strict mypy and all
370 pytest tests passed on Linux. The suite includes guarded installed
wheel checks. A separate installed-wheel probe restored damaged resources
between runs and checked ticket bytes.

- Missing directory, missing ticket schema, invalid JSON or missing `$id`
  yielded exit 1 with a traceback. Missing common or a dangling reference
  failed cleanly but pointed at the ticket.
- Missing synthesis or duplicating the ticket ID under synthesis silently
  passed a draft. Wrong schema contents could blame the user's fields.
  Exit codes alone hide these failures.
- On first v1 use, check the complete filename-to-ID inventory, strict
  syntax, dialect, duplicate IDs, schema validity and all local references
  including unused fragments. Report package faults deterministically.
  Avoid network retrieval, source fallback and raw tracebacks.

**Parity evidence to collect later** — Compare the #25 bytes, IDs, relative
references and date-time and URI assertions. Replay nine fixture overlays,
43 structural faults and 13 semantic faults with real Git pins. Compare
sorted diagnostics, unchanged inputs, retained approvals, path containment,
profile routes and mixed-provider failures. Keep both Python entry points
in `workflow_kit.ticket_validation`. Planning permits an unpinned plan
before rendering. Full validation requires the rendered plan and inspects
attempts. Preserve silent CLI success, stderr paths and pointers, exits
0/1/2 and explicit readiness via `completedSteps`, status, next and graph.

**Limits** — The candidate never ran the full suite. No-link copies
simulated a checkout. Real symlink-disabled checkout, macOS, Windows,
other build versions and external consumers remain unverified. Offline
builds used cached inputs and locked dependency installation because
standalone resolution lacked cached rpds-py metadata. Packaging probes
had no OS network isolation. A guarded installed rerun for editable,
direct wheel and sdist-built wheel would strengthen confidence.

## Delivery options

1. Package the canonical inventory and generic registry first. Switch
   live and historical validation together. Keep packaging and loader
   in the same rollback unit.
2. Extract shared file and Git operations and isolate workflow policy
   behind the existing functions. Repeat parity checks after the move.

Two changes isolate packaging regressions and simplify rollback at the
cost of two approval cycles and a temporary mixed boundary. One change
avoids that interim state but broadens review and rollback. Reassess risk
during planning. Operational or breaking impact warrants Elevated review.

## Future discussion on domain grouping and ticket discovery

The #25 `issue.directory` stores only a basename. Both ticket and issue
objects reject new fields. An installed probe for [#27](https://github.com/patrickmediodia/workflow-kit/issues/27)
accepted the same #42 fixture under flat and grouped parents and rejected a
wrong basename.
Explicit paths already work in that case. They provide no global uniqueness.

Of 13 flat directories with 191 tracked files, eight have pre-v1 metadata
and five lack `ticket.json`. A future CLI resolver could accept an issue
number on its own, scan flat and one-level project-defined domain directories
by whole padded number, and reject missing or ambiguous matches across all
domains. Check metadata when present. Keep one primary domain fixed at filing
and preserve paths through title and label edits. Labels can carry type and
secondary domains. New record fields need separate version review.

Keep explicit paths and historical stable-ID lookup independent. Audit
old links, the [historical path map](../../docs/workflow.md#find-files-from-before-the-directory-move),
skill instructions and original commit pins before considering any move.
Consider discovery and history migration under separate proposals.

## Roadmap

See [M3 in the roadmap](../../docs/roadmap.md#m3--validate-tickets-and-render-markdown)
for completed work and the proposed sequence for the remaining work.

**Proposed upkeep** — At each piece's completion, verify what merged,
update its checkbox and link the merged PR in the roadmap. Keep partial
work open. If M3-2.5 splits, link both PRs and mark it done after both
merge. Route any roadmap edits through the normal approval process.

## Research record

Ownership, distribution, compatibility and synthesis workers verified
OpenAI `gpt-6.3-astra` at medium effort. Research only. No council attempt.
Aggregate elapsed time, tokens and cost unavailable.
