from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ProjectCreate(BaseModel):
    name: str
    description: str = ""
    board_width_mm: float = 100.0
    board_height_mm: float = 100.0
    num_layers: int = 2
    grid_resolution_mm: float = 0.254


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    board_width_mm: Optional[float] = None
    board_height_mm: Optional[float] = None
    num_layers: Optional[int] = None
    grid_resolution_mm: Optional[float] = None


class DesignRuleResponse(BaseModel):
    min_trace_width_mm: float
    min_trace_spacing_mm: float
    min_via_diameter_mm: float
    min_via_drill_mm: float
    min_pad_spacing_mm: float
    min_component_spacing_mm: float


class DesignRuleUpdate(BaseModel):
    min_trace_width_mm: Optional[float] = None
    min_trace_spacing_mm: Optional[float] = None
    min_via_diameter_mm: Optional[float] = None
    min_via_drill_mm: Optional[float] = None
    min_pad_spacing_mm: Optional[float] = None
    min_component_spacing_mm: Optional[float] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str
    board_width_mm: float
    board_height_mm: float
    num_layers: int
    grid_resolution_mm: float
    design_rules: Optional[DesignRuleResponse] = None

    class Config:
        from_attributes = True
