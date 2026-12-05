import time
import uuid
import logging
from typing import Dict, Any, List, Optional, Tuple
from agents import Agent, Runner
from dynaagent.schemas.models import WorkerRecord, WorkerStateEnum
from dynaagent.utils.config import settings

logger = logging.getLogger("dynaagent.agents.worker_manager")

class WorkerManager:
    """
    WorkerManager generates, executes, tracks, and retires ephemeral worker agents.
    Workers are instantiated dynamically per task and retired upon completion.
    """
    def __init__(self, tool_registry: Optional[Dict[str, Any]] = None):
        self.tool_registry = tool_registry or {}
        self.active_workers: Dict[str, Agent] = {}
        self.worker_records: Dict[str, WorkerRecord] = {}
        self.retired_workers: Dict[str, WorkerRecord] = {}

    def update_tool_registry(self, registry: Dict[str, Any]):
        self.tool_registry = registry

    def select_model(self, task_data: Dict[str, Any]) -> str:
        """
        Dynamically selects appropriate LLM model based on task complexity and domain.
        """
        complexity = str(task_data.get("estimated_complexity", "")).upper()
        role = str(task_data.get("role", "") or task_data.get("required_skill", "")).lower()

        if complexity == "HIGH" or any(kw in role for kw in ["reasoning", "analyzer", "synthesizer", "judge", "deep"]):
            return settings.DEFAULT_REASONING_MODEL
        return settings.DEFAULT_MINI_MODEL

    def resolve_tools(self, tool_names: List[str]) -> List[Any]:
        tools = []
        for name in tool_names:
            t = self.tool_registry.get(name)
            if t:
                tools.append(t)
        return tools

    def generate_worker(self, task_data: Dict[str, Any]) -> Tuple[Agent, WorkerRecord]:
        """
        Creates a dynamic worker specification and instantiates an ephemeral Agent.
        """
        t_id = task_data.get("task_id") or task_data.get("id") or f"task_{uuid.uuid4().hex[:6]}"
        w_id = f"wrk_{t_id}_{uuid.uuid4().hex[:4]}"
        
        role = task_data.get("role") or task_data.get("required_skill") or "Specialized Assistant"
        desc = task_data.get("description") or task_data.get("label") or f"Execute task {t_id}"
        model = self.select_model(task_data)
        tool_names = task_data.get("tools") or task_data.get("tools_required") or []
        tools = self.resolve_tools(tool_names)

        now = time.time()
        record = WorkerRecord(
            worker_id=w_id,
            task_id=t_id,
            role=role,
            task_description=desc,
            model=model,
            tools=tool_names,
            status=WorkerStateEnum.CREATED,
            created_at=now
        )
        self.worker_records[w_id] = record

        # Instantiate ephemeral Agent
        instructions = f"You are an ephemeral worker agent [{w_id}] with role: {role}.\nTask: {desc}\nFocus strictly on your assigned subtask output."
        agent = Agent(
            name=f"{role.replace(' ', '')}_{t_id}",
            instructions=instructions,
            tools=tools,
            model=model
        )
        self.active_workers[w_id] = agent
        logger.info("Generated ephemeral worker [%s] for task '%s' with model '%s'", w_id, t_id, model)

        return agent, record

    async def execute_worker(
        self,
        worker_id: str,
        prompt: str,
        budget_tracker=None
    ) -> Dict[str, Any]:
        """
        Executes an ephemeral worker, tracks status & execution timing, and updates worker state.
        """
        if worker_id not in self.active_workers or worker_id not in self.worker_records:
            raise ValueError(f"Worker '{worker_id}' not found in active worker pool.")

        agent = self.active_workers[worker_id]
        record = self.worker_records[worker_id]

        record.status = WorkerStateEnum.RUNNING
        t0 = time.time()

        try:
            result = await Runner.run(agent, prompt)
            dur = time.time() - t0
            output_text = result.final_output

            if budget_tracker:
                budget_tracker.record_usage(model=record.model, tokens_used=600)

            record.status = WorkerStateEnum.COMPLETED
            record.result = output_text
            record.execution_time = round(dur, 3)
            record.completed_at = time.time()
            record.token_usage = 600

            logger.info("Worker [%s] completed task '%s' in %.2fs", worker_id, record.task_id, dur)
            return {"worker_id": worker_id, "task_id": record.task_id, "status": WorkerStateEnum.COMPLETED, "output": output_text, "duration": dur}

        except Exception as e:
            dur = time.time() - t0
            err_msg = f"Error: {str(e)}"
            record.status = WorkerStateEnum.FAILED
            record.error = err_msg
            record.execution_time = round(dur, 3)
            record.completed_at = time.time()

            logger.error("Worker [%s] failed on task '%s': %s", worker_id, record.task_id, err_msg)
            return {"worker_id": worker_id, "task_id": record.task_id, "status": WorkerStateEnum.FAILED, "output": err_msg, "duration": dur}

    def retire_worker(self, worker_id: str):
        """
        Retires an ephemeral worker, removing it from active pool to free resources.
        """
        if worker_id in self.worker_records:
            record = self.worker_records[worker_id]
            record.status = WorkerStateEnum.RETIRED
            self.retired_workers[worker_id] = record

        if worker_id in self.active_workers:
            del self.active_workers[worker_id]
            logger.info("Retired ephemeral worker [%s]", worker_id)

    def get_active_workers(self) -> List[WorkerRecord]:
        return [r for r in self.worker_records.values() if r.status in [WorkerStateEnum.CREATED, WorkerStateEnum.RUNNING]]

    def get_retired_workers(self) -> List[WorkerRecord]:
        return list(self.retired_workers.values())
