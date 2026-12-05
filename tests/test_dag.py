import pytest
from dynaagent.dag.task_analyzer import TaskAnalyzer
from dynaagent.dag.dynamic_dag import AdaptiveDynamicDAG, NodeStatus

def test_task_analyzer_fallback():
    analyzer = TaskAnalyzer()
    subtasks = analyzer.parse_decomposition("invalid json text", "What is quantum computing?")
    assert len(subtasks) == 1
    assert subtasks[0]["id"] == "task_1"

def test_dynamic_dag_topological_levels():
    dag = AdaptiveDynamicDAG()
    subtasks = [
        {"id": "t1", "label": "Search data", "dependencies": []},
        {"id": "t2", "label": "Analyze trend", "dependencies": []},
        {"id": "t3", "label": "Synthesize report", "dependencies": ["t1", "t2"]}
    ]
    dag.build_from_subtasks(subtasks)
    levels = dag.get_parallel_execution_levels()

    assert len(levels) == 2
    assert set(levels[0]) == {"t1", "t2"}
    assert levels[1] == ["t3"]

def test_dynamic_dag_cycle_resolution():
    dag = AdaptiveDynamicDAG()
    subtasks = [
        {"id": "t1", "label": "Step 1", "dependencies": ["t2"]},
        {"id": "t2", "label": "Step 2", "dependencies": ["t1"]}
    ]
    dag.build_from_subtasks(subtasks)
    levels = dag.get_parallel_execution_levels()
    assert len(levels) > 0
