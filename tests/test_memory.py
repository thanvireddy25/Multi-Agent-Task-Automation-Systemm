import os
import pytest
from dynaagent.memory.redis_memory import RedisMemoryManager
from dynaagent.memory.sqlite_memory import SQLiteMemoryManager
from dynaagent.memory.hierarchical_memory import HierarchicalMemory

TEST_DB = "test_memory.db"

@pytest.fixture(autouse=True)
def cleanup():
    yield
    if os.path.exists(TEST_DB):
        try:
            os.remove(TEST_DB)
        except Exception:
            pass

def test_redis_memory_fallback():
    redis_mem = RedisMemoryManager(redis_url="redis://invalid_host:6379/0")
    redis_mem.set("test_key", {"a": 1})
    val = redis_mem.get("test_key")
    assert val == {"a": 1}

def test_sqlite_memory():
    sqlite_mem = SQLiteMemoryManager(db_path=TEST_DB)
    sqlite_mem.create_task("t1", "What is 2+2?")

    task = sqlite_mem.get_task("t1")
    assert task is not None
    assert task["question"] == "What is 2+2?"
    assert task["status"] == "RUNNING"

    sqlite_mem.update_task_completion("t1", "COMPLETED", "4", total_tokens=100, cost=0.01)
    task_after = sqlite_mem.get_task("t1")
    assert task_after["status"] == "COMPLETED"
    assert task_after["final_answer"] == "4"

def test_hierarchical_memory():
    h_mem = HierarchicalMemory(sqlite_path=TEST_DB)
    h_mem.start_task_session("t2", "Calculate area of circle")
    h_mem.record_worker_output("t2", "MathAgent", "r=5, area=78.54")
    h_mem.add_coordinator_note("t2", "Math calculation completed successfully")

    snapshot = h_mem.get_working_snapshot("t2")
    assert "Math calculation completed successfully" in snapshot
    assert "MathAgent" in snapshot

    h_mem.finish_task_session("t2", "COMPLETED", "78.54")
    t2_task = h_mem.sqlite.get_task("t2")
    assert t2_task["final_answer"] == "78.54"
