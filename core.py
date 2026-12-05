import asyncio
from typing import Optional, Dict, Any, Callable
from dotenv import load_dotenv

from dynaagent.coordinator.coordinator import MasterCoordinator

load_dotenv()

class DynaAgent:
    """
    Backward-compatible wrapper around MasterCoordinator for legacy CLI and Streamlit interfaces.
    """
    def __init__(self, redis_url: Optional[str] = None, sqlite_path: Optional[str] = None):
        self.coordinator = MasterCoordinator(redis_url=redis_url, sqlite_path=sqlite_path)
        self.callbacks = []
        self.coordinator.on_event(self._handle_event)

    def on_event(self, callback: Callable):
        self.callbacks.append(callback)

    def _handle_event(self, who: str, text: str = "", code: str = "", task_id: str = "", node_id: str = "", event_type: str = "INFO"):
        for cb in self.callbacks:
            try:
                # Support both 2-arg (who, text) and 3-arg (who, text, code) callback signatures
                import inspect
                sig = inspect.signature(cb)
                params_len = len(sig.parameters)
                if params_len == 2:
                    cb(who, text)
                elif params_len >= 3:
                    cb(who, text, code)
            except Exception:
                pass

    def trigger(self, who: str, text: str = "", code: str = ""):
        self._handle_event(who, text, code)

    @property
    def agents(self):
        return self.coordinator.lifecycle.active_agents

    @property
    def tool_map(self):
        return self.coordinator.tool_generator.tool_map

    @property
    def tools(self):
        return list(self.tool_map.values())

    async def execute(self, question: str, task_id: Optional[str] = None, budget_options: Optional[Dict[str, Any]] = None) -> str:
        res = await self.coordinator.execute(question, task_id=task_id, budget_options=budget_options)
        return res.get("final_answer", "")
