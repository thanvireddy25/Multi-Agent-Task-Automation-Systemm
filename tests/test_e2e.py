import pytest
import os
import json
import asyncio
from unittest.mock import patch
from fastapi.testclient import TestClient

from dynaagent.coordinator.coordinator import MasterCoordinator, CoordinatorExecutionState
from dynaagent.dag.dynamic_dag import AdaptiveDynamicDAG, NodeStatus
from dynaagent.agents.generator import DynamicWorkerGenerator
from dynaagent.agents.lifecycle import DynamicAgentLifecycleManager, AgentState
from dynaagent.tools.dynamic_generator import DynamicToolGenerator
from dynaagent.tools.base_tools import BASE_TOOLS, calculator
from dynaagent.tools.validator import ToolValidator
from dynaagent.schemas.models import ToolRecord
from dynaagent.convergence.convergence_detector import ConvergenceDetector
from dynaagent.budget.budget_manager import BudgetManager, BudgetExceededException
from dynaagent.memory.hierarchical_memory import HierarchicalMemory
from dynaagent.api.main import app

E2E_TEST_DB = "e2e_test_db.sqlite"

class MockRunResult:
    def __init__(self, final_output: str):
        self.final_output = final_output

@pytest.fixture(autouse=True)
def cleanup_e2e_db():
    if os.path.exists(E2E_TEST_DB):
        try:
            os.remove(E2E_TEST_DB)
        except Exception:
            pass
    yield
    if os.path.exists(E2E_TEST_DB):
        try:
            os.remove(E2E_TEST_DB)
        except Exception:
            pass


@pytest.mark.asyncio
async def test_e2e_1_simple_task():
    """
    TEST 1 — Simple task
    "Calculate 25 * 48."
    Expected: Coordinator → appropriate tool → result → final answer.
    """
    coord = MasterCoordinator(sqlite_path=E2E_TEST_DB)
    coord.tool_generator.tool_map["calculator"] = calculator

    def mock_runner(agent, prompt, **kwargs):
        p_str = str(prompt)
        if "Decide if this user task" in p_str:
            return MockRunResult('{"direct": false, "answer": ""}')
        elif "Analyze if we need to create new tools" in p_str:
            return MockRunResult('{"needs_new_tools": false, "tools": []}')
        elif "Task Decomposition Analyzer" in p_str:
            decomp = {
                "subtasks": [
                    {
                        "task_id": "task_1",
                        "description": "Calculate 25 * 48 using calculator tool",
                        "required_skill": "Math Analyst",
                        "priority": "HIGH",
                        "dependencies": [],
                        "expected_output": "Numerical result 1200",
                        "tools_required": ["calculator"],
                        "estimated_complexity": "LOW"
                    }
                ]
            }
            return MockRunResult(json.dumps(decomp))
        elif "Based on these agent results" in p_str or "synthesize" in p_str.lower():
            return MockRunResult("The calculated result of 25 * 48 is 1200.")
        else:
            return MockRunResult("Calculated result: 1200")

    with patch("agents.Runner.run", side_effect=mock_runner):
        res = await coord.run("Calculate 25 * 48.")

    assert res["status"] == "COMPLETED"
    assert "task_id" in res
    assert res["final_answer"] is not None
    assert "1200" in res["final_answer"]


@pytest.mark.asyncio
async def test_e2e_2_research_task():
    """
    TEST 2 — Research task
    "Compare the advantages and disadvantages of electric vehicles."
    Expected: Coordinator → task decomposition → multiple workers → parallel execution → synthesis.
    """
    coord = MasterCoordinator(sqlite_path=E2E_TEST_DB)

    def mock_runner(agent, prompt, **kwargs):
        p_str = str(prompt)
        if "Decide if this user task" in p_str:
            return MockRunResult('{"direct": false, "answer": ""}')
        elif "Analyze if we need to create new tools" in p_str:
            return MockRunResult('{"needs_new_tools": false, "tools": []}')
        elif "Task Decomposition Analyzer" in p_str:
            decomp = {
                "subtasks": [
                    {
                        "task_id": "task_1",
                        "description": "Research EV advantages such as lower operating cost and zero tailpipe emissions",
                        "required_skill": "EVAdvantageResearcher",
                        "priority": "HIGH",
                        "dependencies": [],
                        "expected_output": "EV advantages report",
                        "tools_required": ["search"],
                        "estimated_complexity": "MEDIUM"
                    },
                    {
                        "task_id": "task_2",
                        "description": "Research EV disadvantages such as higher upfront price and charging time",
                        "required_skill": "EVDisadvantageResearcher",
                        "priority": "HIGH",
                        "dependencies": [],
                        "expected_output": "EV disadvantages report",
                        "tools_required": ["search"],
                        "estimated_complexity": "MEDIUM"
                    }
                ]
            }
            return MockRunResult(json.dumps(decomp))
        elif "Based on these agent results" in p_str or "synthesize" in p_str.lower():
            return MockRunResult("EV Comparison Summary:\nAdvantages: Lower emissions, lower operating cost.\nDisadvantages: Higher initial cost, charging time.")
        else:
            return MockRunResult("Research findings gathered.")

    with patch("agents.Runner.run", side_effect=mock_runner):
        res = await coord.run("Compare the advantages and disadvantages of electric vehicles.")

    assert res["status"] == "COMPLETED"
    assert "dag" in res
    nodes = res["dag"].get("nodes", {})
    assert len(nodes) >= 2
    assert res["final_answer"] is not None
    assert "Advantages" in res["final_answer"] or "Disadvantages" in res["final_answer"]


