"""Tests for CLI commands."""

from __future__ import annotations

from click.testing import CliRunner

from bridgeguard.cli import cli


class TestCLI:
    """Tests for Click CLI commands."""

    def test_version(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output

    def test_status(self, tmp_db, monkeypatch):
        monkeypatch.setattr(
            "bridgeguard.cli.TokenTracker",
            lambda: __import__("bridgeguard.storage.token_tracker", fromlist=["TokenTracker"]).TokenTracker(db_path=tmp_db),
        )
        runner = CliRunner()
        result = runner.invoke(cli, ["status"])
        assert result.exit_code == 0
        assert "BridgeGuard Status" in result.output

    def test_tokens(self, tmp_db, monkeypatch):
        monkeypatch.setattr(
            "bridgeguard.cli.TokenTracker",
            lambda: __import__("bridgeguard.storage.token_tracker", fromlist=["TokenTracker"]).TokenTracker(db_path=tmp_db),
        )
        runner = CliRunner()
        result = runner.invoke(cli, ["tokens"])
        assert result.exit_code == 0

    def test_monitor_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["monitor", "--help"])
        assert result.exit_code == 0
        assert "bridge" in result.output

    def test_replay_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["replay", "--help"])
        assert result.exit_code == 0
        assert "tx-hash" in result.output
