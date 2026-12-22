# Workflow state publication

Every orchestrated run requires the Linux writer to publish and verify
`<root>/<run_id>/state.json` alongside the private host work record.
The terminal viewer is optional. Follow the
[workflow coordination rules](workflow/delegation.md#live-reporting).

## Setup and use

Install uv and Python 3.14. Use the approved Workflow Kit checkout or verified
extracted archive outside the adopting project. Supply the absolute location
of its `docs/monitor.md` in every worker brief. From that checkout or archive,
start the writer.

```sh
uv python install 3.14 \
  && uv sync --locked \
  && export WORKFLOW_MONITOR_ROOT="$HOME/.local/state/workflow-monitor" \
  && uv run --locked workflow-monitor-report serve
```

Confirm `{"ready": true}` before dispatching or resuming work. Keep affected
dispatch and acceptance pending if the environment or writer is unavailable.
One writer can run per root. After reconciling pending requests and
coordinating submissions, stop it with Ctrl+C or SIGTERM to drain accepted
requests before releasing ownership.

The state root defaults to the path above. Both CLI tools accept
`--root /absolute/private/path` before subcommands and honor
`WORKFLOW_MONITOR_ROOT`. Use a private directory outside Git checkouts on local
storage, shared under the same Unix account. The store creates private
directories and files, rejects symlink paths and requires owner-only access
(normally 0700 and 0600). Same-account filesystem access is trusted. Route
read-only or restricted workers through the host proxy.

## Host dispatch and reporting

The host or its adapter owns publication and acceptance. Keep a durable
private work record with original handoffs, bindings, exact pending intent,
independent acceptance and human approval decisions. Serialize publication
and manifest changes per run, and acceptance with reassignment.

1. **Before dispatch.** Publish and verify the current ordered manifest,
   including the first planner and manual assignments. Start with known
   tasks and extend the manifest as work becomes known. On resumption,
   reconcile pending requests and confirm current saved state.
2. **Bind and observe.** Durably bind each current assignment to its trusted
   session before delivering the brief, and record its role and settings.
   Capture actual start, meaningful progress, block, resume, handoff and
   early-exit events. Silence alone establishes no lifecycle event.
   Workers may reply in prose or Markdown.
3. **Publish events.** Derive reports from the observed events and
   host-interpreted handoff facts. Persist exact intent before sending each
   request and verify its full confirmation against current saved state.
   Reconcile pending manifest and attempt requests before dispatch, further
   reporting or reassignment. Use the shared writer for all publication.
4. **Verify and accept.** Verify the current saved handoff and independently
   inspect the original reply, interpreted facts, current evidence, work
   revision, dependencies and criteria before acceptance or dependent work.
   Recheck identity and sequence after inspecting evidence. Keep acceptance
   and human approval separate from reported progress.

Use the [host API or CLI reporting procedure](monitor/reporting.md#host-dispatch-and-reporting)
and the [JSON contract](monitor/reporting.md#json-contract) for record shapes,
limits, lifecycle rules and exact confirmation checks. The Python host API
provides `publish_manifest()`, `report_event()`, `reconcile()` and
`verify_saved_handoff()`. A CLI-based host using
`workflow-monitor-report manifest FILE`, `publish FILE` and `verify` must
perform the equivalent durable intent and independent acceptance checks.
CLI verification alone checks identity, sequence and required evidence presence.

Keep affected work pending if current publication or independent verification
fails or is uncertain. Direct writes and a work record alone cannot satisfy
the publication gate.

## Recovery and rollback

- If publication fails, retain the exact pending request and recover the
  writer. Reconcile the same request and confirm durability before advancing.
  Do not increment the sequence or discard pending intent to bypass uncertainty.
  See [definitive rejection handling](monitor/reporting.md#correct-a-definitively-rejected-request)
  for when an intent can be corrected.
- If a run image is missing, malformed, unsafe or incompatible, withhold
  dispatch and acceptance. Preserve the affected root and recover from
  independently established host history. Use a fresh root and fresh UUIDs
  if complete current history cannot be verified. Never edit saved images
  to force acceptance.
- When adopting publication for existing work, reconcile the prior record,
  trusted bindings, revisions, evidence and approvals. Preserve original
  history and use a fresh private root and fresh identities when complete
  reporting history cannot be verified. Apply the
  [evidence renewal rules](workflow/verification.md#renew-evidence).
  Publish the new manifest before dispatching required work or rechecks.
  Keep affected acceptance and dependent work pending until current saved
  handoffs and evidence are verified. Capture real events as they occur.
  Never invent historical events to populate state.
- On rollback, coordinate submissions and reconcile pending work before
  stopping the writer. Preserve the reporting root and host record.
  Restore prior guidance and matching tools together, using a fresh root
  for incompatible contracts and fresh identities for redispatched work.
  Apply the restored publication contract and established approval gates.

## Further reading

- [Reporting pilot](../examples/monitor/monitor-pilot.md) for a disposable
  end-to-end exchange including the headless path and failure recovery.
- [Optional viewer and headless readers](monitor/viewer.md) for controls and
  read-only snapshots.
- [Contributor reference](monitor/development.md) for architecture, checks
  and benchmarks.
