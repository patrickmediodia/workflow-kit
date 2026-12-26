# Testing and verification

Could wrong behavior pass the existing checks, and does the evidence prove the
agreed outcomes?

- Map evidence, at the current revision, to criteria, invariants and failure
  paths.
- Imagine a plausible defect and ask which check would catch it.
- Look for checks that pass without exercising the behavior, test implementation
  details or hide integration assumptions.
- Use [choosing tests](../testing.md) to pick checks for important gaps.

For each gap, give the wrong behavior that could pass, the checks that miss it
and the simplest check that would catch it. Say what you inspected, ran or left
unverified.
