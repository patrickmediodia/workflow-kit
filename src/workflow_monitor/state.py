"""Compatibility imports for the original state module."""

from workflow_kit.state import models
from workflow_kit.state import records
from workflow_kit.state import transitions

STATE_NAME = models.STATE_NAME
MAX_MANIFEST_BYTES = models.MAX_MANIFEST_BYTES
MAX_REPORT_BYTES = models.MAX_REPORT_BYTES
MAX_ID_LENGTH = models.MAX_ID_LENGTH
MAX_NUMBER = models.MAX_NUMBER
InvalidRecordError = models.InvalidRecordError
Progress = models.Progress
Event = models.Event
Handoff = models.Handoff
Assignment = models.Assignment
Parent = models.Parent
Manifest = models.Manifest
Report = models.Report
valid_id = records.valid_id
valid_assignment_id = records.valid_assignment_id
safe_text = records.safe_text
parse_manifest = records.parse_manifest
parse_report = records.parse_report
manifest_data = records.manifest_data
report_data = records.report_data
report_digest = records.report_digest
match_report = transitions.match_report
check_manifest_update = transitions.check_manifest_update
check_report_progress = transitions.check_report_progress
