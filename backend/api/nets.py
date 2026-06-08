from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.database.connection import get_db
from backend.database.models import Net, NetPin, Component, Footprint
from backend.schemas.net import NetCreate, NetResponse, NetPinResponse, NetlistImport

router = APIRouter()


@router.post("", response_model=NetResponse)
async def create_net(project_id: int, data: NetCreate, db: AsyncSession = Depends(get_db)):
    net = Net(project_id=project_id, name=data.name)
    db.add(net)
    await db.flush()

    for pin_data in data.pins:
        comp_result = await db.execute(
            select(Component).where(Component.project_id == project_id, Component.reference == pin_data.component_ref)
        )
        comp = comp_result.scalar_one_or_none()
        if not comp:
            raise HTTPException(status_code=404, detail=f"Component '{pin_data.component_ref}' not found")
        net_pin = NetPin(net_id=net.id, component_id=comp.id, pin_number=pin_data.pin_number)
        db.add(net_pin)

    await db.commit()
    return await _get_net_response(net.id, db)


@router.get("", response_model=list[NetResponse])
async def list_nets(project_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Net).where(Net.project_id == project_id)
        .options(selectinload(Net.pins).selectinload(NetPin.component))
    )
    nets = result.scalars().all()
    return [_to_response(n) for n in nets]


@router.delete("/{net_id}")
async def delete_net(project_id: int, net_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Net).where(Net.id == net_id, Net.project_id == project_id))
    net = result.scalar_one_or_none()
    if not net:
        raise HTTPException(status_code=404, detail="Net not found")
    await db.delete(net)
    await db.commit()
    return {"ok": True}


@router.post("/import", response_model=list[NetResponse])
async def import_netlist(project_id: int, data: NetlistImport, db: AsyncSession = Depends(get_db)):
    for comp_data in data.components:
        existing = await db.execute(
            select(Component).where(Component.project_id == project_id, Component.reference == comp_data["reference"])
        )
        if existing.scalar_one_or_none():
            continue
        fp_result = await db.execute(select(Footprint).where(Footprint.name == comp_data["footprint"]))
        fp = fp_result.scalar_one_or_none()
        if not fp:
            raise HTTPException(status_code=404, detail=f"Footprint '{comp_data['footprint']}' not found")
        comp = Component(project_id=project_id, reference=comp_data["reference"], footprint_id=fp.id)
        db.add(comp)

    await db.flush()

    created_nets = []
    for net_data in data.nets:
        existing = await db.execute(
            select(Net).where(Net.project_id == project_id, Net.name == net_data["name"])
        )
        if existing.scalar_one_or_none():
            continue
        net = Net(project_id=project_id, name=net_data["name"])
        db.add(net)
        await db.flush()

        for pin_info in net_data["pins"]:
            comp_result = await db.execute(
                select(Component).where(Component.project_id == project_id, Component.reference == pin_info["ref"])
            )
            comp = comp_result.scalar_one_or_none()
            if comp:
                net_pin = NetPin(net_id=net.id, component_id=comp.id, pin_number=pin_info["pin"])
                db.add(net_pin)
        created_nets.append(net)

    await db.commit()

    result = await db.execute(
        select(Net).where(Net.project_id == project_id)
        .options(selectinload(Net.pins).selectinload(NetPin.component))
    )
    return [_to_response(n) for n in result.scalars().all()]


async def _get_net_response(net_id: int, db: AsyncSession) -> NetResponse:
    result = await db.execute(
        select(Net).where(Net.id == net_id)
        .options(selectinload(Net.pins).selectinload(NetPin.component))
    )
    net = result.scalar_one_or_none()
    return _to_response(net)


def _to_response(net: Net) -> NetResponse:
    pins = [
        NetPinResponse(id=p.id, component_id=p.component_id, component_ref=p.component.reference, pin_number=p.pin_number)
        for p in net.pins
    ]
    return NetResponse(id=net.id, name=net.name, pins=pins)
