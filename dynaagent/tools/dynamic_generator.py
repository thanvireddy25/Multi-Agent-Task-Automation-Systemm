import os
import uuid
import json
import logging
import requests
from typing import Dict, Any, Tuple, Optional
from agents import Runner, function_tool

from dynaagent.schemas.models import ToolRecord
from dynaagent.tools.tool_manager import ToolManager
from dynaagent.tools.validator import ToolValidator, ToolValidationError
from dynaagent.memory.hierarchical_memory import HierarchicalMemory
from prompts import codegen, analyze

logger = logging.getLogger("dynaagent.tools.generator")

class DynamicToolGenerator:
    """
    Generates and registers dynamic Python tools at runtime.
    Validates implementation via ToolValidator AST security inspector.
    """
    def __init__(self, tool_manager: Optional[ToolManager] = None, memory: Optional[HierarchicalMemory] = None):
        self.memory = memory
        self.tool_manager = tool_manager or ToolManager(memory=memory)

    @property
    def tool_map(self) -> Dict[str, Any]:
        return self.tool_manager.tool_map

    async def analyze_and_generate_tools(
        self,
        question: str,
        coordinator_agent,
        event_callback=None
    ) -> Dict[str, Any]:
        try:
            tool_analysis = await Runner.run(coordinator_agent, analyze(question))
            raw_text = tool_analysis.final_output

            if "{" not in raw_text or "}" not in raw_text:
                return self.tool_manager.tool_map

            start = raw_text.find("{")
            end = raw_text.rfind("}") + 1
            tool_data = json.loads(raw_text[start:end])

            if tool_data.get("needs_new_tools") and tool_data.get("tools"):
                pending = [
                    spec for spec in tool_data["tools"]
                    if spec.get("name") and spec["name"] not in self.tool_manager.tool_map
                ]
                for spec in pending:
                    t_name = spec["name"]
                    t_desc = spec.get("description", "")
                    if event_callback:
                        event_callback("Agent", f"Generating dynamic tool `{t_name}`: {t_desc}")

                    tool, record = await self.build_tool(coordinator_agent, spec)
                    if tool and record:
                        self.tool_manager.register_tool(record, tool)
                        if event_callback:
                            event_callback("Agent", f"Successfully created and validated tool `{t_name}`.", record.implementation)
                    else:
                        if event_callback:
                            event_callback("Agent", f"Failed to generate valid tool `{t_name}`.")
        except Exception as e:
            logger.warning("Tool generation analysis skipped: %s", e)

        return self.tool_manager.tool_map

    async def build_tool(self, coordinator_agent, spec: Dict[str, Any]) -> Tuple[Optional[Any], Optional[ToolRecord]]:
        prompt = codegen(spec)
        result = await Runner.run(coordinator_agent, prompt)
        code = result.final_output.strip()

        # Clean code block backticks
        if "```" in code:
            code = code.split("```")[1]
            if code.startswith("python"):
                code = code[6:]
            code = code.strip()

        if "@function_tool" in code:
            code = code.replace("@function_tool\n", "").replace("@function_tool", "")

        tool_name = spec["name"]

        # AST Security Validation
        is_valid, validation_msg = ToolValidator.validate_code(code, tool_name)
        if not is_valid:
            logger.error("Generated code for tool '%s' rejected by security validator: %s", tool_name, validation_msg)
            return None, None

        try:
            import math
            namespace = {
                "__builtins__": {
                    "range": range, "len": len, "int": int, "float": float, "str": str,
                    "list": list, "dict": dict, "set": set, "tuple": tuple, "bool": bool,
                    "abs": abs, "min": min, "max": max, "sum": sum, "round": round,
                    "enumerate": enumerate, "zip": zip, "isinstance": isinstance
                },
                "requests": requests,
                "json": json,
                "math": math
            }
            exec(code, namespace)
            tool_func = namespace.get(tool_name)

            if tool_func and callable(tool_func):
                decorated_tool = function_tool(tool_func)
                record = ToolRecord(
                    tool_id=f"tool_{tool_name}_{uuid.uuid4().hex[:6]}",
                    name=tool_name,
                    description=spec.get("description", f"Dynamic tool {tool_name}"),
                    parameters={"query": "str"},
                    return_type="str",
                    implementation=code,
                    timeout=float(spec.get("timeout", 10.0))
                )
                return decorated_tool, record

        except Exception as e:
            logger.error("Error evaluating generated code for tool '%s': %s", tool_name, e)

        return None, None
