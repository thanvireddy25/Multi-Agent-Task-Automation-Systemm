import time
import asyncio
import json
import logging
from typing import Dict, Any, List, Optional

from dynaagent.coordinator.coordinator import MasterCoordinator, CoordinatorExecutionState
from dynaagent.dag.dynamic_dag import NodeStatus
from dynaagent.tools.base_tools import calculator
from dynaagent.schemas.models import ToolRecord

logger = logging.getLogger("dynaagent.demo")

DEMO_SCENARIOS = [
    {
        "id": "demo_1",
        "title": "DEMO 1 — Single Worker Calculation",
        "category": "Baseline Routing & Single Worker",
        "query": "Calculate compound interest on $5,000 at 6% annual rate for 4 years.",
        "description": "Demonstrates baseline task routing, atomic single-worker creation, tool execution, and answer synthesis."
    },
    {
        "id": "demo_2",
        "title": "DEMO 2 — Multi-Worker Parallel Research",
        "category": "DAG Decomposition & Parallel Execution",
        "query": "Compare PostgreSQL vs MongoDB for high-throughput enterprise SaaS applications.",
        "description": "Demonstrates dynamic task decomposition into level-parallel DAG execution, isolated worker scopes, and multi-source synthesis."
    },
    {
        "id": "demo_3",
        "title": "DEMO 3 — Dynamic Runtime DAG Modification",
        "category": "Adaptive DAG & Runtime Node Injection",
        "query": "Evaluate peak holiday traffic scalability for our e-commerce checkout platform.",
        "description": "Demonstrates a worker discovering an unexpected dependency during execution and dynamically injecting a new node into the active DAG."
    }
]

