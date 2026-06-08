import numpy as np
from dataclasses import dataclass, field


EMPTY = 0
BLOCKED = 1
PAD = 2
TRACE = 3
VIA = 4


@dataclass
class PadInfo:
    x: int
    y: int
    layer: int
    net_id: int
    component_id: int
    pin_number: int


class RoutingGrid:
    def __init__(self, board_width_mm: float, board_height_mm: float, num_layers: int, resolution_mm: float):
        self.resolution = resolution_mm
        self.cols = int(np.ceil(board_width_mm / resolution_mm))
        self.rows = int(np.ceil(board_height_mm / resolution_mm))
        self.num_layers = num_layers
        self.grid = np.zeros((num_layers, self.rows, self.cols), dtype=np.uint8)
        self.net_owner = np.full((num_layers, self.rows, self.cols), -1, dtype=np.int32)
        self.pads: list[PadInfo] = []
        self.congestion = np.zeros((self.rows, self.cols), dtype=np.float32)

    def mm_to_grid(self, x_mm: float, y_mm: float) -> tuple[int, int]:
        gx = int(round(x_mm / self.resolution))
        gy = int(round(y_mm / self.resolution))
        gx = max(0, min(self.cols - 1, gx))
        gy = max(0, min(self.rows - 1, gy))
        return gx, gy

    def grid_to_mm(self, gx: int, gy: int) -> tuple[float, float]:
        return gx * self.resolution, gy * self.resolution

    def in_bounds(self, x: int, y: int, layer: int) -> bool:
        return 0 <= x < self.cols and 0 <= y < self.rows and 0 <= layer < self.num_layers

    def is_available(self, x: int, y: int, layer: int, net_id: int) -> bool:
        if not self.in_bounds(x, y, layer):
            return False
        cell = self.grid[layer, y, x]
        if cell == EMPTY or cell == PAD:
            return True
        if cell == TRACE or cell == VIA:
            return self.net_owner[layer, y, x] == net_id
        return False

    def mark_blocked_rect(self, x_mm: float, y_mm: float, width_mm: float, height_mm: float, layer: int):
        x1, y1 = self.mm_to_grid(x_mm - width_mm / 2, y_mm - height_mm / 2)
        x2, y2 = self.mm_to_grid(x_mm + width_mm / 2, y_mm + height_mm / 2)
        for gy in range(max(0, y1), min(self.rows, y2 + 1)):
            for gx in range(max(0, x1), min(self.cols, x2 + 1)):
                if self.grid[layer, gy, gx] == EMPTY:
                    self.grid[layer, gy, gx] = BLOCKED

    def mark_pad(self, x_mm: float, y_mm: float, layer: int, net_id: int, component_id: int, pin_number: int):
        gx, gy = self.mm_to_grid(x_mm, y_mm)
        if self.in_bounds(gx, gy, layer):
            self.grid[layer, gy, gx] = PAD
            self.net_owner[layer, gy, gx] = net_id
            self.pads.append(PadInfo(x=gx, y=gy, layer=layer, net_id=net_id,
                                     component_id=component_id, pin_number=pin_number))

    def mark_trace(self, x: int, y: int, layer: int, net_id: int):
        if self.in_bounds(x, y, layer):
            self.grid[layer, y, x] = TRACE
            self.net_owner[layer, y, x] = net_id

    def mark_via(self, x: int, y: int, from_layer: int, to_layer: int, net_id: int):
        for l in range(min(from_layer, to_layer), max(from_layer, to_layer) + 1):
            if self.in_bounds(x, y, l):
                self.grid[l, y, x] = VIA
                self.net_owner[l, y, x] = net_id

    def clear_net(self, net_id: int):
        mask = self.net_owner == net_id
        trace_or_via = (self.grid == TRACE) | (self.grid == VIA)
        clear_mask = mask & trace_or_via
        self.grid[clear_mask] = EMPTY
        self.net_owner[clear_mask] = -1

    def get_pads_for_net(self, net_id: int) -> list[PadInfo]:
        return [p for p in self.pads if p.net_id == net_id]

    def check_spacing(self, x: int, y: int, layer: int, net_id: int, spacing_cells: int) -> bool:
        for dy in range(-spacing_cells, spacing_cells + 1):
            for dx in range(-spacing_cells, spacing_cells + 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if not self.in_bounds(nx, ny, layer):
                    continue
                owner = self.net_owner[layer, ny, nx]
                if owner != -1 and owner != net_id:
                    cell = self.grid[layer, ny, nx]
                    if cell == TRACE or cell == VIA:
                        return False
        return True
