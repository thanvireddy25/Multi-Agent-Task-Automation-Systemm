import time
import asyncio
import pytest
from dynaagent.execution.engine import ParallelExecutionEngine
from dynaagent.dag.dynamic_dag import AdaptiveDynamicDAG, NodeStatus
from dynaagent.agents.worker_manager import WorkerManager
from dynaagent.budget.budget_manager import BudgetManager

@pytest.mark.asyncio
async def test_concurrent_execution_speedup():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Parallel Task 1")
    dag.add_task("t2", "Parallel Task 2")
    dag.add_task("t3", "Parallel Task 3")

    engine = ParallelExecutionEngine(max_concurrency=5)
    wm = WorkerManager()

    # Mock worker runner with simulated async delay of 0.15s per worker
    async def mock_async_worker(agent, prompt):
        await asyncio.sleep(0.15)
        return f"Result for {agent.name}"

    t0 = time.time()
    results = await engine.execute_ready_tasks(
        task_id="t_conc_1",
        question="Parallel query",
        dag=dag,
        worker_manager=wm,
        mock_runner=mock_async_worker
    )
    total_duration = time.time() - t0

    assert len(results) == 3
    # If executed sequentially: 0.15 * 3 = 0.45s.
    # Concurrently: should finish in ~0.15s to < 0.35s!
    assert total_duration < 0.35
    assert len(dag.get_completed_tasks()) == 3

@pytest.mark.asyncio
async def test_max_concurrency_limit():
    dag = AdaptiveDynamicDAG()
    for i in range(4):
        dag.add_task(f"t{i}", f"Task {i}")

    max_active_observed = 0
    current_active = 0
    lock = asyncio.Lock()

    engine = ParallelExecutionEngine(max_concurrency=2)
    wm = WorkerManager()

    async def mock_rate_limited_worker(agent, prompt):
        nonlocal max_active_observed, current_active
        async with lock:
            current_active += 1
            if current_active > max_active_observed:
                max_active_observed = current_active

        await asyncio.sleep(0.05)

        async with lock:
            current_active -= 1

        return "OK"

    results = await engine.execute_ready_tasks(
        task_id="t_conc_2",
        question="Max concurrency query",
        dag=dag,
        worker_manager=wm,
        mock_runner=mock_rate_limited_worker
    )

    assert len(results) == 4
    assert max_active_observed <= 2

@pytest.mark.asyncio
async def test_fault_tolerance_and_dependency_skipping():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Failing Task 1")
    dag.add_task("t2", "Independent Task 2")
    dag.add_task("t3", "Dependent Task 3", dependencies=["t1"])

    engine = ParallelExecutionEngine(max_concurrency=5)
    wm = WorkerManager()

    async def mock_failing_runner(agent, prompt):
        await asyncio.sleep(0.02)
        if "t1" in prompt or "Failing" in agent.instructions:
            raise RuntimeError("Database connection timeout")
        return "Success Output"

    results = await engine.execute_ready_tasks(
        task_id="t_fault_1",
        question="Fault tolerance query",
        dag=dag,
        worker_manager=wm,
        mock_runner=mock_failing_runner
    )

    # t1 should be FAILED
    # t2 should be COMPLETED
    # t3 should be SKIPPED because upstream dependency t1 failed!
    assert dag.nodes_data["t1"]["status"] == NodeStatus.FAILED
    assert dag.nodes_data["t2"]["status"] == NodeStatus.COMPLETED
    assert dag.nodes_data["t3"]["status"] == NodeStatus.SKIPPED
    assert "Database connection timeout" in dag.nodes_data["t1"]["error"]