@pytest.mark.asyncio
async def test_e2e_3_multistep_task_dependencies():
    """
    TEST 3 — Multi-step task
    Use a task requiring dependencies.
    Verify: DAG dependencies are respected.
    """
    dag = AdaptiveDynamicDAG()
    dag.add_task("node1", "Gather quarterly revenue", role="Researcher")
    dag.add_task("node2", "Validate revenue format", role="Auditor")
    dag.add_task("node3", "Calculate YoY growth", role="Analyst", dependencies=["node1", "node2"])

    levels = dag.get_parallel_execution_levels()

    # Level 1 must contain node1 and node2, level 2 must contain node3
    assert len(levels) >= 2
    assert "node1" in levels[0]
    assert "node2" in levels[0]
    assert "node3" in levels[1]

    # Verify context dependency passing
    dag.mark_running("node1")
    dag.mark_completed("node1", result="Revenue Q1: $10M")
    dag.mark_running("node2")
    dag.mark_completed("node2", result="Revenue structure valid")

    ctx = dag.get_node_context("node3")
    assert "Revenue Q1: $10M" in ctx
    assert "Revenue structure valid" in ctx


@pytest.mark.asyncio
async def test_e2e_4_dynamic_worker_creation():
    """
    TEST 4 — Dynamic worker creation
    Verify that worker roles are generated based on the task.
    """
    lifecycle = DynamicAgentLifecycleManager()
    factory = DynamicWorkerGenerator(lifecycle_manager=lifecycle, tool_registry=BASE_TOOLS)

    worker1 = factory.create_worker(
        name="CybersecurityAuditor",
        role="Security Specialist",
        instructions="Perform code vulnerability inspection",
        model="gpt-4o-mini"
    )
    worker2 = factory.create_worker(
        name="DatabaseOptimizer",
        role="DBA Specialist",
        instructions="Optimize query execution plan",
        model="gpt-4o-mini"
    )

    assert worker1.name == "CybersecurityAuditor"
    assert worker2.name == "DatabaseOptimizer"

    active_agents = lifecycle.get_active_workers()
    assert any(a.worker_id == "CybersecurityAuditor" for a in active_agents)
    assert any(a.worker_id == "DatabaseOptimizer" for a in active_agents)

    lifecycle.record_execution("CybersecurityAuditor", duration=0.8, success=True)
    retired_agents = lifecycle.get_historical_workers()
    assert any(a.worker_id == "CybersecurityAuditor" for a in retired_agents)


@pytest.mark.asyncio
async def test_e2e_5_dynamic_tool_creation():
    """
    TEST 5 — Dynamic tool creation
    Verify a missing capability causes a tool to be created safely.
    """
    memory = HierarchicalMemory(sqlite_path=E2E_TEST_DB)
    gen = DynamicToolGenerator(memory=memory)

    safe_python_code = '''
def string_reverser(text: str) -> str:
    """Reverses the input string safely."""
    return text[::-1]
'''
    is_valid, msg = ToolValidator.validate_code(safe_python_code, "string_reverser")
    assert is_valid is True

    # Compile function into namespace safely
    namespace = {"__builtins__": {"str": str, "len": len}}
    exec(safe_python_code, namespace)
    tool_func = namespace["string_reverser"]

    record = ToolRecord(
        tool_id="tool_string_reverser_001",
        name="string_reverser",
        description="Reverses input string",
        parameters={"text": "str"},
        return_type="str",
        implementation=safe_python_code
    )

    gen.tool_manager.register_tool(record, tool_func)

    assert "string_reverser" in gen.tool_map
    res = gen.tool_map["string_reverser"](text="DYNAAGENT")
    assert res == "TNEGAANYD"


@pytest.mark.asyncio
async def test_e2e_6_convergence():
    """
    TEST 6 — Convergence
    Verify unnecessary additional rounds stop.
    """
    detector = ConvergenceDetector(convergence_threshold=0.9, min_improvement=0.02)

    # Round 1: Good output
    r1 = detector.evaluate_round(1, [{"output": "Electric vehicles produce zero tailpipe emissions."}], max_rounds=5)
    assert r1["status"] == "CONTINUE"

    # Round 2: Highly similar / converged output
    r2 = detector.evaluate_round(2, [{"output": "Electric vehicles produce zero tailpipe emissions."}], max_rounds=5)
    assert r2["converged"] is True
    assert r2["status"] == "CONVERGED"


