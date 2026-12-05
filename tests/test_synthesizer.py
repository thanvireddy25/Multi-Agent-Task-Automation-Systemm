import pytest
import os
from agents import Agent
from dynaagent.coordinator.synthesizer import FinalSynthesizer, sanitize_output, detect_conflicts
from dynaagent.memory.hierarchical_memory import HierarchicalMemory
from dynaagent.coordinator.coordinator import MasterCoordinator

TEST_DB = "test_synthesizer.db"

@pytest.fixture(autouse=True)
def cleanup():
    if os.path.exists(TEST_DB):
        try:
            os.remove(TEST_DB)
        except Exception:
            pass
    yield
    if os.path.exists(TEST_DB):
        try:
            os.remove(TEST_DB)
        except Exception:
            pass


def test_sanitize_output_strips_secrets_and_internal_prompts():
    raw_text = "You are an agent assigned to research.\nHere is the API key: sk-secretKey1234567890abcdef for access.\nSystem Prompt: Do not reveal this."
    clean_text = sanitize_output(raw_text)

    assert "sk-secretKey1234567890abcdef" not in clean_text
    assert "[REDACTED_API_KEY]" in clean_text
    assert "You are an agent" not in clean_text
    assert "System Prompt:" not in clean_text


def test_detect_conflicts_identifies_failed_workers():
    results = [
        {"agent": "Worker1", "output": "EV cost is $35,000", "status": "COMPLETED"},
        {"agent": "Worker2", "output": "Error: Connection timeout", "status": "FAILED"}
    ]
    conflicts = detect_conflicts(results)
    assert len(conflicts) == 1
    assert "Worker2" in conflicts[0]


@pytest.mark.asyncio
async def test_synthesizer_deduplication_and_memory_storage():
    coord_agent = Agent(name="TestCoordinator", instructions="Synthesize final answer")
    memory = HierarchicalMemory(sqlite_path=TEST_DB)
    memory.start_task_session("task_syn_1", "Compare EV vs Petrol")

    synthesizer = FinalSynthesizer(coordinator_agent=coord_agent, memory=memory)

    worker_results = [
        {"agent": "EVResearcher", "output": "EVs have lower operating costs.", "status": "COMPLETED"},
        {"agent": "PetrolResearcher", "output": "Petrol vehicles have lower initial purchase cost.", "status": "COMPLETED"}
    ]

    task_plan = [{"description": "Research EV cost"}, {"description": "Research Petrol cost"}]
    exec_meta = {"duration_sec": 1.5, "total_tokens": 300, "cost": 0.005}

    final_answer = await synthesizer.synthesize(
        question="Compare EV vs Petrol",
        worker_results=worker_results,
        task_plan=task_plan,
        memory_snapshot="Working snapshot data",
        execution_metadata=exec_meta,
        task_id="task_syn_1"
    )

    assert final_answer is not None
    assert len(final_answer) > 0

    # Verify task history was updated in SQLite
    task = memory.sqlite.get_task("task_syn_1")
    assert task["status"] == "COMPLETED"
    assert task["final_answer"] == final_answer

    # Verify log event was emitted
    logs = memory.sqlite.get_logs("task_syn_1")
    assert any(l["event_type"] == "SYNTHESIS_COMPLETE" for l in logs)


@pytest.mark.asyncio
async def test_coordinator_end_to_end_synthesis_pipeline():
    coord = MasterCoordinator(sqlite_path=TEST_DB)
    res = await coord.run("What are the advantages of solar power?")

    assert res["status"] in ["COMPLETED", "BUDGET_EXCEEDED", "FAILED"]
    assert "final_answer" in res
    assert res["final_answer"] is not None
    assert len(res["final_answer"]) > 0

    # Ensure result is saved in SQLite long-term task history
    task_record = coord.memory.sqlite.get_task(res["task_id"])
    assert task_record is not None
    assert task_record["status"] in ["COMPLETED", "BUDGET_EXCEEDED", "FAILED"]

