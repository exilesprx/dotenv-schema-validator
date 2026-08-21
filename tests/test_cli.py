from pathlib import Path

from click.testing import CliRunner

from dotenv_schema_validator.cli import main


def test_empty_schema_warns_and_exits_zero(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("")
    env_file = tmp_path / ".env"
    env_file.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 0
    assert "⚠" in result.output
    assert "empty" in result.output


def test_valid_env_passes(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("KEY=string\n")
    env_file = tmp_path / ".env"
    env_file.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 0
    assert f"✓ {env_file} is valid" in result.output


def test_single_file_validation_success(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("API_KEY=string(min=32)\nPORT=int(min=1,max=65535)\n")
    env_file = tmp_path / ".env"
    env_file.write_text("API_KEY=abcdefghijklmnopqrstuvwxyz012345\nPORT=8080\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 0
    assert "is valid" in result.output


def test_multi_file_validation_success(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("PORT=int\n")
    env1 = tmp_path / ".env.staging"
    env1.write_text("PORT=8080\n")
    env2 = tmp_path / ".env.production"
    env2.write_text("PORT=443\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env1), str(env2)])

    assert result.exit_code == 0
    assert ".env.staging is valid" in result.output
    assert ".env.production is valid" in result.output


def test_invalid_env_fails_with_errors_on_stderr(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("PORT=int(max=65535)\n")
    env_file = tmp_path / ".env"
    env_file.write_text("PORT=99999\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 1
    assert f"✗ {env_file} failed validation:" in result.stderr
    assert "PORT" in result.output
    assert "must be <= 65535" in result.output


def test_invalid_schema_path_exits_one(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(
        main, ["--schema", str(tmp_path / "nonexistent.schema"), str(env_file)]
    )

    assert result.exit_code == 1
    assert "Failed to load schema" in result.stderr


def test_malformed_schema_exits_one(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("KEY=uuid\n")
    env_file = tmp_path / ".env"
    env_file.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(main, ["--schema", str(schema_file), str(env_file)])

    assert result.exit_code == 1
    assert "Failed to load schema" in result.stderr


def test_missing_env_file_exits_one(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("KEY=string\n")

    runner = CliRunner()
    result = runner.invoke(
        main, ["--schema", str(schema_file), str(tmp_path / "nonexistent.env")]
    )

    assert result.exit_code == 1
    assert "Failed to load" in result.stderr


def test_short_flag_s_works(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("KEY=string\n")
    env_file = tmp_path / ".env"
    env_file.write_text("KEY=hello\n")

    runner = CliRunner()
    result = runner.invoke(main, ["-s", str(schema_file), str(env_file)])

    assert result.exit_code == 0
    assert "is valid" in result.output


def test_malformed_env_file_continues_to_next_file(tmp_path: Path) -> None:
    schema_file = tmp_path / ".schema.env"
    schema_file.write_text("KEY=string\n")
    bad_env = tmp_path / ".env.bad"
    bad_env.write_text("NO_EQUALS_SIGN\n")
    good_env = tmp_path / ".env.good"
    good_env.write_text("KEY=value\n")

    runner = CliRunner()
    result = runner.invoke(
        main, ["--schema", str(schema_file), str(bad_env), str(good_env)]
    )

    assert result.exit_code == 1
    assert f"✗ Failed to load '{bad_env}'" in result.stderr
    assert f"✓ {good_env} is valid" in result.output
