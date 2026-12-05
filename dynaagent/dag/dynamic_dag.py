import time
import logging
import networkx as nx
from typing import Dict, Any, List, Set, Optional, Tuple

logger = logging.getLogger("dynaagent.dag.graph")

class CircularDependencyError(Exception):
    """Raised when an operation would introduce a cycle into the DAG."""
    pass

class NodeStatus:
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"

class AdaptiveDynamicDAG:
    """
    Adaptive Dynamic DAG Manager using NetworkX.
    Supports dynamic node/edge mutations during execution, cycle prevention,
    dependency readiness resolution, parallel execution levels, and visualization payload formatting.
    """
    def __init__(self):
        self.graph = nx.DiGraph()
        self.nodes_data: Dict[str, Dict[str, Any]] = {}

    def clear(self):
        self.graph.clear()
        self.nodes_data.clear()

    def add_task(
        self,
        task_id: str,
        label: str,
        agent_name: str = "Worker",
        role: str = "Assistant",
        instructions: str = "",
        model: str = "gpt-5-mini",
        tools: Optional[List[str]] = None,
        dependencies: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Adds a new task to the DAG. Raises CircularDependencyError if a cycle would be created.
        """
        deps = dependencies or []
        tools_list = tools or []
        now = time.time()

        # Check if node already exists; if so, update metadata
        if task_id in self.nodes_data:
            node = self.nodes_data[task_id]
            node["label"] = label
            node["agent_name"] = agent_name
            node["role"] = role
            node["instructions"] = instructions
            node["model"] = model
            node["tools"] = tools_list
            if metadata:
                node["metadata"].update(metadata)
        else:
            node = {
                "id": task_id,
                "task_id": task_id,
                "label": label,
                "agent_name": agent_name,
                "role": role,
                "instructions": instructions,
                "model": model,
                "tools": tools_list,
                "dependencies": list(deps),
                "status": NodeStatus.PENDING,
                "result": None,
                "error": None,
                "created_at": now,
                "started_at": None,
                "completed_at": None,
                "duration": None,
                "metadata": metadata or {}
            }
            self.nodes_data[task_id] = node
            self.graph.add_node(task_id)

        # Add edges for dependencies
        edges_added = []
        for dep_id in deps:
            if dep_id in self.nodes_data:
                self.graph.add_edge(dep_id, task_id)
                edges_added.append((dep_id, task_id))

        # Validate cycle-free constraint
        if not nx.is_directed_acyclic_graph(self.graph):
            # Rollback edges added
            for u, v in edges_added:
                if self.graph.has_edge(u, v):
                    self.graph.remove_edge(u, v)
            if task_id in self.nodes_data and len(list(self.graph.in_edges(task_id))) == 0 and len(list(self.graph.out_edges(task_id))) == 0:
                self.graph.remove_node(task_id)
                del self.nodes_data[task_id]
            raise CircularDependencyError(f"Adding task '{task_id}' with dependencies {deps} creates a circular dependency!")

        return node

    def add_dependency(self, task_id: str, depends_on_id: str) -> bool:
        """
        Adds a dependency edge: depends_on_id -> task_id.
        Raises CircularDependencyError if cycle introduced.
        """
        if task_id not in self.nodes_data or depends_on_id not in self.nodes_data:
            return False

        if depends_on_id not in self.nodes_data[task_id]["dependencies"]:
            self.nodes_data[task_id]["dependencies"].append(depends_on_id)

        self.graph.add_edge(depends_on_id, task_id)

        if not nx.is_directed_acyclic_graph(self.graph):
            self.graph.remove_edge(depends_on_id, task_id)
            self.nodes_data[task_id]["dependencies"].remove(depends_on_id)
            raise CircularDependencyError(f"Adding dependency '{depends_on_id}' -> '{task_id}' creates a circular dependency!")

        return True

    def remove_task(self, task_id: str):
        """
        Removes a task node and its associated edges from the graph.
        """
        if task_id in self.nodes_data:
            del self.nodes_data[task_id]
        if self.graph.has_node(task_id):
            self.graph.remove_node(task_id)

        # Clean up dependency lists in remaining nodes
        for node in self.nodes_data.values():
            if task_id in node["dependencies"]:
                node["dependencies"].remove(task_id)

    def mark_running(self, task_id: str):
        if task_id in self.nodes_data:
            self.nodes_data[task_id]["status"] = NodeStatus.RUNNING
            self.nodes_data[task_id]["started_at"] = time.time()

    def mark_completed(self, task_id: str, result: Optional[str] = None):
        if task_id in self.nodes_data:
            now = time.time()
            node = self.nodes_data[task_id]
            node["status"] = NodeStatus.COMPLETED
            node["result"] = result
            node["completed_at"] = now
            if node["started_at"]:
                node["duration"] = round(now - node["started_at"], 3)

    def mark_failed(self, task_id: str, error: Optional[str] = None):
        if task_id in self.nodes_data:
            now = time.time()
            node = self.nodes_data[task_id]
            node["status"] = NodeStatus.FAILED
            node["error"] = error
            node["completed_at"] = now
            if node["started_at"]:
                node["duration"] = round(now - node["started_at"], 3)

    def mark_skipped(self, task_id: str, error: Optional[str] = None):
        if task_id in self.nodes_data:
            node = self.nodes_data[task_id]
            node["status"] = NodeStatus.SKIPPED
            node["error"] = error or "Skipped"

    def update_node_status(self, task_id: str, status: str, result: Optional[str] = None, error: Optional[str] = None):
        if task_id in self.nodes_data:
            node = self.nodes_data[task_id]
            node["status"] = status
            if result is not None:
                node["result"] = result
            if error is not None:
                node["error"] = error

    def get_ready_tasks(self) -> List[Dict[str, Any]]:
        """
        Returns tasks whose status is PENDING and whose dependencies are ALL COMPLETED.
        """
        ready = []
        for n_id, n_data in self.nodes_data.items():
            if n_data["status"] == NodeStatus.PENDING:
                preds = list(self.graph.predecessors(n_id))
                if all(self.nodes_data[p]["status"] == NodeStatus.COMPLETED for p in preds if p in self.nodes_data):
                    ready.append(n_data)
        return ready

    def get_pending_tasks(self) -> List[Dict[str, Any]]:
        return [n for n in self.nodes_data.values() if n["status"] == NodeStatus.PENDING]

    def get_completed_tasks(self) -> List[Dict[str, Any]]:
        return [n for n in self.nodes_data.values() if n["status"] == NodeStatus.COMPLETED]

    def get_failed_tasks(self) -> List[Dict[str, Any]]:
        return [n for n in self.nodes_data.values() if n["status"] == NodeStatus.FAILED]

    def build_from_subtasks(self, subtasks: List[Dict[str, Any]]):
        """
        Clears and initializes DAG graph from subtasks decomposition list.
        """
        self.clear()
        for subtask in subtasks:
            t_id = subtask.get("task_id") or subtask.get("id") or f"task_{len(self.nodes_data)+1}"
            label = subtask.get("description") or subtask.get("label") or t_id
            agent_name = subtask.get("agent_name") or f"{subtask.get('required_skill', 'Worker').replace(' ', '')}Agent"
            role = subtask.get("role") or subtask.get("required_skill") or "Assistant"
            instructions = subtask.get("instructions") or subtask.get("description") or ""
            model = subtask.get("model", "gpt-5-mini")
            tools = subtask.get("tools") or subtask.get("tools_required") or []
            deps = subtask.get("dependencies", [])

            self.add_task(
                task_id=t_id,
                label=label,
                agent_name=agent_name,
                role=role,
                instructions=instructions,
                model=model,
                tools=tools,
                dependencies=deps
            )

    def dynamically_add_discovered_task(
        self,
        label: str,
        discovered_by_agent: str,
        dependencies: Optional[List[str]] = None,
        role: str = "Discovered Specialist"
    ) -> Dict[str, Any]:
        """
        Allows workers/coordinator to dynamically discover and insert a new required subtask into the DAG at runtime.
        """
        new_id = f"task_dyn_{len(self.nodes_data) + 1}"
        agent_name = f"DynWorker_{len(self.nodes_data) + 1}"
        node = self.add_task(
            task_id=new_id,
            label=label,
            agent_name=agent_name,
            role=role,
            instructions=f"Dynamically discovered subtask by {discovered_by_agent}: {label}",
            dependencies=dependencies or []
        )
        logger.info("Dynamically added subtask [%s] discovered by '%s'", new_id, discovered_by_agent)
        return node

    def validate_dag(self) -> Tuple[bool, str]:
        """
        Validates that the DAG is non-empty, cycle-free, and all dependencies are valid node references.
        """
        if not self.nodes_data:
            return False, "DAG graph is empty"

        if not nx.is_directed_acyclic_graph(self.graph):
            return False, "DAG contains circular dependencies"

        for n_id, n_data in self.nodes_data.items():
            for dep_id in n_data["dependencies"]:
                if dep_id not in self.nodes_data:
                    return False, f"Task '{n_id}' references missing dependency '{dep_id}'"

        return True, "DAG is valid"

    def get_parallel_execution_levels(self) -> List[List[str]]:
        """
        Groups task IDs into parallel topological execution levels.
        """
        if not self.graph.nodes:
            return []

        in_degree = dict(self.graph.in_degree())
        levels = []
        zero_in_degree = [node for node, deg in in_degree.items() if deg == 0]

        visited = set()
        while zero_in_degree:
            levels.append(zero_in_degree)
            visited.update(zero_in_degree)
            next_level = []
            for node in self.graph.nodes:
                if node not in visited:
                    preds = list(self.graph.predecessors(node))
                    if all(p in visited for p in preds):
                        next_level.append(node)
            zero_in_degree = next_level

        return levels

    def get_node(self, task_id: str) -> Optional[Dict[str, Any]]:
        return self.nodes_data.get(task_id)

    def get_node_context(self, task_id: str) -> str:
        preds = list(self.graph.predecessors(task_id))
        parts = []
        for p in preds:
            p_data = self.nodes_data.get(p, {})
            parts.append(f"Dependency [{p_data.get('label', p)}]: {p_data.get('result', 'N/A')}")
        return "\n".join(parts) if parts else "No direct dependencies."

    def to_dict(self) -> Dict[str, Any]:
        """
        Serializes DAG graph for React visualizer & API response.
        """
        nodes = []
        for n_id, n_data in self.nodes_data.items():
            nodes.append({
                "id": n_id,
                "task_id": n_id,
                "label": n_data["label"],
                "agent_name": n_data["agent_name"],
                "role": n_data["role"],
                "status": n_data["status"],
                "dependencies": n_data["dependencies"],
                "result": n_data["result"],
                "error": n_data["error"],
                "started_at": n_data["started_at"],
                "completed_at": n_data["completed_at"],
                "duration": n_data["duration"]
            })

        edges = []
        for u, v in self.graph.edges():
            edges.append({"source": u, "target": v})

        return {
            "nodes": nodes,
            "edges": edges,
            "execution_levels": self.get_parallel_execution_levels(),
            "summary": {
                "total": len(nodes),
                "pending": len(self.get_pending_tasks()),
                "completed": len(self.get_completed_tasks()),
                "failed": len(self.get_failed_tasks()),
                "is_valid": self.validate_dag()[0]
            }
        }
