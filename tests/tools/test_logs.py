"""read_log: validering af input og tolkning af journalctl-output. journalctl køres aldrig."""
import subprocess

import pytest

from opsagent.tools import logs

ALLOWED = ["nginx", "cron"]


@pytest.fixture(autouse=True)
def allowlist(monkeypatch):
    # Uafhængig af config.local.toml på maskinen.
    monkeypatch.setattr(logs, "ALLOWED_SERVICES", ALLOWED)

# fake_run kommer fra conftest.py.


# --- Validering af input -------------------------------------------------

@pytest.mark.parametrize("lines", [0, -1, logs.MAX_LINES + 1])
def test_lines_out_of_range(lines, fake_run):
    with pytest.raises(ValueError, match="lines"):
        logs.read_log("nginx", lines)
    assert fake_run.calls == []


@pytest.mark.parametrize("lines", [1, logs.MAX_LINES])
def test_lines_boundaries_are_allowed(lines, fake_run):
    fake_run.respond(stdout="en linje\n")
    logs.read_log("nginx", lines)
    assert len(fake_run.calls) == 1


@pytest.mark.parametrize("service", ["sshd", "nginx.service", "", "nginx; rm -rf /", "../etc"])
def test_service_not_in_allowlist(service, fake_run):
    with pytest.raises(ValueError) as exc:
        logs.read_log(service)
    for allowed in ALLOWED:
        assert allowed in str(exc.value)
    assert fake_run.calls == [], "kommandoen må ikke køres for en service uden for allowlisten"


# --- Kommandoen ----------------------------------------------------------

def test_command_is_a_list_without_shell(fake_run):
    fake_run.respond(stdout="x\n")
    logs.read_log("nginx", 25)

    args, kwargs = fake_run.calls[0]
    assert args == ["journalctl", "-u", "nginx", "-n", "25", "--no-pager"]
    assert not kwargs.get("shell")
    assert kwargs.get("timeout") == logs.TIMEOUT


# --- Tolkning af output --------------------------------------------------

def test_returns_log_lines(fake_run):
    fake_run.respond(stdout="Dec 08 10:00 host nginx[1]: started\nDec 08 10:01 host nginx[1]: ok\n")
    result = logs.read_log("nginx")
    assert "started" in result
    assert "ok" in result
    assert "Warning" not in result


@pytest.mark.parametrize("stdout", ["", "-- No entries --\n", "  -- No entries --  "])
def test_no_entries(stdout, fake_run):
    fake_run.respond(stdout=stdout)
    assert logs.read_log("nginx") == "No logs found for nginx"


def test_warning_is_appended_to_logs(fake_run):
    fake_run.respond(stdout="en linje\n", stderr="Hint: You are currently not seeing messages from other users\n")
    result = logs.read_log("nginx")
    assert result.startswith("en linje")
    assert "Warning: Hint" in result


def test_warning_with_no_entries_keeps_both(fake_run):
    # Det farlige tilfælde: ingen adgang ligner "ingen fejl", hvis advarslen forsvinder.
    fake_run.respond(stdout="-- No entries --\n", stderr="Hint: not seeing messages from other users\n")
    result = logs.read_log("nginx")
    assert "No logs found for nginx" in result
    assert "Warning:" in result


def test_nonzero_exit_raises_with_stderr(fake_run):
    fake_run.respond(returncode=1, stderr="Failed to add match '3': Invalid argument\n")
    with pytest.raises(RuntimeError, match="Invalid argument"):
        logs.read_log("nginx")


def test_timeout_becomes_timeout_error(fake_run):
    fake_run.exception = subprocess.TimeoutExpired(cmd="journalctl", timeout=logs.TIMEOUT)
    with pytest.raises(TimeoutError) as exc:
        logs.read_log("nginx")
    assert isinstance(exc.value.__cause__, subprocess.TimeoutExpired)
