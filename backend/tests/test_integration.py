"""
End-to-end integration test for the PCB Layout Assistant.
Tests the full pipeline: create project → import netlist → auto-place → auto-route → DRC.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from backend.main import app
from backend.database.connection import engine
from backend.database.models import Base


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    from backend.database.seed import seed_footprints
    await seed_footprints()
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


SAMPLE_NETLIST = {
    "components": [
        {"reference": "U1", "footprint": "SOIC-8"},
        {"reference": "R1", "footprint": "0805"},
        {"reference": "R2", "footprint": "0805"},
        {"reference": "C1", "footprint": "0805"},
        {"reference": "C2", "footprint": "0603"},
    ],
    "nets": [
        {"name": "VCC", "pins": [{"ref": "U1", "pin": 8}, {"ref": "C1", "pin": 1}, {"ref": "C2", "pin": 1}]},
        {"name": "GND", "pins": [{"ref": "U1", "pin": 4}, {"ref": "R1", "pin": 2}, {"ref": "C1", "pin": 2}, {"ref": "C2", "pin": 2}]},
        {"name": "SIG1", "pins": [{"ref": "U1", "pin": 1}, {"ref": "R1", "pin": 1}]},
        {"name": "SIG2", "pins": [{"ref": "U1", "pin": 2}, {"ref": "R2", "pin": 1}]},
    ],
}


@pytest.mark.asyncio
async def test_full_pipeline(client: AsyncClient):
    # 1. Create project
    resp = await client.post("/api/projects", json={
        "name": "Test PCB",
        "board_width_mm": 60,
        "board_height_mm": 60,
        "num_layers": 2,
    })
    assert resp.status_code == 200
    project = resp.json()
    pid = project["id"]
    assert project["design_rules"] is not None
    assert project["board_width_mm"] == 60

    # 2. Import netlist
    resp = await client.post(f"/api/projects/{pid}/nets/import", json=SAMPLE_NETLIST)
    assert resp.status_code == 200
    nets = resp.json()
    assert len(nets) == 4

    # 3. Verify components created
    resp = await client.get(f"/api/projects/{pid}/components")
    assert resp.status_code == 200
    components = resp.json()
    assert len(components) == 5
    refs = {c["reference"] for c in components}
    assert refs == {"U1", "R1", "R2", "C1", "C2"}

    # 4. Auto-placement
    resp = await client.post(f"/api/projects/{pid}/placement/auto", json={
        "algorithm": "simulated_annealing",
        "iterations": 1000,
        "cooling_rate": 0.99,
    })
    assert resp.status_code == 200
    placement = resp.json()
    assert len(placement["components"]) == 5
    assert placement["metrics"]["overlap_area"] == 0.0

    # Verify all components within board boundaries
    for comp in placement["components"]:
        assert 0 <= comp["x_mm"] <= 60, f"{comp['reference']} x out of bounds"
        assert 0 <= comp["y_mm"] <= 60, f"{comp['reference']} y out of bounds"

    # 5. Auto-routing
    resp = await client.post(f"/api/projects/{pid}/routing/auto", json={
        "algorithm": "astar",
        "max_rip_reroute_iterations": 5,
        "via_cost": 50,
        "bend_cost": 5,
        "congestion_weight": 2.0,
        "net_order_strategy": "shortest_first",
    })
    assert resp.status_code == 200
    routing = resp.json()
    stats = routing["stats"]
    assert stats["total_nets"] == 4
    assert stats["routed_nets"] > 0
    assert stats["completion_pct"] > 0

    # 6. Get traces
    resp = await client.get(f"/api/projects/{pid}/routing/traces")
    assert resp.status_code == 200
    traces = resp.json()
    assert len(traces) > 0

    # 7. Run DRC
    resp = await client.post(f"/api/projects/{pid}/drc/run")
    assert resp.status_code == 200
    drc = resp.json()
    assert "violations" in drc
    assert "summary" in drc
    assert drc["summary"]["total"] >= 0

    # 8. Verify DRC violations have proper structure
    for v in drc["violations"]:
        assert v["violation_type"] in ("spacing", "width", "via_size", "short", "open", "overlap", "boundary")
        assert v["severity"] in ("error", "warning")
        assert "message" in v


@pytest.mark.asyncio
async def test_component_rotation_and_lock(client: AsyncClient):
    # Create project and import
    resp = await client.post("/api/projects", json={"name": "Rot Test", "board_width_mm": 50, "board_height_mm": 50, "num_layers": 2})
    pid = resp.json()["id"]

    await client.post(f"/api/projects/{pid}/nets/import", json={
        "components": [{"reference": "U1", "footprint": "SOIC-8"}],
        "nets": [],
    })

    resp = await client.get(f"/api/projects/{pid}/components")
    comp = resp.json()[0]
    cid = comp["id"]

    # Rotate
    resp = await client.put(f"/api/projects/{pid}/components/{cid}", json={"rotation_deg": 90})
    assert resp.status_code == 200
    assert resp.json()["rotation_deg"] == 90

    # Lock
    resp = await client.put(f"/api/projects/{pid}/components/{cid}", json={"is_locked": True})
    assert resp.status_code == 200
    assert resp.json()["is_locked"] is True

    # Placement should respect lock
    resp = await client.post(f"/api/projects/{pid}/placement/auto", json={
        "algorithm": "simulated_annealing", "iterations": 100, "respect_locked": True
    })
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_drc_detects_overlap(client: AsyncClient):
    """Place two components overlapping and verify DRC catches it."""
    resp = await client.post("/api/projects", json={"name": "Overlap", "board_width_mm": 50, "board_height_mm": 50, "num_layers": 2})
    pid = resp.json()["id"]

    await client.post(f"/api/projects/{pid}/nets/import", json={
        "components": [
            {"reference": "R1", "footprint": "0805"},
            {"reference": "R2", "footprint": "0805"},
        ],
        "nets": [],
    })

    # Place both at same location
    resp = await client.get(f"/api/projects/{pid}/components")
    comps = resp.json()
    await client.put(f"/api/projects/{pid}/components/{comps[0]['id']}", json={"x_mm": 25, "y_mm": 25})
    await client.put(f"/api/projects/{pid}/components/{comps[1]['id']}", json={"x_mm": 25, "y_mm": 25})

    resp = await client.post(f"/api/projects/{pid}/drc/run")
    drc = resp.json()
    overlap_violations = [v for v in drc["violations"] if v["violation_type"] == "overlap"]
    assert len(overlap_violations) > 0


@pytest.mark.asyncio
async def test_drc_detects_boundary(client: AsyncClient):
    """Place a component outside board and verify DRC catches it."""
    resp = await client.post("/api/projects", json={"name": "Boundary", "board_width_mm": 20, "board_height_mm": 20, "num_layers": 2})
    pid = resp.json()["id"]

    await client.post(f"/api/projects/{pid}/nets/import", json={
        "components": [{"reference": "U1", "footprint": "SOIC-8"}],
        "nets": [],
    })

    resp = await client.get(f"/api/projects/{pid}/components")
    comp = resp.json()[0]
    await client.put(f"/api/projects/{pid}/components/{comp['id']}", json={"x_mm": 1, "y_mm": 1})

    resp = await client.post(f"/api/projects/{pid}/drc/run")
    drc = resp.json()
    boundary_violations = [v for v in drc["violations"] if v["violation_type"] == "boundary"]
    assert len(boundary_violations) > 0


@pytest.mark.asyncio
async def test_clear_routing(client: AsyncClient):
    resp = await client.post("/api/projects", json={"name": "Clear Test", "board_width_mm": 50, "board_height_mm": 50, "num_layers": 2})
    pid = resp.json()["id"]

    await client.post(f"/api/projects/{pid}/nets/import", json=SAMPLE_NETLIST)
    await client.post(f"/api/projects/{pid}/placement/auto", json={"algorithm": "simulated_annealing", "iterations": 500})
    await client.post(f"/api/projects/{pid}/routing/auto", json={"algorithm": "astar", "max_rip_reroute_iterations": 3})

    # Verify traces exist
    resp = await client.get(f"/api/projects/{pid}/routing/traces")
    assert len(resp.json()) > 0

    # Clear
    resp = await client.delete(f"/api/projects/{pid}/routing/clear")
    assert resp.status_code == 200

    # Verify traces gone
    resp = await client.get(f"/api/projects/{pid}/routing/traces")
    assert len(resp.json()) == 0
