"""Generate each host's worker role files from the shared role source.

Run from the repository root. Writes the files by default. Use --check to
compare them without writing.

    python -m scripts.generate_roles [--check]
"""

import argparse
from collections.abc import Iterator, Sequence
import json
import pathlib
import re
import string
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROLE_FIELDS = frozenset({"description", "tier", "effort", "instructions"})
HOST_FIELDS = frozenset({"output", "models"})
TIERS = frozenset({"advanced", "general"})
ROLE_NAME = re.compile(r"[a-z]+(?:-[a-z]+)*")


def load_tables(path: pathlib.Path) -> dict[str, object]:
    """Read the top-level tables of a TOML file.

    Returns:
        The parsed tables by name.

    Raises:
        OSError: If the file cannot be read.
        ValueError: If the file is not valid UTF-8 or TOML.
    """
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def require_fields(
    value: object, fields: frozenset[str], location: str
) -> dict[str, object]:
    """Require a table with exactly the given fields.

    Returns:
        The original table.

    Raises:
        TypeError: If the value is not a table.
        ValueError: If fields are missing or unknown.
    """
    if not isinstance(value, dict):
        raise TypeError(f"{location}: expected a table")
    if missing := fields - value.keys():
        raise ValueError(f"{location}: missing {', '.join(sorted(missing))}")
    if unknown := value.keys() - fields:
        raise ValueError(f"{location}: unknown {', '.join(sorted(unknown))}")
    return value


def require_text(value: object, location: str) -> str:
    """Require text that JSON quoting keeps valid in both TOML and YAML.

    Returns:
        The original text.

    Raises:
        TypeError: If the value is not a string.
        ValueError: If the text is blank or contains nonprintable characters.
    """
    if not isinstance(value, str):
        raise TypeError(f"{location}: expected text")
    if not value.strip():
        raise ValueError(f"{location}: expected nonempty text")
    if not value.isprintable():
        raise ValueError(f"{location}: contains a nonprintable character")
    return value


def require_instructions(value: object, location: str) -> str:
    """Require multiline text that is safe inside a TOML multiline string.

    Returns:
        The original text.

    Raises:
        TypeError: If the value is not a string.
        ValueError: If the text is blank or contains backslashes, triple
            quotes or nonprintable characters other than newlines.
    """
    if not isinstance(value, str):
        raise TypeError(f"{location}: expected text")
    require_text(value.replace("\n", " "), location)
    if "\\" in value or '"""' in value:
        raise ValueError(f"{location}: contains a backslash or triple quotes")
    return value


def load_roles(root: pathlib.Path) -> dict[str, dict[str, str]]:
    """Read and validate the shared role source.

    Returns:
        The text fields of each role by role name.

    Raises:
        OSError: If the source cannot be read.
        TypeError: If a role or field has the wrong type.
        ValueError: If a role name, field or tier is invalid.
    """
    roles: dict[str, dict[str, str]] = {}
    for name, value in load_tables(root / "adapters/roles.toml").items():
        location = f"roles.toml [{name}]"
        if not ROLE_NAME.fullmatch(name):
            raise ValueError(
                f"{location}: expected a lowercase kebab-case name"
            )
        fields = require_fields(value, ROLE_FIELDS, location)
        instructions = require_instructions(
            fields.pop("instructions"), f"{location} instructions"
        )
        role = {
            field: require_text(text, f"{location} {field}")
            for field, text in fields.items()
        }
        if role["tier"] not in TIERS:
            raise ValueError(f"{location}: unknown tier {role['tier']}")
        roles[name] = {**role, "instructions": instructions}
    return roles


def substitute(source: str, values: dict[str, str], location: str) -> str:
    """Fill in a template, requiring a value for every variable.

    Returns:
        The rendered text.

    Raises:
        ValueError: If the template has an undefined variable or an
            invalid placeholder.
    """
    try:
        return string.Template(source).substitute(values)
    except KeyError as error:
        raise ValueError(f"{location}: undefined variable {error}") from error
    except ValueError as error:
        raise ValueError(f"{location}: {error}") from error


def render_files(root: pathlib.Path) -> dict[pathlib.Path, bytes]:
    """Validate all sources and render every host's role files in memory.

    Returns:
        The expected contents by absolute output path.

    Raises:
        OSError: If a source or template cannot be read.
        TypeError: If a source value has the wrong type.
        ValueError: If a source or template is invalid, or if two roles
            share an output path.
    """
    roles = load_roles(root)
    files: dict[pathlib.Path, bytes] = {}
    for host, value in load_tables(root / "adapters/hosts.toml").items():
        location = f"hosts.toml [{host}]"
        config = require_fields(value, HOST_FIELDS, location)
        output = require_text(config["output"], f"{location} output")
        models = {
            tier: require_text(model, f"{location} models {tier}")
            for tier, model in require_fields(
                config["models"], TIERS, f"{location} models"
            ).items()
        }
        template_path = root / "adapters" / host / "role.tmpl"
        template = template_path.read_text(encoding="utf-8")
        for name, role in roles.items():
            path = root / substitute(output, {"name": name}, location)
            if path in files:
                raise ValueError(f"{location}: duplicate output {path}")
            settings = {
                "name": name,
                "description": role["description"],
                "model": models[role["tier"]],
                "effort": role["effort"],
            }
            # A JSON string of printable text is also a valid double-quoted
            # string in TOML and YAML.
            values = {
                field: json.dumps(text, ensure_ascii=False)
                for field, text in settings.items()
            }
            values["instructions"] = role["instructions"]
            files[path] = substitute(
                template, values, str(template_path)
            ).encode()
    return files


def find_problems(files: dict[pathlib.Path, bytes]) -> Iterator[str]:
    """Describe differences between the expected and existing role files.

    Yields:
        One message for each missing, stale or unexpected file.

    Raises:
        OSError: If an existing role file cannot be read.
    """
    for path, content in files.items():
        if not path.exists():
            yield f"missing: {path}"
        elif path.read_bytes() != content:
            yield f"stale: {path}"
    for directory in sorted({path.parent for path in files}):
        for path in sorted(directory.glob("*")):
            if path not in files:
                yield f"unexpected: {path}"


def main(
    arguments: Sequence[str] | None = None, *, root: pathlib.Path = ROOT
) -> int:
    """Write or check the role files under the given repository root.

    Unexpected files are reported in both modes and never deleted.

    Returns:
        Zero if the role files match the source afterwards, one if they
        differ or the source is invalid.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="report differences without writing",
    )
    options = parser.parse_args(arguments)
    try:
        files = render_files(root)
        if not options.check:
            for path, content in files.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        problems = list(find_problems(files))
    except (OSError, TypeError, ValueError) as error:
        print(f"Role generation failed: {error}", file=sys.stderr)
        return 1
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print(
            "Run python -m scripts.generate_roles to update role files. "
            "Remove unexpected files by hand.",
            file=sys.stderr,
        )
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
