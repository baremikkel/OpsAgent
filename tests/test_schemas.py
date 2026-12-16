import pytest
from pydantic import ValidationError

from opsagent.schemas import LogAnalysis

# Gyldigt udgangspunkt. Hver test kopierer det og ændrer ét felt: {**VALID, felt: værdi}
VALID = {
    "severity": "error",
    "service": "nginx",
    "probable_cause": "Port 80 er optaget af en anden proces",
    "evidence": ["bind() to 0.0.0.0:80 failed (98: Address already in use)"],
    "suggested_fix": "Find og stop processen på port 80",
    "confidence": 0.9,
}

# Skal give ValidationError
invalid_cases = [
    pytest.param("confidence", 1.5, id="confidence over 1"),
    pytest.param("confidence", -0.1, id="confidence under 0"),
    pytest.param("confidence", "høj", id="confidence ikke et tal"),
    pytest.param("severity", "fatal", id="severity ikke i Literal"),
    pytest.param("severity", "Error", id="severity med stort bogstav"),
    pytest.param("severity", "", id="severity tom"),
    pytest.param("evidence", "én streng", id="evidence ikke en liste"),
    pytest.param("evidence", None, id="evidence None"),
    pytest.param("service", None, id="service None"),
]

# Skal bestå (grænseværdier og tilladte varianter)
valid_cases = [
    pytest.param("confidence", 0, id="confidence 0 er tilladt"),
    pytest.param("confidence", 1, id="confidence 1 er tilladt"),
    pytest.param("confidence", "0.5", id="confidence som streng konverteres"),
    pytest.param("evidence", [], id="evidence tom liste"),
    pytest.param("severity", "info", id="severity info"),
]

# service-validatoren: (input, forventet)
service_cases = [
    pytest.param(" Nginx.service ", "nginx", id="mellemrum, stort bogstav og .service"),
    pytest.param("NGINX", "nginx", id="kun store bogstaver"),
    pytest.param("postgresql@16-main.service", "postgresql@16-main", id="instans bevares"),
    pytest.param("none", "none", id="none er et gyldigt navn"),
]

@pytest.mark.parametrize("parameter,value",invalid_cases)
def test_invalid_cases(parameter,value):
    temp = VALID.copy()
    temp[parameter] = value
    with pytest.raises(ValidationError):
        LogAnalysis.model_validate(temp)

@pytest.mark.parametrize("parameter,value",valid_cases)
def test_valid_cases(parameter,value):
    temp = VALID.copy()
    temp[parameter] = value
    LogAnalysis.model_validate(temp)

@pytest.mark.parametrize("raw, expected",service_cases)
def test_service_cases(raw, expected):
    temp = VALID.copy()
    temp["service"] = raw
    validated = LogAnalysis.model_validate(temp)
    assert validated.service == expected
