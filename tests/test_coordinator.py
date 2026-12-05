import pytest
import asyncio
from dynaagent.coordinator.coordinator import MasterCoordinator, CoordinatorExecutionState, TaskComplexity
from dynaagent.coordinator.synthesizer import FinalSynthesizer
from agents import Agent

@pytest.mark.asyncio
async def test_coordinator_initialization():
    coord = MasterCoordinator()
    assert coord.state == CoordinatorExecutionState.IDLE
    assert len(coord.active_workers) == 0
    assert len(coord.completed_workers) == 0
    assert len(coord.failed_workers) == 0
    assert coord.memory is not None
    assert coord.budget is not None

@pytest.mark.asyncio
async def test_complexity_analysis_single_worker():
    coord = MasterCoordinator()
    # Simple question without complex multi-step keywords
    complexity, _ = await coord.analyze_complexity("Hi there")
    assert complexity in [TaskComplexity.DIRECT_RESPONSE, TaskComplexity.SINGLE_WORKER]

@pytest.mark.asyncio
async def test_final_synthesizer():
    coord = MasterCoordinator()
    synthesizer = FinalSynthesizer(coordinator_agent=coord.coordinator_agent)

    worker_results = [
        {"agent": "MathAgent", "output": "15 * 8 = 120", "status": "COMPLETED"},
        {"agent": "SearchAgent", "output": "Data gathered successfully", "status": "COMPLETED"}
    ]

    # Synthesizer should format worker outputs cleanly
    result = await synthesizer.synthesize("Calculate math and search", worker_results)
    assert result is not None
    assert len(result) > 0

@pytest.mark.asyncio
async def test_worker_tracking():
    coord = MasterCoordinator()
    coord.active_workers.add("Worker1")
    assert "Worker1" in coord.active_workers

    coord.completed_workers["Worker1"] = {"status": "COMPLETED", "output": "Done"}
    coord.active_workers.remove("Worker1")
    assert "Worker1" not in coord.active_workers
    assert "Worker1" in coord.completed_workers
