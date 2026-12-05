import os
import pytest
import sqlite3
from dynaagent.memory.sqlite_memory import SQLiteMemoryManager, sanitize_secrets
from dynaagent.memory.hierarchical_memory import MemoryManager

TEST_DB = "test_sqlite_phase9.db"

@pytest.fixture(autouse=True)
def cleanup_db():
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


def test_sqlite_db_init_and_migration():
    manager = SQLiteMemoryManager(db_path=TEST_DB)
    # Check schema version table
    conn = sqlite3.connect(TEST_DB)
    cursor = conn.cursor()
    cursor.execute("SELECT version FROM schema_version")
    row = cursor.fetchone()
    conn.close()

    assert row is not None
    assert row[0] == SQLiteMemoryManager.CURRENT_SCHEMA_VERSION


def test_sqlite_crud_and_task_history():
    mem = SQLiteMemoryManager(db_path=TEST_DB)
    
    # 1. Create task
    mem.create_task("task_001", "Research renewable energy", {"user_id": "u123", "api_key": "sk-secret123"})
    task = mem.get_task("task_001")
    assert task is not None
    assert task["question"] == "Research renewable energy"
    assert task["status"] == "RUNNING"
    # Verify secret was sanitized
    assert task["metadata"].get("api_key") == "[REDACTED_SECRET]"

    # 2. Update task completion
    mem.update_task_completion("task_001", "COMPLETED", "Solar energy is key. Key=sk-9999", total_tokens=150, cost=0.02)
    completed_task = mem.get_task("task_001")
    assert completed_task["status"] == "COMPLETED"
    assert completed_task["total_tokens"] == 150
    assert completed_task["final_answer"] == "[REDACTED_SECRET]"

    # 3. Query task history
    history = mem.get_task_history(status="COMPLETED")
    assert len(history) == 1
    assert history[0]["id"] == "task_001"

    # 4. Delete task
    deleted = mem.delete_task("task_001")
    assert deleted is True
    assert mem.get_task("task_001") is None


def test_worker_history_and_successful_patterns():
    mem = SQLiteMemoryManager(db_path=TEST_DB)
    mem.create_task("t1", "Execute math operations")

    # Record worker executions
    mem.record_worker_execution(
        worker_id="w_math_1",
        task_id="t1",
        role="MathSpecialist",
        task_description="Compute compound interest",
        model="gpt-5-mini",
        tools=["calculator"],
        status="COMPLETED",
        result="Compound interest is $1,250",
        token_usage=80,
        execution_time=0.5
    )

    history = mem.get_worker_history(worker_id="w_math_1")
    assert len(history) == 1
    assert history[0]["role"] == "MathSpecialist"
    assert history[0]["tools"] == ["calculator"]

    # Check successful patterns update
    patterns = mem.get_successful_worker_patterns(role="MathSpecialist")
    assert len(patterns) == 1
    assert patterns[0]["recommended_model"] == "gpt-5-mini"
    assert patterns[0]["success_count"] == 1

    # Delete worker history
    deleted = mem.delete_worker_history("w_math_1")
    assert deleted is True
    assert len(mem.get_worker_history(worker_id="w_math_1")) == 0


def test_tool_history_and_registry():
    mem = SQLiteMemoryManager(db_path=TEST_DB)

    # 1. Register tool
    mem.register_tool(
        name="custom_eval",
        description="Evaluates math formula",
        code="def run(expr): return eval(expr)",
        parameters={"expr": "string"},
        return_type="number",
        source="generated"
    )

    tools = mem.list_tools()
    assert any(t["name"] == "custom_eval" for t in tools)

    # 2. Record tool usage
    mem.record_tool_usage(
        tool_name="custom_eval",
        worker_id="w1",
        task_id="t1",
        inputs={"expr": "2+2", "token": "bearer123"},
        result=4,
        success=True,
        execution_time=0.01
    )

    tool_hist = mem.get_tool_history(tool_name="custom_eval")
    assert len(tool_hist) == 1
    assert tool_hist[0]["tool_name"] == "custom_eval"
    assert "[REDACTED_SECRET]" in tool_hist[0]["inputs"]

    # Delete tool
    deleted = mem.delete_tool("custom_eval")
    assert deleted is True
    assert not any(t["name"] == "custom_eval" for t in mem.list_tools())


def test_execution_metrics():
    mem = SQLiteMemoryManager(db_path=TEST_DB)
    mem.create_task("task_metrics", "Test metrics")

    mem.record_execution_metrics(
        task_id="task_metrics",
        total_workers=4,
        successful_workers=4,
        failed_workers=0,
        tools_generated=1,
        total_tokens=500,
        estimated_cost=0.05,
        total_duration_sec=3.2
    )

    metrics = mem.get_execution_metrics("task_metrics")
    assert len(metrics) == 1
    assert metrics[0]["total_workers"] == 4
    assert metrics[0]["tools_generated"] == 1


def test_data_persistence_across_restart():
    """
    Verifies that SQLite data persists when the SQLiteMemoryManager application instance restarts.
    """
    # Phase A: Initialize and save data
    mem1 = SQLiteMemoryManager(db_path=TEST_DB)
    mem1.create_task("persist_task_1", "What is quantum computing?")
    mem1.update_task_completion("persist_task_1", "COMPLETED", "Quantum computing uses qubits.")
    mem1.register_tool("persist_tool", "Quantum simulator", "def run(): pass")

    # Simulate shutdown / dereference
    del mem1

    # Phase B: Restart memory instance pointing to exact same database file
    mem2 = SQLiteMemoryManager(db_path=TEST_DB)
    task = mem2.get_task("persist_task_1")
    assert task is not None
    assert task["question"] == "What is quantum computing?"
    assert task["final_answer"] == "Quantum computing uses qubits."

    tool = next((t for t in mem2.list_tools() if t["name"] == "persist_tool"), None)
    assert tool is not None
    assert tool["description"] == "Quantum simulator"


def test_memory_manager_hierarchical_integration():
    mm = MemoryManager(sqlite_path=TEST_DB)
    mm.start_task_session("h_task_1", "Hierarchical test question")

    mm.record_worker_execution(
        worker_id="w_h1",
        task_id="h_task_1",
        role="Researcher",
        task_description="Search web",
        model="gpt-5-mini",
        tools=["search"],
        status="COMPLETED",
        result="Found 10 sources",
        execution_time=1.2
    )

    history = mm.get_worker_history(task_id="h_task_1")
    assert len(history) == 1
    assert history[0]["worker_id"] == "w_h1"

    mm.finish_task_session("h_task_1", "COMPLETED", "Synthesis complete.")
    task = mm.sqlite.get_task("h_task_1")
    assert task["status"] == "COMPLETED"
