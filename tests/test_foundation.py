import os
import pytest
from dynaagent.utils.config import settings, setup_logging
from dynaagent.schemas.models import BudgetConfig, SubtaskSpec, TaskExecutionRequest, TaskExecutionResult
from dynaagent.budget.budget_manager import BudgetManager
from dynaagent.execution.engine import ParallelExecutionEngine

def test_config_management():
    assert settings.DEFAULT_MINI_MODEL is not None
    assert settings.DEFAULT_REASONING_MODEL is not None
    assert isinstance(settings.DEFAULT_MAX_TOKENS, int)
    setup_logging("DEBUG")

def test_pydantic_schemas():
    budget = BudgetConfig(max_tokens=25000, max_cost=0.5)
    assert budget.max_tokens == 25000
    assert budget.max_cost == 0.5

    subtask = SubtaskSpec(
        id="t1",
        label="Test Task",
        agent_name="MathAgent",
        role="Math Specialist",
        instructions="Perform math",
        tools=["calculator"]
    )
    assert subtask.id == "t1"
    assert subtask.tools == ["calculator"]

    req = TaskExecutionRequest(question="Test question", budget=budget)
    assert req.question == "Test question"
    assert req.budget.max_tokens == 25000

def test_execution_engine_init():
    bm = BudgetManager()
    engine = ParallelExecutionEngine(bm)
    assert engine is not None
    assert engine.budget == bm
