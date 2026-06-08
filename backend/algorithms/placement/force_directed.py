import numpy as np
from dataclasses import dataclass


@dataclass
class ComponentData:
    id: int
    x: float
    y: float
    width: float
    height: float
    is_locked: bool
    net_ids: list[int]


def force_directed_placement(
    components: list[ComponentData],
    nets: dict[int, list[int]],
    board_width: float,
    board_height: float,
    iterations: int = 500,
    k_attract: float = 0.1,
    k_repel: float = 1000.0,
    k_boundary: float = 2.0,
    damping: float = 0.85,
    dt: float = 0.1,
) -> list[ComponentData]:
    n = len(components)
    if n == 0:
        return components

    positions = np.array([[c.x, c.y] for c in components], dtype=np.float64)
    velocities = np.zeros((n, 2), dtype=np.float64)
    widths = np.array([c.width for c in components])
    heights = np.array([c.height for c in components])
    locked = np.array([c.is_locked for c in components])

    comp_index = {c.id: i for i, c in enumerate(components)}

    for _ in range(iterations):
        forces = np.zeros((n, 2), dtype=np.float64)

        for net_id, comp_ids in nets.items():
            indices = [comp_index[cid] for cid in comp_ids if cid in comp_index]
            if len(indices) < 2:
                continue
            net_positions = positions[indices]
            centroid = net_positions.mean(axis=0)
            strength = k_attract / len(indices)
            for idx in indices:
                if not locked[idx]:
                    forces[idx] += strength * (centroid - positions[idx])

        for i in range(n):
            for j in range(i + 1, n):
                diff = positions[j] - positions[i]
                dist = np.linalg.norm(diff)
                if dist < 0.01:
                    diff = np.random.randn(2) * 0.1
                    dist = np.linalg.norm(diff)

                direction = diff / dist
                half_w_sum = (widths[i] + widths[j]) / 2
                half_h_sum = (heights[i] + heights[j]) / 2
                min_dist = np.sqrt(half_w_sum**2 + half_h_sum**2)

                if dist < min_dist:
                    repel_force = k_repel * (min_dist - dist) / min_dist * direction
                    if not locked[i]:
                        forces[i] -= repel_force
                    if not locked[j]:
                        forces[j] += repel_force
                else:
                    coulomb = 500.0 / (dist**2) * direction
                    if not locked[i]:
                        forces[i] -= coulomb
                    if not locked[j]:
                        forces[j] += coulomb

        for i in range(n):
            if locked[i]:
                continue
            x, y = positions[i]
            hw, hh = widths[i] / 2, heights[i] / 2
            if x - hw < 0:
                forces[i, 0] += k_boundary * (hw - x)
            if x + hw > board_width:
                forces[i, 0] -= k_boundary * (x + hw - board_width)
            if y - hh < 0:
                forces[i, 1] += k_boundary * (hh - y)
            if y + hh > board_height:
                forces[i, 1] -= k_boundary * (y + hh - board_height)

        velocities = damping * (velocities + dt * forces)
        for i in range(n):
            if not locked[i]:
                positions[i] += dt * velocities[i]
                positions[i, 0] = max(widths[i] / 2, min(board_width - widths[i] / 2, positions[i, 0]))
                positions[i, 1] = max(heights[i] / 2, min(board_height - heights[i] / 2, positions[i, 1]))

        if np.max(np.abs(velocities)) < 0.01:
            break

    for i, comp in enumerate(components):
        if not comp.is_locked:
            comp.x = float(positions[i, 0])
            comp.y = float(positions[i, 1])

    return components
