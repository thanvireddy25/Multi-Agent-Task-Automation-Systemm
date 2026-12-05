import uuid
import asyncio
import logging
from typing import Dict, Any, List, Optional
from dynaagent.coordinator.coordinator import MasterCoordinator

logger = logging.getLogger("dynaagent.api.service")

class TaskService:
    """
    Service Layer encapsulating all business logic for task execution, monitoring,
    DAG topology, agent tracking, log streams, and task cancellation.
    ISOLATES route handlers from engine implementation details.
    """
    def __init__(self, coordinator: Optional[MasterCoordinator] = None):
        self.coordinator = coordinator or MasterCoordinator()
        self.active_tasks: Dict[str, asyncio.Task] = {}
        self.task_owners: Dict[str, Optional[str]] = {}

    async def submit_task(
        self,
        question: str,
        budget_options: Optional[Dict[str, Any]] = None,
        run_in_background: bool = False,
        task_id: Optional[str] = None,
        user_id: Optional[str] = None,
        conversation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        task_id = task_id or f"task_{uuid.uuid4().hex[:8]}"
        self.task_owners[task_id] = user_id

        if run_in_background:
            self.coordinator.memory.sqlite.create_task(
                task_id, question, user_id=user_id, conversation_id=conversation_id
            )
            bg_task = asyncio.create_task(
                self.coordinator.execute(
                    question,
                    task_id=task_id,
                    budget_options=budget_options,
                    user_id=user_id,
                    conversation_id=conversation_id
                )
            )
            self.active_tasks[task_id] = bg_task
            return {
                "task_id": task_id,
                "status": "RUNNING",
                "message": "Task submitted for background execution."
            }
        else:
            res = await self.coordinator.execute(
                question,
                task_id=task_id,
                budget_options=budget_options,
                user_id=user_id,
                conversation_id=conversation_id
            )
            return res

    def list_tasks(
        self,
        limit: int = 20,
        offset: int = 0,
        user_id: Optional[str] = None,
        unowned_only: bool = False
    ) -> List[Dict[str, Any]]:
        return self.coordinator.memory.sqlite.list_tasks(
            limit=limit,
            offset=offset,
            user_id=user_id,
            unowned_only=unowned_only
        )

    def get_task_details(self, task_id: str) -> Dict[str, Any]:
        task = self.coordinator.memory.sqlite.get_task(task_id)
        if not task:
            return {}
        return task

    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        task = self.coordinator.memory.sqlite.get_task(task_id)
        if not task:
            return {}

        metrics = self.coordinator.memory.sqlite.get_execution_metrics(task_id)
        metric_data = metrics[0] if metrics else {}

        return {
            "task_id": task_id,
            "status": task.get("status", "UNKNOWN"),
            "coordinator_state": self.coordinator.state,
            "question": task.get("question", ""),
            "duration_sec": self.coordinator.budget.elapsed_time() if task.get("status") == "RUNNING" else task.get("duration_sec", 0.0),
            "total_tokens": self.coordinator.budget.current_tokens if task.get("status") == "RUNNING" else task.get("total_tokens", 0),
            "estimated_cost": self.coordinator.budget.current_cost if task.get("status") == "RUNNING" else task.get("estimated_cost", 0.0),
            "created_at": task.get("created_at"),
            "completed_at": task.get("completed_at"),
            "metrics": metric_data,
            "budget": self.coordinator.budget.get_summary(),
            "active_workers": list(self.coordinator.active_workers),
            "completed_workers": list(self.coordinator.completed_workers.keys()),
            "failed_workers": list(self.coordinator.failed_workers.keys()),
            "dag": self.coordinator.dag.to_dict(),
            "tools_used": list(self.coordinator.tool_generator.tool_map.keys()),
            "convergence": getattr(self.coordinator.convergence, "latest_status", {}),
            "final_answer": task.get("final_answer")
        }

    def get_task_agents(self, task_id: str) -> Dict[str, Any]:
        traces = self.coordinator.memory.sqlite.get_agent_traces(task_id)
        workers = self.coordinator.memory.sqlite.get_worker_history(task_id=task_id)
        active_workers = [
            r for r in self.coordinator.lifecycle.get_monitoring_info()
            if r.get("task_id") == task_id or r.get("name") in self.coordinator.active_workers
        ]
        return {
            "task_id": task_id,
            "active_workers": active_workers,
            "historical_workers": workers,
            "agent_traces": traces
        }

    def get_task_dag(self, task_id: str) -> Dict[str, Any]:
        nodes = self.coordinator.memory.sqlite.get_dag_nodes(task_id)
        return {
            "task_id": task_id,
            "nodes": nodes,
            "count": len(nodes)
        }

    def get_task_history(self, task_id: str) -> Dict[str, Any]:
        traces = self.coordinator.memory.sqlite.get_agent_traces(task_id)
        logs = self.coordinator.memory.sqlite.get_logs(task_id)
        return {
            "task_id": task_id,
            "agent_traces": traces,
            "execution_logs": logs
        }

    def get_task_logs(
        self,
        task_id: Optional[str] = None,
        event_type: Optional[str] = None,
        agent_name: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 500,
        user_id: Optional[str] = None,
        unowned_only: bool = False
    ) -> List[Dict[str, Any]]:
        return self.coordinator.memory.get_logs(
            task_id=task_id,
            event_type=event_type,
            agent_name=agent_name,
            search=search,
            limit=limit,
            user_id=user_id,
            unowned_only=unowned_only
        )

    def delete_task(self, task_id: str) -> bool:
        self.task_owners.pop(task_id, None)
        return self.coordinator.memory.delete_task_memory(task_id)

    def stop_task(self, task_id: str) -> Dict[str, Any]:
        task = self.coordinator.memory.sqlite.get_task(task_id)
        if not task:
            return {"task_id": task_id, "status": "NOT_FOUND", "stopped": False}

        if task_id in self.active_tasks:
            bg_task = self.active_tasks.pop(task_id)
            if not bg_task.done():
                bg_task.cancel()

        self.coordinator.memory.finish_task_session(task_id, "STOPPED", "Task manually stopped by user.")
        return {"task_id": task_id, "status": "STOPPED", "stopped": True}
