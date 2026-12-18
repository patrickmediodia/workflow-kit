# M3-2.75 technical exploration · revision 1

The [research approval](../research-approval.md) settles the domain list,
standalone lookup and limited relocation of evidence. The interface and map
format below are proposals for the technical plan. This draft has no issue
number. Publication and execution remain pending.

## What the checkout establishes

At `6a1906dbe90c593e8c9e1ba6ef09a5767c261680`, `git ls-files tickets`
returned 335 files under 18 numbered roots. Inspecting root metadata found
nine without it, eight with a numeric string ID and an `issueUrl`, and one
v1 ticket. Eight local draft directories now include this one. Exclude
unnumbered drafts from the move and recount at cutover.

- `sha256sum plan/research.{json,md}` from this ticket matched both decision
  inputs. Keep those files byte-identical.
- `.venv/bin/workflow validate tickets/038-m3-2-5b-ticket-validation`
  exited 0. The overview at `review/attempt/1/human-overview.md` hashed to
  `14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb`,
  matching the repository input in `ticket.json`. Its enclosing
  `sourceCommit` does not give the input a `commit`.
- `git cat-file -t 18b357bfaae07b7376e1d00ce89dcf6214721e91:tickets/005/implement/attempt-2.json`
  returned `blob`, confirming the older example in `docs/workflow.md`.
  These checks establish a baseline only. No trial move or full audit ran.

## Ownership and identity

Follow `docs/design.md` sections on boundaries and distribution. In
`src/workflow_kit/`, keep Typer argument handling, root selection and
output in `cli.py`. Keep contained reads, hashing and any new no-follow
filesystem operations in `files.py`, and local object access in
`local_git.py`. Pass the root and file operations explicitly by keyword.
`ContainedFiles.resolve` checks resolved containment but permits internal
symlinks. Use component-by-component no-follow checks for discovery and
relocation, including the roots. A missing symlink target can otherwise
look like a missing old file.

Under `workflows/software-development/`, own the two layouts, number and
slug rules, binding checks and map interpretation. Keep this project's
primary domains in repository guidance and the actual moves in repository
data. A reusable lookup can inspect one level of valid domain names
without shipping this project's vocabulary in the engine. At publication
choose the area responsible for the outcome from `workflow`, `engine` and
`tooling`. Use labels for secondary domains and type. Keep the basename,
parent and ID stable through title and label changes. Drafts stay flat
until numbered. No new v1 field or index is needed.

`ticket_approvals.py` lines 356–360 compare the published basename with
the padded number and slug. The closed `schemas/v1/ticket.schema.json`
keeps that basename in `issue.directory`. A parent move preserves both.
#38 still has a draft-prefixed ID, so filtering by ID would hide it.

## Proposed offline lookup

Run `workflow find 38` from the repository root. Anchor at the supplied
working directory and inspect its `tickets/` without Git, network access,
schema loading or readiness evaluation. Leave `validate`, `next`, `status`
and `graph` unchanged. Follow the exit conventions in `cli.py`.

1. Accept a positive ASCII decimal number including padded input. Strip
   leading zeros and pad to a minimum of three digits. Reject zero,
   signs, non-digits and missing arguments as usage errors (2).
2. Enumerate direct children and direct children of domain directories
   only. Exclude drafts, symlinks, files and numbered roots from domain
   descent. Match the entire canonical number followed by a hyphen and
   lowercase alphanumeric slug segments separated by single hyphens.
   Test 7, 007, 070 and 1000, nested decoys and same-number different slugs.
3. Fail on incomplete enumeration, including an unavailable tickets root
   or unreadable domain. Report the location. With a complete scan, report
   zero matches explicitly or list **all** colliding repository paths in
   lexical order across both layouts. Never use metadata to break a tie.
4. For one match, allow absent metadata. Read present metadata strictly
   with `schema_registry.strict_json`. Report unreadable, linked or malformed
   metadata separately from contradictory bindings. Compare legacy issue
   URLs and numeric IDs where present. For v1 require published status and
   agreement of issue number, directory and slug with the candidate.
   Avoid validating the entire planning handoff to locate a directory.
5. Emit only the repository-relative POSIX directory and newline on
   success (0). Operational failures above use stderr, empty stdout and
   exit 1. Exercise streams, ordering and exit codes in `tests/test_cli.py`.

