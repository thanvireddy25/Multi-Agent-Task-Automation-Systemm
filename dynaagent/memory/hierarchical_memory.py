from typing import Dict, Any, List, Optional
from dynaagent.memory.redis_memory import RedisMemoryManager
from dynaagent.memory.sqlite_memory import SQLiteMemoryManager

class HierarchicalMemory:
    """
    Unified Hierarchical Memory System for DynaAgent.
    Layer 1: Redis (Short/Mid-Term Memory) - Fast working memory, active context, pub/sub logs.
    Layer 2: SQLite (Long-Term Memory) - Structured task records, DAG states, agent traces, worker patterns, tool history.
    """
    def __init__(self, redis_url: Optional[str] = None, sqlite_path: Optional[str] = None):
        self.redis = RedisMemoryManager(redis_url=redis_url)
        self.sqlite = SQLiteMemoryManager(db_path=sqlite_path or "dynaagent_memory.db")

    # --- Short-Term & Mid-Term Redis Delegates ---
    def save_short_term(self, task_id: str, key: str, data: Any, ttl: Optional[int] = 3600, worker_id: Optional[str] = None) -> bool:
        return self.redis.save_short_term(task_id, key, data, ttl=ttl, worker_id=worker_id)

    def get_short_term(self, task_id: str, key: str, worker_id: Optional[str] = None) -> Optional[Any]:
        return self.redis.get_short_term(task_id, key, worker_id=worker_id)

    def delete_short_term(self, task_id: str, key: str, worker_id: Optional[str] = None) -> bool:
        return self.redis.delete_short_term(task_id, key, worker_id=worker_id)

    def save_mid_term(self, task_id: str, key: str, data: Any, ttl: Optional[int] = 86400) -> bool:
        return self.redis.save_mid_term(task_id, key, data, ttl=ttl)

    def get_mid_term(self, task_id: str, key: str) -> Optional[Any]:
        return self.redis.get_mid_term(task_id, key)

    def delete_task_memory(self, task_id: str) -> bool:
        redis_del = self.redis.delete_task_memory(task_id)
        sqlite_del = self.sqlite.delete_task(task_id)
        return redis_del or sqlite_del

    # --- Task Lifecycle & Long-Term Storage ---
    def start_task_session(
        self,
        task_id: str,
        question: str,
        metadata: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
        conversation_id: Optional[str] = None
    ):
        self.sqlite.create_task(task_id, question, metadata, user_id=user_id, conversation_id=conversation_id)
        initial_context = {
            "task_id": task_id,
            "user_id": user_id,
            "conversation_id": conversation_id,
            "question": question,
            "notes": [],
            "worker_outputs": {},
            "status": "RUNNING"
        }
        self.redis.set_working_context(task_id, initial_context)
        self.save_short_term(task_id, "current_task", {"task_id": task_id, "question": question, "user_id": user_id})
        self.log_event(task_id, "TASK_START", f"Started task: {question}")

    def log_event(self, task_id: str, event_type: str, message: str, agent_name: str = "", node_id: str = "", details: Optional[Dict[str, Any]] = None):
        entry = {
            "task_id": task_id,
            "event_type": event_type,
            "message": message,
            "agent_name": agent_name,
            "node_id": node_id,
            "details": details or {}
        }
        self.redis.append_log(task_id, entry)
        self.sqlite.add_log(task_id, event_type, message, agent_name, node_id, details)

    def record_worker_output(self, task_id: str, agent_name: str, output: str):
        ctx = self.redis.get_working_context(task_id)
        if "worker_outputs" not in ctx:
            ctx["worker_outputs"] = {}
        ctx["worker_outputs"][agent_name] = output
        self.redis.set_working_context(task_id, ctx)
        self.save_short_term(task_id, "latest_worker_results", {agent_name: output})

    def add_coordinator_note(self, task_id: str, note: str):
        ctx = self.redis.get_working_context(task_id)
        if "notes" not in ctx:
            ctx["notes"] = []
        ctx["notes"].append(note)
        self.redis.set_working_context(task_id, ctx)

    def get_working_snapshot(self, task_id: str) -> str:
        ctx = self.redis.get_working_context(task_id)
        notes = ctx.get("notes", [])
        outs = ctx.get("worker_outputs", {})

        note_text = "\n".join(notes[-3:])
        outs_text = "\n".join([f"- {name}: {text}" for name, text in outs.items()])

        return f"Shared Notes:\n{note_text or 'None'}\n\nWorker Outputs:\n{outs_text or 'None'}"

    def finish_task_session(
        self,
        task_id: str,
        status: str,
        final_answer: str,
        total_tokens: int = 0,
        cost: float = 0.0,
        worker_count: int = 0,
        rounds: int = 0,
        tools_used: Optional[List[str]] = None,
        convergence_reason: Optional[str] = None,
        error: Optional[str] = None
    ):
        ctx = self.redis.get_working_context(task_id)
        ctx["status"] = status
        ctx["final_answer"] = final_answer
        self.redis.set_working_context(task_id, ctx)

        self.sqlite.update_task_completion(
            task_id=task_id,
            status=status,
            final_answer=final_answer,
            total_tokens=total_tokens,
            cost=cost,
            worker_count=worker_count,
            rounds=rounds,
            tools_used=tools_used,
            convergence_reason=convergence_reason,
            error=error
        )
        self.log_event(task_id, "TASK_COMPLETE", f"Finished with status {status}")

        # Sync user-scoped AI memory and task cache if task belongs to a user
        task_rec = self.sqlite.get_task(task_id)
        if task_rec and task_rec.get("user_id"):
            self.update_user_ai_memory(
                user_id=task_rec["user_id"],
                question=task_rec.get("question", ""),
                final_answer=final_answer,
                task_id=task_id,
                status=status,
                conversation_id=task_rec.get("conversation_id")
            )

    # --- Per-User Isolated AI Memory & Context ---
    def get_user_ai_memory(self, user_id: str) -> Dict[str, Any]:
        """
        Retrieves isolated AI memory for a specific user from Redis (user:{user_id}:memory),
        hydrating from SQLite if Redis cache is empty.
        """
        mem = self.redis.get_user_memory(user_id)
        if not mem:
            rows = self.sqlite.get_user_memories(user_id)
            if rows:
                mem = {
                    "notes": {r["memory_key"]: r["parsed_value"] for r in rows if not r["memory_key"].startswith("interaction:")},
                    "recent_interactions": [
                        r["parsed_value"] for r in rows if r["memory_key"].startswith("interaction:")
                    ][:10]
                }
                self.redis.save_user_memory(user_id, mem)
        return mem or {}

    def get_user_ai_context(self, user_id: str, conversation_id: Optional[str] = None) -> str:
        """
        Builds a strictly user-isolated context snippet for AI agents using ONLY
        this user's memory and conversation history.
        """
        parts = []
        mem = self.get_user_ai_memory(user_id)
        notes = mem.get("notes", {})
        if isinstance(notes, dict) and notes:
            note_lines = [f"- {k}: {v}" for k, v in list(notes.items())[:8]]
            parts.append("User Memory Notes:\n" + "\n".join(note_lines))

        if conversation_id:
            msgs = self.sqlite.get_conversation_messages(conversation_id, user_id, limit=8)
            if msgs:
                conv_lines = [f"{m['role'].capitalize()}: {m['content'][:400]}" for m in msgs[-6:]]
                parts.append("Recent Conversation History:\n" + "\n".join(conv_lines))
        else:
            recent = mem.get("recent_interactions", [])
            if isinstance(recent, list) and recent:
                hist_lines = [
                    f"- Q: {item.get('question', '')[:160]} -> A: {item.get('answer', '')[:240]}"
                    for item in recent[-4:]
                    if isinstance(item, dict)
                ]
                if hist_lines:
                    parts.append("Recent User Interactions:\n" + "\n".join(hist_lines))

        return "\n\n".join(parts)

    def save_user_memory_note(self, user_id: str, key: str, value: Any, source_task_id: Optional[str] = None):
        self.sqlite.upsert_user_memory(user_id, key, value, source_task_id=source_task_id)
        mem = self.get_user_ai_memory(user_id)
        notes = mem.get("notes") if isinstance(mem.get("notes"), dict) else {}
        notes[key] = value
        mem["notes"] = notes
        self.redis.save_user_memory(user_id, mem)

    def update_user_ai_memory(
        self,
        user_id: str,
        question: str,
        final_answer: str,
        task_id: str,
        status: str = "COMPLETED",
        conversation_id: Optional[str] = None
    ):
        mem = self.get_user_ai_memory(user_id)
        recent = mem.get("recent_interactions")
        if not isinstance(recent, list):
            recent = []
        entry = {
            "task_id": task_id,
            "question": question[:500],
            "answer": (final_answer or "")[:1000],
            "status": status
        }
        # Avoid duplicates for same task_id
        recent = [r for r in recent if not (isinstance(r, dict) and r.get("task_id") == task_id)]
        recent.append(entry)
        mem["recent_interactions"] = recent[-10:]
        self.redis.save_user_memory(user_id, mem)
        self.sqlite.upsert_user_memory(user_id, f"interaction:{task_id}", entry, source_task_id=task_id)

        # Refresh user's Redis task & conversation caches
        user_tasks = self.sqlite.list_tasks(limit=25, user_id=user_id)
        compact_tasks = [
            {"id": t["id"], "question": t["question"], "status": t["status"], "created_at": t.get("created_at")}
            for t in user_tasks
        ]
        self.redis.save_user_tasks(user_id, compact_tasks)

        user_convs = self.sqlite.list_conversations(user_id=user_id, limit=25)
        self.redis.save_user_conversations(user_id, user_convs)

    def clear_user_memory(self, user_id: str):
        self.sqlite.delete_user_memory(user_id)
        self.redis.delete_user_namespace(user_id)

    # --- SQLite History & Patterns Delegates ---
    def get_task_history(
        self,
        task_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        unowned_only: bool = False
    ) -> List[Dict[str, Any]]:
        return self.sqlite.get_task_history(
            task_id=task_id,
            status=status,
            limit=limit,
            offset=offset,
            user_id=user_id,
            unowned_only=unowned_only
        )

    def get_worker_history(self, worker_id: Optional[str] = None, task_id: Optional[str] = None, role: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        return self.sqlite.get_worker_history(worker_id=worker_id, task_id=task_id, role=role, limit=limit)

    def get_successful_worker_patterns(self, role: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.sqlite.get_successful_worker_patterns(role=role)

    def record_worker_execution(self, **kwargs):
        self.sqlite.record_worker_execution(**kwargs)

    def record_tool_usage(self, **kwargs):
        self.sqlite.record_tool_usage(**kwargs)

    def get_tool_history(self, tool_name: Optional[str] = None, task_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        return self.sqlite.get_tool_history(tool_name=tool_name, task_id=task_id, limit=limit)

    def get_logs(
        self,
        task_id: Optional[str] = None,
        event_type: Optional[str] = None,
        agent_name: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 500,
        user_id: Optional[str] = None,
        unowned_only: bool = False
    ) -> List[Dict[str, Any]]:
        return self.sqlite.get_logs(
            task_id=task_id,
            event_type=event_type,
            agent_name=agent_name,
            search=search,
            limit=limit,
            user_id=user_id,
            unowned_only=unowned_only
        )

    def record_execution_metrics(self, **kwargs):
        self.sqlite.record_execution_metrics(**kwargs)

    def get_execution_metrics(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.sqlite.get_execution_metrics(task_id=task_id)

    # --- Tool Registry Sync ---
    def register_tool(self, name: str, description: str, code: str, parameters: Optional[Dict[str, Any]] = None, return_type: str = "string", source: str = "generated"):
        self.sqlite.register_tool(name, description, code, parameters, return_type=return_type, source=source)
        self.redis.set(f"tool:{name}", {"name": name, "description": description, "code": code, "parameters": parameters}, ttl=86400)

    def get_tool(self, name: str) -> Optional[Dict[str, Any]]:
        cached = self.redis.get(f"tool:{name}")
        if cached and isinstance(cached, dict):
            return cached
        tools = self.sqlite.list_tools()
        for t in tools:
            if t["name"] == name:
                self.redis.set(f"tool:{name}", t, ttl=86400)
                return t
        return None

# Alias for standard system usage
MemoryManager = HierarchicalMemory

