"""Compatibility imports for the original monitor module."""

from workflow_kit.monitoring import backend

RECONCILE_SECONDS = backend.RECONCILE_SECONDS
WATCH_TIMEOUT_MS = backend.WATCH_TIMEOUT_MS
WATCH_DEBOUNCE_MS = backend.WATCH_DEBOUNCE_MS
WATCH_STEP_MS = backend.WATCH_STEP_MS
Counts = backend.Counts
TaskSnapshot = backend.TaskSnapshot
ParentSnapshot = backend.ParentSnapshot
RunSnapshot = backend.RunSnapshot
Snapshot = backend.Snapshot
Delta = backend.Delta
Monitor = backend.Monitor
