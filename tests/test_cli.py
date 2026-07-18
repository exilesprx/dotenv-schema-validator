import pytest
from click.testing import CliRunner

from dotenv_schema_validator.cli import main


def test_empty_schema_warns_and_exits_zero(tmp_path: pytest.TempPathFactory) -> None:
    schema_file = tmp_path / ".schema.env"  # type: ignore[operator]
    schema_file.write_text("")
    env_file = tmp_path / ".env"  # type: ignore[operator]
    env_file.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 0
    assert "⚠" in result.output
    assert "empty" in result.output


def test_single_file_validation_success(tmp_path: pytest.TempPathFactory) -> None:
    schema_file = tmp_path / ".schema.env"  # type: ignore[operator]
    schema_file.write_text("API_KEY=string(min=32)\nPORT=int(min=1,max=65535)\n")
    env_file = tmp_path / ".env"  # type: ignore[operator]
    env_file.write_text("API_KEY=abcdefghijklmnopqrstuvwxyz012345\nPORT=8080\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 0
    assert "is valid" in result.output


def test_multi_file_validation_success(tmp_path: pytest.TempPathFactory) -> None:
    schema_file = tmp_path / ".schema.env"  # type: ignore[operator]
    schema_file.write_text("PORT=int\n")
    env1 = tmp_path / ".env.staging"  # type: ignore[operator]
    env1.write_text("PORT=8080\n")
    env2 = tmp_path / ".env.production"  # type: ignore[operator]
    env2.write_text("PORT=443\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env1), str(env2)])

    assert result.exit_code == 0
    assert ".env.staging is valid" in result.output
    assert ".env.production is valid" in result.output


def test_validation_failure_exits_one(tmp_path: pytest.TempPathFactory) -> None:
    schema_file = tmp_path / ".schema.env"  # type: ignore[operator]
    schema_file.write_text("PORT=int(min=1,max=65535)\n")
    env_file = tmp_path / ".env"  # type: ignore[operator]
    env_file.write_text("PORT=99999\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 1
    assert "failed validation" in result.output
    assert "PORT" in result.output


def test_invalid_schema_path_exits_one(tmp_path: pytest.TempPathFactory) -> None:
    env_file = tmp_path / ".env"  # type: ignore[operator]
    env_file.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(
        main, ["--schema", str(tmp_path / "nonexistent.schema"), str(env_file)]
    )

    assert result.exit_code == 1
    assert "Failed to load schema" in result.output


def test_malformed_schema_exits_one(tmp_path: pytest.TempPathFactory) -> None:
    schema_file = tmp_path / ".schema.env"  # type: ignore[operator]
    schema_file.write_text("KEY=uuid\n")
    env_file = tmp_path / ".env"  # type: ignore[operator]
    env_file.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 1
    assert "Failed to load schema" in result.output


def test_missing_env_file_exits_one(tmp_path: pytest.TempPathFactory) -> None:
    schema_file = tmp_path / ".schema.env"  # type: ignore[operator]
    schema_file.write_text("KEY=string\n")

    runner = CliRunner()
    result = runner.invoke(
        main, ["--schema", str(schema_file), str(tmp_path / "nonexistent.env")]
    )

    assert result.exit_code == 1
    assert "Failed to load" in result.output


def test_short_flag_s_works(tmp_path: pytest.TempPathFactory) -> None:
    schema_file = tmp_path / ".schema.env"  # type: ignore[operator]
    schema_file.write_text("KEY=string\n")
    env_file = tmp_path / ".env"  # type: ignore[operator]
    env_file.write_text("KEY=hello\n")

    runner = CliRunner()
    result = runner.invoke(main, ["-s", str(schema_file), str(env_file)])

    assert result.exit_code == 0
    assert "is valid" in result.output
