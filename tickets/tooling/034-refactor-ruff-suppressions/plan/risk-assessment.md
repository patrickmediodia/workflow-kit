## Risk and approval gates

Use **Standard** for this bounded, reversible code and test refactor at
13d4374. A behaviour-preserving cleanup alone could qualify for Lightweight.
The agreed research direction requires independent review. Twenty sites in
attempts.py alone affect checks that can accept invalid evidence or reject
valid tickets if extraction changes early returns, ordering or coverage.
Approval replay and revision selection can alter which records count. JSON
and workflow parsing can change the first error seen by CLI users and Python
callers. The intended change preserves those decisions, offline validation,
readiness, schema formats, operations and human authority.

Preserve supported call forms. Treat the packaged, non-private
TicketContext.check_pins as callable with revision omitted, supplied by
keyword or supplied fourth positionally. The package initializer and docs
give no guarantee that outside callers are absent. The list and mapping
recursions and ticket_approvals._replay use the fourth position today.
Making revision keyword-only alone would break those calls. If needed,
use a narrow, explicitly tested compatibility adapter with a direct
keyword-only implementation. Verify equivalent call results, retained pins,
nested binding precedence, explicit None and invalid duplicate or extra
arguments against the baseline. Keep strict typing and the existing lint
limits. Reject a catch-all that merely hides excess parameters.

Require implementer self-review, AC1–AC3 evidence for all 41 sites and 51
findings, targeted baseline comparisons and all four CI checks including
both lint passes and wheel priming. One fresh independent reviewer checks
every criterion, especially simultaneous errors, approval chronology,
classifier independence and merge evidence. After fixes, a separate fresh
classifier checks the complete final diff against trusted base policy and
the approved plan. Follow AGENTS.md for verified assignments and retries.

Research approval covers direction only. Obtain product owner plan approval
and publish the approved scope on #34 before implementation. Failed checks,
stale evidence or unresolved findings block progress. Stop and seek a revised
approved plan if compatibility cannot be preserved within policy, the scope
changes materially or new authority is needed. Breaking, operational or
authority changes require at least Elevated review with full checks, three
reviewers, applicable specialists, synthesis and migration and rollback
assessment. Require a separate human merge decision on current evidence.

No migration is planned. Revert the refactor and associated tests together
through a reviewed change, rerun required checks and compare affected
validation results with the baseline. Recheck any evidence affected by
a regression before relying on it.
