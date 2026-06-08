from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.database.connection import get_db
from backend.database.models import Footprint

router = APIRouter()


@router.get("")
async def list_footprints(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Footprint).options(selectinload(Footprint.pins)))
    footprints = result.scalars().all()
    return [
        {
            "id": fp.id,
            "name": fp.name,
            "width_mm": fp.width_mm,
            "height_mm": fp.height_mm,
            "pin_count": fp.pin_count,
            "pins": [
                {"pin_number": p.pin_number, "name": p.name, "x_offset_mm": p.x_offset_mm, "y_offset_mm": p.y_offset_mm}
                for p in fp.pins
            ],
        }
        for fp in footprints
    ]
