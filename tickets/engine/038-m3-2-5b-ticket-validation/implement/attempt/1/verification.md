# M3-2.5B implementation verification

Source: `2ad1bc0394ac5f1ecace46086ee7f0a40e0a6c65` against approved
base `5474d50749cb1cc1e7695b69e0c3b5baa01b2245`. Plan revision 1.
Implementer: OpenAI `gpt-6.2-sol`, medium. The linked session and executed
turn records confirmed those settings.

## Local results

| Plan check | Evidence |
| --- | --- |
| V-001 | The baseline comparison matched exact Python diagnostic tuples and CLI exits, stdout and stderr for identical inputs across nine historical lifecycle stages. Malformed JSON, broken links, missing retained bytes, and mismatched retained bytes also matched. The fixture bytes were identical before and after the comparisons. The focused validation suite checks read-only operation and a command sentinel. |
| V-002 | `test_ticket_validation.py` covers pre-render planning, later attempt separation, original imports, pin argument errors, recursion, dispatch and revision propagation. |
| V-003 | `test_files.py` covers contained reads, sorting, digest, cached versus fresh snapshots, distinct missing and nonregular paths, symlink/root escapes, and a fresh process with policy imports blocked. |
| V-004 | `test_local_git.py` covers a nested worktree, executable blobs, NUL-delimited paths containing tabs and newlines, symlinks and gitlinks, and unavailable, abbreviated and non-commit objects. Tests verify environment isolation, replacement isolation, prompts and lazy fetch disabled, and the 30-second timeout. |
| V-005 | The baseline and candidate matched when local commit, tree, blob or regular path was missing for both pin scopes despite live checkout bytes. Focused tests also replay moved roots, schema-invalid candidates, duplicate matches, unreadable metadata and root-relative repository evidence. |
| V-006 | Focused tests reject aliased history directories, links escaping a retained revision, incorrect digests and committed bytes that differ from the retained revision. |
| V-007 | Focused and matrix tests replay publication identity, multiple diagnostics, approval withdrawal, and research reuse with reordered inputs. |
| V-008 | `test_attempts.py` and the staged fixture matrix replay prior failures, review and classifier retries, cross-record bindings, provider and route requirements, publication and merge evidence. |
| V-009 | Clean editable, direct wheel and sdist-built wheel installations matched source Python diagnostics and exercised the installed CLI outside the checkout through plan editing, retry and invalid retained evidence. |
| V-010 | Both built wheels include one workflow implementation of each policy module. Generic module imports remain independent, package mapping is unchanged, all 17 schema bytes match source, and unmodified v1 fixtures pass. |
| V-011 | Installation tests remove the package, contract module and each required policy module, verify preflight before ticket reads, leave unrelated import errors visible, and retry successfully after repair. Unreadable contracts, broken unused references, required formats and explicit readiness remain covered. |
| V-012 | The required local checks below passed. Hosted CI evidence remains pending on the eventual PR head. |

- `uv run --locked ruff format --check .`
- `uv run --locked ruff check .`
- `uv run --locked ruff check --config lint.preview=true --select PLR1702 .`
- `uv run --locked python scripts/check_types.py`
- `uv build --wheel --python 3.14` on a clean copy of the source package inputs
- `uv run --locked pytest`: 533 passed

The sandbox's home uv cache is read-only. Copying the existing cache to a
writable temporary directory allowed the locked checks, isolated builds and
installs to run offline. No repository dependency or cache settings changed.

Independent review, final classification, hosted checks, publication and
separate human merge approval are pending.
