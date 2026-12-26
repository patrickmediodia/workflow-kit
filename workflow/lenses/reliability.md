# Reliability and resilience

Does state stay consistent and recoverable after interruption, partial failure,
repetition and concurrency?

- Trace side effects across persistence and dependency boundaries, including a
  timeout with an unknown outcome and partial writes.
- Check retries, duplicates, ordering, stale state and lost work.
- Check cleanup, error propagation, rollback, and whether an operator can tell
  the current state and resume safely.

For each finding, give the starting state, the sequence of events, the failure
and the recovery or control needed.
