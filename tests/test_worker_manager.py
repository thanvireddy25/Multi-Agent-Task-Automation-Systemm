import pytest
from dynaagent.agents.worker_manager import WorkerManager
from dynaagent.schemas.models import WorkerStateEnum
from dynaagent.tools.base_tools import calculator

def test_worker_generation_per_task():
    wm = WorkerManager(tool_registry={"calculator": calculator})

    task_data_1 = {
        "task_id": "t1",
        "description": "Calculate quarterly profit margin",
        "role": "Financial Analyst",
        "estimated_complexity": "LOW",
        "tools": ["calculator"]
    }

    agent, record = wm.generate_worker(task_data_1)
    assert record is not None
    assert record.worker_id.startswith("wrk_t1_")
    assert record.role == "Financial Analyst"
    assert record.model == "gpt-5-mini"
    assert record.status == WorkerStateEnum.CREATED
    assert agent is not None

def test_model_selection_reasoning():
    wm = WorkerManager()

    high_complexity_task = {
        "task_id": "t2",
        "description": "Deep architectural reasoning and synthesis",
        "role": "Deep Analyzer",
        "estimated_complexity": "HIGH"
    }

    _, record = wm.generate_worker(high_complexity_task)
    assert record.model == "gpt-5.4"

def test_worker_lifecycle_and_retire():
    wm = WorkerManager()

    task_data = {
        "task_id": "t3",
        "description": "Research market trend",
        "role": "Market Researcher"
    }

    agent, record = wm.generate_worker(task_data)
    w_id = record.worker_id

    assert len(wm.get_active_workers()) == 1
    assert wm.active_workers[w_id] == agent

    # Retire worker
    wm.retire_worker(w_id)
    assert len(wm.get_active_workers()) == 0
    assert len(wm.get_retired_workers()) == 1
    assert wm.retired_workers[w_id].status == WorkerStateEnum.RETIRED
