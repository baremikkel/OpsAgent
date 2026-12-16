import pytest
from typer.testing import CliRunner

from opsagent.cli import app
from opsagent.schemas import LogAnalysis

runner = CliRunner()

bad_usage_cases = [
    [],                          # manglende argument
    ["MAPPE"],                   # en mappe, ikke en fil
    ["FINDESIKKE"],              # filen findes ikke
    ["FIL", "--last", "0"],      # under min=1
    ["FIL", "--last", "-1"],     # negativ
    ["FIL", "--last", "abc"],    # ikke et tal
]


@pytest.mark.parametrize("args", bad_usage_cases)
def test_app(args, tmp_path):
    log = tmp_path / "x.log"
    log.write_text("en linje\n")
    not_exist = tmp_path / "not-exist.log"

    place_holders = {
    "MAPPE": str(tmp_path),
    "FIL": str(log),
    "FINDESIKKE": str(not_exist)
    }
    resolved = [place_holders.get(arg, arg) for arg in args]
    result = runner.invoke(app, resolved)
    assert result.exit_code == 2

#Tom fil giver exit 1
def test_empty_file(tmp_path):
    log = tmp_path / "x.log"
    log.write_text("")
    result = runner.invoke(app,["analyze",str(log)])
    assert result.exit_code == 1

FAKE_ANALYSIS = LogAnalysis(
    severity="error",
    service="nginx",
    probable_cause="Port 80 er optaget af en anden proces",
    evidence=["bind() to 0.0.0.0:80 failed (98: Address already in use)"],
    suggested_fix="Find og stop processen på port 80",
    confidence=0.9,
)


@pytest.fixture
def received(monkeypatch):
    """Erstatter analyze_log med en mock uden API-kald.

    Returnerer en liste, hvor mocken gemmer den tekst, den blev kaldt med.
    """
    calls = []

    def fake_analyze_log(log_message):
        calls.append(log_message)
        return FAKE_ANALYSIS, None

    # Patch navnet i opsagent.cli, for det er dér, analyze() slår det op
    monkeypatch.setattr("opsagent.cli.analyze_log", fake_analyze_log)
    return calls


#Gyldig analyze
def test_valid_analysis_prints_json(tmp_path, received):
    log = tmp_path / "x.log"
    log.write_text("en linje\n")

    result = runner.invoke(app, ["analyze", str(log)])

    assert result.exit_code == 0
    assert len(received) == 1
    # stdout skal være ren JSON, der kan valideres tilbage til samme objekt
    assert LogAnalysis.model_validate_json(result.stdout) == FAKE_ANALYSIS


#--last 3
def test_last_sends_only_last_lines(tmp_path, received):
    log = tmp_path / "x.log"
    log.write_text("".join(f"{x} linje\n" for x in range(10)))

    result = runner.invoke(app, ["analyze", str(log), "--last", "3"])

    assert result.exit_code == 0
    assert len(received) == 1
    assert received[0] == "7 linje\n8 linje\n9 linje\n"
