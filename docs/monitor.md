# Workflow state publication

Every run that dispatches a worker requires verified publication to
`<root>/<run_id>/state.json`. The viewer is optional. Follow the
[workflow coordination rules](../workflow/delegation.md#live-reporting).

## Setup and use

On Linux, install uv and use the approved Workflow Kit checkout or verified
archive outside the adopting project. Start the writer from there.

```sh
uv python install 3.14 \
  && uv sync --locked \
  && export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor" \
  && uv run --locked workflow-monitor-report serve
```

Confirm `{"ready": true}` before dispatch or resumption. Run one writer per
root. Reconcile pending requests and coordinate submissions before stopping
with Ctrl+C or SIGTERM, which drains accepted requests.

The default root is shown above. These rules apply to any root:

- Both CLIs honor `WORKFLOW_MONITOR_ROOT` and take
  `--root /absolute/private/path` before subcommands.
- Use private local storage outside Git checkouts, shared under one Unix
  account. Same-account access is trusted.
- The store requires owner-only access (0700 directories, 0600 files) and
  rejects symlinks.
- Route restricted workers through the host proxy.

## Host dispatch and reporting

The host owns reporting and acceptance. Retain original handoffs, bindings,
exact pending intent, acceptance and human decisions in a durable private work
record. Serialize publication and manifest changes per run, and acceptance
with reassignment.

1. **Before dispatch.** Reconcile pending requests. Verify writer readiness
   and publish and verify the current ordered manifest, including initial
   planning and manual assignments. Extend it as work becomes known.
2. **Bind and observe.** Record the trusted session, role and settings before
   delivering the brief. Capture actual lifecycle events. Silence establishes
   no event.
3. **Publish.** Derive reports from observations and interpreted handoff facts.
   Persist exact intent, submit through the writer and verify the full
   confirmation against saved state. Reconcile pending manifest and attempt
   requests before further reporting or reassignment.
4. **Accept.** Check the current saved handoff and independently inspect the
   original reply, interpreted facts, evidence, revision, dependencies and
   criteria. Recheck identity and sequence after inspection. Progress grants
   neither acceptance nor approval.

For API methods, CLI equivalents, reconciliation and record formats, use the
[reporting reference](monitor/reporting.md#host-dispatch-and-reporting)
and [JSON contract](monitor/reporting.md#json-contract). Keep affected work
pending on unavailable tools, failed or uncertain saves or failed verification.
Direct writes and a work record alone cannot satisfy the publication gate.

## Recovery and rollback

- On failure, recover the writer and reconcile the exact pending request
  before advancing. Do not discard intent or increment sequence to bypass
  uncertainty. See [definitive rejection handling](monitor/reporting.md#correct-a-definitively-rejected-request).
- For missing, malformed, unsafe or incompatible saved state, withhold
  dispatch and acceptance. Preserve the root and recover from independently
  established history. Use a fresh root and UUIDs when complete history
  cannot be verified. Never edit saved images to force acceptance.
- When adopting publication for existing work, reconcile prior records,
  bindings, revisions, evidence and approvals. Preserve original history,
  use fresh roots and identities for unverifiable history and apply
  [evidence renewal](../workflow/verification.md#renew-evidence).
  Publish the manifest before dispatch or recheck. Withhold acceptance and
  dependent work until saved handoffs and evidence are verified. Capture
  actual events as they occur. Never invent historical events.
- On rollback, coordinate submissions, reconcile pending work and stop the
  writer. Preserve root and work record. Restore matching prior guidance
  and tools together, using a fresh root for incompatible contracts and
  fresh identities for redispatched work. Apply restored publication and
  approval gates.

## Further reading

- [Reporting pilot](../scripts/monitor/pilot/README.md)
- [Optional viewer and headless readers](monitor/viewer.md)
- [Contributor reference](monitor/development.md)
