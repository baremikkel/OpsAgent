"""service_status: validering af input og parsing af systemctl show. systemctl køres aldrig."""
import subprocess

import pytest

from opsagent.tools import services

ALLOWED = ["nginx", "cron"]

RUNNING = (
    "Names=cron.service\n"
    "LoadState=loaded\n"
    "ActiveState=active\n"
    "SubState=running\n"
    "Result=success\n"
    "NRestarts=0\n"
    "ActiveEnterTimestamp=Tue 2026-12-08 18:35:54 CET\n"
    "FragmentPath=/usr/lib/systemd/system/cron.service\n"
)


@pytest.fixture(autouse=True)
def allowlist(monkeypatch):
    monkeypatch.setattr(services, "ALLOWED_SERVICES", ALLOWED)

# fake_run kommer fra conftest.py.


# --- Validering af input -------------------------------------------------

@pytest.mark.parametrize("name", ["sshd", "cron.service", "", "cron; reboot"])
def test_service_not_in_allowlist(name, fake_run):
    with pytest.raises(ValueError) as exc:
        services.service_status(name)
    for allowed in ALLOWED:
        assert allowed in str(exc.value)
    assert fake_run.calls == []


# --- Kommandoen ----------------------------------------------------------

def test_command_is_a_list_with_separate_arguments(fake_run):
    fake_run.respond(stdout=RUNNING)
    services.service_status("cron")

    args, kwargs = fake_run.calls[0]
    # "systemctl show" som ét element ville give FileNotFoundError.
    assert args[:3] == ["systemctl", "show", "cron"]
    assert "--no-pager" in args
    assert not kwargs.get("shell")
    assert kwargs.get("timeout") == services.TIMEOUT


def test_requests_all_properties(fake_run):
    fake_run.respond(stdout=RUNNING)
    services.service_status("cron")

    args, _ = fake_run.calls[0]
    requested = args[args.index("--property") + 1].split(",")
    assert requested == services.PROPERTIES
    # En stavefejl som "ActiceState" ignoreres af systemctl uden fejl.
    for prop in ["LoadState", "ActiveState", "SubState", "Result", "NRestarts"]:
        assert prop in requested


# --- Parsing af output ---------------------------------------------------

def test_parses_running_service(fake_run):
    fake_run.respond(stdout=RUNNING)
    status = services.service_status("cron")

    assert status["ActiveState"] == "active"
    assert status["SubState"] == "running"
    assert status["NRestarts"] == "0"
    assert status["ActiveEnterTimestamp"] == "Tue 2026-12-08 18:35:54 CET"


def test_failed_service_is_returned_not_raised(fake_run):
    # En crashet service er netop det svar, agenten leder efter.
    fake_run.respond(stdout=(
        "LoadState=loaded\nActiveState=failed\nSubState=failed\nResult=exit-code\nNRestarts=5\n"
    ))
    status = services.service_status("nginx")
    assert status["ActiveState"] == "failed"
    assert status["Result"] == "exit-code"
    assert status["NRestarts"] == "5"


def test_value_containing_equals_is_split_once(fake_run):
    fake_run.respond(stdout="LoadState=loaded\nFragmentPath=/etc/systemd/system/a=b.service\n")
    status = services.service_status("nginx")
    assert status["FragmentPath"] == "/etc/systemd/system/a=b.service"


def test_empty_value_is_kept(fake_run):
    fake_run.respond(stdout="LoadState=loaded\nActiveEnterTimestamp=\n")
    status = services.service_status("nginx")
    assert status["ActiveEnterTimestamp"] == ""


def test_lines_without_equals_are_ignored(fake_run):
    fake_run.respond(stdout="LoadState=loaded\n\nnoget mærkeligt\n")
    assert services.service_status("nginx") == {"LoadState": "loaded"}


def test_not_installed_raises(fake_run):
    fake_run.respond(stdout="Names=nginx.service\nLoadState=not-found\nActiveState=inactive\n")
    with pytest.raises(RuntimeError, match="not installed"):
        services.service_status("nginx")


def test_nonzero_exit_raises_with_stderr(fake_run):
    fake_run.respond(returncode=1, stderr="systemctl: unrecognized option '--propertyNames'\n")
    with pytest.raises(RuntimeError, match="unrecognized option"):
        services.service_status("nginx")


def test_timeout_becomes_timeout_error(fake_run):
    fake_run.exception = subprocess.TimeoutExpired(cmd="systemctl", timeout=services.TIMEOUT)
    with pytest.raises(TimeoutError) as exc:
        services.service_status("nginx")
    assert isinstance(exc.value.__cause__, subprocess.TimeoutExpired)
