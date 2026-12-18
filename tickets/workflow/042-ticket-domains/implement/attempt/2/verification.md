# Implementation recheck · Revision 2, attempt 2

The source under review is
`69767ad95f36c24740af91a4d970a02946018604` against
`2558e06b2d4a8d0e3fa50e85afd547a025c3cfd9`. Review attempt 1 requested
three fixes. Its [synthesis](../../../review/attempt/1/synthesis.json) and
[frozen implementation checks](../1/checks.json) remain in the ticket.

## V-002–V-005 · Lookup, metadata and evidence reads

The legacy lookup validates the URL authority and explicit port, and
rejects raw controls and whitespace before Python parses the value.
Matching DNS and IPv6 URLs with valid ports still resolve. Regression
cases verify an empty stdout and an `issueUrl` diagnostic for malformed
authority, port and raw control input.

On Windows the repository root is opened without following a final
reparse point. Each literal component then opens relative to its parent
handle with `FILE_OPEN_REPARSE_POINT`. The implementation checks
the returned handle's kind and reparse attributes. A directory handle
supplies its own enumeration and the regular file handle supplies the
bytes. A link, object of the wrong kind or access failure prevents
relocation. Only absence statuses can reach the existing exact
path-and-digest authorization. POSIX lookup and reads still use
no-follow directory descriptors. [Relative Windows file handles](https://learn.microsoft.com/windows/win32/api/winternl/nf-winternl-ntcreatefile)
· [Directory and attribute information by handle](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-getfileinformationbyhandleex)

The full Linux pytest suite covered the original lookup, validation and
pin cases, and the new legacy URL cases. Separately, the Linux strict
mypy check with `--platform win32` resolved all 37 typed sources against
Windows declarations. Ran the prior trusted-base wheel and the new wheel with identical
explicit inputs. The `next`, `status` and `graph` outputs matched byte for byte.

## V-007–V-009 · Refreshed inventory, frozen links and real tickets

Canonical main added ticket #40 and its review overview skill after
review began. The refreshed flat source
`61492ab2bcab0ad97cc03bdd08d493adbf69123b` retains the earlier pre-move
source and the new base as parents. An independent migration specialist
verified the revised map and [ledger](migration-ledger.json) before the
move. The move map SHA-256 is
`7494fa58bbe97f8845dabb987af11809e8f03855ef9967e47812874c5be81de9`.
It has 20 roots and 404 pre-move files. The new ticket moved to
`tickets/workflow/040-review-overview-skill` because its outcome is part of
the review workflow. The two authorized working-tree SHA-256 pins are the
existing #38 overview and the #40 merge approval overview. All 41 #40
files retained their bytes and modes.

Ran all 20 issue lookups before and after grouping in full disposable
clones using the isolated installed wheel. Compared every ledger row in
both directions by Git blob and mode, then checked disk SHA-256. All
original files matched except the migration ticket's own state record,
which advanced as implementation and review proceeded. Only #42 gained
post-cutover implementation and review records. Validated #38, #40 and
#42 on both layouts. The unchanged original flat approval references
for #38 and #40 resolved against their authorized digests. Trial edits to
each grouped overview failed at the respective original citation and
decision input pointer. Both trial files were restored.

[The replacement companion](migration-links.md) preserves the exact
frozen review bytes. For all 14 numbered #005 test citations, confirmed
the current and reviewed line numbers name the same test function. The
three shifted functions are `test_next` (146/141), `test_status` (186/181),
and `test_legacy_ticket` (227/222), listed as current/reviewed. Verified
all companion file targets and local Markdown or named HTML anchors.
Replayed the three historical maps for #005 and confirmed blob
`20c299483c61c060d1e8e5f8c0e2c5ece011e2ed` both at the original
`18b357bfaae07b7376e1d00ce89dcf6214721e91` path and the current path.
The #40 companion records one outbound link affected by the move and
four missing destinations that predate the move. The #31 archive remains
an advisory as recorded in attempt 1.

## V-010 · Locked checks and installed wheel

Ran all six locked checks on the refreshed consolidated candidate
`0a57f232e8c9aedca951acb90765ccd23baf1967`. Ruff verified formatting for 176 files,
both lint passes succeeded, strict mypy checked 37 sources, and the
wheel built with Python 3.14.10. Pytest passed 620 tests and skipped the
native Windows junction test on Linux. The only change in the successor
source is the correction to the Windows checkout action SHA. Local
verification confirmed both action SHAs exactly match the existing Linux
pins and both use 40 lowercase hexadecimal characters.
The isolated wheel was installed directly from the build with locked
runtime dependencies and executed outside the source tree. All five
[hosted jobs](hosted-ci.md) passed on the successor source, including
the installed-wheel NTFS checks on Windows Server 2025.

## V-011–V-012 · Inverse migration and exact-source retention

Replayed the inverse migration in a disposable clone. Moved all 20 roots
back to their flat paths and removed the map in that clone. All 20 finds
returned flat paths. #38, #40 and #42 validated. Both approval pins still
matched their original literal bytes and SHA-256 values.

Verified the refreshed source is an ancestor of the candidate. The
approved retention strategy remains a GitHub merge commit. In ordinary
full clones of simulated results, merge
`d7120e7516ccbe7b2ab4e3ea454c254b2c95bbeb` retained the exact refreshed
source on the default branch and both original pin digests. Squash
`5ac2adf63dbac7660574bc8b1508f03545878537` lost the exact source.
A temporary branch retained the object without default-branch ancestry.
Deleting that temporary branch removed the object from a new full clone.

**AC-016 remains pending.** After the real merge, the publication worker
must repeat the [approved fresh-clone procedure](../../../plan.md#verify-the-published-history-after-merge)
against the canonical remote.
