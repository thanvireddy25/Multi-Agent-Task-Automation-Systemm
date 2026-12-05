import time
import asyncio
import logging
from typing import Dict, Any, List, Optional, Callable

from dynaagent.dag.dynamic_dag import AdaptiveDynamicDAG, NodeStatus
from dynaagent.agents.worker_manager import WorkerManager
from dynaagent.memory.hierarchical_memory import HierarchicalMemory
from dynaagent.budget.budget_manager import BudgetManager
from dynaagent.utils.config import settings

from prompts import work

logger = logging.getLogger("dynaagent.execution.engine")

class ParallelExecutionEngine:
    """
    Asynchronous Parallel Execution Engine for DYNAAGENT.
    Executes independent ready tasks concurrently using asyncio and asyncio.Semaphore,
    respecting DAG dependencies, capturing worker metrics, and handling worker failures gracefully.
    """
    def __init__(
        self,
        budget_manager: Optional[BudgetManager] = None,
        memory_manager: Optional[HierarchicalMemory] = None,
        max_concurrency: int = settings.MAX_CONCURRENT_WORKERS
    ):
        self.budget = budget_manager or BudgetManager()
        self.memory = memory_manager
        self.max_concurrency = max_concurrency
        self.semaphore = asyncio.Semaphore(max_concurrency)

    def _mark_descendants_skipped(self, dag: AdaptiveDynamicDAG, failed_node_id: str):
        """
        Recursively marks dependent subtasks of a failed task as SKIPPED.
        """
        for n_id, n_data in list(dag.nodes_data.items()):
            if failed_node_id in n_data["dependencies"] and n_data["status"] == NodeStatus.PENDING:
                dag.update_node_status(n_id, NodeStatus.SKIPPED, error=f"Skipped due to upstream dependency '{failed_node_id}' failure")
                logger.warning("Subtask [%s] skipped because dependency [%s] failed", n_id, failed_node_id)
                self._mark_descendants_skipped(dag, n_id)

    async def execute_ready_tasks(
        self,
        task_id: str,
        question: str,
        dag: AdaptiveDynamicDAG,
        worker_manager: WorkerManager,
        event_trigger: Optional[Callable] = None,
        mock_runner: Optional[Callable] = None
    ) -> List[Dict[str, Any]]:
        """
        Executes ready tasks concurrently while enforcing max_concurrency limit.
        """
        results = []

        while True:
            self.budget.check_limits()
            ready_nodes = dag.get_ready_tasks()

            if not ready_nodes:
                break

            logger.info("Parallel Engine found %d ready tasks: %s", len(ready_nodes), [n["task_id"] for n in ready_nodes])

            async def run_single_task(node_data: Dict[str, Any]) -> Dict[str, Any]:
                async with self.semaphore:
                    node_id = node_data["task_id"]
                    dag.mark_running(node_id)
                    if self.memory:
                        self.memory.sqlite.update_dag_node(task_id, node_id, NodeStatus.RUNNING)

                    if event_trigger:
                        event_trigger("ExecutionEngine", f"Started worker for [{node_data['label']}]", task_id=task_id, node_id=node_id, event_type="NODE_START")

                    # Generate worker using WorkerManager
                    agent_instance, record = worker_manager.generate_worker(node_data)
                    w_id = record.worker_id

                    parent_context = dag.get_node_context(node_id)
                    prompt = work(
                        record.role,
                        record.role,
                        f"Subtask: {node_data['label']}\nTask: {question}",
                        parent_context,
                        1
                    )

                    t0 = time.time()
                    try:
                        if mock_runner:
                            out_text = await mock_runner(agent_instance, prompt)
                            dur = time.time() - t0
                            record.status = "COMPLETED"
                            record.result = out_text
                            record.execution_time = round(dur, 3)
                            record.token_usage = 300
                        else:
                            exec_res = await worker_manager.execute_worker(w_id, prompt, budget_tracker=self.budget)
                            out_text = exec_res["output"]
                            dur = exec_res["duration"]

                        # Update DAG & Memory
                        dag.mark_completed(node_id, result=out_text)
                        if self.memory:
                            self.memory.sqlite.update_dag_node(task_id, node_id, NodeStatus.COMPLETED, result=out_text)
                            self.memory.record_worker_output(task_id, record.role, out_text)
                            self.memory.sqlite.record_agent_trace(
                                task_id=task_id,
                                agent_name=record.role,
                                role=record.role,
                                model=record.model,
                                input_prompt=prompt,
                                output_response=out_text,
                                tools_used=record.tools,
                                duration_sec=dur
                            )

                        if event_trigger:
                            event_trigger(record.role, out_text, task_id=task_id, node_id=node_id, event_type="NODE_COMPLETE")

                        # Ephemeral worker retirement
                        worker_manager.retire_worker(w_id)

                        return {
                            "node_id": node_id,
                            "worker_id": w_id,
                            "agent": record.role,
                            "output": out_text,
                            "status": NodeStatus.COMPLETED,
                            "duration": dur,
                            "tokens": record.token_usage
                        }

                    except Exception as e:
                        dur = time.time() - t0
                        err_msg = f"Worker Failure: {str(e)}"
                        dag.mark_failed(node_id, error=err_msg)

                        if self.memory:
                            self.memory.sqlite.update_dag_node(task_id, node_id, NodeStatus.FAILED, result=err_msg)

                        if event_trigger:
                            event_trigger(record.role, err_msg, task_id=task_id, node_id=node_id, event_type="NODE_FAILED")

                        # Mark dependent tasks as SKIPPED so non-dependent parallel subtasks continue cleanly!
                        self._mark_descendants_skipped(dag, node_id)

                        # Retire failed ephemeral worker
                        worker_manager.retire_worker(w_id)

                        return {
                            "node_id": node_id,
                            "worker_id": w_id,
                            "agent": record.role,
                            "output": err_msg,
                            "status": NodeStatus.FAILED,
                            "duration": dur,
                            "tokens": 0
                        }

            # Concurrent execution of current ready batch
            batch_results = await asyncio.gather(*[run_single_task(nd) for nd in ready_nodes])
            results.extend(batch_results)
            self.budget.increment_step()

        return results
