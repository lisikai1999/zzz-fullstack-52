from pydantic import BaseModel
from typing import Optional


class DRCViolationResponse(BaseModel):
    id: int
    violation_type: str
    severity: str
    message: str
    x_mm: Optional[float] = None
    y_mm: Optional[float] = None
    entity1_type: Optional[str] = None
    entity1_id: Optional[int] = None
    entity2_type: Optional[str] = None
    entity2_id: Optional[int] = None

    class Config:
        from_attributes = True


class DRCResult(BaseModel):
    violations: list[DRCViolationResponse]
    summary: dict
