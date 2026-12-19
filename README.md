# Workflow Kit

Workflow Kit provides a reusable [AGENTS.md](AGENTS.md) for working with coding
agents. It covers planning, risk-based verification and review, handoff, and
human approval.

## Setup

1. Read [AGENTS.md](AGENTS.md) and check how your coding agent discovers project
   instructions.
2. If your project has no AGENTS.md, copy the file into the project root. If it
   already has one, manually integrate the relevant guidance into the existing
   file. Preserve project-specific rules, approval requirements and host controls.
3. Review the resulting instructions with your team and commit them through your
   project's established process.

## Use

Start a fresh agent session in the project and give it a concrete task. For
example:

> Update the CLI help text for an existing option so it accurately describes
> the current behavior. Follow the project instructions and verify the result.

Try this on an actual small, reversible change in your project. Inspect the
diff and verification evidence, confirm that the guidance works with your
project's process, and refine the instructions if needed.

AGENTS.md provides guidance to agents. Your project's permissions, checks,
review requirements and approval mechanisms provide enforcement.

## License

Workflow Kit is distributed under the [MIT License](LICENSE).
