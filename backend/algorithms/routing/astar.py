import heapq
from dataclasses import dataclass
from typing import Optional
from backend.algorithms.routing.grid import RoutingGrid, PadInfo


@dataclass
class PathNode:
    x: int
    y: int
    layer: int

    def __hash__(self):
        return hash((self.x, self.y, self.layer))

    def __eq__(self, other):
        return self.x == other.x and self.y == other.y and self.layer == other.layer


@dataclass
class RouteResult:
    path: list[PathNode]
    vias: list[tuple[int, int, int, int]]
    success: bool


def manhattan_distance(n1: PathNode, n2: PathNode) -> float:
    return abs(n1.x - n2.x) + abs(n1.y - n2.y)


def heuristic(node: PathNode, targets: list[PathNode], via_cost: float) -> float:
    if not targets:
        return 0
    return min(
        manhattan_distance(node, t) + via_cost * abs(node.layer - t.layer)
        for t in targets
    )


def astar_route_single(
    grid: RoutingGrid,
    start: PathNode,
    targets: set[tuple[int, int, int]],
    net_id: int,
    via_cost: float = 50.0,
    bend_cost: float = 5.0,
    congestion_weight: float = 2.0,
    spacing_cells: int = 1,
    layer_pref_penalty: float = 3.0,
) -> Optional[RouteResult]:
    target_nodes = [PathNode(x, y, l) for x, y, l in targets]

    open_set: list[tuple[float, int, PathNode, Optional[tuple[int, int]]]] = []
    counter = 0
    h = heuristic(start, target_nodes, via_cost)
    heapq.heappush(open_set, (h, counter, start, None))
    counter += 1

    g_score: dict[tuple[int, int, int], float] = {(start.x, start.y, start.layer): 0}
    came_from: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    direction_at: dict[tuple[int, int, int], Optional[tuple[int, int]]] = {(start.x, start.y, start.layer): None}

    directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]

    while open_set:
        f, _, current, prev_dir = heapq.heappop(open_set)
        ck = (current.x, current.y, current.layer)

        if ck in targets:
            path = _reconstruct_path(came_from, ck, (start.x, start.y, start.layer))
            vias = _extract_vias(path)
            return RouteResult(path=[PathNode(*p) for p in path], vias=vias, success=True)

        current_g = g_score.get(ck, float('inf'))

        for dx, dy in directions:
            nx, ny = current.x + dx, current.y + dy
            nl = current.layer
            nk = (nx, ny, nl)

            if not grid.is_available(nx, ny, nl, net_id):
                continue

            if not grid.check_spacing(nx, ny, nl, net_id, spacing_cells):
                continue

            move_cost = 1.0

            new_dir = (dx, dy)
            if prev_dir is not None and new_dir != prev_dir:
                move_cost += bend_cost

            if nl % 2 == 0 and dy != 0:
                move_cost += layer_pref_penalty
            elif nl % 2 == 1 and dx != 0:
                move_cost += layer_pref_penalty

            local_congestion = float(grid.congestion[ny, nx])
            move_cost += congestion_weight * local_congestion

            new_g = current_g + move_cost
            if new_g < g_score.get(nk, float('inf')):
                g_score[nk] = new_g
                came_from[nk] = ck
                direction_at[nk] = new_dir
                h = heuristic(PathNode(nx, ny, nl), target_nodes, via_cost)
                heapq.heappush(open_set, (new_g + h, counter, PathNode(nx, ny, nl), new_dir))
                counter += 1

        for dl in [-1, 1]:
            nl = current.layer + dl
            if not grid.in_bounds(current.x, current.y, nl):
                continue
            nk = (current.x, current.y, nl)

            if not grid.is_available(current.x, current.y, nl, net_id):
                continue

            new_g = current_g + via_cost
            if new_g < g_score.get(nk, float('inf')):
                g_score[nk] = new_g
                came_from[nk] = ck
                direction_at[nk] = None
                h = heuristic(PathNode(current.x, current.y, nl), target_nodes, via_cost)
                heapq.heappush(open_set, (new_g + h, counter, PathNode(current.x, current.y, nl), None))
                counter += 1

    return RouteResult(path=[], vias=[], success=False)


def astar_route_net(
    grid: RoutingGrid,
    net_id: int,
    via_cost: float = 50.0,
    bend_cost: float = 5.0,
    congestion_weight: float = 2.0,
    spacing_cells: int = 1,
    layer_pref_penalty: float = 3.0,
) -> RouteResult:
    pads = grid.get_pads_for_net(net_id)
    if len(pads) < 2:
        return RouteResult(path=[], vias=[], success=len(pads) <= 1)

    tree_points: set[tuple[int, int, int]] = set()
    first_pad = pads[0]
    tree_points.add((first_pad.x, first_pad.y, first_pad.layer))

    remaining_pads = list(pads[1:])
    full_path: list[PathNode] = []
    all_vias: list[tuple[int, int, int, int]] = []

    while remaining_pads:
        best_pad = None
        best_dist = float('inf')
        for pad in remaining_pads:
            for tx, ty, tl in tree_points:
                d = abs(pad.x - tx) + abs(pad.y - ty) + abs(pad.layer - tl) * 5
                if d < best_dist:
                    best_dist = d
                    best_pad = pad

        if best_pad is None:
            break

        remaining_pads.remove(best_pad)
        start = PathNode(best_pad.x, best_pad.y, best_pad.layer)

        result = astar_route_single(
            grid, start, tree_points, net_id,
            via_cost, bend_cost, congestion_weight, spacing_cells, layer_pref_penalty
        )

        if not result.success:
            return RouteResult(path=full_path, vias=all_vias, success=False)

        for node in result.path:
            tree_points.add((node.x, node.y, node.layer))
            grid.mark_trace(node.x, node.y, node.layer, net_id)

        for via in result.vias:
            grid.mark_via(via[0], via[1], via[2], via[3], net_id)

        full_path.extend(result.path)
        all_vias.extend(result.vias)

    return RouteResult(path=full_path, vias=all_vias, success=True)


def _reconstruct_path(came_from, end, start):
    path = [end]
    current = end
    while current != start:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def _extract_vias(path: list[tuple[int, int, int]]) -> list[tuple[int, int, int, int]]:
    vias = []
    for i in range(1, len(path)):
        if path[i][0] == path[i-1][0] and path[i][1] == path[i-1][1] and path[i][2] != path[i-1][2]:
            vias.append((path[i][0], path[i][1], path[i-1][2], path[i][2]))
    return vias
