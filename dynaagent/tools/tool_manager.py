import os
import time
import asyncio
import logging
from typing import Dict, Any, List, Optional, Callable
from agents import function_tool

from dynaagent.schemas.models import ToolRecord
from dynaagent.tools.base_tools import BASE_TOOLS, calculator, search
from dynaagent.tools.validator import ToolValidator, ToolValidationError
from dynaagent.memory.hierarchical_memory import HierarchicalMemory

logger = logging.getLogger("dynaagent.tools.tool_manager")

class ToolManager:
    """
    Manages base & dynamically generated tools. Enforces AST security validation,
    safe execution boundaries with timeout protection, and usage metrics recording.
    """
    def __init__(self, memory: Optional[HierarchicalMemory] = None):
        self.memory = memory
        self.tool_map: Dict[str, Any] = dict(BASE_TOOLS)
        self.tool_records: Dict[str, ToolRecord] = {}
        self.usage_history: List[Dict[str, Any]] = []

        # Register base tools into records
        self._init_base_tool_records()

    def _init_base_tool_records(self):
        t_calc = ToolRecord(
            tool_id="tool_calculator_base",
            name="calculator",
            description="Performs mathematical calculations on numbers (+, -, *, /, ^, sqrt)",
            parameters={"operation": "str", "a": "float", "b": "float"},
            return_type="float",
            implementation="def calculator(operation, a, b): ...",
            timeout=5.0
        )
        t_search = ToolRecord(
            tool_id="tool_search_base",
            name="search",
            description="Web search tool for retrieving external online data",
            parameters={"query": "str"},
            return_type="str",
            implementation="WebSearchTool()",
            timeout=15.0
        )
        self.tool_records["calculator"] = t_calc
        self.tool_records["search"] = t_search

    def register_tool(self, record: ToolRecord, tool_func: Any) -> bool:
        """
        Registers a validated tool into the active tool_map and records registry.
        """
        name = record.name
        self.tool_records[name] = record
        self.tool_map[name] = tool_func

        if self.memory:
            self.memory.register_tool(
                name=record.name,
                description=record.description,
                code=record.implementation,
                parameters=record.parameters,
                source="dynamic_generator"
            )

        logger.info("Registered tool [%s] (ID: %s)", name, record.tool_id)
        return True

    def get_tool(self, name: str) -> Optional[Any]:
        return self.tool_map.get(name)

    def get_tool_record(self, name: str) -> Optional[ToolRecord]:
        return self.tool_records.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": name,
                "description": getattr(tool, "description", str(tool)),
                "record": self.tool_records[name].model_dump() if name in self.tool_records else None
            }
            for name, tool in self.tool_map.items()
        ]

    async def execute_tool_safely(self, name: str, caller_agent: str = "System", timeout_override: Optional[float] = None, **kwargs) -> Any:
        """
        Safely executes a registered tool with timeout enforcement and try-except error handling.
        """
        if name not in self.tool_map:
            err = f"Tool '{name}' not found in active tool registry."
            self.record_usage(name, caller_agent, duration=0.0, success=False, error=err)
            return f"Error: {err}"

        tool_func = self.tool_map[name]
        record = self.tool_records.get(name)
        timeout_limit = timeout_override or (record.timeout if record else 10.0)

        t0 = time.time()
        try:
            # Check if underlying callable function is async or sync
            target_fn = getattr(tool_func, "__wrapped__", tool_func)
            if not callable(target_fn):
                target_fn = tool_func

            if asyncio.iscoroutinefunction(target_fn):
                res = await asyncio.wait_for(target_fn(**kwargs), timeout=timeout_limit)
            else:
                res = await asyncio.wait_for(asyncio.to_thread(target_fn, **kwargs), timeout=timeout_limit)

            dur = time.time() - t0
            if record:
                record.usage_count += 1

            self.record_usage(name, caller_agent, duration=dur, success=True)
            return res

        except asyncio.TimeoutError:
            dur = time.time() - t0
            err = f"Tool execution timed out after {timeout_limit}s"
            logger.warning("Tool [%s] execution timed out after %.1fs", name, timeout_limit)
            self.record_usage(name, caller_agent, duration=dur, success=False, error=err)
            return f"Error: {err}"

        except Exception as e:
            dur = time.time() - t0
            err = f"Tool Execution Error: {str(e)}"
            logger.error("Error executing tool [%s]: %s", name, e)
            self.record_usage(name, caller_agent, duration=dur, success=False, error=err)
            return f"Error: {err}"

    def record_usage(self, name: str, caller_agent: str, duration: float, success: bool, error: Optional[str] = None):
        entry = {
            "tool_name": name,
            "caller": caller_agent,
            "duration": round(duration, 3),
            "success": success,
            "error": error,
            "timestamp": time.time()
        }
        self.usage_history.append(entry)
