# Security and authority

Does the change keep permissions, trust boundaries, approval requirements and
confidentiality?

- Trace where authority is granted and checked, that it is scoped to the
  intended actor, resource and operation, and that failure keeps restrictions.
- Check that untrusted input is validated and unauthorized requests are
  rejected, in an approved test environment.
- Check how credentials and sensitive data are stored and handled, and that
  logs, responses and records do not expose them.
- Confirm that approvals cover the action and current revision.

For each finding, give the boundary, the intended restriction, the observed
behavior, the impact and the control needed. Keep sensitive values out.
