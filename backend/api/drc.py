import asyncio
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload

from backend.database.connection import get_db
from backend.database.models import (
    Project, Component, Net, NetPin, Trace, TraceSegment, Via,
    DRCViolation, DesignRule, Footprint, FootprintPin
)
from backend.schemas.drc import DRCViolationResponse, DRCResult
from backend.schemas.project import DesignRuleUpdate, DesignRuleResponse
from backend.algorithms.drc.checks import (
    run_all_checks, TraceData, ViaData, PadData, ComponentBBox, DesignRules
)

router = APIRouter()


@router.post("/run", response_model=DRCResult)
async def run_drc(project_id: int, db: AsyncSession = Depends(get_db)):
    project_result = await db.execute(
        select(Project).where(Project.id == project_id)
        .options(selectinload(Project.design_rules))
    )
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    comp_result = await db.execute(
        select(Component).where(Component.project_id == project_id)
        .options(selectinload(Component.footprint).selectinload(Footprint.pins))
        .options(selectinload(Component.net_pins))
    )
    components = comp_result.scalars().all()

    net_result = await db.execute(select(Net).where(Net.project_id == project_id))
    nets = net_result.scalars().all()
    net_ids = [n.id for n in nets]

    traces_db = []
    vias_db = []
    if net_ids:
        trace_result = await db.execute(
            select(Trace).where(Trace.net_id.in_(net_ids))
            .options(selectinload(Trace.segments))
            .options(selectinload(Trace.vias))
        )
        traces_db = trace_result.scalars().all()

    dr = project.design_rules
    rules = DesignRules(
        min_trace_width_mm=dr.min_trace_width_mm if dr else 0.2,
        min_trace_spacing_mm=dr.min_trace_spacing_mm if dr else 0.2,
        min_via_diameter_mm=dr.min_via_diameter_mm if dr else 0.6,
        min_via_drill_mm=dr.min_via_drill_mm if dr else 0.3,
        min_pad_spacing_mm=dr.min_pad_spacing_mm if dr else 0.25,
        min_component_spacing_mm=dr.min_component_spacing_mm if dr else 0.5,
        board_width_mm=project.board_width_mm,
        board_height_mm=project.board_height_mm,
    )

    trace_data_list = []
    via_data_list = []
    for trace in traces_db:
        segments = [(s.x1_mm, s.y1_mm, s.x2_mm, s.y2_mm) for s in trace.segments]
        trace_data_list.append(TraceData(id=trace.id, net_id=trace.net_id, layer=trace.layer,
                                         width_mm=trace.width_mm, segments=segments))
        for via in trace.vias:
            via_data_list.append(ViaData(id=via.id, net_id=trace.net_id, x_mm=via.x_mm, y_mm=via.y_mm,
                                         diameter_mm=via.diameter_mm, from_layer=via.from_layer, to_layer=via.to_layer))

    pad_data_list = []
    comp_bbox_list = []
    for comp in components:
        comp_bbox_list.append(ComponentBBox(
            id=comp.id, x_mm=comp.x_mm, y_mm=comp.y_mm,
            width_mm=comp.footprint.width_mm, height_mm=comp.footprint.height_mm, layer=comp.layer
        ))
        for fp_pin in comp.footprint.pins:
            net_pin = next((np for np in comp.net_pins if np.pin_number == fp_pin.pin_number), None)
            net_id = net_pin.net_id if net_pin else -1
            pad_data_list.append(PadData(
                component_id=comp.id, net_id=net_id,
                x_mm=comp.x_mm + fp_pin.x_offset_mm, y_mm=comp.y_mm + fp_pin.y_offset_mm,
                width_mm=fp_pin.pad_width_mm, height_mm=fp_pin.pad_height_mm, layer=comp.layer
            ))

    loop = asyncio.get_event_loop()
    violations = await loop.run_in_executor(
        None, run_all_checks, trace_data_list, via_data_list, pad_data_list, comp_bbox_list, rules
    )

    await db.execute(delete(DRCViolation).where(DRCViolation.project_id == project_id))

    for v in violations:
        drc_v = DRCViolation(
            project_id=project_id, violation_type=v.violation_type, severity=v.severity,
            message=v.message, x_mm=v.x_mm, y_mm=v.y_mm,
            entity1_type=v.entity1_type, entity1_id=v.entity1_id,
            entity2_type=v.entity2_type, entity2_id=v.entity2_id,
        )
        db.add(drc_v)

    await db.commit()

    violation_responses = [
        DRCViolationResponse(
            id=i + 1, violation_type=v.violation_type, severity=v.severity,
            message=v.message, x_mm=v.x_mm, y_mm=v.y_mm,
            entity1_type=v.entity1_type, entity1_id=v.entity1_id,
            entity2_type=v.entity2_type, entity2_id=v.entity2_id,
        )
        for i, v in enumerate(violations)
    ]

    summary = {
        "total": len(violations),
        "errors": sum(1 for v in violations if v.severity == "error"),
        "warnings": sum(1 for v in violations if v.severity == "warning"),
        "by_type": {},
    }
    for v in violations:
        summary["by_type"][v.violation_type] = summary["by_type"].get(v.violation_type, 0) + 1

    return DRCResult(violations=violation_responses, summary=summary)


@router.get("/violations", response_model=list[DRCViolationResponse])
async def get_violations(project_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(DRCViolation).where(DRCViolation.project_id == project_id)
    )
    violations = result.scalars().all()
    return [DRCViolationResponse(
        id=v.id, violation_type=v.violation_type, severity=v.severity,
        message=v.message, x_mm=v.x_mm, y_mm=v.y_mm,
        entity1_type=v.entity1_type, entity1_id=v.entity1_id,
        entity2_type=v.entity2_type, entity2_id=v.entity2_id,
    ) for v in violations]


@router.delete("/violations")
async def clear_violations(project_id: int, db: AsyncSession = Depends(get_db)):
    await db.execute(delete(DRCViolation).where(DRCViolation.project_id == project_id))
    await db.commit()
    return {"ok": True}


@router.get("/rules", response_model=DesignRuleResponse)
async def get_rules(project_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DesignRule).where(DesignRule.project_id == project_id))
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Design rules not found")
    return DesignRuleResponse(
        min_trace_width_mm=rule.min_trace_width_mm,
        min_trace_spacing_mm=rule.min_trace_spacing_mm,
        min_via_diameter_mm=rule.min_via_diameter_mm,
        min_via_drill_mm=rule.min_via_drill_mm,
        min_pad_spacing_mm=rule.min_pad_spacing_mm,
        min_component_spacing_mm=rule.min_component_spacing_mm,
    )


@router.put("/rules", response_model=DesignRuleResponse)
async def update_rules(project_id: int, data: DesignRuleUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DesignRule).where(DesignRule.project_id == project_id))
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Design rules not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(rule, field, value)
    await db.commit()
    await db.refresh(rule)
    return DesignRuleResponse(
        min_trace_width_mm=rule.min_trace_width_mm,
        min_trace_spacing_mm=rule.min_trace_spacing_mm,
        min_via_diameter_mm=rule.min_via_diameter_mm,
        min_via_drill_mm=rule.min_via_drill_mm,
        min_pad_spacing_mm=rule.min_pad_spacing_mm,
        min_component_spacing_mm=rule.min_component_spacing_mm,
    )
