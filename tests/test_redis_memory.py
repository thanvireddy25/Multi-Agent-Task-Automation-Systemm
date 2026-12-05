import pytest
from dynaagent.memory.redis_memory import RedisMemoryManager, sanitize_secrets

def test_secret_sanitization():
    raw_data = {
        "user_query": "Calculate stock data",
        "api_key": "sk-proj-secret12345",
        "password": "my_super_secret_password",
        "normal_field": "public_data"
    }

    sanitized = sanitize_secrets(raw_data)
    assert sanitized["user_query"] == "Calculate stock data"
    assert sanitized["api_key"] == "[REDACTED_SECRET]"
    assert sanitized["password"] == "[REDACTED_SECRET]"
    assert sanitized["normal_field"] == "public_data"

def test_short_term_memory_crud():
    mem = RedisMemoryManager(redis_url="redis://invalid_host:6379/0")
    task_id = "t_short_1"

    data = {"task": "Calculate math", "current_worker": "MathAgent", "result": "42"}
    mem.save_short_term(task_id, data, ttl=300)

    retrieved = mem.get_short_term(task_id)
    assert retrieved["current_worker"] == "MathAgent"
    assert retrieved["result"] == "42"

    mem.delete_short_term(task_id)
    retrieved_after_delete = mem.get_short_term(task_id)
    assert retrieved_after_delete == {}

def test_mid_term_memory_crud():
    mem = RedisMemoryManager(redis_url="redis://invalid_host:6379/0")
    task_id = "t_mid_1"

    dag_state = {"nodes_count": 3, "completed": ["t1", "t2"], "status": "EXECUTING"}
    mem.save_mid_term(task_id, dag_state, ttl=3600)

    retrieved = mem.get_mid_term(task_id)
    assert retrieved["nodes_count"] == 3
    assert retrieved["completed"] == ["t1", "t2"]

def test_worker_context_namespace():
    mem = RedisMemoryManager(redis_url="redis://invalid_host:6379/0")
    worker_id = "wrk_t1_9f3a"

    context = {"assigned_task": "t1", "persona": "EV Research Specialist"}
    mem.save_worker_context(worker_id, context, ttl=600)

    retrieved = mem.get_worker_context(worker_id)
    assert retrieved["assigned_task"] == "t1"
    assert retrieved["persona"] == "EV Research Specialist"

def test_delete_task_memory_namespace():
    mem = RedisMemoryManager(redis_url="redis://invalid_host:6379/0")
    task_id = "t_purge_1"

    mem.save_short_term(task_id, {"step": 1})
    mem.save_mid_term(task_id, {"step": 2})

    assert len(mem.get_short_term(task_id)) > 0
    assert len(mem.get_mid_term(task_id)) > 0

    mem.delete_task_memory(task_id)

    assert mem.get_short_term(task_id) == {}
    assert mem.get_mid_term(task_id) == {}
