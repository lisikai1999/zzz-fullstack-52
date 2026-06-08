from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.database.connection import get_db
from backend.database.models import Component, Footprint, FootprintPin
from backend.schemas.component import ComponentCreate, ComponentUpdate, ComponentResponse, PinResponse

router = APIRouter()


@router.post("", response_model=ComponentResponse)
async def create_component(project_id: int, data: ComponentCreate, db: AsyncSession = Depends(get_db)):
    fp_result = await db.execute(
        select(Footprint).where(Footprint.name == data.footprint_name).options(selectinload(Footprint.pins))
    )
    footprint = fp_result.scalar_one_or_none()
    if not footprint:
        raise HTTPException(status_code=404, detail=f"Footprint '{data.footprint_name}' not found")

    comp = Component(
        project_id=project_id, reference=data.reference, footprint_id=footprint.id,
        x_mm=data.x_mm, y_mm=data.y_mm, rotation_deg=data.rotation_deg, layer=data.layer,
    )
    db.add(comp)
    await db.commit()
    await db.refresh(comp)
    return _to_response(comp, footprint)


@router.get("", response_model=list[ComponentResponse])
async def list_components(project_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Component).where(Component.project_id == project_id)
        .options(selectinload(Component.footprint).selectinload(Footprint.pins))
    )
    components = result.scalars().all()
    return [_to_response(c, c.footprint) for c in components]


@router.put("/{component_id}", response_model=ComponentResponse)
async def update_component(project_id: int, component_id: int, data: ComponentUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Component).where(Component.id == component_id, Component.project_id == project_id)
        .options(selectinload(Component.footprint).selectinload(Footprint.pins))
    )
    comp = result.scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="Component not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(comp, field, value)
    await db.commit()
    await db.refresh(comp)
    return _to_response(comp, comp.footprint)


@router.delete("/{component_id}")
async def delete_component(project_id: int, component_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Component).where(Component.id == component_id, Component.project_id == project_id)
    )
    comp = result.scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="Component not found")
    await db.delete(comp)
    await db.commit()
    return {"ok": True}


def _to_response(comp: Component, footprint: Footprint) -> ComponentResponse:
    pins = [PinResponse(pin_number=p.pin_number, name=p.name or "", x_offset_mm=p.x_offset_mm, y_offset_mm=p.y_offset_mm)
            for p in footprint.pins]
    return ComponentResponse(
        id=comp.id, reference=comp.reference, footprint_name=footprint.name,
        footprint_id=footprint.id, width_mm=footprint.width_mm, height_mm=footprint.height_mm,
        x_mm=comp.x_mm, y_mm=comp.y_mm, rotation_deg=comp.rotation_deg,
        layer=comp.layer, is_locked=comp.is_locked, pins=pins,
    )
