import pytest
from dynaagent.dag.task_analyzer import TaskAnalyzer
from dynaagent.schemas.models import AtomicSubtask, StructuredTaskPlan

def test_atomic_subtask_schema_validation():
    subtask = AtomicSubtask(
        task_id="task_1",
        description="Research EV battery efficiency",
        required_skill="Energy Analyst",
        priority="HIGH",
        dependencies=[],
        expected_output="Battery efficiency report",
        tools_required=["search"],
        estimated_complexity="MEDIUM"
    )

    assert subtask.task_id == "task_1"
    assert subtask.description == "Research EV battery efficiency"
    assert subtask.required_skill == "Energy Analyst"
    assert subtask.priority == "HIGH"
    assert subtask.dependencies == []
    assert subtask.expected_output == "Battery efficiency report"
    assert subtask.tools_required == ["search"]
    assert subtask.estimated_complexity == "MEDIUM"

def test_task_analyzer_parse_valid_json():
    analyzer = TaskAnalyzer()
    valid_json = """
    {
      "subtasks": [
        {
          "task_id": "task_1",
          "description": "Research electric vehicle cost",
          "required_skill": "Financial Research",
          "priority": "HIGH",
          "dependencies": [],
          "expected_output": "EV cost metrics",
          "tools_required": ["search"],
          "estimated_complexity": "MEDIUM"
        },
        {
          "task_id": "task_2",
          "description": "Compare EV and petrol costs",
          "required_skill": "Data Comparison",
          "priority": "MEDIUM",
          "dependencies": ["task_1"],
          "expected_output": "Cost comparison table",
          "tools_required": ["calculator"],
          "estimated_complexity": "LOW"
        }
      ]
    }
    """

    plan = analyzer.parse_and_validate(valid_json, "Compare EV and petrol costs")
    assert plan.is_valid is True
    assert len(plan.subtasks) == 2
    assert plan.subtasks[0].task_id == "task_1"
    assert plan.subtasks[1].dependencies == ["task_1"]

def test_task_analyzer_safe_rejection_malformed_json():
    analyzer = TaskAnalyzer()
    malformed_json = "This is not valid json text at all"

    plan = analyzer.parse_and_validate(malformed_json, "Compare cars")
    assert plan.is_valid is False
    assert plan.error_message is not None
    assert len(plan.subtasks) == 1
    assert plan.subtasks[0].task_id == "task_1"

def test_task_analyzer_legacy_keys_mapping():
    analyzer = TaskAnalyzer()
    json_with_legacy_keys = """
    {
      "subtasks": [
        {
          "id": "t1",
          "label": "Calculate compound interest",
          "dependencies": []
        }
      ]
    }
    """
    plan = analyzer.parse_and_validate(json_with_legacy_keys, "Calculate interest")
    assert plan.is_valid is True
    assert plan.subtasks[0].task_id == "t1"
    assert plan.subtasks[0].description == "Calculate compound interest"

def test_parse_decomposition_helper():
    analyzer = TaskAnalyzer()
    valid_json = """
    {
      "subtasks": [
        {
          "task_id": "task_1",
          "description": "Research stock data",
          "required_skill": "Financial Analyst",
          "dependencies": []
        }
      ]
    }
    """
    dicts = analyzer.parse_decomposition(valid_json, "Research stock")
    assert len(dicts) == 1
    assert dicts[0]["id"] == "task_1"
    assert dicts[0]["agent_name"] == "FinancialAnalystAgent"
