import logging
from typing import Dict, Any, List, Optional
from agents import Agent
from dynaagent.agents.lifecycle import DynamicAgentLifecycleManager

logger = logging.getLogger("dynaagent.agents.generator")

class DynamicWorkerGenerator:
    """
    Factory for creating and provisioning dynamic worker agents tailored to DAG subtasks.
    """
    def __init__(self, lifecycle_manager: DynamicAgentLifecycleManager, tool_registry: Dict[str, Any]):
        self.lifecycle = lifecycle_manager
        self.tool_registry = tool_registry

    def resolve_tools(self, tool_names: List[str]) -> List[Any]:
        tools = []
        if not tool_names:
            return list(self.tool_registry.values())

        for name in tool_names:
            tool = self.tool_registry.get(name)
            if tool:
                tools.append(tool)
            else:
                logger.warning("Requested tool '%s' not found in registry.", name)

        return tools if tools else list(self.tool_registry.values())

    def create_worker(
        self,
        name: str,
        role: str,
        instructions: str,
        model: str = "gpt-5-mini",
        tool_names: Optional[List[str]] = None
    ) -> Agent:
        tools = self.resolve_tools(tool_names or [])
        full_instructions = f"You are {name}, a {role}.\n{instructions}\nFocus solely on your subtask."

        # Check if agent already exists in lifecycle manager
        existing = self.lifecycle.get_agent(name)
        if existing:
            existing.instructions = full_instructions
            existing.tools = tools
            existing.model = model
            self.lifecycle.register_agent(name, existing, role, model, tools, instructions)
            return existing

        agent = Agent(
            name=name,
            instructions=full_instructions,
            tools=tools,
            model=model
        )
        self.lifecycle.register_agent(name, agent, role, model, tools, instructions)
        return agent
