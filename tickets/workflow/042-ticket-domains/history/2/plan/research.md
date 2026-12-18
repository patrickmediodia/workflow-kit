# M3-2.75 · Finding tickets by issue number

Revision 1 · Research for product owner decision

## What would break in a move?

The [merged tree](https://github.com/patrickmediodia/workflow-kit/tree/bb7ad32d85fed47e1cd0e2484b5d83875c826ecd/tickets)
has 18 numbered directories. Nine lack ticket.json, eight have pre-v1
metadata and only #38 opts into v1. An index built from v1 metadata would
miss 17 tickets. The seven local, untracked drafts have no issue numbers.
They are outside this inventory. Recount at cutover, including the migration
ticket itself once published.

**#38 is the important exception to a simple rename.** Its current validation
passes. Its merge approval pins the flat repository path to
`review/attempt/1/human-overview.md` by SHA-256. The validator reads the
working tree for that reference even though the decision names a source
commit. Moving the file would strand the pin. Rewriting the decision would
alter the record of approval. See [sources and code](research.json).

## Recommended direction

- **Choose a home once.** Document a small project vocabulary, for example
  `workflow`, `engine` and `tooling`. Use the area primarily responsible
  for the outcome when work spans several. Keep the directory
  `tickets/<primary-domain>/<padded-number>-<stable-slug>/` fixed across
  title and label edits. Keep type and secondary domains in labels.
  A second domain field would require changing the closed v1 contract and
  reconciling conflicting values. The parent already works for legacy files.
- **Look up the number offline.** A dedicated CLI lookup can return a
  repository-relative directory while existing path-based commands keep
  working. Compare the whole padded number at the flat and grouped levels.
  Skip drafts, nested attempts and symlinks. Report no match or list all
  ambiguous paths in stable order, including collisions across layouts.
  Surface unreadable locations and contradictory issue bindings separately.
  A maintained index adds drift risk at this scale. Keep these conventions
  in workflow policy and reuse confined file reads. Historical Git lookup
  serves a different purpose and already resolves by stable ID at the commit.
- **Extend the maps from #17.** Publish a reviewed flat-to-grouped directory
  map and a link to the pre-move tree. Readers can chain it after the
  [earlier maps](../../../docs/workflow.md#find-files-from-before-the-directory-move).
  For old repository digest pins only, consider an explicit mapping of the
  missing original path to the moved file, confined to the repository with
  the same digest required. Reject conflicting destinations or changed
  bytes. Never remap commit references. This adds a compatibility rule but
  avoids duplicate ticket roots and edits to frozen decisions.

Treat this as an elevated migration risk pending formal assessment. Compare
the before and after inventories one file at a time, separating deliberate
live edits from byte-preserved evidence. Audit links from both sides of the
move, including relative links that gain a parent level. Preserve historical
commands and quoted paths. Compare digests and revalidate #38 plus old Git
references. Keep the move and live link fixes reversible together.

## Questions for the product owner

1. Do workflow, engine and tooling fit this project, with labels for type
   and secondary domains? Should unnumbered drafts stay flat until publication?
2. Is a standalone lookup that prints a path sufficient, or should existing
   commands also take issue numbers?
3. Is a documented map plus restricted digest-pin relocation acceptable for
   #38, or should the original evidence path remain readable directly?

## Inspection limits and handoff

The checkout at 6a1906d and merged main at bb7ad32 share Git tree b254b73.
The inventory used tracked paths. This was a source inspection and baseline
validation, without a trial migration, full link audit or historical replay.
The host verified OpenAI gpt-6.3-astra at medium effort for research.
Research approval is pending. No requirements or owner decisions are recorded.
