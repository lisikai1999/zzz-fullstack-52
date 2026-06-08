import math
from typing import Optional


def point_to_segment_distance(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / length_sq))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def segment_to_segment_distance(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2) -> float:
    if _segments_intersect(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2):
        return 0.0
    d1 = point_to_segment_distance(ax1, ay1, bx1, by1, bx2, by2)
    d2 = point_to_segment_distance(ax2, ay2, bx1, by1, bx2, by2)
    d3 = point_to_segment_distance(bx1, by1, ax1, ay1, ax2, ay2)
    d4 = point_to_segment_distance(bx2, by2, ax1, ay1, ax2, ay2)
    return min(d1, d2, d3, d4)


def _segments_intersect(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2) -> bool:
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    d1 = cross((bx1, by1), (bx2, by2), (ax1, ay1))
    d2 = cross((bx1, by1), (bx2, by2), (ax2, ay2))
    d3 = cross((ax1, ay1), (ax2, ay2), (bx1, by1))
    d4 = cross((ax1, ay1), (ax2, ay2), (bx2, by2))

    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and \
       ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return True

    if d1 == 0 and _on_segment(bx1, by1, bx2, by2, ax1, ay1):
        return True
    if d2 == 0 and _on_segment(bx1, by1, bx2, by2, ax2, ay2):
        return True
    if d3 == 0 and _on_segment(ax1, ay1, ax2, ay2, bx1, by1):
        return True
    if d4 == 0 and _on_segment(ax1, ay1, ax2, ay2, bx2, by2):
        return True

    return False


def _on_segment(px, py, qx, qy, rx, ry) -> bool:
    return (min(px, qx) <= rx <= max(px, qx) and
            min(py, qy) <= ry <= max(py, qy))


def bbox_overlap(x1, y1, w1, h1, x2, y2, w2, h2) -> bool:
    left1, right1 = x1 - w1/2, x1 + w1/2
    top1, bottom1 = y1 - h1/2, y1 + h1/2
    left2, right2 = x2 - w2/2, x2 + w2/2
    top2, bottom2 = y2 - h2/2, y2 + h2/2
    return not (right1 < left2 or right2 < left1 or bottom1 < top2 or bottom2 < top1)


def midpoint_of_segment(x1, y1, x2, y2) -> tuple[float, float]:
    return (x1 + x2) / 2, (y1 + y2) / 2
