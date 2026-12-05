import pytest
import os
import asyncio
from fastapi.testclient import TestClient

from dynaagent.coordinator.coordinator import MasterCoordinator
from dynaagent.demo import DEMO_SCENARIOS, execute_demo_scenario
from dynaagent.api.main import app

DEMO_TEST_DB = "demo_test_db.sqlite"

@pytest.fixture(autouse=True)
def cleanup_demo_db():
    if os.path.exists(DEMO_TEST_DB):
        try:
            os.remove(DEMO_TEST_DB)
        except Exception:
            pass
    yield
    if os.path.exists(DEMO_TEST_DB):
        try:
            os.remove(DEMO_TEST_DB)
        except Exception:
            pass


def test_demo_scenarios_listing():
    assert len(DEMO_SCENARIOS) == 3
    assert DEMO_SCENARIOS[0]["id"] == "demo_1"
    assert DEMO_SCENARIOS[1]["id"] == "demo_2"
    assert DEMO_SCENARIOS[2]["id"] == "demo_3"


@pytest.mark.asyncio
async def test_demo_1_execution():
    coord = MasterCoordinator(sqlite_path=DEMO_TEST_DB)
    res = await execute_demo_scenario("demo_1", coord, task_id="task_demo_1_test")

    assert res["status"] == "COMPLETED"
    assert res["task_id"] == "task_demo_1_test"
    assert res["final_answer"] is not None
    assert "1312.38" in res["final_answer"] or "5,000" in res["final_answer"]

    # Verify SQLite DB task record
    task_rec = coord.memory.sqlite.get_task("task_demo_1_test")
    assert task_rec is not None
    assert task_rec["status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_demo_2_execution():
    coord = MasterCoordinator(sqlite_path=DEMO_TEST_DB)
    res = await execute_demo_scenario("demo_2", coord, task_id="task_demo_2_test")

    assert res["status"] == "COMPLETED"
    assert res["task_id"] == "task_demo_2_test"
    assert len(res["dag"]["nodes"]) == 3
    assert res["final_answer"] is not None
    assert "PostgreSQL" in res["final_answer"]
    assert "MongoDB" in res["final_answer"]


@pytest.mark.asyncio
async def test_demo_3_dynamic_dag_mutation():
    coord = MasterCoordinator(sqlite_path=DEMO_TEST_DB)
    res = await execute_demo_scenario("demo_3", coord, task_id="task_demo_3_test")

    assert res["status"] == "COMPLETED"
    assert res["task_id"] == "task_demo_3_test"

    # Verify dynamic node injection
    nodes = res["dag"]["nodes"]
    assert len(nodes) == 3
    injected_node = next((n for n in nodes if n["id"].startswith("task_dyn_")), None)
    assert injected_node is not None
    assert "Redis" in injected_node["label"]

    assert res["final_answer"] is not None
    assert "Redis session eviction" in res["final_answer"] or "Platform is fully ready" in res["final_answer"]


def test_api_demo_endpoints():
    client = TestClient(app)

    # 1. GET /api/demo/scenarios
    scen_resp = client.get("/api/demo/scenarios")
    assert scen_resp.status_code == 200
    scenarios = scen_resp.json()["scenarios"]
    assert len(scenarios) == 3

    # 2. POST /api/demo/run
    run_resp = client.post("/api/demo/run", json={"demo_id": "demo_1"})
    assert run_resp.status_code == 200
    data = run_resp.json()
    assert "task_id" in data
    assert data["demo_id"] == "demo_1"
    assert data["status"] == "RUNNING"
