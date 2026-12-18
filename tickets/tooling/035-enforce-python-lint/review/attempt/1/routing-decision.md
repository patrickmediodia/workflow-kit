# Review routing for attempt 1

**Product-owner decision pending.** The approved Standard plan covered the
named lint additions. The fresh final classification assessed the frozen
implementation at `6162388823a7cdd40e0f0e890031c05f79f7dc1e` as Elevated
because it changes the contribution CI gate beyond those additions. There
is no approval for Elevated scope or merge in this record.
[Approved plan](../../../plan.md) · [Final classification](final-classification.json)

The locked Ruff release enables 45 additional stable defaults when the
required lint preview is on, alongside the explicitly requested preview
rule `PLR1702`. The reviewer reproduced additional `B024` and `UP042`
failures and a change in the existing `F401` rule. An isolated allowlist
experiment removed the 45 additional defaults while the `F401` result
persisted. The wider contributor-facing enforcement explains the profile
change. [Independent review, OBS1](independent.json)

The independent reviewer used a fresh session and a detached checkout at
the frozen revision. The reviewer reproduced the four locked checks,
including 370 passing tests, and the disposable lint and JSON precision
probes. All five published criteria passed locally. A separate synthesis
worker verified the review binding and reproduced the effective rule counts
and representative preview behavior. A fresh final classifier assessed
the frozen change against the trusted workflow independently of planning,
implementation, review, and synthesis. The evidence files preserve the
original reports, with the independent report archived at the ticket-relative
path used by synthesis. Hosted CI remains pending.
[Review brief](brief.json) · [Independent review](independent.json) ·
[Synthesis](synthesis.json) · [Final classification](final-classification.json)

The owner can retain the exact configuration and approve an updated plan
under the Elevated route, with a fresh three-person council, any specialists
required by the plan, and separate synthesis. If the owner prefers to
narrow the lint behavior, that requires a small revised plan and fresh
verification, review and classification of the resulting revision.
Publication will use a draft PR to expose the patch and run hosted CI.
Separate human merge approval remains pending.
