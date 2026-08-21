from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

_VALID_KEY_RE = re.compile(r"^[A-Z0-9_]+$")
_MIN_QUOTED_LEN = 2


@dataclass
class FieldSchema:
    type: str
    optional: bool = False
    constraints: dict[str, str] = field(default_factory=dict)
    enum_values: list[str] = field(default_factory=list)


def _iter_entries(path: str | Path) -> Iterator[tuple[int, str, str]]:
    """Yield (lineno, key, value) for each entry in a dotenv-style file."""
    with Path(path).open(encoding="utf-8") as f:
        for lineno, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise ValueError(
                    f"Line {lineno}: invalid syntax (no '=' found): {raw.rstrip()}"
                )
            key, _, value = line.partition("=")
            key = key.strip()
            if not _VALID_KEY_RE.match(key):
                raise ValueError(
                    f"Line {lineno}: key '{key}' must be uppercase (A-Z, 0-9, _)"
                )
            yield lineno, key, value.strip()


def _strip_quotes(value: str) -> str:
    if len(value) >= _MIN_QUOTED_LEN and (
        (value.startswith('"') and value.endswith('"'))
        or (value.startswith("'") and value.endswith("'"))
    ):
        return value[1:-1]
    return value


def parse_env_file(path: str | Path) -> dict[str, str]:
    """Parse a .env file and return a dict of key/value pairs."""
    result: dict[str, str] = {}
    for lineno, key, value in _iter_entries(path):
        if key in result:
            warnings.warn(
                f"Line {lineno}: duplicate key '{key}' (last value wins)",
                stacklevel=2,
            )
        result[key] = _strip_quotes(value)
    return result


_VALID_TYPES = frozenset({"string", "int", "float", "bool", "url", "email", "enum"})

_CONSTRAINTS_BY_TYPE: dict[str, frozenset[str]] = {
    "string": frozenset({"min", "max"}),
    "int": frozenset({"min", "max"}),
    "float": frozenset({"min", "max"}),
}


def _parse_non_negative_int(raw: str) -> int:
    value = int(raw)
    if value < 0:
        raise ValueError(raw)
    return value


def _check_constraints(
    key: str, type_name: str, constraints: dict[str, str], lineno: int
) -> None:
    """Reject malformed or unsupported constraints at schema-parse time."""
    allowed = _CONSTRAINTS_BY_TYPE.get(type_name)
    if allowed is None:
        raise ValueError(
            f"Line {lineno}: key '{key}': type '{type_name}' does not accept"
            f" constraints"
        )

    for name in constraints:
        if name not in allowed:
            raise ValueError(
                f"Line {lineno}: key '{key}': unknown constraint '{name}' for type"
                f" '{type_name}' (allowed: {', '.join(sorted(allowed))})"
            )

    if type_name == "string":
        convert: Callable[[str], float] = _parse_non_negative_int
        expected = "a non-negative integer"
    elif type_name == "int":
        convert = int
        expected = "an integer"
    else:
        convert = float
        expected = "a number"

    parsed: dict[str, float] = {}
    for name, raw in constraints.items():
        try:
            parsed[name] = convert(raw)
        except ValueError:
            raise ValueError(
                f"Line {lineno}: key '{key}': constraint '{name}' must be"
                f" {expected} (got '{raw}')"
            ) from None

    if "min" in parsed and "max" in parsed and parsed["max"] < parsed["min"]:
        raise ValueError(
            f"Line {lineno}: key '{key}': constraint 'max' must be >= 'min'"
            f" (got max={constraints['max']}, min={constraints['min']})"
        )


def _parse_rule(key: str, raw_rule: str, lineno: int) -> FieldSchema:
    """Parse a single schema rule string into a FieldSchema."""
    rule = raw_rule.strip()
    optional = False

    if rule.startswith("optional|"):
        optional = True
        rule = rule[len("optional|") :]

    # Split type from constraints: e.g. "string(min=32,max=64)" or "enum(a,b,c)"
    paren_open = rule.find("(")
    if paren_open == -1:
        type_name = rule.strip()
        args_str = ""
    else:
        if not rule.endswith(")"):
            raise ValueError(
                f"Line {lineno}: key '{key}': malformed rule, missing closing ')':"
                f" {raw_rule!r}"
            )
        type_name = rule[:paren_open].strip()
        args_str = rule[paren_open + 1 : -1]

    if type_name not in _VALID_TYPES:
        raise ValueError(f"Line {lineno}: key '{key}': unrecognised type '{type_name}'")

    constraints: dict[str, str] = {}
    enum_values: list[str] = []

    if args_str:
        if type_name == "enum":
            enum_values = [v.strip() for v in args_str.split(",")]
            if not enum_values or all(v == "" for v in enum_values):
                raise ValueError(
                    f"Line {lineno}: key '{key}': enum must have at least one value"
                )
        else:
            for part in args_str.split(","):
                stripped = part.strip()
                if "=" not in stripped:
                    raise ValueError(
                        f"Line {lineno}: key '{key}': malformed constraint '{stripped}'"
                    )
                cname, _, cval = stripped.partition("=")
                constraints[cname.strip()] = cval.strip()
            _check_constraints(key, type_name, constraints, lineno)
    elif type_name == "enum":
        raise ValueError(
            f"Line {lineno}: key '{key}': enum must have at least one value"
        )

    return FieldSchema(
        type=type_name,
        optional=optional,
        constraints=constraints,
        enum_values=enum_values,
    )


def parse_schema_file(path: str | Path) -> dict[str, FieldSchema]:
    """Parse a .schema.env file and return a dict of key to FieldSchema."""
    result: dict[str, FieldSchema] = {}
    for lineno, key, rule in _iter_entries(path):
        if key in result:
            warnings.warn(
                f"Line {lineno}: duplicate key '{key}' (last value wins)",
                stacklevel=2,
            )
        result[key] = _parse_rule(key, rule, lineno)
    return result
