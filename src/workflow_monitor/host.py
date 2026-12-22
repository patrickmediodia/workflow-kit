"""Compatibility imports for the original host module."""

from workflow_kit.reporting import host

Binding = host.Binding
Observation = host.Observation
Verdict = host.Verdict
CriterionResult = host.CriterionResult
CriterionEvidence = host.CriterionEvidence
HandoffFacts = host.HandoffFacts
HandoffObservation = host.HandoffObservation
Prepared = host.Prepared
AttemptRecord = host.AttemptRecord
ManifestRecord = host.ManifestRecord
manifest_record_data = host.manifest_record_data
parse_manifest_record = host.parse_manifest_record
record_data = host.record_data
parse_record = host.parse_record
reconcile = host.reconcile
publish_manifest = host.publish_manifest
report_event = host.report_event
verify_saved_handoff = host.verify_saved_handoff
