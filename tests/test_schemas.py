from pydantic import ValidationError

from opsagent.schemas import LogAnalysis
import pytest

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
    ("confidence", 1.5),        # over 1
    ("confidence", -0.1),       # under 0
    ("confidence", "høj"),      # ikke et tal
    ("severity", "fatal"),      # ikke i Literal
    ("severity", "Error"),      # stort bogstav
    ("severity", ""),
    ("evidence", "én streng"),  # skal være en liste
    ("evidence", None),
    ("service", None),
]

# Skal bestå (grænseværdier og tilladte varianter)
valid_cases = [
    ("confidence", 0),          # nedre grænse er inklusiv
    ("confidence", 1),          # øvre grænse er inklusiv
    ("confidence", "0.5"),      # Pydantic konverterer strengen
    ("evidence", []),           # tom liste er ok (f.eks. ved info)
    ("severity", "info"),
]

# service-validatoren: (input, forventet)
service_cases = [
    (" Nginx.service ", "nginx"),
    ("NGINX", "nginx"),
    ("postgresql@16-main.service", "postgresql@16-main"),  # validatoren fjerner ikke instans
    ("none", "none"),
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
