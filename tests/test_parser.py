import warnings
from pathlib import Path

import pytest

from dotenv_schema_validator.parser import parse_env_file, parse_schema_file


def test_parse_env_basic(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("KEY=value\nOTHER=hello\n")
    result = parse_env_file(env)
    assert result == {"KEY": "value", "OTHER": "hello"}


def test_parse_env_strips_double_quotes(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text('KEY="quoted value"\n')
    result = parse_env_file(env)
    assert result == {"KEY": "quoted value"}


def test_parse_env_strips_single_quotes(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("KEY='single quoted'\n")
    result = parse_env_file(env)
    assert result == {"KEY": "single quoted"}


def test_parse_env_skips_comments(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("# this is a comment\nKEY=value\n")
    result = parse_env_file(env)
    assert result == {"KEY": "value"}


def test_parse_env_skips_blank_lines(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("\n\nKEY=value\n\n")
    result = parse_env_file(env)
    assert result == {"KEY": "value"}


def test_parse_env_strips_whitespace(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("  KEY  =  value  \n")
    result = parse_env_file(env)
    assert result == {"KEY": "value"}


def test_parse_env_empty_value(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("KEY=\n")
    result = parse_env_file(env)
    assert result == {"KEY": ""}


def test_parse_env_value_with_equals(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("KEY=foo=bar\n")
    result = parse_env_file(env)
    assert result == {"KEY": "foo=bar"}


def test_parse_env_raises_on_missing_equals(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("INVALID_LINE\n")
    with pytest.raises(ValueError, match="Line 1"):
        parse_env_file(env)


def test_parse_env_raises_on_lowercase_key(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("port=8080\n")
    with pytest.raises(ValueError, match="key 'port' must be uppercase"):
        parse_env_file(env)


def test_parse_env_warns_on_duplicate_key(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("KEY=one\nKEY=two\n")
    with pytest.warns(UserWarning, match=r"Line 2: duplicate key 'KEY'"):
        result = parse_env_file(env)
    assert result == {"KEY": "two"}


def test_parse_env_no_warning_on_unique_keys(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("A=1\nB=2\n")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = parse_env_file(env)
    assert result == {"A": "1", "B": "2"}


# --- parse_schema_file tests ---


def test_parse_schema_required_string(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("API_KEY=string\n")
    result = parse_schema_file(schema)
    assert result["API_KEY"].type == "string"
    assert result["API_KEY"].optional is False
    assert result["API_KEY"].constraints == {}
    assert result["API_KEY"].enum_values == []


def test_parse_schema_optional_bool(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("DEBUG=optional|bool\n")
    result = parse_schema_file(schema)
    assert result["DEBUG"].type == "bool"
    assert result["DEBUG"].optional is True


def test_parse_schema_string_constraints(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("API_KEY=string(min=32,max=64)\n")
    result = parse_schema_file(schema)
    assert result["API_KEY"].type == "string"
    assert result["API_KEY"].constraints == {"min": "32", "max": "64"}


def test_parse_schema_enum_values(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("APP_ENV=enum(development,staging,production)\n")
    result = parse_schema_file(schema)
    assert result["APP_ENV"].type == "enum"
    assert result["APP_ENV"].enum_values == ["development", "staging", "production"]


def test_parse_schema_skips_comments_and_blanks(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("# comment\n\nKEY=string\n")
    result = parse_schema_file(schema)
    assert list(result.keys()) == ["KEY"]


def test_parse_schema_raises_on_unrecognised_type(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("KEY=uuid\n")
    with pytest.raises(ValueError, match="unrecognised type"):
        parse_schema_file(schema)


def test_parse_schema_raises_on_enum_no_values(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("KEY=enum()\n")
    with pytest.raises(ValueError, match="enum must have at least one value"):
        parse_schema_file(schema)


def test_parse_schema_raises_on_lowercase_key(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("port=int\n")
    with pytest.raises(ValueError, match="key 'port' must be uppercase"):
        parse_schema_file(schema)


def test_parse_schema_raises_on_malformed_constraint_missing_paren(
    tmp_path: Path,
) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("KEY=string(min=32\n")
    with pytest.raises(ValueError, match="malformed rule, missing closing"):
        parse_schema_file(schema)


def test_parse_schema_raises_on_empty_enum_with_commas(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("KEY=enum(,)\n")
    with pytest.raises(ValueError, match="enum must have at least one value"):
        parse_schema_file(schema)


def test_parse_schema_raises_on_constraint_without_equals(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("KEY=string(min32)\n")
    with pytest.raises(ValueError, match="malformed constraint"):
        parse_schema_file(schema)


def test_parse_schema_warns_on_duplicate_key(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("KEY=string\nKEY=int\n")
    with pytest.warns(UserWarning, match=r"Line 2: duplicate key 'KEY'"):
        result = parse_schema_file(schema)
    assert result["KEY"].type == "int"


# --- schema error line numbers ---


def test_parse_schema_error_includes_line_number(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("# comment\n\nKEY=uuid\n")
    with pytest.raises(ValueError, match="Line 3"):
        parse_schema_file(schema)


def test_parse_schema_lowercase_key_error_includes_line_number(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("GOOD=string\nbad=int\n")
    with pytest.raises(ValueError, match=r"Line 2: key 'bad' must be uppercase"):
        parse_schema_file(schema)


# --- parse-time constraint validation ---


def test_parse_schema_rejects_non_integer_int_constraint(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("PORT=int(min=abc)\n")
    with pytest.raises(ValueError, match="constraint 'min' must be an integer"):
        parse_schema_file(schema)


def test_parse_schema_rejects_non_numeric_float_constraint(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("RATIO=float(max=nope)\n")
    with pytest.raises(ValueError, match="constraint 'max' must be a number"):
        parse_schema_file(schema)


def test_parse_schema_rejects_negative_string_min(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("KEY=string(min=-1)\n")
    with pytest.raises(ValueError, match="must be a non-negative integer"):
        parse_schema_file(schema)


def test_parse_schema_rejects_unknown_constraint_name(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("API_KEY=string(minLen=5)\n")
    with pytest.raises(ValueError, match="unknown constraint 'minLen'"):
        parse_schema_file(schema)


def test_parse_schema_rejects_constraints_on_unsupported_type(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("DEBUG=bool(min=1)\n")
    with pytest.raises(ValueError, match="type 'bool' does not accept constraints"):
        parse_schema_file(schema)


def test_parse_schema_rejects_max_below_min(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("PORT=int(min=100,max=10)\n")
    with pytest.raises(ValueError, match="constraint 'max' must be >="):
        parse_schema_file(schema)


def test_parse_schema_accepts_valid_float_constraints(tmp_path: Path) -> None:
    schema = tmp_path / ".schema.env"
    schema.write_text("RATIO=float(min=0.0,max=1.5)\n")
    result = parse_schema_file(schema)
    assert result["RATIO"].constraints == {"min": "0.0", "max": "1.5"}
