#!/usr/bin/env bash
# Exercise the manual-envelope contract with two scripted example workers.
# Validate every handoff with the same standalone helper used by the host.
set -euo pipefail
umask 077
kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export PYTHONPATH="$kit/src"
demo=$(mktemp -d)
cd "$demo"

write_id=$(python3 -c 'import uuid; print(uuid.uuid4())')
review_id=$(python3 -c 'import uuid; print(uuid.uuid4())')
retry_id=$(python3 -c 'import uuid; print(uuid.uuid4())')
cat > work-record.json <<JSON
{
  "run": "offline-demo",
  "parent": {
    "id": "example",
    "title": "Working greeting",
    "outcome": "Readers can reproduce a greeting",
    "criteria": ["AC-1: example prints hello"]
  },
  "children": [
    {
      "id": "write",
      "title": "Write example",
      "objective": "Create a command printing hello",
      "role": "implementer",
      "criteria": [],
      "inputs": ["AC-1"],
      "dependencies": [],
      "constraints": ["Edit greeting.sh only"],
      "expected_evidence": ["greeting.sh and command output"],
      "attempt": {"id": "$write_id", "revision": 1, "owner": "writer",
                  "channel": "writer-envelope", "settings": "Unverified"},
      "accepted": false
    },
    {
      "id": "check",
      "title": "Verify example",
      "objective": "Independently check AC-1",
      "role": "reviewer",
      "criteria": ["AC-1"],
      "inputs": ["AC-1", "greeting.sh"],
      "dependencies": ["write"],
      "constraints": ["Read-only independent assessment"],
      "expected_evidence": ["Observed output and verdict on AC-1"],
      "attempt": {"id": "$review_id", "revision": 1, "owner": "reviewer",
                  "channel": "reviewer-envelope", "settings": "Unverified"},
      "accepted": false
    }
  ],
  "retired": [],
  "human_approval": "pending"
}
JSON

# A direct dispatch and manual correlation envelope.
cat > direct-dispatch.md <<'MD'
Create greeting.sh so that bash greeting.sh prints hello. Edit only that file.
Return one JSON object with status, summary and evidence of the command output.
MD
printf '%s\n' "$write_id" > direct-dispatch.envelope
# The illustrative writer executes its assignment.
(
    printf '%s\n' 'printf "hello\\n"' > greeting.sh
    bash greeting.sh > writer-output.txt
    cat > direct-reply.json <<'JSON'
{"status":"Completed","summary":"Created greeting.sh to print hello.",
 "evidence":["greeting.sh","writer-output.txt"]}
JSON
    printf '%s\n' "$write_id" > direct-reply.envelope
)

# Each invocation reloads the association from disk, as on host restart.
# The host checks correlation and invokes the shared JSON parser and renderer
# with trusted context loaded from the durable work record.
check_reply() {
    python3 - "$@" <<'PY'
import json
import pathlib
import subprocess
import sys
from workflow_monitor import handoff

task, sender, envelope, message, *options = sys.argv[1:]
path = pathlib.Path("work-record.json")
record = json.loads(path.read_text())
child = next(item for item in record["children"] if item["id"] == task)
attempt = child["attempt"]
identity = pathlib.Path(envelope).read_text().strip()
if (identity != attempt["id"] or identity in record["retired"]
        or sender != attempt["channel"]):
    sys.exit("Rejected: missing, unknown, misbound or superseded attempt")
try:
    result = handoff.parse_result(
        pathlib.Path(message).read_text(),
        review=child["role"] == "reviewer",
        expected_criteria=tuple(child["criteria"]),
    )
except handoff.InvalidResultError as error:
    sys.exit(f"Rejected worker result: {error}")
summary = handoff.render_summary(
    result,
    context=handoff.HandoffContext(
        assignment_id=attempt["id"], task_id=task, role=child["role"],
        revision=str(attempt["revision"]), settings=attempt["settings"],
        parent_id=record["parent"]["id"], run_id=record["run"],
        owner=attempt["owner"],
    ),
)
pathlib.Path(message).with_suffix(".summary.md").write_text(summary)
print(summary, end="")
if options == ["--accept"]:
    if result.status is not handoff.Status.COMPLETED:
        sys.exit("Acceptance pending: work is incomplete")
    # Inspect this example's required evidence independently. The work
    # record is owned by a single serial host; this invocation reloads the
    # binding before assessment and acceptance.
    if task == "write":
        if set(result.evidence) != {"greeting.sh", "writer-output.txt"}:
            sys.exit("Acceptance pending: mismatched evidence")
        artifact = pathlib.Path("writer-output.txt")
    else:
        if (result.verdict is not handoff.Verdict.APPROVED
                or result.criterion_evidence[0].evidence != "reviewer-output.txt"):
            sys.exit("Acceptance pending: mismatched review evidence")
        artifact = pathlib.Path("reviewer-output.txt")
    observed = subprocess.run(["bash", "greeting.sh"], capture_output=True,
                              check=True).stdout
    pathlib.Path("host-output.txt").write_bytes(observed)
    if observed != b"hello\n" or artifact.read_bytes() != observed:
        sys.exit("Acceptance pending: evidence differs from current output")
    child["accepted"] = True
    path.write_text(json.dumps(record, indent=2) + "\n")
PY
}

