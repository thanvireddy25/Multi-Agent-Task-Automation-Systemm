import time
import logging
from typing import Dict, Any, List, Optional
from agents import Agent
from dynaagent.schemas.models import WorkerRecord, WorkerStateEnum

logger = logging.getLogger("dynaagent.agents.lifecycle")

class AgentState(WorkerStateEnum):
    """Alias for WorkerStateEnum compatibility."""
    IDLE = "CREATED"

class AgentLifecycleManager:
    """
    Manages complete worker agent lifecycle transitions:
    CREATED -> INITIALIZED -> RUNNING -> WAITING / TOOL_USE -> COMPLETED or FAILED -> RETIRED

    Responsibilities:
    - Unique worker ID and task tracking
    - Granular state & timestamp management
    - Current tool usage tracking
    - Result, error, token usage, and execution duration recording
    - Automatic worker retirement & orphan worker cleanup
    - Active & historical worker monitoring queries
    """
    def __init__(self):
        self.active_agents: Dict[str, Agent] = {}
        self.worker_records: Dict[str, WorkerRecord] = {}

    def create_worker(
        self,
        worker_id: str,
        task_id: str,
        role: str,
        task_description: str,
        model: str,
        tools: List[str]
    ) -> WorkerRecord:
        now = time.time()
        record = WorkerRecord(
            worker_id=worker_id,
            task_id=task_id,
            role=role,
            task_description=task_description,
            model=model,
            tools=tools,
            status=WorkerStateEnum.CREATED,
            created_at=now
        )
        self.worker_records[worker_id] = record
        logger.info("Worker [%s] CREATED for subtask '%s' (Role: %s)", worker_id, task_id, role)
        return record

    def initialize_worker(self, worker_id: str, agent: Agent) -> WorkerRecord:
        if worker_id in self.worker_records:
            record = self.worker_records[worker_id]
            record.status = WorkerStateEnum.INITIALIZED
            record.initialized_at = time.time()
            self.active_agents[worker_id] = agent
            logger.info("Worker [%s] INITIALIZED with Agent [%s]", worker_id, agent.name)
            return record
        raise KeyError(f"Worker '{worker_id}' not found.")

    def set_running(self, worker_id: str) -> WorkerRecord:
        if worker_id in self.worker_records:
            record = self.worker_records[worker_id]
            record.status = WorkerStateEnum.RUNNING
            record.started_at = time.time()
            logger.info("Worker [%s] RUNNING subtask '%s'", worker_id, record.task_id)
            return record
        raise KeyError(f"Worker '{worker_id}' not found.")

    def set_tool_use(self, worker_id: str, tool_name: str, waiting: bool = False) -> WorkerRecord:
        if worker_id in self.worker_records:
            record = self.worker_records[worker_id]
            record.status = WorkerStateEnum.WAITING_TOOL if waiting else WorkerStateEnum.TOOL_USE
            record.current_tool = tool_name
            logger.info("Worker [%s] TOOL_USE: '%s' (Waiting: %s)", worker_id, tool_name, waiting)
            return record
        raise KeyError(f"Worker '{worker_id}' not found.")

    def complete_worker(
        self,
        worker_id: str,
        result: str,
        token_usage: int = 0,
        execution_time: float = 0.0,
        auto_retire: bool = True
    ) -> WorkerRecord:
        if worker_id in self.worker_records:
            record = self.worker_records[worker_id]
            now = time.time()
            record.status = WorkerStateEnum.COMPLETED
            record.result = result
            record.token_usage = token_usage
            record.execution_time = round(execution_time, 3)
            record.completed_at = now
            record.current_tool = None
            logger.info("Worker [%s] COMPLETED in %.2fs (Tokens: %d)", worker_id, execution_time, token_usage)

            if auto_retire:
                self.retire_worker(worker_id)
            return record
        raise KeyError(f"Worker '{worker_id}' not found.")

    def fail_worker(
        self,
        worker_id: str,
        error: str,
        execution_time: float = 0.0,
        auto_retire: bool = True
    ) -> WorkerRecord:
        if worker_id in self.worker_records:
            record = self.worker_records[worker_id]
            now = time.time()
            record.status = WorkerStateEnum.FAILED
            record.error = error
            record.execution_time = round(execution_time, 3)
            record.completed_at = now
            record.current_tool = None
            logger.error("Worker [%s] FAILED: %s", worker_id, error)

            if auto_retire:
                self.retire_worker(worker_id)
            return record
        raise KeyError(f"Worker '{worker_id}' not found.")

    def retire_worker(self, worker_id: str) -> WorkerRecord:
        if worker_id in self.worker_records:
            record = self.worker_records[worker_id]
            record.status = WorkerStateEnum.RETIRED
            record.retired_at = time.time()
            record.current_tool = None
            # Teardown active reference to prevent orphan worker leaks
            self.active_agents.pop(worker_id, None)
            logger.info("Worker [%s] RETIRED and active references cleared", worker_id)
            return record
        raise KeyError(f"Worker '{worker_id}' not found.")

    def cleanup_orphan_workers(self) -> int:
        """
        Cleans up any orphan active workers that have finished or been left in stale states.
        Retires them automatically.
        """
        count = 0
        for w_id in list(self.worker_records.keys()):
            record = self.worker_records[w_id]
            if record.status not in [WorkerStateEnum.RETIRED]:
                if record.status in [WorkerStateEnum.COMPLETED, WorkerStateEnum.FAILED]:
                    self.retire_worker(w_id)
                    count += 1
                elif w_id not in self.active_agents and record.status in [WorkerStateEnum.CREATED, WorkerStateEnum.INITIALIZED]:
                    self.retire_worker(w_id)
                    count += 1
        return count

    # --- Query APIs ---

    def get_active_workers(self) -> List[WorkerRecord]:
        return [
            r for r in self.worker_records.values()
            if r.status in [WorkerStateEnum.CREATED, WorkerStateEnum.INITIALIZED, WorkerStateEnum.RUNNING, WorkerStateEnum.TOOL_USE, WorkerStateEnum.WAITING_TOOL]
        ]

    def get_historical_workers(self) -> List[WorkerRecord]:
        return [
            r for r in self.worker_records.values()
            if r.status in [WorkerStateEnum.COMPLETED, WorkerStateEnum.FAILED, WorkerStateEnum.RETIRED]
        ]

    def get_worker_status(self, worker_id: str) -> Optional[WorkerRecord]:
        return self.worker_records.get(worker_id)

    def get_monitoring_info(self) -> List[Dict[str, Any]]:
        out = []
        for r in self.worker_records.values():
            d = r.model_dump()
            d["name"] = r.worker_id
            d["state"] = r.status
            out.append(d)
        return out


    # Backward compatibility wrappers
    def register_agent(self, name: str, agent: Agent, role: str, model: str, tools: List[Any], instructions: str):
        w_id = name
        self.create_worker(w_id, w_id, role, instructions, model, [getattr(t, "name", str(t)) for t in tools])
        self.initialize_worker(w_id, agent)

    def set_state(self, name: str, state: str):
        if name in self.worker_records:
            self.worker_records[name].status = state

    def record_execution(self, name: str, duration: float, success: bool = True):
        if name in self.worker_records:
            if success:
                self.complete_worker(name, "Completed execution", execution_time=duration, auto_retire=True)
            else:
                self.fail_worker(name, "Failed execution", execution_time=duration, auto_retire=True)

    def get_agent(self, name: str) -> Optional[Agent]:
        return self.active_agents.get(name)

    def clear(self):
        self.active_agents.clear()
        self.worker_records.clear()

DynamicAgentLifecycleManager = AgentLifecycleManager

