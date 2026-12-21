#!/usr/bin/env bash
# Exercise the manual-envelope contract with two scripted example workers.
# This is a disposable example, not an adapter or general Markdown parser.
set -euo pipefail
umask 077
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
Return the file and observed command output.
MD
printf '%s\n' "$write_id" > direct-dispatch.envelope
# The illustrative writer executes its assignment.
(
    printf '%s\n' 'printf "hello\\n"' > greeting.sh
    bash greeting.sh > writer-output.txt
    cat > direct-reply.md <<'MD'
Completed. Created greeting.sh to print hello.

Evidence: greeting.sh, writer-output.txt (hello, exit 0).
MD
    printf '%s\n' "$write_id" > direct-reply.envelope
)

# Each invocation reloads the association from disk, as on host restart.
# For these particular sample messages the host also checks the known facts
# in the text. The real contract allows ordinary Markdown and free-form text.
check_reply() {
    python3 - "$@" <<'PY'
import json
import pathlib
import sys

task, sender, envelope, message = sys.argv[1:]
record = json.loads(pathlib.Path("work-record.json").read_text())
child = next(item for item in record["children"] if item["id"] == task)
attempt = child["attempt"]
identity = pathlib.Path(envelope).read_text().strip()
if (identity != attempt["id"] or identity in record["retired"]
        or sender != attempt["channel"]):
    sys.exit("Rejected: missing, unknown, misbound or superseded attempt")
reply = pathlib.Path(message).read_text()
if task == "write":
    facts = ("Completed.", "Created greeting.sh", "Evidence: greeting.sh",
             "writer-output.txt")
elif reply.startswith("Status: Blocked"):
    facts = ("Status: Blocked", "Cannot rerun the example",
             "Blocker: greeting.sh unavailable")
else:
    facts = ("Status: Completed", "Observed hello", "Verdict: approved",
             "| AC-1 | pass |", "reviewer-output.txt")
if not all(fact in reply for fact in facts):
    sys.exit("Rejected: missing required sample handoff facts")
PY
}
accept() {
    python3 - "$1" <<'PY'
import json
import pathlib
import sys

path = pathlib.Path("work-record.json")
record = json.loads(path.read_text())
child = next(item for item in record["children"] if item["id"] == sys.argv[1])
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

check_reply write writer-envelope direct-reply.envelope direct-reply.md
# Independent evidence inspection by the host, prior to accepting the writer.
printf 'hello\n' > expected.txt
bash greeting.sh > host-output.txt
cmp expected.txt host-output.txt
cmp writer-output.txt host-output.txt
check_reply write writer-envelope direct-reply.envelope direct-reply.md
accept write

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
output and verdict on AC-1.
MD
printf '%s\n' "$review_id" > template-dispatch.envelope
# The illustrative reviewer performs the check and returns a filled review.
(
    bash greeting.sh > reviewer-output.txt
    cmp expected.txt reviewer-output.txt
    cat > template-reply.md <<'MD'
# Review

Status: Completed

## Summary

Observed hello with exit 0. Reviewed revision: greeting.sh in this demo.
Risk: lightweight (disposable greeting example).
Verdict: approved

## Evidence

| ID | Result (pass / fail / unverified) | Evidence |
| --- | --- | --- |
| AC-1 | pass | reviewer-output.txt matches hello, exit 0 |

## Findings

No findings.
MD
    printf '%s\n' "$review_id" > template-reply.envelope
)

# Restarted host: reject incorrect correlation and absent required facts.
printf '%s\n' "$write_id" > misbound.envelope
printf '%s\n' "$retry_id" > unknown.envelope
: > missing.envelope
reject check_reply check reviewer-envelope misbound.envelope template-reply.md
reject check_reply check reviewer-envelope unknown.envelope template-reply.md
reject check_reply check writer-envelope template-reply.envelope template-reply.md
reject check_reply check reviewer-envelope missing.envelope template-reply.md
printf 'Status: Completed\n' > missing-summary.md
reject check_reply check reviewer-envelope template-reply.envelope missing-summary.md
sed '/Verdict: approved/d' template-reply.md > missing-verdict.md
reject check_reply check reviewer-envelope template-reply.envelope missing-verdict.md
sed '/| AC-1 | pass |/d' template-reply.md > missing-evidence.md
reject check_reply check reviewer-envelope template-reply.envelope missing-evidence.md

check_reply check reviewer-envelope template-reply.envelope template-reply.md
bash greeting.sh > host-output.txt
cmp expected.txt host-output.txt
cmp reviewer-output.txt host-output.txt
check_reply check reviewer-envelope template-reply.envelope template-reply.md
accept check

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
reject check_reply check reviewer-envelope template-reply.envelope template-reply.md

# A blocked handoff is valid with a summary and blocker without completion
# evidence. It leaves acceptance pending.
printf '%s\n' "$retry_id" > retry-reply.envelope
mkdir retry-workspace
if (cd retry-workspace && bash greeting.sh) > retry-output.txt 2> retry-error.txt; then
    echo "Expected retry to fail with the example unavailable" >&2
    exit 1
fi
cat > blocked-reply.md <<'MD'
Status: Blocked

Cannot rerun the example.
Blocker: greeting.sh unavailable
MD
check_reply check retry-envelope retry-reply.envelope blocked-reply.md
sed '/Blocker:/d' blocked-reply.md > missing-blocker.md
reject check_reply check retry-envelope retry-reply.envelope missing-blocker.md
printf '\nDirect and template exchanges checked; recheck and approval pending.\n'
printf 'Inspect retained example artifacts in %s\n' "$demo"