reject() {
    if "$@"; then
        echo "Unexpected acceptance" >&2
        exit 1
    fi
}

check_reply write writer-envelope direct-reply.envelope direct-reply.json
# Independent evidence inspection by the host, prior to accepting the writer.
printf 'hello\n' > expected.txt
sed 's/writer-output.txt/wrong.txt/' direct-reply.json > wrong-evidence.json
reject check_reply write writer-envelope direct-reply.envelope wrong-evidence.json --accept
check_reply write writer-envelope direct-reply.envelope direct-reply.json --accept

# Fill the dispatch template after verifying its dependency is accepted.
python3 - <<'PYTHON'
import json
import pathlib

record = json.loads(pathlib.Path("work-record.json").read_text())
accepted = {item["id"] for item in record["children"] if item["accepted"]}
assert set(record["children"][1]["dependencies"]) <= accepted
PYTHON
cat > template-dispatch.md <<'MD'
# Dispatch

## Objective

Independently verify the greeting example.

## Inputs

greeting.sh, AC-1 (example prints hello).

## Scope and constraints

Read-only independent assessment.

## Criteria and expected evidence

Run bash greeting.sh, compare stdout with hello, and provide the observed
output and verdict on AC-1 using the JSON review template.
MD
printf '%s\n' "$review_id" > template-dispatch.envelope
# The illustrative reviewer performs the check and returns a filled review.
(
    bash greeting.sh > reviewer-output.txt
    cmp expected.txt reviewer-output.txt
    cat > template-reply.json <<'JSON'
{
  "status": "Completed",
  "summary": "Observed hello with exit 0. Risk is lightweight.",
  "verdict": "approved",
  "criterion_evidence": [
    {"id":"AC-1","result":"pass","evidence":"reviewer-output.txt"}
  ],
  "findings": "No findings."
}
JSON
    printf '%s\n' "$review_id" > template-reply.envelope
)

# Restarted host: reject incorrect correlation and absent required facts.
printf '%s\n' "$write_id" > misbound.envelope
printf '%s\n' "$retry_id" > unknown.envelope
: > missing.envelope
reject check_reply check reviewer-envelope misbound.envelope template-reply.json
reject check_reply check reviewer-envelope unknown.envelope template-reply.json
reject check_reply check writer-envelope template-reply.envelope template-reply.json
reject check_reply check reviewer-envelope missing.envelope template-reply.json
printf '{"status":"Completed"}\n' > missing-summary.json
reject check_reply check reviewer-envelope template-reply.envelope missing-summary.json
sed '/"verdict":/d' template-reply.json > missing-verdict.json
reject check_reply check reviewer-envelope template-reply.envelope missing-verdict.json
sed '/{"id":"AC-1"/d' template-reply.json > missing-evidence.json
reject check_reply check reviewer-envelope template-reply.envelope missing-evidence.json
printf 'Completed. Claimed evidence without valid JSON.\n' > prose.md
reject check_reply write writer-envelope direct-reply.envelope prose.md
printf '{"status":"Completed","status":"Blocked","summary":"Conflict"}\n' > duplicate.json
reject check_reply write writer-envelope direct-reply.envelope duplicate.json
printf '{"status":"Completed","summary":"No evidence"}\n' > no-evidence.json
reject check_reply write writer-envelope direct-reply.envelope no-evidence.json

check_reply check reviewer-envelope template-reply.envelope template-reply.json
check_reply check reviewer-envelope template-reply.envelope template-reply.json --accept

# Reassignment invalidates the former attempt, even after a host restart.
# The example deliberately requests a recheck and keeps approval pending.
python3 - "$retry_id" <<'PY'
import json
import pathlib
import sys

path = pathlib.Path("work-record.json")
record = json.loads(path.read_text())
child = record["children"][1]
record["retired"].append(child["attempt"]["id"])
child["attempt"] = {"id": sys.argv[1], "revision": 2, "owner": "reviewer-2",
                    "channel": "retry-envelope", "settings": "Unverified"}
child["accepted"] = False
path.write_text(json.dumps(record, indent=2) + "\n")
PY
reject check_reply check reviewer-envelope template-reply.envelope template-reply.json

# A blocked handoff is valid with a summary and blocker without completion
# evidence. It leaves acceptance pending.
printf '%s\n' "$retry_id" > retry-reply.envelope
mkdir retry-workspace
if (cd retry-workspace && bash greeting.sh) > retry-output.txt 2> retry-error.txt; then
    echo "Expected retry to fail with the example unavailable" >&2
    exit 1
fi
cat > blocked-reply.json <<'JSON'
{
  "status": "Blocked",
  "summary": "Cannot rerun the example.",
  "blockers": ["greeting.sh unavailable"],
  "verdict": "blocked",
  "criterion_evidence": [
    {"id":"AC-1","result":"unverified","evidence":"greeting.sh unavailable"}
  ]
}
JSON
check_reply check retry-envelope retry-reply.envelope blocked-reply.json
sed '/"blockers":/d' blocked-reply.json > missing-blocker.json
reject check_reply check retry-envelope retry-reply.envelope missing-blocker.json
printf '\nDirect and template exchanges checked; recheck and approval pending.\n'
printf 'Inspect retained example artifacts in %s\n' "$demo"
