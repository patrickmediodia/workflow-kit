# TASK-001 · Publication transition and baseline

This is the opening handoff for implementation attempt 1 of
[approved revision 2](../../../plan-approval.md). The host verified OpenAI
`gpt-6.2-sol` at medium reasoning effort for the implementation worker,
session `01a284c1-1608-73f1-9210-73d80b891fc5`.

## Baseline before implementation edits

Source `3f81bffa47f708f55bfab17f817f747fddebd8fe` is the issue-binding
commit on `codex/42-m3-2-75-ticket-domains` and descends from the verified
`origin/main` at `bb7ad32d85fed47e1cd0e2484b5d83875c826ecd`. The
[issue binding](../../../plan/issue-binding.md) records GitHub publication.

Ran these commands from the repository root using the checked-out CLI
entry point with Python 3.14.10 and existing local dependencies. Each
exited 0 with empty stderr.

| Command | Stdout bytes | Stdout SHA-256 |
| --- | ---: | --- |
| `workflow next examples/ticket.json --workflow examples/workflow.yaml --json` | 203 | `78bfd5a6ed6b4e995c969d0ccc47813112d1484fc311cd215fe7f4bce1048a62` |
| `workflow status examples/ticket.json --workflow examples/workflow.yaml` | 981 | `081906e25ee296ef34ad0063b613be001e9be0aafade779d63650c8e8d624455` |
| `workflow graph examples/workflow.yaml` | 3664 | `f0fd2000a627d480ddaf36f35b8570b678c9a8da2ff95c28c83bc28c6cba25c3` |
| `workflow validate tickets/038-m3-2-5b-ticket-validation` | 0 | empty |
| `workflow validate tickets/042-m3-2-75-ticket-domains` | 0 | empty |

- The #38 merge decision's literal repository pin for
  `tickets/038-m3-2-5b-ticket-validation/review/attempt/1/human-overview.md`
  matched SHA-256
  `14dfe206c876f6c6cca2e8833793a161282bcb33eb1d6cb3d6dc058852f750eb`.
  The reference supplies no commit. Its enclosing decision supplies
  `2ad1bc0394ac5f1ecace46086ee7f0a40e0a6c65` as `sourceCommit`.
- The #42 binding and plan approval matched the exact `plan.md` SHA-256
  `7570297d605e8a9d87c2f3624095e2b3a9a87017ed0b25310e515ac9a71b374b`.
- `git show 18b357bfaae07b7376e1d00ce89dcf6214721e91:tickets/005/implement/attempt-2.json`
  returned Git blob `20c299483c61c060d1e8e5f8c0e2c5ece011e2ed` with SHA-256
  `9633c962ec4215adb428181c16b42ca4b68bcdeaa1220012a738339975d7766e`.

## V-001 · Publication and inventory

Used a disposable directory with the contract's `draft` and `published`
test fixtures. Validated `tickets/draft-structured-handoff/` before it
had an issue number. Simulated GitHub assigning #42, chose `workflow`
as primary, modeled `engine` and `documentation` as issue labels and
published at `tickets/workflow/042-structured-handoff/`. Validated the
grouped ticket, edited its title, replaced the simulated labels with
`tooling` and `maintenance`, and validated it again. All three CLI calls
exited 0. The assertions confirmed a single publication path, the original
draft ID and slug, the stable numbered basename, and identical approval
references and digests before and after the transition.

Compared Git's numbered roots and tracked file paths against disk before
the edits. `git status --short --ignored -- tickets` was empty. All 19
numbered roots were flat, with 360 tracked files in total. No already
grouped roots, drafts, duplicate numbers or extra files were present.
The approved inventory accounts for every root, including the 25 files
added by binding #42 after the plan exploration.

| Current basename under `tickets/` | Cutover destination | Tracked files | Metadata |
| --- | --- | ---: | --- |
| `001-document-workflow` | `tickets/workflow/001-document-workflow/` | 10 | legacy |
| `003-cli-foundation` | `tickets/engine/003-cli-foundation/` | 10 | legacy |
| `005-workflow-readiness` | `tickets/engine/005-workflow-readiness/` | 27 | legacy |
| `007-approver-attention` | `tickets/engine/007-approver-attention/` | 14 | legacy |
| `009-worker-role-assignments` | `tickets/workflow/009-worker-role-assignments/` | 19 | legacy |
| `010-roadmap` | `tickets/workflow/010-roadmap/` | 19 | legacy |
| `013-ci-checks` | `tickets/tooling/013-ci-checks/` | 29 | legacy |
| `017-descriptive-ticket-directories` | `tickets/workflow/017-descriptive-ticket-directories/` | 12 | legacy |
| `019-roadmap-priorities` | `tickets/workflow/019-roadmap-priorities/` | 1 | absent |
| `021-proportional-review` | `tickets/workflow/021-proportional-review/` | 9 | absent |
| `023-post-review-classification` | `tickets/workflow/023-post-review-classification/` | 9 | absent |
| `025-version-contracts` | `tickets/workflow/025-version-contracts/` | 12 | absent |
| `027-validate-tickets` | `tickets/engine/027-validate-tickets/` | 20 | absent |
| `029-m325-research` | `tickets/workflow/029-m325-research/` | 4 | absent |
| `031-schema-installation` | `tickets/engine/031-schema-installation/` | 70 | absent |
| `034-refactor-ruff-suppressions` | `tickets/tooling/034-refactor-ruff-suppressions/` | 30 | absent |
| `035-enforce-python-lint` | `tickets/tooling/035-enforce-python-lint/` | 19 | absent |
| `038-m3-2-5b-ticket-validation` | `tickets/engine/038-m3-2-5b-ticket-validation/` | 21 | 1 |
| `042-m3-2-75-ticket-domains` | `tickets/workflow/042-m3-2-75-ticket-domains/` | 25 | 1 |

V-001 passed for the publication walkthrough and initial inventory. The
cutover inventory and file ledger still need a fresh scan at the clean
pre-move source in TASK-004. The remaining implementation tasks, stage
summary, structured checks and self-review are pending.
