import asyncio
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.database.connection import get_db
from backend.database.models import Project, Component, Net, NetPin, Footprint, FootprintPin
from backend.schemas.routing import PlacementParams, PlacementResult
from backend.algorithms.placement.force_directed import force_directed_placement, ComponentData
from backend.algorithms.placement.simulated_annealing import simulated_annealing_placement

router = APIRouter()


@router.post("/auto", response_model=PlacementResult)
async def auto_placement(project_id: int, params: PlacementParams, db: AsyncSession = Depends(get_db)):
    project = await _get_project(project_id, db)

    comp_result = await db.execute(
        select(Component).where(Component.project_id == project_id)
        .options(selectinload(Component.footprint).selectinload(Footprint.pins))
        .options(selectinload(Component.net_pins))
    )
    components = comp_result.scalars().all()

    if not components:
        raise HTTPException(status_code=400, detail="No components to place")

    net_result = await db.execute(
        select(Net).where(Net.project_id == project_id)
        .options(selectinload(Net.pins))
    )
    nets_db = net_result.scalars().all()

    nets_map: dict[int, list[int]] = {}
    pin_offsets: dict = {}
    for net in nets_db:
        comp_ids = []
        for pin in net.pins:
            comp_ids.append(pin.component_id)
            comp_obj = next((c for c in components if c.id == pin.component_id), None)
            if comp_obj:
                fp_pin = next((p for p in comp_obj.footprint.pins if p.pin_number == pin.pin_number), None)
                if fp_pin:
                    pin_offsets[(net.id, pin.component_id)] = (fp_pin.x_offset_mm, fp_pin.y_offset_mm)
        nets_map[net.id] = comp_ids

    comp_data_list = []
    for comp in components:
        net_ids = list(set(np.net_id for np in comp.net_pins))
        comp_data_list.append(ComponentData(
            id=comp.id, x=comp.x_mm, y=comp.y_mm,
            width=comp.footprint.width_mm, height=comp.footprint.height_mm,
            is_locked=comp.is_locked, net_ids=net_ids,
        ))

    def run_placement():
        if params.algorithm == "force_directed":
            return force_directed_placement(
                comp_data_list, nets_map,
                project.board_width_mm, project.board_height_mm,
                iterations=params.iterations,
            ), {"algorithm": "force_directed"}
        else:
            force_directed_placement(
                comp_data_list, nets_map,
                project.board_width_mm, project.board_height_mm,
                iterations=500,
            )
            result, metrics = simulated_annealing_placement(
                comp_data_list, nets_map, pin_offsets,
                project.board_width_mm, project.board_height_mm,
                iterations=params.iterations,
                temperature_start=params.temperature_start,
                temperature_end=params.temperature_end,
                cooling_rate=params.cooling_rate,
                grid_resolution=project.grid_resolution_mm,
                respect_locked=params.respect_locked,
            )
            return result, metrics

    loop = asyncio.get_event_loop()
    placed_components, metrics = await loop.run_in_executor(None, run_placement)

    result_list = []
    for cd in placed_components:
        comp_obj = next(c for c in components if c.id == cd.id)
        comp_obj.x_mm = cd.x
        comp_obj.y_mm = cd.y
        result_list.append({"id": cd.id, "reference": comp_obj.reference, "x_mm": cd.x, "y_mm": cd.y})

    await db.commit()

    return PlacementResult(components=result_list, metrics=metrics)


@router.post("/reset")
async def reset_placement(project_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Component).where(Component.project_id == project_id))
    components = result.scalars().all()
    for comp in components:
        comp.x_mm = 0.0
        comp.y_mm = 0.0
    await db.commit()
    return {"ok": True}


async def _get_project(project_id: int, db: AsyncSession) -> Project:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project
