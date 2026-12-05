import pytest
from fastapi.testclient import TestClient
from dynaagent.api.main import app, task_service

client = TestClient(app)

def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "version" in data


def test_api_list_tools():
    res = client.get("/api/tools")
    assert res.status_code == 200
    data = res.json()
    assert "active_tools" in data
    assert "registered_tools" in data


def test_api_list_agents():
    res = client.get("/api/agents")
    assert res.status_code == 200
    data = res.json()
    assert "agents" in data


def test_api_create_and_list_tasks():
    # 1. Create task
    req_body = {
        "question": "Calculate compound interest on $1000 at 5% for 3 years",
        "budget": {
            "max_tokens": 10000,
            "max_cost": 0.50,
            "max_steps": 5,
            "max_time_sec": 60.0
        }
    }
    create_res = client.post("/api/tasks", json=req_body)
    assert create_res.status_code == 200
    task_data = create_res.json()
    assert "task_id" in task_data
    task_id = task_data["task_id"]

    # 2. List tasks
    list_res = client.get("/api/tasks")
    assert list_res.status_code == 200
    tasks_json = list_res.json()
    assert "tasks" in tasks_json
    assert any(t["id"] == task_id for t in tasks_json["tasks"])

    # 3. Get task details
    detail_res = client.get(f"/api/tasks/{task_id}")
    assert detail_res.status_code == 200
    detail_json = detail_res.json()
    assert detail_json["task"]["id"] == task_id
    assert "dag_nodes" in detail_json
    assert "logs" in detail_json

    # 4. Get task status
    status_res = client.get(f"/api/tasks/{task_id}/status")
    assert status_res.status_code == 200
    status_json = status_res.json()
    assert status_json["task_id"] == task_id
    assert "status" in status_json
    assert "budget" in status_json

    # 5. Get task agents
    agents_res = client.get(f"/api/tasks/{task_id}/agents")
    assert agents_res.status_code == 200
    agents_json = agents_res.json()
    assert agents_json["task_id"] == task_id

    # 6. Get task DAG
    dag_res = client.get(f"/api/tasks/{task_id}/dag")
    assert dag_res.status_code == 200
    dag_json = dag_res.json()
    assert dag_json["task_id"] == task_id

    # 7. Get task history
    hist_res = client.get(f"/api/tasks/{task_id}/history")
    assert hist_res.status_code == 200
    hist_json = hist_res.json()
    assert hist_json["task_id"] == task_id

    # 8. Get task logs
    logs_res = client.get(f"/api/tasks/{task_id}/logs")
    assert logs_res.status_code == 200
    logs_json = logs_res.json()
    assert logs_json["task_id"] == task_id

    # 9. Stop task
    stop_res = client.post(f"/api/tasks/{task_id}/stop")
    assert stop_res.status_code == 200
    stop_json = stop_res.json()
    assert stop_json["stopped"] is True
    assert stop_json["status"] == "STOPPED"


def test_api_task_not_found_handling():
    res = client.get("/api/tasks/non_existent_task_123")
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()