## Recovering a working-tree pin

Use a reviewed repository file such as `tickets/moves.json` with an array
of exact flat and grouped directory pairs. Include the pre-move commit for
readers. Document the same inventory by linking to it from the guide.
Limit machine use further by listing the exact old pinned file suffixes
and SHA-256 values eligible under each pair, starting with #38's overview.
Derive the destination by preserving the basename and suffix. This avoids
arbitrary redirects and guessing from a matching hash. Verify the allowlist
against the pre-move pin inventory during review.

In `ticket_context.py`, narrow the change to the repository working-tree
read in `pin` (lines 211–218).

1. Use `LocalGit.root` as today. Try the literal path first. Existing bytes
   must pass the existing digest comparison. A read error, non-file,
   invalid path, broken link or digest mismatch cannot trigger relocation.
2. Only on genuine absence of a canonical old path with repository scope,
   SHA-256 and no commit, consult the map at that root. Reject malformed
   data, duplicate keys or rows, ambiguous or colliding destinations,
   changed basenames, traversal, absolute paths, aliases and symlinks.
   Require a single allowed source and digest. Never chain runtime maps.
3. Read the one contained regular target and compare its bytes with the
   **original reference** digest. Fail closed on missing or changed bytes.
   Keep the original path and JSON Pointer in diagnostics, adding the map
   or destination reason. Never rewrite the decision or substitute the map's
   digest. Leave ticket-scoped reads and retained revisions alone.

Keep the earlier commit branch intact. `ticket_git.py` resolves repository
paths literally in the specified commit and ticket paths under exactly one
schema-valid metadata root with the stable ID in that tree. Test pre- and
post-move commits, missing objects, ambiguous historical IDs and an absent
commit path whose mapped working copy exists. All historical failures must
remain failures. Add filesystem and pin cases to `tests/test_files.py`,
`tests/test_ticket_validation.py` and the validation matrix, including a
valid literal with no map, wrong literal with correct target, broken links,
unreadable paths, unlisted pins and changed mapped bytes.

## Cutover and reversal

1. Immediately before moving, record the full source commit, all tracked
   ticket paths, modes and byte digests, issue bindings and frozen inputs.
   Review one destination per numbered root including the migration ticket
   if flat. Account separately for already grouped tickets. Stop on
   collisions, unexpected files or local edits at source or destination.
2. Land lookup and pin support in the change before exercising the move.
   Move each directory once with its internal layout intact. Compare the
   expanded map against both inventories in both directions. Require exact
   frozen bytes and modes, enumerate new files separately and review each
   intentional live edit. Never leave aliases or duplicate roots.
3. Audit links from both sides, resolving relative targets and anchors
   before and after. `git grep -l 'tickets/' -- ':!tickets'` identified
   AGENTS, README, design, workflow, roadmap, review skill, contract
   fixtures and workflow guides. Classify examples and quoted paths before
   editing. Also inspect outgoing links without a tickets prefix. For
   example, the approved `plan/research.md` links via
   `../../../docs/workflow.md`. Grouping adds a parent. Keep the pinned
   brief unchanged and supply a corrected link in a live companion plus
   a commit-pinned original view. Record such exceptions explicitly.
4. Preserve #17's directory and attempt maps and original tree link in
   `docs/workflow.md`. Apply those two rules first for older paths, then
   the new directory map for today's location. Add the actual pre-grouping
   tree permalink. For reviewed bytes always use the recorded commit and
   its path. Replay the #005 example and compare its blob before and after.
5. Check every number against its expected destination, validate #38 and
   the published migration ticket, and rerun the link and digest audits
   in a clean checkout with relevant history. Run all six locked checks
   in AGENTS order, building the wheel before pytest. Exercise the installed
   CLI outside the source tree with a repository fixture.
6. Rehearse reverting the move, map and live edits together before merge.
   Restore literal paths before retiring compatibility code. Repeat the
   inventory, link, lookup and #38 checks against the baseline. If later
   work depends on grouped paths, inventory those additions and pins before
   an inverse move. Preserve all decisions and later records.

The technical plan still needs to settle command spelling, root convention,
map serialization and individual domain assignments. Capture the final
inventory and permalink at cutover. Formal risk selection is a separate step.
