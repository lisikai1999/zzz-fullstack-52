import asyncio
import math
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload

from backend.database.connection import get_db
from backend.database.models import (
    Project, Component, Net, NetPin, Trace, TraceSegment, Via, Footprint, FootprintPin
)
from backend.schemas.routing import RoutingParams, RoutingResult, TraceResponse, TraceSegmentResponse, ViaResponse
from backend.algorithms.routing.grid import RoutingGrid
from backend.algorithms.routing.rip_reroute import rip_up_and_reroute

router = APIRouter()


@router.post("/auto", response_model=RoutingResult)
async def auto_routing(project_id: int, params: RoutingParams, db: AsyncSession = Depends(get_db)):
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    comp_result = await db.execute(
        select(Component).where(Component.project_id == project_id)
        .options(selectinload(Component.footprint).selectinload(Footprint.pins))
        .options(selectinload(Component.net_pins))
    )
    components = comp_result.scalars().all()

    net_result = await db.execute(
        select(Net).where(Net.project_id == project_id)
        .options(selectinload(Net.pins))
    )
    nets = net_result.scalars().all()

    if not nets:
        raise HTTPException(status_code=400, detail="No nets to route")

    await db.execute(delete(Trace).where(Trace.net_id.in_([n.id for n in nets])))
    await db.flush()

    spacing_cells = max(1, int(math.ceil(0.2 / project.grid_resolution_mm)))

    def run_routing():
        grid = RoutingGrid(
            project.board_width_mm, project.board_height_mm,
            project.num_layers, project.grid_resolution_mm
        )

        for comp in components:
            grid.mark_blocked_rect(comp.x_mm, comp.y_mm, comp.footprint.width_mm, comp.footprint.height_mm, comp.layer)
            for fp_pin in comp.footprint.pins:
                pin_x = comp.x_mm + fp_pin.x_offset_mm
                pin_y = comp.y_mm + fp_pin.y_offset_mm
                net_pin = next((np for np in comp.net_pins if np.pin_number == fp_pin.pin_number), None)
                if net_pin:
                    grid.mark_pad(pin_x, pin_y, comp.layer, net_pin.net_id, comp.id, fp_pin.pin_number)

        net_ids = [n.id for n in nets if len(n.pins) >= 2]

        results = rip_up_and_reroute(
            grid, net_ids,
            via_cost=params.via_cost,
            bend_cost=params.bend_cost,
            congestion_weight=params.congestion_weight,
            spacing_cells=spacing_cells,
            max_iterations=params.max_rip_reroute_iterations,
            net_order_strategy=params.net_order_strategy,
        )

        return grid, results

    loop = asyncio.get_event_loop()
    grid, route_results = await loop.run_in_executor(None, run_routing)

    net_name_map = {n.id: n.name for n in nets}
    all_traces = []
    all_vias = []
    routed_count = 0
    total_via_count = 0

    for net_id, result in route_results.items():
        if not result.success or not result.path:
            continue
        routed_count += 1

        layer_segments: dict[int, list] = {}
        prev_node = result.path[0]
        for node in result.path[1:]:
            if node.layer == prev_node.layer:
                layer_segments.setdefault(node.layer, []).append(
                    (prev_node.x, prev_node.y, node.x, node.y)
                )
            prev_node = node

        for layer, segments in layer_segments.items():
            trace = Trace(net_id=net_id, layer=layer, width_mm=0.2)
            db.add(trace)
            await db.flush()

            for order, (gx1, gy1, gx2, gy2) in enumerate(segments):
                x1, y1 = grid.grid_to_mm(gx1, gy1)
                x2, y2 = grid.grid_to_mm(gx2, gy2)
                seg = TraceSegment(trace_id=trace.id, segment_order=order,
                                   x1_mm=x1, y1_mm=y1, x2_mm=x2, y2_mm=y2)
                db.add(seg)

            seg_responses = [
                TraceSegmentResponse(segment_order=i, x1_mm=grid.grid_to_mm(s[0], s[1])[0],
                                     y1_mm=grid.grid_to_mm(s[0], s[1])[1],
                                     x2_mm=grid.grid_to_mm(s[2], s[3])[0],
                                     y2_mm=grid.grid_to_mm(s[2], s[3])[1])
                for i, s in enumerate(segments)
            ]
            all_traces.append(TraceResponse(
                id=trace.id, net_id=net_id, net_name=net_name_map.get(net_id, ""),
                layer=layer, width_mm=0.2, segments=seg_responses, vias=[]
            ))

        for vx, vy, from_l, to_l in result.vias:
            x_mm, y_mm = grid.grid_to_mm(vx, vy)
            if layer_segments:
                first_trace_id = all_traces[-1].id if all_traces else None
                via_obj = Via(trace_id=first_trace_id or 0, x_mm=x_mm, y_mm=y_mm,
                              diameter_mm=0.6, drill_mm=0.3, from_layer=from_l, to_layer=to_l)
                db.add(via_obj)
            total_via_count += 1
            all_vias.append(ViaResponse(x_mm=x_mm, y_mm=y_mm, diameter_mm=0.6,
                                         drill_mm=0.3, from_layer=from_l, to_layer=to_l))

    await db.commit()

    total_nets = len([n for n in nets if len(n.pins) >= 2])
    stats = {
        "total_nets": total_nets,
        "routed_nets": routed_count,
        "failed_nets": total_nets - routed_count,
        "completion_pct": round(routed_count / max(total_nets, 1) * 100, 1),
        "total_vias": total_via_count,
    }

    return RoutingResult(traces=all_traces, vias=all_vias, stats=stats)


@router.delete("/clear")
async def clear_routing(project_id: int, db: AsyncSession = Depends(get_db)):
    net_result = await db.execute(select(Net).where(Net.project_id == project_id))
    nets = net_result.scalars().all()
    if nets:
        await db.execute(delete(Trace).where(Trace.net_id.in_([n.id for n in nets])))
        await db.commit()
    return {"ok": True}


@router.get("/traces", response_model=list[TraceResponse])
async def get_traces(project_id: int, db: AsyncSession = Depends(get_db)):
    net_result = await db.execute(select(Net).where(Net.project_id == project_id))
    nets = net_result.scalars().all()
    net_ids = [n.id for n in nets]
    net_name_map = {n.id: n.name for n in nets}

    if not net_ids:
        return []

    trace_result = await db.execute(
        select(Trace).where(Trace.net_id.in_(net_ids))
        .options(selectinload(Trace.segments))
        .options(selectinload(Trace.vias))
    )
    traces = trace_result.scalars().all()

    response = []
    for trace in traces:
        segs = [TraceSegmentResponse(segment_order=s.segment_order, x1_mm=s.x1_mm, y1_mm=s.y1_mm,
                                      x2_mm=s.x2_mm, y2_mm=s.y2_mm) for s in trace.segments]
        via_list = [ViaResponse(x_mm=v.x_mm, y_mm=v.y_mm, diameter_mm=v.diameter_mm,
                                drill_mm=v.drill_mm, from_layer=v.from_layer, to_layer=v.to_layer)
                    for v in trace.vias]
        response.append(TraceResponse(
            id=trace.id, net_id=trace.net_id, net_name=net_name_map.get(trace.net_id, ""),
            layer=trace.layer, width_mm=trace.width_mm, segments=segs, vias=via_list
        ))
    return response
