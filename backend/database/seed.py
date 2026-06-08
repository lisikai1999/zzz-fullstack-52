from sqlalchemy import select
from backend.database.connection import async_session_factory
from backend.database.models import Footprint, FootprintPin


SEED_FOOTPRINTS = [
    {
        "name": "SOIC-8",
        "width_mm": 5.0,
        "height_mm": 4.0,
        "pin_count": 8,
        "pins": [
            {"pin_number": 1, "name": "1", "x_offset_mm": -1.905, "y_offset_mm": -2.5},
            {"pin_number": 2, "name": "2", "x_offset_mm": -0.635, "y_offset_mm": -2.5},
            {"pin_number": 3, "name": "3", "x_offset_mm": 0.635, "y_offset_mm": -2.5},
            {"pin_number": 4, "name": "4", "x_offset_mm": 1.905, "y_offset_mm": -2.5},
            {"pin_number": 5, "name": "5", "x_offset_mm": 1.905, "y_offset_mm": 2.5},
            {"pin_number": 6, "name": "6", "x_offset_mm": 0.635, "y_offset_mm": 2.5},
            {"pin_number": 7, "name": "7", "x_offset_mm": -0.635, "y_offset_mm": 2.5},
            {"pin_number": 8, "name": "8", "x_offset_mm": -1.905, "y_offset_mm": 2.5},
        ],
    },
    {
        "name": "0805",
        "width_mm": 2.0,
        "height_mm": 1.25,
        "pin_count": 2,
        "pins": [
            {"pin_number": 1, "name": "1", "x_offset_mm": -0.95, "y_offset_mm": 0.0},
            {"pin_number": 2, "name": "2", "x_offset_mm": 0.95, "y_offset_mm": 0.0},
        ],
    },
    {
        "name": "0603",
        "width_mm": 1.6,
        "height_mm": 0.8,
        "pin_count": 2,
        "pins": [
            {"pin_number": 1, "name": "1", "x_offset_mm": -0.75, "y_offset_mm": 0.0},
            {"pin_number": 2, "name": "2", "x_offset_mm": 0.75, "y_offset_mm": 0.0},
        ],
    },
    {
        "name": "QFP-44",
        "width_mm": 12.0,
        "height_mm": 12.0,
        "pin_count": 44,
        "pins": [{"pin_number": i + 1, "name": str(i + 1),
                   "x_offset_mm": -6.0 + (i % 11) * 1.0 if i < 11 else (6.0 if i < 22 else (6.0 - (i - 22) % 11 * 1.0 if i < 33 else -6.0)),
                   "y_offset_mm": -6.0 if i < 11 else (-6.0 + (i - 11) % 11 * 1.0 if i < 22 else (6.0 if i < 33 else 6.0 - (i - 33) % 11 * 1.0))}
                  for i in range(44)],
    },
    {
        "name": "DIP-8",
        "width_mm": 9.5,
        "height_mm": 6.35,
        "pin_count": 8,
        "pins": [
            {"pin_number": 1, "name": "1", "x_offset_mm": -3.81, "y_offset_mm": -2.54},
            {"pin_number": 2, "name": "2", "x_offset_mm": -1.27, "y_offset_mm": -2.54},
            {"pin_number": 3, "name": "3", "x_offset_mm": 1.27, "y_offset_mm": -2.54},
            {"pin_number": 4, "name": "4", "x_offset_mm": 3.81, "y_offset_mm": -2.54},
            {"pin_number": 5, "name": "5", "x_offset_mm": 3.81, "y_offset_mm": 2.54},
            {"pin_number": 6, "name": "6", "x_offset_mm": 1.27, "y_offset_mm": 2.54},
            {"pin_number": 7, "name": "7", "x_offset_mm": -1.27, "y_offset_mm": 2.54},
            {"pin_number": 8, "name": "8", "x_offset_mm": -3.81, "y_offset_mm": 2.54},
        ],
    },
    {
        "name": "SOT-23",
        "width_mm": 2.9,
        "height_mm": 1.3,
        "pin_count": 3,
        "pins": [
            {"pin_number": 1, "name": "1", "x_offset_mm": -0.95, "y_offset_mm": -0.65},
            {"pin_number": 2, "name": "2", "x_offset_mm": 0.95, "y_offset_mm": -0.65},
            {"pin_number": 3, "name": "3", "x_offset_mm": 0.0, "y_offset_mm": 0.65},
        ],
    },
]


async def seed_footprints():
    async with async_session_factory() as session:
        for fp_data in SEED_FOOTPRINTS:
            existing = await session.execute(select(Footprint).where(Footprint.name == fp_data["name"]))
            if existing.scalar_one_or_none():
                continue
            fp = Footprint(name=fp_data["name"], width_mm=fp_data["width_mm"],
                           height_mm=fp_data["height_mm"], pin_count=fp_data["pin_count"])
            session.add(fp)
            await session.flush()
            for pin_data in fp_data["pins"]:
                pin = FootprintPin(footprint_id=fp.id, **pin_data)
                session.add(pin)
            await session.commit()
