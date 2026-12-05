import os
import time
import pytest
from dynaagent.memory.sqlite_memory import SQLiteMemoryManager, sanitize_secrets
from dynaagent.memory.hierarchical_memory import HierarchicalMemory

def test_observability_event_logging_and_filtering(tmp_path):
    db_file = str(tmp_path / "test_observability.db")
    memory = HierarchicalMemory(sqlite_path=db_file)
    task_id = "obs_task_456"

    memory.start_task_session(task_id, "Test observability task execution trace")

    # 1. Log various event types with metadata
    memory.log_event(task_id, "WORKER_CREATED", "Created worker agent Worker_1", agent_name="Worker_1", details={"role": "Researcher", "model": "gpt-4o-mini"})
    memory.log_event(task_id, "WORKER_START", "Worker_1 started task execution", agent_name="Worker_1", details={"node_id": "subtask_1"})
    memory.log_event(task_id, "TOOL_CREATED", "Created dynamic tool calculator", details={"tool": "calculator", "source": "generated"})
    memory.log_event(task_id, "TOOL_EXECUTION", "Executed calculator with input 5+5", agent_name="Worker_1", details={"result": "10", "execution_time": 0.02})
    memory.log_event(task_id, "MEMORY_WRITE", "Saved short term memory key current_task", agent_name="System", details={"key": "current_task"})
    memory.log_event(task_id, "MEMORY_READ", "Retrieved working snapshot context", agent_name="System", details={"length": 250})
    memory.log_event(task_id, "BUDGET_CHECK", "Budget check passed (Tokens: 100/50000)", agent_name="Coordinator", details={"tokens": 100, "cost": 0.001})
    memory.log_event(task_id, "CONVERGENCE_CHECK", "Convergence round 1 evaluated", agent_name="ConvergenceDetector", details={"score": 0.85, "converged": False})
    memory.log_event(task_id, "WORKER_COMPLETED", "Worker_1 completed subtask_1", agent_name="Worker_1", details={"output": "Subtask result"})
    memory.log_event(task_id, "FINAL_ANSWER", "Synthesized final answer", agent_name="MasterCoordinator", details={"answer": "Final response"})

    memory.finish_task_session(task_id, "COMPLETED", "Final response", total_tokens=500, cost=0.01)

    # 2. Retrieve all logs and verify required attributes
    all_logs = memory.get_logs(task_id=task_id)
    assert len(all_logs) >= 10, "Should record all observability execution trace events"

    for entry in all_logs:
        assert "timestamp" in entry, "Log entry must contain timestamp"
        assert "task_id" in entry, "Log entry must contain task_id"
        assert "event_type" in entry, "Log entry must contain event_type"
        assert "message" in entry, "Log entry must contain message"
        assert "details" in entry or "metadata" in entry, "Log entry must contain metadata/details"
        assert "worker_id" in entry, "Log entry must contain worker_id/agent_name"

    # 3. Test Log Filtering by event_type
    tool_logs = memory.get_logs(task_id=task_id, event_type="TOOL_EXECUTION")
    assert len(tool_logs) == 1
    assert tool_logs[0]["event_type"] == "TOOL_EXECUTION"
    assert tool_logs[0]["worker_id"] == "Worker_1"

    # 4. Test Log Filtering by worker_id / agent_name
    worker_logs = memory.get_logs(task_id=task_id, agent_name="Worker_1")
    assert len(worker_logs) >= 3

    # 5. Test Log Free-Text Search
    budget_logs = memory.get_logs(task_id=task_id, search="Budget check")
    assert len(budget_logs) >= 1

    # 6. Verify Secret Redaction / Sanitization in Logs
    secret_details = {"api_key": "sk-1234567890abcdef", "openai_api_key": "Bearer secret_token"}
    memory.log_event(task_id, "SECURITY_TEST", "Logging with sk-test_secret_key", agent_name="System", details=secret_details)

    sec_logs = memory.get_logs(task_id=task_id, event_type="SECURITY_TEST")
    assert len(sec_logs) == 1
    assert "sk-" not in sec_logs[0]["message"], "Secrets in message string should be sanitized"
    assert sec_logs[0]["details"]["api_key"] == "[REDACTED_SECRET]", "Secret keys in details metadata must be redacted"
