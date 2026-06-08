from pydantic import BaseModel
from typing import Optional


class PlacementParams(BaseModel):
    algorithm: str = "simulated_annealing"
    iterations: int = 5000
    temperature_start: float = 100.0
    temperature_end: float = 0.1
    cooling_rate: float = 0.995
    respect_locked: bool = True


class PlacementResult(BaseModel):
    components: list[dict]
    metrics: dict


class RoutingParams(BaseModel):
    algorithm: str = "astar"
    max_rip_reroute_iterations: int = 10
    via_cost: float = 50.0
    bend_cost: float = 5.0
    congestion_weight: float = 2.0
    net_order_strategy: str = "shortest_first"


class TraceSegmentResponse(BaseModel):
    segment_order: int
    x1_mm: float
    y1_mm: float
    x2_mm: float
    y2_mm: float


class ViaResponse(BaseModel):
    x_mm: float
    y_mm: float
    diameter_mm: float
    drill_mm: float
    from_layer: int
    to_layer: int


class TraceResponse(BaseModel):
    id: int
    net_id: int
    net_name: str
    layer: int
    width_mm: float
    segments: list[TraceSegmentResponse] = []
    vias: list[ViaResponse] = []

    class Config:
        from_attributes = True


class RoutingResult(BaseModel):
    traces: list[TraceResponse]
    vias: list[ViaResponse]
    stats: dict
