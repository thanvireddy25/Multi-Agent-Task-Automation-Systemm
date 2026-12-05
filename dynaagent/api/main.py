import os
import re
import json
import time
import uuid
import asyncio
import logging
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, BackgroundTasks, HTTPException, Query, Depends, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from dynaagent.coordinator.coordinator import MasterCoordinator
from dynaagent.api.service import TaskService
from dynaagent.demo import DEMO_SCENARIOS, execute_demo_scenario
from dynaagent.utils.config import settings
from dynaagent.auth import (
    auth_router,
    set_auth_memory,
    get_current_user,
    get_optional_current_user,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dynaagent.api")

app = FastAPI(
    title="DYNAAGENT API",
    description="FastAPI Backend for Dynamic Multi-Agent AI System",
    version="1.0.0"
)

# Enable CORS for Frontend with credentials support
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Service Layer Singleton
task_service = TaskService()
set_auth_memory(task_service.coordinator.memory)

# Register Auth Routes
app.include_router(auth_router)

# SSE Event Queues
task_event_queues: Dict[str, List[asyncio.Queue]] = {}


def global_event_listener(
    who: str,
    text: str = "",
    code: str = "",
    task_id: str = "",
    node_id: str = "",
    event_type: str = "INFO",
    details: Optional[Dict[str, Any]] = None
):
    if task_id in task_event_queues:
        payload = {
            "who": who,
            "text": text,
            "code": code,
            "task_id": task_id,
            "node_id": node_id,
            "event_type": event_type,
            "details": details or {},
            "timestamp": asyncio.get_event_loop().time() if asyncio.get_event_loop().is_running() else 0
        }
        for q in task_event_queues[task_id]:
            q.put_nowait(payload)


task_service.coordinator.on_event(global_event_listener)


# --- Pydantic Schemas ---
class BudgetOptions(BaseModel):
    max_tokens: int = Field(default=50000, ge=1000, le=500000)
    max_cost: float = Field(default=1.00, ge=0.01, le=50.0)
    max_steps: int = Field(default=10, ge=1, le=50)
    max_time_sec: float = Field(default=180.0, ge=10.0, le=600.0)


class TaskRequest(BaseModel):
    question: str = Field(..., min_length=1, description="User request or major problem prompt")
    budget: Optional[BudgetOptions] = Field(default_factory=BudgetOptions)
    run_async: bool = Field(default=False, description="Run in background task asynchronously")
    task_id: Optional[str] = Field(default=None, description="Optional custom task_id")
    conversation_id: Optional[str] = Field(default=None, description="Optional conversation ID for authenticated user")


class TaskResponse(BaseModel):
    task_id: str
    status: str
    final_answer: Optional[str] = None
    dag: Optional[Dict[str, Any]] = None
    budget: Optional[Dict[str, Any]] = None
    message: Optional[str] = None


class DemoRunRequest(BaseModel):
    demo_id: str = Field(..., description="Demo scenario identifier (demo_1, demo_2, or demo_3)")
    task_id: Optional[str] = Field(default=None, description="Optional custom task_id override")


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", min_length=1, max_length=140)


class ConversationMessageRequest(BaseModel):
    question: str = Field(..., min_length=1, description="User prompt message")
    budget: Optional[BudgetOptions] = Field(default_factory=BudgetOptions)


class MemoryNoteRequest(BaseModel):
    key: str = Field(..., min_length=1, max_length=100)
    value: str = Field(..., min_length=1, max_length=2000)


# --- Security & Ownership Helpers ---
def validate_task_id(task_id: str) -> str:
    """
    Validates task_id format to prevent path traversal, SQL injection, and header injection.
    """
    if not task_id or not re.match(r"^[a-zA-Z0-9_\-]+$", task_id):
        raise HTTPException(status_code=400, detail="Invalid task_id format. Must contain alphanumeric characters, hyphens, or underscores.")
    return task_id


def _verify_task_access(task_id: str, current_user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    validate_task_id(task_id)
    task = task_service.get_task_details(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")

    owner_id = task.get("user_id")
    if current_user is not None:
        if owner_id != current_user["id"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you do not have permission to access this task."
            )
    else:
        if owner_id is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to access this task.",
                headers={"WWW-Authenticate": "Bearer"},
            )
    return task


def _verify_conversation_access(conv_id: str, current_user: Dict[str, Any]) -> Dict[str, Any]:
    if not conv_id or not re.match(r"^[a-zA-Z0-9_\-]+$", conv_id):
        raise HTTPException(status_code=400, detail="Invalid conversation ID format.")
    conv = task_service.coordinator.memory.sqlite.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation '{conv_id}' not found.")
    if conv.get("user_id") != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you do not have permission to access this conversation."
        )
    return conv


# --- API Endpoints ---
@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "system": "DYNAAGENT Dynamic Multi-Agent AI System",
        "redis_connected": not task_service.coordinator.memory.redis.is_fallback,
        "sqlite_db": task_service.coordinator.memory.sqlite.db_path,
        "demo_mode": settings.DEMO_MODE,
        "version": "1.0.0"
    }


