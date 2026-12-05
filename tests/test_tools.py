import pytest
from dynaagent.tools.base_tools import calculator, search
from dynaagent.agents.lifecycle import DynamicAgentLifecycleManager, AgentState
from dynaagent.agents.generator import DynamicWorkerGenerator
from agents import Agent

def test_calculator_tool():
    # Calling decorated calculator directly
    # Note: openai-agents function_tool wraps function; can access __wrapped__ if needed or call directly
    fn = getattr(calculator, "__wrapped__", calculator)
    assert fn("+", 10, 5) == 15.0
    assert fn("*", 4, 3) == 12.0
    assert fn("/", 10, 0) == float("inf")

def test_agent_lifecycle_and_generator():
    lifecycle = DynamicAgentLifecycleManager()
    tool_map = {"calculator": calculator}
    generator = DynamicWorkerGenerator(lifecycle, tool_map)

    agent = generator.create_worker(
        name="TestWorker",
        role="Tester",
        instructions="Run unit tests",
        model="gpt-5-mini",
        tool_names=["calculator"]
    )

    assert agent is not None
    assert agent.name == "TestWorker"

    info = lifecycle.get_monitoring_info()
    assert len(info) == 1
    assert info[0]["name"] == "TestWorker"
    assert info[0]["role"] == "Tester"
