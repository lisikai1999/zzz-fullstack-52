import numpy as np
import math
import random
from dataclasses import dataclass
from backend.algorithms.placement.force_directed import ComponentData
from backend.algorithms.placement.constraints import check_overlap, clamp_to_board, snap_to_grid


def compute_hpwl(components: list[ComponentData], nets: dict[int, list[int]], pin_offsets: dict) -> float:
    comp_map = {c.id: c for c in components}
    total = 0.0
    for net_id, comp_ids in nets.items():
        xs, ys = [], []
        for cid in comp_ids:
            if cid not in comp_map:
                continue
            c = comp_map[cid]
            offsets = pin_offsets.get((net_id, cid), (0.0, 0.0))
            xs.append(c.x + offsets[0])
            ys.append(c.y + offsets[1])
        if len(xs) >= 2:
            total += (max(xs) - min(xs)) + (max(ys) - min(ys))
    return total


def compute_overlap_penalty(components: list[ComponentData], min_spacing: float = 0.5) -> float:
    penalty = 0.0
    for i in range(len(components)):
        for j in range(i + 1, len(components)):
            c1, c2 = components[i], components[j]
            ov = check_overlap(c1.x, c1.y, c1.width, c1.height,
                               c2.x, c2.y, c2.width, c2.height, min_spacing)
            penalty += ov
    return penalty


def compute_boundary_penalty(components: list[ComponentData], board_w: float, board_h: float) -> float:
    penalty = 0.0
    for c in components:
        hw, hh = c.width / 2, c.height / 2
        if c.x - hw < 0:
            penalty += (hw - c.x) ** 2
        if c.x + hw > board_w:
            penalty += (c.x + hw - board_w) ** 2
        if c.y - hh < 0:
            penalty += (hh - c.y) ** 2
        if c.y + hh > board_h:
            penalty += (c.y + hh - board_h) ** 2
    return penalty


def cost_function(components, nets, pin_offsets, board_w, board_h,
                  w_wire=1.0, w_overlap=100.0, w_boundary=100.0):
    wirelength = compute_hpwl(components, nets, pin_offsets)
    overlap = compute_overlap_penalty(components)
    boundary = compute_boundary_penalty(components, board_w, board_h)
    return w_wire * wirelength + w_overlap * overlap + w_boundary * boundary


def simulated_annealing_placement(
    components: list[ComponentData],
    nets: dict[int, list[int]],
    pin_offsets: dict,
    board_width: float,
    board_height: float,
    iterations: int = 5000,
    temperature_start: float = 100.0,
    temperature_end: float = 0.1,
    cooling_rate: float = 0.995,
    grid_resolution: float = 0.254,
    respect_locked: bool = True,
) -> tuple[list[ComponentData], dict]:
    if not components:
        return components, {"wirelength": 0, "overlaps": 0}

    unlocked = [i for i, c in enumerate(components) if not (respect_locked and c.is_locked)]
    if not unlocked:
        return components, {"wirelength": compute_hpwl(components, nets, pin_offsets), "overlaps": 0}

    current_cost = cost_function(components, nets, pin_offsets, board_width, board_height)
    best_cost = current_cost
    best_state = [(c.x, c.y, c.width, c.height) for c in components]

    temperature = temperature_start
    max_displacement = max(board_width, board_height) * 0.3

    for iteration in range(iterations):
        if temperature < temperature_end:
            break

        move_type = random.random()
        idx = random.choice(unlocked)
        comp = components[idx]

        old_x, old_y = comp.x, comp.y
        old_w, old_h = comp.width, comp.height
        rotated = False
        swapped = False
        idx2 = -1

        if move_type < 0.5:
            displacement_scale = temperature / temperature_start * max_displacement
            dx = random.gauss(0, displacement_scale)
            dy = random.gauss(0, displacement_scale)
            comp.x += dx
            comp.y += dy
            comp.x, comp.y = clamp_to_board(comp.x, comp.y, comp.width, comp.height, board_width, board_height)
        elif move_type < 0.8 and len(unlocked) > 1:
            idx2 = random.choice(unlocked)
            while idx2 == idx:
                idx2 = random.choice(unlocked)
            comp2 = components[idx2]
            comp.x, comp2.x = comp2.x, comp.x
            comp.y, comp2.y = comp2.y, comp.y
            swapped = True
        else:
            comp.width, comp.height = comp.height, comp.width
            rotated = True
            for key in list(pin_offsets.keys()):
                if key[1] == comp.id:
                    ox, oy = pin_offsets[key]
                    pin_offsets[key] = (-oy, ox)
            comp.x, comp.y = clamp_to_board(comp.x, comp.y, comp.width, comp.height, board_width, board_height)

        new_cost = cost_function(components, nets, pin_offsets, board_width, board_height)
        delta = new_cost - current_cost

        if delta < 0 or random.random() < math.exp(-delta / temperature):
            current_cost = new_cost
            if new_cost < best_cost:
                best_cost = new_cost
                best_state = [(c.x, c.y, c.width, c.height) for c in components]
        else:
            if rotated:
                comp.width, comp.height = old_w, old_h
                for key in list(pin_offsets.keys()):
                    if key[1] == comp.id:
                        ox, oy = pin_offsets[key]
                        pin_offsets[key] = (oy, -ox)
                comp.x, comp.y = old_x, old_y
            elif swapped:
                comp2 = components[idx2]
                comp.x, comp2.x = comp2.x, comp.x
                comp.y, comp2.y = comp2.y, comp.y
            else:
                comp.x, comp.y = old_x, old_y

        temperature *= cooling_rate

    for i, (bx, by, bw, bh) in enumerate(best_state):
        components[i].x = bx
        components[i].y = by
        components[i].width = bw
        components[i].height = bh

    for comp in components:
        if not (respect_locked and comp.is_locked):
            comp.x, comp.y = snap_to_grid(comp.x, comp.y, grid_resolution)
            comp.x, comp.y = clamp_to_board(comp.x, comp.y, comp.width, comp.height, board_width, board_height)

    final_wirelength = compute_hpwl(components, nets, pin_offsets)
    final_overlaps = compute_overlap_penalty(components)

    return components, {
        "wirelength": round(final_wirelength, 2),
        "overlap_area": round(final_overlaps, 4),
        "iterations_run": iterations,
        "final_temperature": round(temperature, 4),
    }