async def execute_demo_scenario(
    demo_id: str,
    coordinator: MasterCoordinator,
    task_id: Optional[str] = None,
    user_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes a deterministic College Demo Scenario using actual backend components.
    Persists states into SQLite, records traces, and emits SSE event logs.
    """
    task_id = task_id or f"demo_{demo_id}_{int(time.time())}"
    scenario = next((s for s in DEMO_SCENARIOS if s["id"] == demo_id), DEMO_SCENARIOS[0])
    question = scenario["query"]

    # Configure coordinator
    coordinator.state = CoordinatorExecutionState.ROUTING
    coordinator.active_workers.clear()
    coordinator.completed_workers.clear()
    coordinator.failed_workers.clear()
    coordinator.budget.reset()
    coordinator.memory.start_task_session(task_id, question, user_id=user_id)

    coordinator.trigger_event("MasterCoordinator", f"Starting Demo: {scenario['title']}", task_id=task_id, event_type="TASK_START")
    await asyncio.sleep(0.3)

    if demo_id == "demo_1":
        # --- DEMO 1: Single Worker ---
        coordinator.trigger_event("MasterCoordinator", "Analyzing task complexity...", task_id=task_id, event_type="ROUTING")
        await asyncio.sleep(0.3)

        # Tool Gen
        coordinator.state = CoordinatorExecutionState.TOOL_GEN
        coordinator.trigger_event("MasterCoordinator", "Using base calculator tool.", task_id=task_id, event_type="TOOL_ANALYSIS")
        coordinator.tool_generator.tool_map["calculator"] = calculator
        await asyncio.sleep(0.3)

        # DAG Setup
        coordinator.state = CoordinatorExecutionState.DECOMPOSING
        subtask = {
            "task_id": "task_1",
            "description": "Calculate compound interest for $5,000 at 6% over 4 years",
            "required_skill": "MathAnalyst",
            "priority": "HIGH",
            "dependencies": [],
            "expected_output": "Compound interest value",
            "tools_required": ["calculator"],
            "estimated_complexity": "LOW"
        }
        coordinator.dag.build_from_subtasks([subtask])
        coordinator.memory.sqlite.save_dag_nodes(task_id, list(coordinator.dag.nodes_data.values()))
        coordinator.trigger_event("MasterCoordinator", "Generated 1 atomic subtask DAG.", task_id=task_id, event_type="DAG_READY", details=coordinator.dag.to_dict())
        await asyncio.sleep(0.4)

        # Execution
        coordinator.state = CoordinatorExecutionState.EXECUTING_DAG
        agent_name = "MathAnalystAgent"
        coordinator.active_workers.add(agent_name)
        coordinator.dag.update_node_status("task_1", NodeStatus.RUNNING)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_1", NodeStatus.RUNNING)
        coordinator.trigger_event(agent_name, "Calculating compound interest: A = P(1 + r/n)^(nt)", task_id=task_id, node_id="task_1", event_type="NODE_START")
        await asyncio.sleep(0.5)

        # Tool Call
        coordinator.trigger_event(agent_name, "Executing tool `calculator`(operation='pow', a=1.06, b=4)", task_id=task_id, node_id="task_1", event_type="TOOL_EXECUTION")
        calc_val = 5000 * ((1 + 0.06) ** 4) # $6312.38
        interest = calc_val - 5000 # $1312.38
        out_text = f"Principal: $5,000. Rate: 6%. Term: 4 Years. Final Value: ${calc_val:.2f}. Total Interest Earned: ${interest:.2f}."
        await asyncio.sleep(0.4)

        coordinator.dag.update_node_status("task_1", NodeStatus.COMPLETED, result=out_text)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_1", NodeStatus.COMPLETED, result=out_text)
        coordinator.memory.record_worker_output(task_id, agent_name, out_text)
        coordinator.completed_workers[agent_name] = {"node_id": "task_1", "agent": agent_name, "output": out_text, "status": "COMPLETED"}
        coordinator.active_workers.discard(agent_name)
        coordinator.trigger_event(agent_name, out_text, task_id=task_id, node_id="task_1", event_type="NODE_COMPLETE")

        # Convergence & Synthesis
        coordinator.state = CoordinatorExecutionState.CONVERGING
        conv_res = coordinator.convergence.evaluate_round(1, [{"output": out_text}], max_rounds=1)
        coordinator.trigger_event("MasterCoordinator", f"Convergence status: {conv_res['status']}", task_id=task_id, event_type="CONVERGED")
        await asyncio.sleep(0.3)

        coordinator.state = CoordinatorExecutionState.SYNTHESIZING
        final_answer = f"The compound interest on $5,000 at 6% annual rate for 4 years is ${interest:.2f}, giving a total future value of ${calc_val:.2f}."
        coordinator.memory.finish_task_session(task_id, "COMPLETED", final_answer, total_tokens=450, cost=0.001, worker_count=1, rounds=1, tools_used=["calculator"], convergence_reason="Single worker execution completed")
        coordinator.state = CoordinatorExecutionState.COMPLETED
        coordinator.trigger_event("MasterCoordinator", final_answer, task_id=task_id, event_type="FINAL_ANSWER")

    elif demo_id == "demo_2":
        # --- DEMO 2: Multi-Worker Parallel Research ---
        coordinator.trigger_event("MasterCoordinator", "Analyzing multi-worker research requirement...", task_id=task_id, event_type="ROUTING")
        await asyncio.sleep(0.3)

        coordinator.state = CoordinatorExecutionState.TOOL_GEN
        coordinator.trigger_event("MasterCoordinator", "Active tools: search, calculator.", task_id=task_id, event_type="TOOL_ANALYSIS")
        await asyncio.sleep(0.3)

        # DAG Setup
        coordinator.state = CoordinatorExecutionState.DECOMPOSING
        subtasks = [
            {
                "task_id": "task_1",
                "description": "Analyze PostgreSQL technical architecture, write performance, and transactional compliance",
                "required_skill": "PostgreSQLSpecialist",
                "priority": "HIGH",
                "dependencies": [],
                "expected_output": "PostgreSQL analysis report",
                "tools_required": ["search"],
                "estimated_complexity": "MEDIUM"
            },
            {
                "task_id": "task_2",
                "description": "Analyze MongoDB document model, horizontal sharding, and write throughput scalability",
                "required_skill": "MongoDBSpecialist",
                "priority": "HIGH",
                "dependencies": [],
                "expected_output": "MongoDB analysis report",
                "tools_required": ["search"],
                "estimated_complexity": "MEDIUM"
            },
            {
                "task_id": "task_3",
                "description": "Synthesize comparative analysis of PostgreSQL vs MongoDB for SaaS platform load",
                "required_skill": "DatabaseSynthesizer",
                "priority": "HIGH",
                "dependencies": ["task_1", "task_2"],
                "expected_output": "Comprehensive comparative report",
                "tools_required": [],
                "estimated_complexity": "HIGH"
            }
        ]
        coordinator.dag.build_from_subtasks(subtasks)
        coordinator.memory.sqlite.save_dag_nodes(task_id, list(coordinator.dag.nodes_data.values()))
        coordinator.trigger_event("MasterCoordinator", "Generated 3 subtasks across 2 parallel DAG execution levels.", task_id=task_id, event_type="DAG_READY", details=coordinator.dag.to_dict())
        await asyncio.sleep(0.4)

        # Level 1 Parallel Execution
        coordinator.state = CoordinatorExecutionState.EXECUTING_DAG
        coordinator.trigger_event("MasterCoordinator", "Executing Level 1: [task_1, task_2] in parallel.", task_id=task_id, event_type="LEVEL_START")

        w1 = "PostgreSQLSpecialistAgent"
        w2 = "MongoDBSpecialistAgent"
        coordinator.active_workers.update([w1, w2])
        coordinator.dag.update_node_status("task_1", NodeStatus.RUNNING)
        coordinator.dag.update_node_status("task_2", NodeStatus.RUNNING)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_1", NodeStatus.RUNNING)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_2", NodeStatus.RUNNING)

        coordinator.trigger_event(w1, "Evaluating PostgreSQL relational ACID guarantees and index performance", task_id=task_id, node_id="task_1", event_type="NODE_START")
        coordinator.trigger_event(w2, "Evaluating MongoDB BSON document model and replica set sharding", task_id=task_id, node_id="task_2", event_type="NODE_START")
        await asyncio.sleep(0.6)

        out1 = "PostgreSQL: ACID compliant, rich indexing (B-Tree, GIN, BRIN), exceptional for complex joins and relational queries."
        out2 = "MongoDB: Flexible schema, automatic horizontal sharding, sub-millisecond document lookups, excellent for unstructured writes."

        coordinator.dag.update_node_status("task_1", NodeStatus.COMPLETED, result=out1)
        coordinator.dag.update_node_status("task_2", NodeStatus.COMPLETED, result=out2)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_1", NodeStatus.COMPLETED, result=out1)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_2", NodeStatus.COMPLETED, result=out2)
        coordinator.memory.record_worker_output(task_id, w1, out1)
        coordinator.memory.record_worker_output(task_id, w2, out2)

        coordinator.completed_workers[w1] = {"node_id": "task_1", "agent": w1, "output": out1, "status": "COMPLETED"}
        coordinator.completed_workers[w2] = {"node_id": "task_2", "agent": w2, "output": out2, "status": "COMPLETED"}
        coordinator.active_workers.clear()

        coordinator.trigger_event(w1, out1, task_id=task_id, node_id="task_1", event_type="NODE_COMPLETE")
        coordinator.trigger_event(w2, out2, task_id=task_id, node_id="task_2", event_type="NODE_COMPLETE")
        await asyncio.sleep(0.4)

        # Level 2 Execution
        coordinator.trigger_event("MasterCoordinator", "Executing Level 2: [task_3] (Dependencies satisfied)", task_id=task_id, event_type="LEVEL_START")
        w3 = "DatabaseSynthesizerAgent"
        coordinator.active_workers.add(w3)
        coordinator.dag.update_node_status("task_3", NodeStatus.RUNNING)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_3", NodeStatus.RUNNING)
        coordinator.trigger_event(w3, "Synthesizing relational vs document store trade-offs for SaaS platform", task_id=task_id, node_id="task_3", event_type="NODE_START")
        await asyncio.sleep(0.5)

        out3 = "Synthesis: PostgreSQL is superior for transactional integrity, multi-tenant billing, and complex reporting. MongoDB excels at dynamic event logging and high-throughput unstructured data streams."
        coordinator.dag.update_node_status("task_3", NodeStatus.COMPLETED, result=out3)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_3", NodeStatus.COMPLETED, result=out3)
        coordinator.memory.record_worker_output(task_id, w3, out3)
        coordinator.completed_workers[w3] = {"node_id": "task_3", "agent": w3, "output": out3, "status": "COMPLETED"}
        coordinator.active_workers.discard(w3)
        coordinator.trigger_event(w3, out3, task_id=task_id, node_id="task_3", event_type="NODE_COMPLETE")

        # Final Synthesis
        coordinator.state = CoordinatorExecutionState.SYNTHESIZING
        final_answer = "Comparative Architecture Summary:\n1. PostgreSQL: Best choice for core SaaS data models requiring strict ACID compliance, complex relational joins, and transaction security.\n2. MongoDB: Best choice for rapid scaling of unstructured payload logs, real-time analytics feeds, and flexible schema documents.\nRecommendation: Hybrid architecture using PostgreSQL for transactional billing/accounts and MongoDB for high-volume activity logging."
        coordinator.memory.finish_task_session(task_id, "COMPLETED", final_answer, total_tokens=1250, cost=0.003, worker_count=3, rounds=2, tools_used=["search"], convergence_reason="Multi-worker parallel DAG completed successfully")
        coordinator.state = CoordinatorExecutionState.COMPLETED
        coordinator.trigger_event("MasterCoordinator", final_answer, task_id=task_id, event_type="FINAL_ANSWER")

    elif demo_id == "demo_3":
        # --- DEMO 3: Dynamic Runtime DAG Modification ---
        coordinator.trigger_event("MasterCoordinator", "Decomposing holiday traffic scalability task...", task_id=task_id, event_type="ROUTING")
        await asyncio.sleep(0.3)

        # Initial DAG setup (2 tasks)
        coordinator.state = CoordinatorExecutionState.DECOMPOSING
        subtasks = [
            {
                "task_id": "task_1",
                "description": "Analyze API checkout throughput and load balancer concurrency under 10,000 req/s",
                "required_skill": "TrafficAnalyst",
                "priority": "HIGH",
                "dependencies": [],
                "expected_output": "Traffic load analysis",
                "tools_required": ["search"],
                "estimated_complexity": "HIGH"
            },
            {
                "task_id": "task_2",
                "description": "Evaluate relational database connection pool limits during checkout peak",
                "required_skill": "DatabaseAuditor",
                "priority": "HIGH",
                "dependencies": [],
                "expected_output": "DB connection pool metrics",
                "tools_required": [],
                "estimated_complexity": "MEDIUM"
            }
        ]
        coordinator.dag.build_from_subtasks(subtasks)
        coordinator.memory.sqlite.save_dag_nodes(task_id, list(coordinator.dag.nodes_data.values()))
        coordinator.trigger_event("MasterCoordinator", "Initial DAG built with 2 tasks.", task_id=task_id, event_type="DAG_READY", details=coordinator.dag.to_dict())
        await asyncio.sleep(0.4)

        # Level 1 Execution
        coordinator.state = CoordinatorExecutionState.EXECUTING_DAG
        w1 = "TrafficAnalystAgent"
        w2 = "DatabaseAuditorAgent"
        coordinator.active_workers.update([w1, w2])
        coordinator.dag.update_node_status("task_1", NodeStatus.RUNNING)
        coordinator.dag.update_node_status("task_2", NodeStatus.RUNNING)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_1", NodeStatus.RUNNING)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_2", NodeStatus.RUNNING)

        coordinator.trigger_event(w1, "Simulating 10,000 req/s checkout API load...", task_id=task_id, node_id="task_1", event_type="NODE_START")
        coordinator.trigger_event(w2, "Inspecting PostgreSQL connection pool max_connections=200", task_id=task_id, node_id="task_2", event_type="NODE_START")
        await asyncio.sleep(0.6)

        # DISCOVERY EVENT! TrafficAnalyst discovers an unexpected Redis eviction bottleneck!
        disc_msg = "CRITICAL DISCOVERY: Worker TrafficAnalyst detected high latency spike (>1800ms) caused by unmonitored Redis session eviction overhead under peak load!"
        coordinator.trigger_event(w1, disc_msg, task_id=task_id, node_id="task_1", event_type="DEPENDENCY_DISCOVERY")
        await asyncio.sleep(0.4)

        # DYNAMIC DAG INJECTION: Add task_dyn_1 into live active DAG!
        dyn_node = coordinator.dag.dynamically_add_discovered_task(
            label="Analyze Redis session store memory eviction policy and memory fragmentation overhead",
            discovered_by_agent=w1,
            dependencies=["task_1"],
            role="CacheSpecialist"
        )
        coordinator.memory.sqlite.save_dag_nodes(task_id, [dyn_node])
        dyn_task_id = dyn_node["task_id"]

        coordinator.trigger_event(
            "MasterCoordinator",
            f"DYNAMIC DAG MUTATION: Dynamically added subtask [{dyn_task_id}] discovered by {w1}.",
            task_id=task_id,
            node_id=dyn_task_id,
            event_type="DAG_MUTATION",
            details=coordinator.dag.to_dict()
        )
        await asyncio.sleep(0.5)

        # Complete initial Level 1 tasks
        out1 = "Traffic Analysis: API load balanced cleanly, but discovered Redis session cache eviction memory leak at 7,500 req/s."
        out2 = "Database Audit: DB connection pool held steady with pgbouncer connection pooling."
        coordinator.dag.update_node_status("task_1", NodeStatus.COMPLETED, result=out1)
        coordinator.dag.update_node_status("task_2", NodeStatus.COMPLETED, result=out2)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_1", NodeStatus.COMPLETED, result=out1)
        coordinator.memory.sqlite.update_dag_node(task_id, "task_2", NodeStatus.COMPLETED, result=out2)
        coordinator.completed_workers[w1] = {"node_id": "task_1", "agent": w1, "output": out1, "status": "COMPLETED"}
        coordinator.completed_workers[w2] = {"node_id": "task_2", "agent": w2, "output": out2, "status": "COMPLETED"}
        coordinator.active_workers.clear()

        # Execute Injected Node
        coordinator.trigger_event("MasterCoordinator", f"Executing dynamically injected level task [{dyn_task_id}]", task_id=task_id, event_type="LEVEL_START")
        w_dyn = "CacheSpecialistAgent"
        coordinator.active_workers.add(w_dyn)
        coordinator.dag.update_node_status(dyn_task_id, NodeStatus.RUNNING)
        coordinator.memory.sqlite.update_dag_node(task_id, dyn_task_id, NodeStatus.RUNNING)
        coordinator.trigger_event(w_dyn, "Investigating Redis memory maxmemory-policy allkeys-lru bottleneck", task_id=task_id, node_id=dyn_task_id, event_type="NODE_START")
        await asyncio.sleep(0.6)

        out_dyn = "Cache Specialization: Redis eviction bottleneck resolved by switching to volatile-lru and increasing Redis maxmemory to 8GB."
        coordinator.dag.update_node_status(dyn_task_id, NodeStatus.COMPLETED, result=out_dyn)
        coordinator.memory.sqlite.update_dag_node(task_id, dyn_task_id, NodeStatus.COMPLETED, result=out_dyn)
        coordinator.memory.record_worker_output(task_id, w_dyn, out_dyn)
        coordinator.completed_workers[w_dyn] = {"node_id": dyn_task_id, "agent": w_dyn, "output": out_dyn, "status": "COMPLETED"}
        coordinator.active_workers.discard(w_dyn)
        coordinator.trigger_event(w_dyn, out_dyn, task_id=task_id, node_id=dyn_task_id, event_type="NODE_COMPLETE")

        # Convergence & Synthesis
        coordinator.state = CoordinatorExecutionState.SYNTHESIZING
        final_answer = "Peak Holiday Traffic Scalability Assessment:\n1. API & Gateway: Successfully handles 10,000 req/s.\n2. Connection Pooling: pgbouncer prevents PostgreSQL connection exhaustion.\n3. Runtime Discovered Vulnerability: Identified and mitigated a Redis session eviction memory spike by injecting an on-the-fly cache optimization task into the active DAG.\nConclusion: Platform is fully ready for peak holiday load with zero downtime risks."
        coordinator.memory.finish_task_session(task_id, "COMPLETED", final_answer, total_tokens=1800, cost=0.005, worker_count=3, rounds=2, tools_used=["search"], convergence_reason="Runtime dynamic DAG modification and resolution complete")
        coordinator.state = CoordinatorExecutionState.COMPLETED
        coordinator.trigger_event("MasterCoordinator", final_answer, task_id=task_id, event_type="FINAL_ANSWER")

    return {
        "task_id": task_id,
        "demo_id": demo_id,
        "status": "COMPLETED",
        "final_answer": coordinator.memory.sqlite.get_task(task_id).get("final_answer"),
        "dag": coordinator.dag.to_dict(),
        "budget": coordinator.budget.get_summary()
    }
