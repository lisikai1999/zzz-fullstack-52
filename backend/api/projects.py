from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.database.connection import get_db
from backend.database.models import Project, DesignRule
from backend.schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse, DesignRuleResponse

router = APIRouter()


@router.post("", response_model=ProjectResponse)
async def create_project(data: ProjectCreate, db: AsyncSession = Depends(get_db)):
    project = Project(**data.model_dump())
    db.add(project)
    await db.flush()
    rule = DesignRule(project_id=project.id)
    db.add(rule)
    await db.commit()
    await db.refresh(project, attribute_names=["design_rules"])
    return _to_response(project)


@router.get("", response_model=list[ProjectResponse])
async def list_projects(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Project).options(selectinload(Project.design_rules)))
    return [_to_response(p) for p in result.scalars().all()]


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: int, db: AsyncSession = Depends(get_db)):
    project = await _get_project(project_id, db)
    return _to_response(project)


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: int, data: ProjectUpdate, db: AsyncSession = Depends(get_db)):
    project = await _get_project(project_id, db)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    await db.commit()
    await db.refresh(project, attribute_names=["design_rules"])
    return _to_response(project)


@router.delete("/{project_id}")
async def delete_project(project_id: int, db: AsyncSession = Depends(get_db)):
    project = await _get_project(project_id, db)
    await db.delete(project)
    await db.commit()
    return {"ok": True}


async def _get_project(project_id: int, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id).options(selectinload(Project.design_rules))
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _to_response(project: Project) -> ProjectResponse:
    dr = None
    if project.design_rules:
        dr = DesignRuleResponse(
            min_trace_width_mm=project.design_rules.min_trace_width_mm,
            min_trace_spacing_mm=project.design_rules.min_trace_spacing_mm,
            min_via_diameter_mm=project.design_rules.min_via_diameter_mm,
            min_via_drill_mm=project.design_rules.min_via_drill_mm,
            min_pad_spacing_mm=project.design_rules.min_pad_spacing_mm,
            min_component_spacing_mm=project.design_rules.min_component_spacing_mm,
        )
    return ProjectResponse(
        id=project.id, name=project.name, description=project.description,
        board_width_mm=project.board_width_mm, board_height_mm=project.board_height_mm,
        num_layers=project.num_layers, grid_resolution_mm=project.grid_resolution_mm,
        design_rules=dr,
    )
