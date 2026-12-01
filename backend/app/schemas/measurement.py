from typing import Literal

InputUnit = Literal["cm", "inch", "unknown"]

from pydantic import BaseModel, Field

class UnitResolutionResponse(BaseModel):
    input_unit: InputUnit
    resolved_unit: Literal["cm", "inch"]
    inferred: bool
    notes: list[str] = Field(default_factory=list)
