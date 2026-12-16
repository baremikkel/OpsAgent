from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LogAnalysis(BaseModel):
    severity: Literal[
        "info",
        "warning",
        "error",
        "critical"]
    service: str
    probable_cause: str
    evidence: list[str] = Field(
        description=(
            "Korte, ordrette uddrag fra loggen, der viser årsagen. "
            "Kopiér teksten præcist uden at oversætte den. "
            "Tom liste, hvis severity er info."
        )
    )
    suggested_fix: str
    confidence: float = Field(ge=0, le=1)

    @field_validator("service")
    @classmethod
    def clean_service(cls, value: str) -> str:
        """Lowercase og uden .service, uanset hvordan modellen skriver navnet."""
        return value.strip().lower().removesuffix(".service")