@app.get("/api/demo/scenarios")
async def get_demo_scenarios():
    return {"scenarios": DEMO_SCENARIOS}


@app.post("/api/demo/run")
async def run_demo(
    req: DemoRunRequest,
    background_tasks: BackgroundTasks,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    t_id = req.task_id or f"demo_{req.demo_id}_{int(time.time())}"
    user_id = current_user["id"] if current_user else None

    task_service.task_owners[t_id] = user_id
    # Pre-create task row so immediate status/detail polls know the owner
    task_service.coordinator.memory.sqlite.create_task(
        t_id,
        f"College Demo: {req.demo_id}",
        user_id=user_id,
    )
    task_service.active_tasks[t_id] = {
        "id": t_id,
        "task_id": t_id,
        "query": f"College Demo: {req.demo_id}",
        "status": "RUNNING",
        "user_id": user_id,
        "created_at": time.time()
    }

    # Execute in background task to stream events asynchronously via SSE
    background_tasks.add_task(execute_demo_scenario, req.demo_id, task_service.coordinator, t_id, user_id)
    return {
        "task_id": t_id,
        "demo_id": req.demo_id,
        "status": "RUNNING",
        "message": f"College Demo scenario '{req.demo_id}' launched successfully."
    }


@app.post("/api/tasks", response_model=TaskResponse)
async def create_task(
    req: TaskRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    if req.task_id:
        validate_task_id(req.task_id)
        existing = task_service.get_task_details(req.task_id)
        if existing:
            owner_id = existing.get("user_id")
            if owner_id is not None and (current_user is None or owner_id != current_user["id"]):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Task ID is already owned by another user."
                )

    user_id = current_user["id"] if current_user else None
    conv_id = req.conversation_id

    if conv_id:
        if not current_user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required for conversations.")
        _verify_conversation_access(conv_id, current_user)
        task_service.coordinator.memory.sqlite.add_conversation_message(
            conversation_id=conv_id,
            user_id=user_id,
            role="user",
            content=req.question,
            task_id=req.task_id,
        )

    budget_dict = req.budget.model_dump() if req.budget else {}
    res = await task_service.submit_task(
        question=req.question,
        budget_options=budget_dict,
        run_in_background=req.run_async,
        task_id=req.task_id,
        user_id=user_id,
        conversation_id=conv_id,
    )

    if conv_id and current_user and not req.run_async and res.get("final_answer"):
        task_service.coordinator.memory.sqlite.add_conversation_message(
            conversation_id=conv_id,
            user_id=user_id,
            role="assistant",
            content=res["final_answer"],
            task_id=res.get("task_id"),
            metadata={"status": res.get("status")},
        )

    return res


@app.get("/api/tasks")
async def list_tasks(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    if current_user is not None:
        tasks = task_service.list_tasks(limit=limit, offset=offset, user_id=current_user["id"])
    else:
        tasks = task_service.list_tasks(limit=limit, offset=offset, unowned_only=True)
    return {"tasks": tasks, "count": len(tasks)}


@app.get("/api/tasks/{task_id}")
async def get_task_details(
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    task = _verify_task_access(task_id, current_user)
    dag_nodes = task_service.coordinator.memory.sqlite.get_dag_nodes(task_id)
    logs = task_service.get_task_logs(task_id)
    agent_traces = task_service.coordinator.memory.sqlite.get_agent_traces(task_id)

    return {
        "task": task,
        "dag_nodes": dag_nodes,
        "logs": logs,
        "agent_traces": agent_traces
    }


@app.delete("/api/tasks/{task_id}")
async def delete_task(
    task_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    _verify_task_access(task_id, current_user)
    deleted = task_service.delete_task(task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")
    return {"deleted": True, "task_id": task_id}


@app.get("/api/tasks/{task_id}/status")
async def get_task_status(
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    _verify_task_access(task_id, current_user)
    status_info = task_service.get_task_status(task_id)
    if not status_info:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")
    return status_info


@app.get("/api/tasks/{task_id}/agents")
async def get_task_agents(
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    _verify_task_access(task_id, current_user)
    return task_service.get_task_agents(task_id)


@app.get("/api/tasks/{task_id}/dag")
async def get_task_dag(
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    _verify_task_access(task_id, current_user)
    return task_service.get_task_dag(task_id)


@app.get("/api/tasks/{task_id}/history")
async def get_task_history(
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    _verify_task_access(task_id, current_user)
    return task_service.get_task_history(task_id)


@app.get("/api/tasks/{task_id}/logs")
async def get_task_logs(
    task_id: str,
    event_type: Optional[str] = Query(default=None),
    agent_name: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=500, ge=1, le=2000),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    _verify_task_access(task_id, current_user)
    logs = task_service.get_task_logs(
        task_id=task_id,
        event_type=event_type,
        agent_name=agent_name,
        search=search,
        limit=limit
    )
    return {"task_id": task_id, "logs": logs, "count": len(logs)}


@app.get("/api/logs")
async def query_all_logs(
    task_id: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    agent_name: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=500, ge=1, le=2000),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    if task_id:
        _verify_task_access(task_id, current_user)
    if current_user is not None:
        logs = task_service.get_task_logs(
            task_id=task_id,
            event_type=event_type,
            agent_name=agent_name,
            search=search,
            limit=limit,
            user_id=current_user["id"],
        )
    else:
        logs = task_service.get_task_logs(
            task_id=task_id,
            event_type=event_type,
            agent_name=agent_name,
            search=search,
            limit=limit,
            unowned_only=True,
        )
    return {"logs": logs, "count": len(logs)}


@app.post("/api/tasks/{task_id}/stop")
async def stop_task(
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    _verify_task_access(task_id, current_user)
    res = task_service.stop_task(task_id)
    if not res.get("stopped") and res.get("status") == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")
    return res


@app.get("/api/agents")
async def list_agents(current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)):
    info = task_service.coordinator.lifecycle.get_monitoring_info()
    if current_user is not None:
        uid = current_user["id"]
        user_tasks = {t["id"] for t in task_service.list_tasks(limit=200, user_id=uid)}
        filtered = [
            item for item in info
            if task_service.task_owners.get(item.get("task_id")) == uid
            or item.get("task_id") in user_tasks
        ]
        return {"agents": filtered}
    else:
        filtered = [
            item for item in info
            if task_service.task_owners.get(item.get("task_id")) is None
        ]
        return {"agents": filtered}


@app.get("/api/tools")
async def list_tools():
    registered = task_service.coordinator.memory.sqlite.list_tools()
    active_tools = [
        {"name": k, "description": getattr(v, "description", str(v))}
        for k, v in task_service.coordinator.tool_generator.tool_map.items()
    ]
    return {"active_tools": active_tools, "registered_tools": registered}


@app.get("/api/stream/{task_id}")
async def stream_task_events(
    task_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user)
):
    """
    Server-Sent Events (SSE) streaming for real-time task logs to frontend dashboard.
    """
    validate_task_id(task_id)
    existing_owner = task_service.task_owners.get(task_id)
    if existing_owner is None:
        task = task_service.get_task_details(task_id)
        if task:
            existing_owner = task.get("user_id")
    if existing_owner is not None:
        if current_user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
        if existing_owner != current_user["id"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    q = asyncio.Queue()
    if task_id not in task_event_queues:
        task_event_queues[task_id] = []
    task_event_queues[task_id].append(q)

    async def event_generator():
        try:
            yield f"data: {json.dumps({'event_type': 'CONNECTED', 'message': f'Subscribed to task {task_id}'})}\n\n"
            while True:
                data = await q.get()
                yield f"data: {json.dumps(data)}\n\n"
                if data.get("event_type") in ["TASK_COMPLETE", "FINAL_ANSWER", "TASK_ERROR", "BUDGET_EXCEEDED", "STOPPED"]:
                    break
        except asyncio.CancelledError:
            pass
        finally:
            if task_id in task_event_queues and q in task_event_queues[task_id]:
                task_event_queues[task_id].remove(q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# --- Protected User Conversations Endpoints ---
@app.get("/api/conversations")
async def list_conversations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    mem = task_service.coordinator.memory
    convs = mem.sqlite.list_conversations(user_id=current_user["id"], limit=limit, offset=offset)
    mem.redis.save_user_conversations(current_user["id"], convs)
    return {"conversations": convs, "count": len(convs)}


@app.post("/api/conversations", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    req: ConversationCreateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    mem = task_service.coordinator.memory
    conv_id = f"conv_{uuid.uuid4().hex[:10]}"
    conv = mem.sqlite.create_conversation(conv_id=conv_id, user_id=current_user["id"], title=req.title)
    convs = mem.sqlite.list_conversations(user_id=current_user["id"], limit=50)
    mem.redis.save_user_conversations(current_user["id"], convs)
    return {"conversation": conv}


@app.get("/api/conversations/{conv_id}")
async def get_conversation_detail(
    conv_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    conv = _verify_conversation_access(conv_id, current_user)
    messages = task_service.coordinator.memory.sqlite.get_conversation_messages(
        conversation_id=conv_id,
        user_id=current_user["id"],
        limit=200,
    )
    return {"conversation": conv, "messages": messages}


@app.post("/api/conversations/{conv_id}/messages")
async def send_conversation_message(
    conv_id: str,
    req: ConversationMessageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    _verify_conversation_access(conv_id, current_user)
    user_id = current_user["id"]
    mem = task_service.coordinator.memory

    task_id = f"task_{uuid.uuid4().hex[:8]}"
    user_msg = mem.sqlite.add_conversation_message(
        conversation_id=conv_id,
        user_id=user_id,
        role="user",
        content=req.question,
        task_id=task_id,
    )

    budget_dict = req.budget.model_dump() if req.budget else {}
    res = await task_service.submit_task(
        question=req.question,
        budget_options=budget_dict,
        run_in_background=False,
        task_id=task_id,
        user_id=user_id,
        conversation_id=conv_id,
    )

    assistant_text = res.get("final_answer") or f"Task finished with status: {res.get('status')}"
    assistant_msg = mem.sqlite.add_conversation_message(
        conversation_id=conv_id,
        user_id=user_id,
        role="assistant",
        content=assistant_text,
        task_id=task_id,
        metadata={"status": res.get("status"), "complexity": res.get("complexity")},
    )

    return {
        "conversation_id": conv_id,
        "task": res,
        "user_message": user_msg,
        "assistant_message": assistant_msg,
    }


@app.delete("/api/conversations/{conv_id}")
async def delete_conversation(
    conv_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    _verify_conversation_access(conv_id, current_user)
    mem = task_service.coordinator.memory
    deleted = mem.sqlite.delete_conversation(conv_id=conv_id, user_id=current_user["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    convs = mem.sqlite.list_conversations(user_id=current_user["id"], limit=50)
    mem.redis.save_user_conversations(current_user["id"], convs)
    return {"deleted": True, "conversation_id": conv_id}


# --- Protected Per-User AI Memory Endpoints ---
@app.get("/api/memory")
async def get_user_memory(current_user: Dict[str, Any] = Depends(get_current_user)):
    uid = current_user["id"]
    mem = task_service.coordinator.memory
    redis_mem = mem.get_user_ai_memory(uid)
    sqlite_rows = mem.sqlite.get_user_memories(uid)
    return {
        "user_id": uid,
        "redis_namespace": f"user:{uid}:memory",
        "memory": redis_mem,
        "records": sqlite_rows,
    }


@app.post("/api/memory")
async def save_user_memory_note(
    req: MemoryNoteRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    uid = current_user["id"]
    mem = task_service.coordinator.memory
    mem.save_user_memory_note(uid, req.key.strip(), req.value.strip())
    return {
        "user_id": uid,
        "key": req.key.strip(),
        "memory": mem.get_user_ai_memory(uid),
    }


@app.delete("/api/memory")
async def clear_user_memory(current_user: Dict[str, Any] = Depends(get_current_user)):
    uid = current_user["id"]
    mem = task_service.coordinator.memory
    mem.clear_user_memory(uid)
    return {"cleared": True, "user_id": uid}