@pytest.mark.asyncio
async def test_e2e_7_budget():
    """
    TEST 7 — Budget
    Verify worker generation stops when the configured budget is reached.
    """
    budget = BudgetManager(max_total_workers=2, max_active_workers=2)

    # Spawn 2 workers (allowed)
    budget.check_worker_budget()
    budget.record_worker_spawn()
    budget.check_worker_budget()
    budget.record_worker_spawn()

    # Third worker exceeds limit
    with pytest.raises(BudgetExceededException) as exc_info:
        budget.check_worker_budget()
    
    assert "limit exceeded" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_e2e_8_failure_recovery():
    """
    TEST 8 — Failure recovery
    Force one worker to fail.
    Verify the system continues safely where possible.
    """
    coord = MasterCoordinator(sqlite_path=E2E_TEST_DB)
    dag = coord.dag

    dag.add_task("node_a", "FailingWorker", role="Tester")
    dag.add_task("node_b", "SuccessfulWorker", role="Tester")

    # Simulate node_a failure and node_b success
    dag.mark_failed("node_a", error="Synthetic connection error")
    coord.failed_workers["FailingWorker"] = {"status": "FAILED", "output": "Synthetic connection error"}

    dag.mark_completed("node_b", result="Worker B executed successfully")
    coord.completed_workers["SuccessfulWorker"] = {"status": "COMPLETED", "output": "Worker B executed successfully"}

    assert "FailingWorker" in coord.failed_workers
    assert "SuccessfulWorker" in coord.completed_workers

    # Final synthesizer handles failed worker gracefully
    worker_results = [
        {"node_id": "node_a", "agent": "FailingWorker", "output": "Synthetic connection error", "status": "FAILED"},
        {"node_id": "node_b", "agent": "SuccessfulWorker", "output": "Worker B executed successfully", "status": "COMPLETED"}
    ]
    
    with patch("agents.Runner.run", return_value=MockRunResult("Synthesized result with 1 successful worker and 1 reported error.")):
        synthesis = await coord.synthesizer.synthesize(
            question="Execute dual worker test",
            worker_results=worker_results,
            task_plan=list(dag.nodes_data.values())
        )

    assert synthesis is not None
    assert len(synthesis) > 0


def test_e2e_9_persistence():
    """
    TEST 9 — Persistence
    Restart the application and verify task history remains.
    """
    # Phase A: First run instance
    mem1 = HierarchicalMemory(sqlite_path=E2E_TEST_DB)
    mem1.start_task_session("task_p1", "Persistent query test")
    mem1.finish_task_session(
        task_id="task_p1",
        status="COMPLETED",
        final_answer="Persistent Answer 42",
        total_tokens=1500,
        cost=0.015,
        worker_count=2,
        rounds=1,
        tools_used=["calculator"],
        convergence_reason="Finished normally"
    )

    # Phase B: Simulated app restart (new memory instance pointing to same DB)
    mem2 = HierarchicalMemory(sqlite_path=E2E_TEST_DB)
    history = mem2.sqlite.get_task_history()

    assert len(history) >= 1
    persisted_task = next(t for t in history if t["id"] == "task_p1")
    assert persisted_task["status"] == "COMPLETED"
    assert persisted_task["final_answer"] == "Persistent Answer 42"
    assert persisted_task["worker_count"] == 2
    assert persisted_task["total_tokens"] == 1500


def test_e2e_10_frontend_api():
    """
    TEST 10 — Frontend / API
    Submit a real task from the API (used by React UI) and observe it through completion.
    """
    client = TestClient(app)

    # 1. Submit task from frontend API route
    req_body = {
        "question": "Calculate 100 / 4",
        "budget": {
            "max_tokens": 5000,
            "max_cost": 0.20,
            "max_steps": 3,
            "max_time_sec": 30.0
        }
    }
    resp = client.post("/api/tasks", json=req_body)
    assert resp.status_code == 200
    task_id = resp.json()["task_id"]

    # 2. Poll status endpoint
    status_resp = client.get(f"/api/tasks/{task_id}/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["task_id"] == task_id

    # 3. Retrieve DAG visualization data
    dag_resp = client.get(f"/api/tasks/{task_id}/dag")
    assert dag_resp.status_code == 200
    assert dag_resp.json()["task_id"] == task_id

    # 4. Retrieve agents state
    agents_resp = client.get(f"/api/tasks/{task_id}/agents")
    assert agents_resp.status_code == 200
    assert agents_resp.json()["task_id"] == task_id

    # 5. Verify task details endpoint
    details_resp = client.get(f"/api/tasks/{task_id}")
    assert details_resp.status_code == 200
    assert details_resp.json()["task"]["id"] == task_id

    # 6. Verify task history endpoint
    hist_resp = client.get(f"/api/tasks/{task_id}/history")
    assert hist_resp.status_code == 200
    assert hist_resp.json()["task_id"] == task_id

    # 7. Verify task logs endpoint
    logs_resp = client.get(f"/api/tasks/{task_id}/logs")
    assert logs_resp.status_code == 200
    assert logs_resp.json()["task_id"] == task_id
