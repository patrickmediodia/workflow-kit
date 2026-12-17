# Check the final change against its required review before merge

[Issue #23](https://github.com/patrickmediodia/workflow-kit/issues/23)

The product owner approved the researched direction and plan revision 1 before
issue publication. The plan uses the proportional routes merged in
[PR #22](https://github.com/patrickmediodia/workflow-kit/pull/22). Separate
human merge approval is required.

## User stories

- **US-01** As a maintainer, I want to know which checks and reviews to arrange before implementation so that work starts with the right safeguards.
- **US-02** As a merge approver, I want independent confirmation that the final changes received all required scrutiny so that I can decide with current evidence.

## Acceptance criteria

- [ ] **AC-01 · US-01** Planning records impact, compatibility, consumers, reversibility, rationale, the highest matching profile and required work before owner approval. A typo starts Lightweight and a compatible optional field starts Standard. Investigate unknown compatibility before routing. Ordinary implementation triggers no classifier. Stop immediately for reassessment and any required decision when scope changes materially or work requires new authority.
- [ ] **AC-02 · US-02** After routed review, including self-review alone for Lightweight, and any fixes, a fresh independent worker examines the final base-to-head diff, approved risk assessment, acceptance criteria, findings, remediation evidence and applicable policy. Verify OpenAI `gpt-6.2-sol` at low effort by default. For explicit Claude selection, verify `claude-sonnet-5-5` at low effort. Record uncertainty and repeat at medium if needed. Missing inputs, unavailable required settings and unresolved uncertainty leave the step pending under the handoff and escalation rules.
- [ ] **AC-03 · US-02** Record the reviewed revision and inputs, approved and assessed profiles, reasons, required work, current evidence and gaps in the ticket handoff. An unchanged typo needs no extra reviewer. A lower assessment preserves the approved requirements and any stronger policy, including a mandated council. The classifier grants no approval.
- [ ] **AC-04 · US-01, US-02** If the final diff reveals a breaking removal missed by Standard review, dispatch the missing Elevated checks and reviews, including applicable specialists and synthesis, then reassess. Reuse current evidence where the route permits. A later fix invalidates affected results. Reuse the decision for unchanged inputs. Appending generated reports alone preserves the source under review and approvals tied to unchanged inputs. New substantive findings trigger reassessment. Preserve attempts and rerun reasons. At the retry limit, escalate to the designated human with gaps open.
- [ ] **AC-05 · US-02** An irreversible change requires Critical safeguards, including explicit human approval before action. Escalate a missed prior gate. Failed checks, open blocking findings, stale results and missing required approvals prevent merge. Present the decision and current evidence for separate human merge approval once coverage is complete.

## Tasks and verification

1. **TASK-01 · AC-02** Update the worker assignments in `AGENTS.md`. Verify low and medium dispatch for both providers, the independence requirement and the pending path for missing inputs or settings and unresolved uncertainty.
2. **TASK-02 · AC-01–05** Update planning, implementation, review and evidence guidance in `docs/workflow.md`. Walk through each criterion and record the expected dispatch, evidence and stopping point. Include a changed revision after review and a lower assessment with a mandatory council.
3. **TASK-03 · AC-01–05** Record verification in the implementation handoff. Check links, anchors and diff scope. Run `git diff --check`, locked Ruff format and lint, strict mypy and pytest. Require GitHub CI.

## Risk and required review

**Elevated.** This host guidance changes when contributors and hosts must
stop, dispatch review work and present coverage to merge approvers. The
existing ticket formats remain compatible. Check active tickets for newly
required coverage before merge. Reverting the guidance restores the previous
process. Preserve existing decisions and evidence.

Scope covers Workflow Kit host instructions and this ticket's handoff and
review evidence. The [roadmap](../../docs/roadmap.md) reserves engine
enforcement for M6.

For this ticket, follow the policy in force on merged main and exercise the
proposed classifier in walkthroughs. Require self-review and all TASK-03
checks. Freeze inputs for three fresh independent council reviewers, a
separate governance specialist and independent synthesis. Prepare the human
review brief and obtain separate human merge approval.
