from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database.connection import engine
from backend.database.models import Base
from backend.database.seed import seed_footprints
from backend.api.projects import router as projects_router
from backend.api.components import router as components_router
from backend.api.nets import router as nets_router
from backend.api.footprints import router as footprints_router
from backend.api.placement import router as placement_router
from backend.api.routing import router as routing_router
from backend.api.drc import router as drc_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_footprints()
    yield
    await engine.dispose()


app = FastAPI(title="PCB Layout Assistant", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects_router, prefix="/api/projects", tags=["projects"])
app.include_router(footprints_router, prefix="/api/footprints", tags=["footprints"])
app.include_router(components_router, prefix="/api/projects/{project_id}/components", tags=["components"])
app.include_router(nets_router, prefix="/api/projects/{project_id}/nets", tags=["nets"])
app.include_router(placement_router, prefix="/api/projects/{project_id}/placement", tags=["placement"])
app.include_router(routing_router, prefix="/api/projects/{project_id}/routing", tags=["routing"])
app.include_router(drc_router, prefix="/api/projects/{project_id}/drc", tags=["drc"])
