from pydantic import BaseModel, Field
from typing import Literal

class LogAnalysis(BaseModel):
    severity: Literal[
        "info",
        "warning",
        "error",
        "critical"]
    service: str
    probable_cause: str
    suggested_fix: str
    confidence: float = Field(ge=0, le=1)
