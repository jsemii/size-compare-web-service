from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.measurement import InputUnit, UnitResolutionResponse
from app.schemas.category import Category, UpdateCategory

class GarmentCreate(BaseModel):
    name: str
    category: Category
    total_length_cm: Decimal | None = None
    shoulder_cm: Decimal | None = None
    chest_cm: Decimal | None = None
    sleeve_cm: Decimal | None = None
    waist_cm: Decimal | None = None
    hip_cm: Decimal | None = None
    photo_key: str | None = None
    input_unit: InputUnit = "cm"

class GarmentUpdate(BaseModel):
    name: str | None = None
    category: UpdateCategory = None
    total_length_cm: Decimal | None = None
    shoulder_cm: Decimal | None = None
    chest_cm: Decimal | None = None
    sleeve_cm: Decimal | None = None
    waist_cm: Decimal | None = None
    hip_cm: Decimal | None = None
    photo_key: str | None = None

class GarmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    name: str
    category: str | None = None
    total_length_cm: Decimal | None = None
    shoulder_cm: Decimal | None = None
    chest_cm: Decimal | None = None
    sleeve_cm: Decimal | None = None
    waist_cm: Decimal | None = None
    hip_cm: Decimal | None = None
    photo_key: str | None = None
    photo_url: str | None = None
    created_at: datetime
    unit_resolution: UnitResolutionResponse | None = None
