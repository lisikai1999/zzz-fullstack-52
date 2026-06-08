from pydantic import BaseModel
from typing import Optional


class ComponentCreate(BaseModel):
    reference: str
    footprint_name: str
    x_mm: float = 0.0
    y_mm: float = 0.0
    rotation_deg: float = 0.0
    layer: int = 0


class ComponentUpdate(BaseModel):
    x_mm: Optional[float] = None
    y_mm: Optional[float] = None
    rotation_deg: Optional[float] = None
    layer: Optional[int] = None
    is_locked: Optional[bool] = None


class PinResponse(BaseModel):
    pin_number: int
    name: str
    x_offset_mm: float
    y_offset_mm: float

    class Config:
        from_attributes = True


class ComponentResponse(BaseModel):
    id: int
    reference: str
    footprint_name: str
    footprint_id: int
    width_mm: float
    height_mm: float
    x_mm: float
    y_mm: float
    rotation_deg: float
    layer: int
    is_locked: bool
    pins: list[PinResponse] = []

    class Config:
        from_attributes = True
