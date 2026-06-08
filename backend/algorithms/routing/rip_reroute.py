import numpy as np
from dataclasses import dataclass
from backend.algorithms.routing.grid import RoutingGrid, TRACE, VIA
from backend.algorithms.routing.astar import astar_route_net, RouteResult, PathNode


@dataclass
class NetRoutingInfo:
    net_id: int
    hpwl: float
    pin_count: int
    is_power: bool = False


def compute_hpwl_for_net(grid: RoutingGrid, net_id: int) -> float:
    pads = grid.get_pads_for_net(net_id)
    if len(pads) < 2:
        return 0.0
    xs = [p.x for p in pads]
    ys = [p.y for p in pads]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def order_nets(grid: RoutingGrid, net_ids: list[int], strategy: str = "shortest_first") -> list[int]:
    net_infos = []
    for nid in net_ids:
        pads = grid.get_pads_for_net(nid)
        hpwl = compute_hpwl_for_net(grid, nid)
        net_infos.append(NetRoutingInfo(net_id=nid, hpwl=hpwl, pin_count=len(pads)))

    if strategy == "shortest_first":
        net_infos.sort(key=lambda n: n.hpwl)
    elif strategy == "most_pins_first":
        net_infos.sort(key=lambda n: -n.pin_count)

    return [n.net_id for n in net_infos]


def rip_up_and_reroute(
    grid: RoutingGrid,
    net_ids: list[int],
    via_cost: float = 50.0,
    bend_cost: float = 5.0,
    congestion_weight: float = 2.0,
    spacing_cells: int = 1,
    layer_pref_penalty: float = 3.0,
    max_iterations: int = 10,
    net_order_strategy: str = "shortest_first",
) -> dict[int, RouteResult]:
    ordered_nets = order_nets(grid, net_ids, net_order_strategy)

    results: dict[int, RouteResult] = {}
    failed_nets: list[int] = []
    ripup_count: dict[int, int] = {nid: 0 for nid in ordered_nets}
    ripup_limit = 3

    for net_id in ordered_nets:
        result = astar_route_net(grid, net_id, via_cost, bend_cost, congestion_weight, spacing_cells, layer_pref_penalty)
        results[net_id] = result
        if not result.success:
            failed_nets.append(net_id)

    if failed_nets:
        _rebuild_congestion(grid)

    for iteration in range(max_iterations):
        if not failed_nets:
            break

        still_failed = []
        for failed_net in failed_nets:
            resolved = False
            blockers = _identify_blockers(grid, failed_net)

            for blocker_id in blockers:
                if ripup_count[blocker_id] >= ripup_limit:
                    continue
                if blocker_id not in results or not results[blocker_id].success:
                    continue

                grid.clear_net(blocker_id)
                grid.clear_net(failed_net)

                new_result = astar_route_net(grid, failed_net, via_cost, bend_cost,
                                             congestion_weight, spacing_cells, layer_pref_penalty)

                if new_result.success:
                    results[failed_net] = new_result
                    blocker_result = astar_route_net(grid, blocker_id, via_cost, bend_cost,
                                                    congestion_weight, spacing_cells, layer_pref_penalty)
                    if blocker_result.success:
                        results[blocker_id] = blocker_result
                        ripup_count[blocker_id] += 1
                        resolved = True
                        break
                    else:
                        grid.clear_net(failed_net)
                        grid.clear_net(blocker_id)
                        _restore_net(grid, blocker_id, results[blocker_id])
                        results[failed_net] = RouteResult(path=[], vias=[], success=False)
                        ripup_count[blocker_id] += 1
                else:
                    _restore_net(grid, blocker_id, results[blocker_id])
                    results[failed_net] = RouteResult(path=[], vias=[], success=False)

            if not resolved:
                still_failed.append(failed_net)

        failed_nets = still_failed

        _rebuild_congestion(grid, failed_nets)

    return results


def _rebuild_congestion(grid: RoutingGrid, failed_nets: list[int] | None = None):
    """Rebuild congestion map from actual grid occupancy using a box-blur of trace density."""
    grid.congestion[:] = 0

    occupancy = np.zeros((grid.rows, grid.cols), dtype=np.float32)
    for layer in range(grid.num_layers):
        occupancy += (grid.grid[layer] == TRACE).astype(np.float32)
        occupancy += (grid.grid[layer] == VIA).astype(np.float32) * 2.0

    kernel_size = 5
    pad_w = kernel_size // 2
    padded = np.pad(occupancy, pad_w, mode='constant', constant_values=0)
    for dy in range(kernel_size):
        for dx in range(kernel_size):
            grid.congestion += padded[dy:dy + grid.rows, dx:dx + grid.cols]
    grid.congestion /= (kernel_size * kernel_size)

    if failed_nets:
        for nid in failed_nets:
            pads = grid.get_pads_for_net(nid)
            for pad in pads:
                for dy in range(-3, 4):
                    for dx in range(-3, 4):
                        ny, nx = pad.y + dy, pad.x + dx
                        if 0 <= ny < grid.rows and 0 <= nx < grid.cols:
                            grid.congestion[ny, nx] += 1.0


def _identify_blockers(grid: RoutingGrid, net_id: int) -> list[int]:
    pads = grid.get_pads_for_net(net_id)
    if len(pads) < 2:
        return []

    blocker_set: set[int] = set()
    for pad in pads:
        for dy in range(-10, 11):
            for dx in range(-10, 11):
                nx, ny = pad.x + dx, pad.y + dy
                for layer in range(grid.num_layers):
                    if grid.in_bounds(nx, ny, layer):
                        owner = int(grid.net_owner[layer, ny, nx])
                        if owner != -1 and owner != net_id:
                            blocker_set.add(owner)

    return list(blocker_set)


def _restore_net(grid: RoutingGrid, net_id: int, result: RouteResult):
    for node in result.path:
        grid.mark_trace(node.x, node.y, node.layer, net_id)
    for via in result.vias:
        grid.mark_via(via[0], via[1], via[2], via[3], net_id)
