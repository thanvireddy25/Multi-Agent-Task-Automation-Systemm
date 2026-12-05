import time
import pytest
from agents import Agent
from dynaagent.agents.lifecycle import AgentLifecycleManager
from dynaagent.schemas.models import WorkerStateEnum

def test_worker_lifecycle_creation_and_initialization():
    lm = AgentLifecycleManager()
    w_id = "wrk_task1_001"
    
    # 1. Create worker -> CREATED state
    record = lm.create_worker(
        worker_id=w_id,
        task_id="task1",
        role="ResearchAgent",
        task_description="Gather EV data",
        model="gpt-5-mini",
        tools=["search"]
    )
    assert record.worker_id == w_id
    assert record.status == WorkerStateEnum.CREATED
    assert record.created_at > 0

    # 2. Initialize worker -> INITIALIZED state
    dummy_agent = Agent(name="TestAgent", instructions="test")
    record_init = lm.initialize_worker(w_id, dummy_agent)
    assert record_init.status == WorkerStateEnum.INITIALIZED
    assert record_init.initialized_at is not None
    assert lm.get_agent(w_id) == dummy_agent


def test_worker_lifecycle_transitions_and_tool_use():
    lm = AgentLifecycleManager()
    w_id = "wrk_task2_002"
    lm.create_worker(w_id, "task2", "MathAgent", "Compute area", "gpt-5-mini", ["calculator"])
    lm.initialize_worker(w_id, Agent(name="MathAgent", instructions="math"))

    # Transition to RUNNING
    rec_run = lm.set_running(w_id)
    assert rec_run.status == WorkerStateEnum.RUNNING
    assert rec_run.started_at is not None

    # Transition to TOOL_USE / WAITING_TOOL
    rec_tool = lm.set_tool_use(w_id, "calculator", waiting=True)
    assert rec_tool.status == WorkerStateEnum.WAITING_TOOL
    assert rec_tool.current_tool == "calculator"


def test_worker_completion_and_auto_retire():
    lm = AgentLifecycleManager()
    w_id = "wrk_task3_003"
    lm.create_worker(w_id, "task3", "WriterAgent", "Draft summary", "gpt-5-mini", [])
    lm.initialize_worker(w_id, Agent(name="WriterAgent", instructions="write"))
    lm.set_running(w_id)

    # Complete worker -> COMPLETED & RETIRED
    rec_comp = lm.complete_worker(
        worker_id=w_id,
        result="Summary draft text",
        token_usage=250,
        execution_time=1.45,
        auto_retire=True
    )

    assert rec_comp.status == WorkerStateEnum.RETIRED
    assert rec_comp.result == "Summary draft text"
    assert rec_comp.token_usage == 250
    assert rec_comp.execution_time == 1.45
    assert rec_comp.completed_at is not None
    assert rec_comp.retired_at is not None

    # Ensure no active agent reference remains (no orphan worker)
    assert lm.get_agent(w_id) is None


def test_worker_failure_and_retire():
    lm = AgentLifecycleManager()
    w_id = "wrk_task4_004"
    lm.create_worker(w_id, "task4", "CodeAgent", "Run script", "gpt-5.4", [])
    lm.initialize_worker(w_id, Agent(name="CodeAgent", instructions="code"))
    lm.set_running(w_id)

    rec_fail = lm.fail_worker(w_id, error="Execution timeout", execution_time=10.0, auto_retire=True)
    assert rec_fail.status == WorkerStateEnum.RETIRED
    assert rec_fail.error == "Execution timeout"
    assert lm.get_agent(w_id) is None


def test_orphan_worker_cleanup():
    lm = AgentLifecycleManager()
    
    # Worker 1: Completed but auto_retire was False
    w1 = "w1"
    lm.create_worker(w1, "t1", "Role1", "Task 1", "gpt-5-mini", [])
    lm.initialize_worker(w1, Agent(name="A1"))
    lm.complete_worker(w1, "Result 1", auto_retire=False)
    assert w1 in lm.active_agents

    # Cleanup orphan workers
    cleaned = lm.cleanup_orphan_workers()
    assert cleaned == 1
    assert w1 not in lm.active_agents
    assert lm.get_worker_status(w1).status == WorkerStateEnum.RETIRED


def test_query_apis_active_and_historical():
    lm = AgentLifecycleManager()
    
    # Active worker
    lm.create_worker("w_active", "t1", "Role1", "Task 1", "gpt-5-mini", [])
    lm.initialize_worker("w_active", Agent(name="A1"))
    lm.set_running("w_active")

    # Retired worker
    lm.create_worker("w_retired", "t2", "Role2", "Task 2", "gpt-5-mini", [])
    lm.initialize_worker("w_retired", Agent(name="A2"))
    lm.complete_worker("w_retired", "Done", auto_retire=True)

    active = lm.get_active_workers()
    assert len(active) == 1
    assert active[0].worker_id == "w_active"

    history = lm.get_historical_workers()
    assert len(history) == 1
    assert history[0].worker_id == "w_retired"

    info = lm.get_monitoring_info()
    assert len(info) == 2
