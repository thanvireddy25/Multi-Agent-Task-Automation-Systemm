import pytest
from dynaagent.dag.dynamic_dag import AdaptiveDynamicDAG, NodeStatus, CircularDependencyError

def test_simple_chain():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Step 1")
    dag.add_task("t2", "Step 2", dependencies=["t1"])
    dag.add_task("t3", "Step 3", dependencies=["t2"])

    is_valid, msg = dag.validate_dag()
    assert is_valid is True

    ready = dag.get_ready_tasks()
    assert len(ready) == 1
    assert ready[0]["task_id"] == "t1"

    dag.mark_running("t1")
    dag.mark_completed("t1", result="Output 1")

    ready_after_t1 = dag.get_ready_tasks()
    assert len(ready_after_t1) == 1
    assert ready_after_t1[0]["task_id"] == "t2"

def test_parallel_tasks():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Parallel Task 1")
    dag.add_task("t2", "Parallel Task 2")
    dag.add_task("t3", "Synthesize", dependencies=["t1", "t2"])

    levels = dag.get_parallel_execution_levels()
    assert len(levels) == 2
    assert set(levels[0]) == {"t1", "t2"}
    assert levels[1] == ["t3"]

    ready = dag.get_ready_tasks()
    assert len(ready) == 2

def test_dependency_handling():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Research EV Cost")
    dag.add_task("t2", "Research Petrol Cost")
    dag.add_task("t3", "Compare Costs", dependencies=["t1", "t2"])

    dag.mark_running("t1")
    dag.mark_completed("t1", result="EV Cost")

    # t3 should NOT be ready yet because t2 is still PENDING
    ready = dag.get_ready_tasks()
    assert len(ready) == 1
    assert ready[0]["task_id"] == "t2"

    dag.mark_running("t2")
    dag.mark_completed("t2", result="Petrol Cost")

    # Now t3 must be ready!
    ready_now = dag.get_ready_tasks()
    assert len(ready_now) == 1
    assert ready_now[0]["task_id"] == "t3"

def test_failed_task():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Web Search")
    dag.mark_running("t1")
    dag.mark_failed("t1", error="API rate limit exceeded")

    failed = dag.get_failed_tasks()
    assert len(failed) == 1
    assert failed[0]["task_id"] == "t1"
    assert failed[0]["error"] == "API rate limit exceeded"
    assert failed[0]["status"] == NodeStatus.FAILED

def test_dynamically_added_task():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Initial Step")
    dag.mark_running("t1")
    dag.mark_completed("t1", result="Discovered need for extra analysis")

    # Dynamically add task discovered by worker
    new_node = dag.dynamically_add_discovered_task(
        label="Analyze unexpected battery degradation data",
        discovered_by_agent="EVResearcherAgent",
        dependencies=["t1"]
    )

    assert new_node is not None
    assert new_node["task_id"].startswith("task_dyn_")
    assert new_node["dependencies"] == ["t1"]

    is_valid, _ = dag.validate_dag()
    assert is_valid is True

    ready = dag.get_ready_tasks()
    assert len(ready) == 1
    assert ready[0]["task_id"] == new_node["task_id"]

def test_circular_dependency_rejection():
    dag = AdaptiveDynamicDAG()
    dag.add_task("t1", "Step 1")
    dag.add_task("t2", "Step 2", dependencies=["t1"])

    # Attempt to introduce circular dependency t1 depends on t2
    with pytest.raises(CircularDependencyError):
        dag.add_dependency("t1", "t2")

    with pytest.raises(CircularDependencyError):
        dag.add_task("t3", "Step 3", dependencies=["t2"])
        dag.add_dependency("t1", "t3")

    is_valid, msg = dag.validate_dag()
    assert is_valid is True
