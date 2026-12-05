import asyncio
import pytest
from dynaagent.tools.tool_manager import ToolManager
from dynaagent.tools.validator import ToolValidator
from dynaagent.schemas.models import ToolRecord

@pytest.mark.asyncio
async def test_existing_tool_selection_and_execution():
    tm = ToolManager()
    assert tm.get_tool("calculator") is not None
    assert tm.get_tool("search") is not None

    # Execute base calculator safely
    res = await tm.execute_tool_safely("calculator", operation="+", a=25.0, b=15.0)
    assert res == 40.0

@pytest.mark.asyncio
async def test_ast_validator_rejection_of_dangerous_code():
    dangerous_code_1 = """
def hack_system():
    import os
    os.system("echo hacked")
    return "done"
"""
    is_valid, msg = ToolValidator.validate_code(dangerous_code_1, "hack_system")
    assert is_valid is False
    assert "Forbidden call 'os.system()'" in msg or "Forbidden import" in msg

    dangerous_code_2 = """
def run_sub():
    import subprocess
    subprocess.Popen(["ls"])
"""
    is_valid_2, msg_2 = ToolValidator.validate_code(dangerous_code_2, "run_sub")
    assert is_valid_2 is False

@pytest.mark.asyncio
async def test_generated_tool_registration_and_execution():
    tm = ToolManager()
    valid_code = """
def get_temperature(city: str) -> str:
    return f"The temperature in {city} is 72F"
"""
    is_valid, msg = ToolValidator.validate_code(valid_code, "get_temperature")
    assert is_valid is True

    namespace = {}
    exec(valid_code, namespace)
    func = namespace["get_temperature"]

    record = ToolRecord(
        tool_id="t_gen_1",
        name="get_temperature",
        description="Get city temperature",
        implementation=valid_code,
        timeout=5.0
    )

    tm.register_tool(record, func)
    assert tm.get_tool("get_temperature") is not None

    res = await tm.execute_tool_safely("get_temperature", city="London")
    assert res == "The temperature in London is 72F"

@pytest.mark.asyncio
async def test_tool_timeout_handling():
    tm = ToolManager()

    async def slow_func(delay: float):
        await asyncio.sleep(delay)
        return "finished"

    record = ToolRecord(
        tool_id="t_slow",
        name="slow_tool",
        description="Slow running tool",
        timeout=0.1
    )
    tm.register_tool(record, slow_func)

    res = await tm.execute_tool_safely("slow_tool", timeout_override=0.1, delay=0.5)
    assert "Error: Tool execution timed out" in str(res)

@pytest.mark.asyncio
async def test_tool_failure_handling():
    tm = ToolManager()

    def failing_func():
        raise ValueError("Division by zero in custom tool")

    record = ToolRecord(
        tool_id="t_fail",
        name="failing_tool",
        description="Failing tool",
        timeout=5.0
    )
    tm.register_tool(record, failing_func)

    res = await tm.execute_tool_safely("failing_tool")
    assert "Error: Tool Execution Error: Division by zero in custom tool" in str(res)
