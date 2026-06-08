import numpy as np
import math
from typing import Optional


def check_overlap(x1, y1, w1, h1, x2, y2, w2, h2, min_spacing=0.0):
    half_w1, half_h1 = w1 / 2 + min_spacing / 2, h1 / 2 + min_spacing / 2
    half_w2, half_h2 = w2 / 2 + min_spacing / 2, h2 / 2 + min_spacing / 2
    dx = abs(x1 - x2)
    dy = abs(y1 - y2)
    overlap_x = (half_w1 + half_w2) - dx
    overlap_y = (half_h1 + half_h2) - dy
    if overlap_x > 0 and overlap_y > 0:
        return overlap_x * overlap_y
    return 0.0


def clamp_to_board(x, y, width, height, board_w, board_h):
    half_w, half_h = width / 2, height / 2
    x = max(half_w, min(board_w - half_w, x))
    y = max(half_h, min(board_h - half_h, y))
    return x, y


def snap_to_grid(x, y, grid_resolution):
    x = round(x / grid_resolution) * grid_resolution
    y = round(y / grid_resolution) * grid_resolution
    return x, y
