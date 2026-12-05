import os
import time
import pytest
from dynaagent.memory.sqlite_memory import SQLiteMemoryManager
from dynaagent.memory.hierarchical_memory import HierarchicalMemory

def test_task_history_persistence_across_reboot(tmp_path):
    db_file = str(tmp_path / "test_persistence.db")

    # Step 1: Initialize first memory instance and create task
    memory1 = HierarchicalMemory(sqlite_path=db_file)
    task_id = "test_persistence_task_123"
    question = "Calculate compound interest for $10,000 at 5% over 5 years"

    memory1.start_task_session(task_id, question)
    memory1.log_event(task_id, "WORKER_START", "Worker 1 started calculation subtask")
    memory1.record_worker_output(task_id, "CalculatorWorker", "Interest calculated as $2762.82")

    memory1.finish_task_session(
        task_id=task_id,
        status="COMPLETED",
        final_answer="The total accrued amount is $12,762.82.",
        total_tokens=1500,
        cost=0.03,
        worker_count=2,
        rounds=2,
        tools_used=["calculator"],
        convergence_reason="Threshold reached",
        error=None
    )

    # Step 2: "Stop the application" by destroying memory1 reference
    del memory1

    # Step 3: "Restart application" by creating new memory instance pointing to same SQLite DB
    memory2 = HierarchicalMemory(sqlite_path=db_file)

    # Step 4: Retrieve task history
    history = memory2.get_task_history(task_id=task_id)

    # Step 5: Confirm the task is present with all 13 stored fields intact
    assert len(history) == 1, "Task should persist across application restart"
    saved_task = history[0]

    assert saved_task["id"] == task_id
    assert saved_task["question"] == question
    assert saved_task["status"] == "COMPLETED"
    assert saved_task["final_answer"] == "The total accrued amount is $12,762.82."
    assert saved_task["created_at"] is not None
    assert saved_task["completed_at"] is not None
    assert saved_task["duration_sec"] >= 0.0
    assert saved_task["total_tokens"] == 1500
    assert saved_task["estimated_cost"] == 0.03
    assert saved_task["worker_count"] == 2
    assert saved_task["rounds"] == 2
    assert saved_task["tools_used"] == ["calculator"]
    assert saved_task["convergence_reason"] == "Threshold reached"
    assert saved_task["error"] == ""
