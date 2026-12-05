import os
import sqlite3
import json
import time
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("dynaagent.memory.sqlite")

DB_FILE = os.getenv("DYNAAGENT_DB_PATH", "dynaagent_memory.db")


def sanitize_secrets(data: Any) -> Any:
    """
    Recursively sanitize sensitive data such as API keys, tokens, passwords, private keys, or .env values.
    """
    SECRET_KEYS = {
        "api_key", "secret", "password", "token", "authorization",
        "openai_api_key", "key", "access_key", "private_key", "credentials", "auth"
    }
    if isinstance(data, dict):
        sanitized = {}
        for k, v in data.items():
            if any(s in k.lower() for s in SECRET_KEYS):
                sanitized[k] = "[REDACTED_SECRET]"
            else:
                sanitized[k] = sanitize_secrets(v)
        return sanitized
    elif isinstance(data, list):
        return [sanitize_secrets(i) for i in data]
    elif isinstance(data, str):
        if any(pat in data for pat in ["sk-", "Bearer ", "AKIA", "BEGIN PRIVATE KEY", "BEGIN RSA PRIVATE KEY", "GHPO_", "ghp_"]):
            return "[REDACTED_SECRET]"
        return data
    return data



class SQLiteMemoryManager:
    """
    SQLite Long-Term Memory Manager for DynaAgent.
    Provides persistent long-term storage for:
    - Task history & results
    - Worker specifications, traces, and successful patterns
    - Dynamic tools registry & tool execution history
    - Execution metrics & system telemetry
    - DAG execution node states & structured log streams

    Features:
    - Parameterized SQL queries preventing injection
    - Schema versioning and migration management
    - Secret sanitization filtering
    - Automatic connection WAL mode for concurrent access
    - Foreign key cascade deletion support
    """

    CURRENT_SCHEMA_VERSION = 3

    def __init__(self, db_path: str = DB_FILE):
        self.db_path = db_path
        self._init_db()
        self._run_migrations()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")

            # 0. Schema Versioning
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER PRIMARY KEY,
                updated_at REAL NOT NULL
            );
            """)

            # 1. Tasks Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                status TEXT NOT NULL,
                final_answer TEXT,
                created_at REAL,
                completed_at REAL,
                duration_sec REAL,
                total_tokens INTEGER DEFAULT 0,
                estimated_cost REAL DEFAULT 0.0,
                metadata TEXT
            );
            """)

            # 2. Worker History & Specifications
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS worker_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                worker_id TEXT NOT NULL,
                task_id TEXT NOT NULL,
                role TEXT NOT NULL,
                task_description TEXT,
                model TEXT,
                tools TEXT,
                status TEXT NOT NULL,
                result TEXT,
                error TEXT,
                token_usage INTEGER DEFAULT 0,
                execution_time REAL DEFAULT 0.0,
                created_at REAL,
                completed_at REAL,
                FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
            """)

            # 3. Successful Worker Patterns
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS worker_patterns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT UNIQUE NOT NULL,
                recommended_model TEXT,
                recommended_tools TEXT,
                success_count INTEGER DEFAULT 1,
                avg_execution_time REAL DEFAULT 0.0,
                avg_token_usage REAL DEFAULT 0.0,
                updated_at REAL NOT NULL
            );
            """)

            # 4. Dynamic Tools Registry
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS dynamic_tools (
                name TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                code TEXT NOT NULL,
                parameters TEXT,
                return_type TEXT DEFAULT 'string',
                source TEXT DEFAULT 'generated',
                created_at REAL NOT NULL
            );
            """)

            # 5. Tool History
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tool_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tool_name TEXT NOT NULL,
                worker_id TEXT,
                task_id TEXT,
                inputs TEXT,
                result TEXT,
                success INTEGER DEFAULT 1,
                error TEXT,
                execution_time REAL DEFAULT 0.0,
                timestamp REAL NOT NULL,
                FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
            """)

            # 6. Execution Metrics
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS execution_metrics (
                task_id TEXT PRIMARY KEY,
                total_workers INTEGER DEFAULT 0,
                successful_workers INTEGER DEFAULT 0,
                failed_workers INTEGER DEFAULT 0,
                tools_generated INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                estimated_cost REAL DEFAULT 0.0,
                total_duration_sec REAL DEFAULT 0.0,
                created_at REAL NOT NULL,
                FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
            """)

            # 7. DAG Nodes
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS dag_nodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                label TEXT NOT NULL,
                agent_name TEXT,
                role TEXT,
                dependencies TEXT,
                status TEXT DEFAULT 'PENDING',
                result TEXT,
                started_at REAL,
                completed_at REAL,
                FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
            """)

            # 8. Execution Logs
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS execution_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                timestamp REAL NOT NULL,
                node_id TEXT,
                agent_name TEXT,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                details TEXT,
                FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
            """)

            # 9. Agent Traces
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS agent_traces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                agent_name TEXT NOT NULL,
                role TEXT,
                model TEXT,
                input_prompt TEXT,
                output_response TEXT,
                tools_used TEXT,
                duration_sec REAL,
                created_at REAL,
                FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
            );
            """)

            # 10. Users Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                created_at REAL NOT NULL,
                updated_at REAL
            );
            """)

            # 11. Conversations Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            # 12. Conversation Messages Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversation_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                task_id TEXT,
                metadata TEXT,
                created_at REAL NOT NULL,
                FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            # 13. User Memories Table (Long-term per-user AI memory)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                memory_key TEXT NOT NULL,
                memory_value TEXT NOT NULL,
                source_task_id TEXT,
                updated_at REAL NOT NULL,
                UNIQUE(user_id, memory_key),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            # 14. Revoked Tokens Table (Persistent logout/revocation store)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                jti TEXT PRIMARY KEY,
                expires_at REAL NOT NULL,
                revoked_at REAL NOT NULL
            );
            """)

            conn.commit()

    def _run_migrations(self):
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT MAX(version) FROM schema_version")
            row = cursor.fetchone()
            current_ver = row[0] if row and row[0] is not None else 0

            if current_ver < self.CURRENT_SCHEMA_VERSION:
                logger.info(f"Migrating SQLite schema from version {current_ver} to {self.CURRENT_SCHEMA_VERSION}")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_worker_history_task ON worker_history(task_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_worker_history_worker ON worker_history(worker_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_tool_history_name ON tool_history(tool_name);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_agent_traces_task ON agent_traces(task_id);")

                # Safely add user_id and conversation_id columns to existing tasks table
                cursor.execute("PRAGMA table_info(tasks)")
                existing_cols = {col["name"] for col in cursor.fetchall()}
                if "user_id" not in existing_cols:
                    cursor.execute("ALTER TABLE tasks ADD COLUMN user_id TEXT;")
                if "conversation_id" not in existing_cols:
                    cursor.execute("ALTER TABLE tasks ADD COLUMN conversation_id TEXT;")

                cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_user_id ON tasks(user_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_conv_msgs_conv ON conversation_messages(conversation_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_conv_msgs_user ON conversation_messages(user_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_memories_user ON user_memories(user_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_revoked_tokens_exp ON revoked_tokens(expires_at);")

                cursor.execute("""
                    INSERT OR REPLACE INTO schema_version (version, updated_at)
                    VALUES (?, ?)
                """, (self.CURRENT_SCHEMA_VERSION, time.time()))
                conn.commit()

    # --- Task History Operations ---
    def create_task(
        self,
        task_id: str,
        question: str,
        metadata: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
        conversation_id: Optional[str] = None
    ):
        sanitized_meta = sanitize_secrets(metadata or {})
        with self._get_conn() as conn:
            cursor = conn.cursor()
            meta_json = json.dumps(sanitized_meta)
            cursor.execute("""
                INSERT INTO tasks (id, question, status, created_at, metadata, user_id, conversation_id)
                VALUES (?, ?, 'RUNNING', ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    question = excluded.question,
                    status = 'RUNNING',
                    metadata = excluded.metadata,
                    user_id = COALESCE(excluded.user_id, tasks.user_id),
                    conversation_id = COALESCE(excluded.conversation_id, tasks.conversation_id)
            """, (task_id, question, time.time(), meta_json, user_id, conversation_id))
            conn.commit()

    def update_task_completion(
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
        sanitized_answer = sanitize_secrets(final_answer)
        now = time.time()
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT created_at, metadata FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            created_at = row["created_at"] if row else now
            duration = max(0.0, now - created_at)

            existing_meta = json.loads(row["metadata"]) if (row and row["metadata"]) else {}
            existing_meta.update({
                "worker_count": worker_count,
                "rounds": rounds,
                "tools_used": tools_used or [],
                "convergence_reason": convergence_reason or "",
                "error": error or ""
            })
            meta_json = json.dumps(sanitize_secrets(existing_meta))

            cursor.execute("""
                UPDATE tasks
                SET status = ?, final_answer = ?, completed_at = ?, duration_sec = ?, total_tokens = ?, estimated_cost = ?, metadata = ?
                WHERE id = ?
            """, (status, sanitized_answer, now, duration, total_tokens, cost, meta_json, task_id))
            conn.commit()

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            if not row:
                return None
            res = dict(row)
            meta = json.loads(res["metadata"]) if res.get("metadata") else {}
            res["metadata"] = meta
            res["worker_count"] = meta.get("worker_count", 0)
            res["rounds"] = meta.get("rounds", 0)
            res["tools_used"] = meta.get("tools_used", [])
            res["convergence_reason"] = meta.get("convergence_reason", "")
            res["error"] = meta.get("error", "")
            return res

    def get_task_history(
        self,
        task_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        unowned_only: bool = False
    ) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM tasks WHERE 1=1"
            params = []
            if task_id:
                query += " AND id = ?"
                params.append(task_id)
            if status:
                query += " AND status = ?"
                params.append(status)
            if user_id is not None:
                query += " AND user_id = ?"
                params.append(user_id)
            elif unowned_only:
                query += " AND user_id IS NULL"
            query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
            out = []
            for row in rows:
                item = dict(row)
                meta = json.loads(item["metadata"]) if item.get("metadata") else {}
                item["metadata"] = meta
                item["worker_count"] = meta.get("worker_count", 0)
                item["rounds"] = meta.get("rounds", 0)
                item["tools_used"] = meta.get("tools_used", [])
                item["convergence_reason"] = meta.get("convergence_reason", "")
                item["error"] = meta.get("error", "")
                out.append(item)
            return out

    def list_tasks(
        self,
        limit: int = 50,
        offset: int = 0,
        user_id: Optional[str] = None,
        unowned_only: bool = False
    ) -> List[Dict[str, Any]]:
        return self.get_task_history(limit=limit, offset=offset, user_id=user_id, unowned_only=unowned_only)

    def delete_task(self, task_id: str) -> bool:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()
            return cursor.rowcount > 0

    # --- Worker History & Pattern Operations ---
    def record_worker_execution(
        self,
        worker_id: str,
        task_id: str,
        role: str,
        task_description: str,
        model: str,
        tools: List[str],
        status: str,
        result: Optional[str] = None,
        error: Optional[str] = None,
        token_usage: int = 0,
        execution_time: float = 0.0
    ):
        now = time.time()
        sanitized_result = sanitize_secrets(result)
        sanitized_error = sanitize_secrets(error)
        tools_json = json.dumps(tools or [])

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO worker_history (
                    worker_id, task_id, role, task_description, model, tools,
                    status, result, error, token_usage, execution_time, created_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                worker_id, task_id, role, task_description, model, tools_json,
                status, sanitized_result, sanitized_error, token_usage, execution_time, now - execution_time, now
            ))

            # Update successful worker pattern if worker succeeded
            if status == "COMPLETED":
                cursor.execute("SELECT * FROM worker_patterns WHERE role = ?", (role,))
                pattern = cursor.fetchone()
                if pattern:
                    cnt = pattern["success_count"] + 1
                    avg_time = (pattern["avg_execution_time"] * pattern["success_count"] + execution_time) / cnt
                    avg_tokens = (pattern["avg_token_usage"] * pattern["success_count"] + token_usage) / cnt
                    cursor.execute("""
                        UPDATE worker_patterns
                        SET success_count = ?, avg_execution_time = ?, avg_token_usage = ?, recommended_model = ?, recommended_tools = ?, updated_at = ?
                        WHERE role = ?
                    """, (cnt, avg_time, avg_tokens, model, tools_json, now, role))
                else:
                    cursor.execute("""
                        INSERT INTO worker_patterns (role, recommended_model, recommended_tools, success_count, avg_execution_time, avg_token_usage, updated_at)
                        VALUES (?, ?, ?, 1, ?, ?, ?)
                    """, (role, model, tools_json, execution_time, token_usage, now))

            conn.commit()

    def get_worker_history(self, worker_id: Optional[str] = None, task_id: Optional[str] = None, role: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM worker_history WHERE 1=1"
            params = []
            if worker_id:
                query += " AND worker_id = ?"
                params.append(worker_id)
            if task_id:
                query += " AND task_id = ?"
                params.append(task_id)
            if role:
                query += " AND role = ?"
                params.append(role)
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)

            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["tools"] = json.loads(item["tools"]) if item.get("tools") else []
                out.append(item)
            return out

    def get_successful_worker_patterns(self, role: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if role:
                cursor.execute("SELECT * FROM worker_patterns WHERE role = ?", (role,))
            else:
                cursor.execute("SELECT * FROM worker_patterns ORDER BY success_count DESC")
            rows = cursor.fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["recommended_tools"] = json.loads(item["recommended_tools"]) if item.get("recommended_tools") else []
                out.append(item)
            return out

    def delete_worker_history(self, worker_id: str) -> bool:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM worker_history WHERE worker_id = ?", (worker_id,))
            conn.commit()
            return cursor.rowcount > 0

    # --- Tool Registry & History Operations ---
    def register_tool(
        self,
        name: str,
        description: str,
        code: str,
        parameters: Optional[Dict[str, Any]] = None,
        return_type: str = "string",
        source: str = "generated"
    ):
        sanitized_params = sanitize_secrets(parameters or {})
        with self._get_conn() as conn:
            cursor = conn.cursor()
            params_json = json.dumps(sanitized_params)
            cursor.execute("""
                INSERT OR REPLACE INTO dynamic_tools (name, description, code, parameters, return_type, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (name, description, code, params_json, return_type, source, time.time()))
            conn.commit()

    def record_tool_usage(
        self,
        tool_name: str,
        worker_id: Optional[str],
        task_id: Optional[str],
        inputs: Any,
        result: Any,
        success: bool = True,
        error: Optional[str] = None,
        execution_time: float = 0.0
    ):
        sanitized_inputs = sanitize_secrets(inputs)
        sanitized_result = sanitize_secrets(result)
        sanitized_error = sanitize_secrets(error)
        inputs_json = json.dumps(sanitized_inputs) if not isinstance(sanitized_inputs, str) else sanitized_inputs
        result_str = json.dumps(sanitized_result) if not isinstance(sanitized_result, str) else sanitized_result

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO tool_history (tool_name, worker_id, task_id, inputs, result, success, error, execution_time, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                tool_name, worker_id, task_id, inputs_json, result_str,
                1 if success else 0, sanitized_error, execution_time, time.time()
            ))
            conn.commit()

    def get_tool_history(self, tool_name: Optional[str] = None, task_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM tool_history WHERE 1=1"
            params = []
            if tool_name:
                query += " AND tool_name = ?"
                params.append(tool_name)
            if task_id:
                query += " AND task_id = ?"
                params.append(task_id)
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)

            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def list_tools(self) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM dynamic_tools ORDER BY created_at DESC")
            rows = cursor.fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["parameters"] = json.loads(item["parameters"]) if item.get("parameters") else {}
                out.append(item)
            return out

    def delete_tool(self, name: str) -> bool:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM dynamic_tools WHERE name = ?", (name,))
            conn.commit()
            return cursor.rowcount > 0

    # --- Execution Metrics Operations ---
    def record_execution_metrics(
        self,
        task_id: str,
        total_workers: int = 0,
        successful_workers: int = 0,
        failed_workers: int = 0,
        tools_generated: int = 0,
        total_tokens: int = 0,
        estimated_cost: float = 0.0,
        total_duration_sec: float = 0.0
    ):
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO execution_metrics (
                    task_id, total_workers, successful_workers, failed_workers,
                    tools_generated, total_tokens, estimated_cost, total_duration_sec, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task_id, total_workers, successful_workers, failed_workers,
                tools_generated, total_tokens, estimated_cost, total_duration_sec, time.time()
            ))
            conn.commit()

    def get_execution_metrics(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if task_id:
                cursor.execute("SELECT * FROM execution_metrics WHERE task_id = ?", (task_id,))
            else:
                cursor.execute("SELECT * FROM execution_metrics ORDER BY created_at DESC")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    # --- DAG Operations ---
    def save_dag_nodes(self, task_id: str, nodes: List[Dict[str, Any]]):
        with self._get_conn() as conn:
            cursor = conn.cursor()
            for node in nodes:
                deps_json = json.dumps(node.get("dependencies", []))
                cursor.execute("""
                    INSERT INTO dag_nodes (task_id, node_id, label, agent_name, role, dependencies, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    task_id,
                    node["id"],
                    node.get("label", node["id"]),
                    node.get("agent_name"),
                    node.get("role"),
                    deps_json,
                    node.get("status", "PENDING")
                ))
            conn.commit()

    def update_dag_node(self, task_id: str, node_id: str, status: str, result: Optional[str] = None):
        now = time.time()
        sanitized_res = sanitize_secrets(result)
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if status == "RUNNING":
                cursor.execute("""
                    UPDATE dag_nodes SET status = ?, started_at = ? WHERE task_id = ? AND node_id = ?
                """, (status, now, task_id, node_id))
            else:
                cursor.execute("""
                    UPDATE dag_nodes SET status = ?, result = ?, completed_at = ? WHERE task_id = ? AND node_id = ?
                """, (status, sanitized_res, now, task_id, node_id))
            conn.commit()

    def get_dag_nodes(self, task_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM dag_nodes WHERE task_id = ? ORDER BY id ASC", (task_id,))
            rows = cursor.fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["dependencies"] = json.loads(item["dependencies"]) if item.get("dependencies") else []
                out.append(item)
            return out

    # --- Execution Logs ---
    def add_log(self, task_id: str, event_type: str, message: str, agent_name: str = "", node_id: str = "", details: Optional[Dict[str, Any]] = None):
        sanitized_msg = sanitize_secrets(message)
        sanitized_details = sanitize_secrets(details or {})
        with self._get_conn() as conn:
            cursor = conn.cursor()
            dt_json = json.dumps(sanitized_details)
            cursor.execute("""
                INSERT INTO execution_logs (task_id, timestamp, node_id, agent_name, event_type, message, details)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (task_id, time.time(), node_id, agent_name, event_type, sanitized_msg, dt_json))
            conn.commit()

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
        with self._get_conn() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM execution_logs WHERE 1=1"
            params = []
            if task_id:
                query += " AND task_id = ?"
                params.append(task_id)
            if user_id is not None:
                query += " AND task_id IN (SELECT id FROM tasks WHERE user_id = ?)"
                params.append(user_id)
            elif unowned_only:
                query += " AND task_id IN (SELECT id FROM tasks WHERE user_id IS NULL)"
            if event_type:
                query += " AND event_type = ?"
                params.append(event_type)
            if agent_name:
                query += " AND (agent_name = ? OR node_id = ?)"
                params.extend([agent_name, agent_name])
            if search:
                query += " AND (message LIKE ? OR details LIKE ? OR event_type LIKE ?)"
                params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
            query += " ORDER BY id ASC LIMIT ?"
            params.append(limit)

            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
            out = []
            for row in rows:
                item = dict(row)
                dt = json.loads(item["details"]) if item.get("details") else {}
                item["details"] = dt
                item["metadata"] = dt
                item["worker_id"] = item.get("agent_name") or item.get("node_id") or "System"
                out.append(item)
            return out

    # --- Agent Traces ---
    def record_agent_trace(self, task_id: str, agent_name: str, role: str, model: str, input_prompt: str, output_response: str, tools_used: List[str], duration_sec: float):
        sanitized_prompt = sanitize_secrets(input_prompt)
        sanitized_resp = sanitize_secrets(output_response)
        with self._get_conn() as conn:
            cursor = conn.cursor()
            tools_json = json.dumps(tools_used or [])
            cursor.execute("""
                INSERT INTO agent_traces (task_id, agent_name, role, model, input_prompt, output_response, tools_used, duration_sec, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (task_id, agent_name, role, model, sanitized_prompt, sanitized_resp, tools_json, duration_sec, time.time()))
            conn.commit()

    def get_agent_traces(self, task_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM agent_traces WHERE task_id = ? ORDER BY id ASC", (task_id,))
            rows = cursor.fetchall()
            out = []
            for row in rows:
                item = dict(row)
                item["tools_used"] = json.loads(item["tools_used"]) if item.get("tools_used") else []
                out.append(item)
            return out

    # --- User Authentication & Profile Operations ---
    def create_user(self, user_id: str, full_name: str, email: str, hashed_password: str) -> Dict[str, Any]:
        now = time.time()
        norm_email = email.strip().lower()
        clean_name = full_name.strip()
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO users (id, full_name, email, hashed_password, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, 1, ?, ?)
            """, (user_id, clean_name, norm_email, hashed_password, now, now))
            conn.commit()
        return {
            "id": user_id,
            "full_name": clean_name,
            "email": norm_email,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        norm_email = (email or "").strip().lower()
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE email = ?", (norm_email,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_user_profile(
        self,
        user_id: str,
        full_name: Optional[str] = None,
        hashed_password: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        now = time.time()
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if full_name is not None and hashed_password is not None:
                cursor.execute(
                    "UPDATE users SET full_name = ?, hashed_password = ?, updated_at = ? WHERE id = ?",
                    (full_name.strip(), hashed_password, now, user_id)
                )
            elif full_name is not None:
                cursor.execute(
                    "UPDATE users SET full_name = ?, updated_at = ? WHERE id = ?",
                    (full_name.strip(), now, user_id)
                )
            elif hashed_password is not None:
                cursor.execute(
                    "UPDATE users SET hashed_password = ?, updated_at = ? WHERE id = ?",
                    (hashed_password, now, user_id)
                )
            conn.commit()
        return self.get_user_by_id(user_id)

    # --- Token Revocation (Logout) ---
    def revoke_token(self, jti: str, expires_at: float):
        now = time.time()
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM revoked_tokens WHERE expires_at < ?", (now,))
            cursor.execute("""
                INSERT OR REPLACE INTO revoked_tokens (jti, expires_at, revoked_at)
                VALUES (?, ?, ?)
            """, (jti, expires_at, now))
            conn.commit()

    def is_token_revoked(self, jti: str) -> bool:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,))
            return cursor.fetchone() is not None

    # --- Conversations & Messages Operations (User-Isolated) ---
    def create_conversation(self, conv_id: str, user_id: str, title: str) -> Dict[str, Any]:
        now = time.time()
        clean_title = (title or "New Conversation").strip()[:140]
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO conversations (id, user_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
            """, (conv_id, user_id, clean_title, now, now))
            conn.commit()
        return {
            "id": conv_id,
            "user_id": user_id,
            "title": clean_title,
            "created_at": now,
            "updated_at": now,
        }

    def list_conversations(self, user_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT c.*,
                       (SELECT COUNT(*) FROM conversation_messages m WHERE m.conversation_id = c.id AND m.user_id = c.user_id) AS message_count
                FROM conversations c
                WHERE c.user_id = ?
                ORDER BY c.updated_at DESC
                LIMIT ? OFFSET ?
            """, (user_id, limit, offset))
            return [dict(row) for row in cursor.fetchall()]

    def get_conversation(self, conv_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def delete_conversation(self, conv_id: str, user_id: str) -> bool:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.execute("DELETE FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def add_conversation_message(
        self,
        conversation_id: str,
        user_id: str,
        role: str,
        content: str,
        task_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        now = time.time()
        sanitized_content = sanitize_secrets(content)
        sanitized_meta = sanitize_secrets(metadata or {})
        meta_json = json.dumps(sanitized_meta)
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO conversation_messages (conversation_id, user_id, role, content, task_id, metadata, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (conversation_id, user_id, role, sanitized_content, task_id, meta_json, now))
            msg_id = cursor.lastrowid
            cursor.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ? AND user_id = ?",
                (now, conversation_id, user_id)
            )
            conn.commit()
        return {
            "id": msg_id,
            "conversation_id": conversation_id,
            "user_id": user_id,
            "role": role,
            "content": sanitized_content,
            "task_id": task_id,
            "metadata": sanitized_meta,
            "created_at": now,
        }

    def get_conversation_messages(self, conversation_id: str, user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM conversation_messages
                WHERE conversation_id = ? AND user_id = ?
                ORDER BY id ASC
                LIMIT ?
            """, (conversation_id, user_id, limit))
            out = []
            for row in cursor.fetchall():
                item = dict(row)
                item["metadata"] = json.loads(item["metadata"]) if item.get("metadata") else {}
                out.append(item)
            return out

    # --- Per-User AI Memory Operations ---
    def upsert_user_memory(
        self,
        user_id: str,
        memory_key: str,
        memory_value: Any,
        source_task_id: Optional[str] = None
    ):
        now = time.time()
        sanitized_val = sanitize_secrets(memory_value)
        val_str = json.dumps(sanitized_val) if not isinstance(sanitized_val, str) else sanitized_val
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO user_memories (user_id, memory_key, memory_value, source_task_id, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, memory_key) DO UPDATE SET
                    memory_value = excluded.memory_value,
                    source_task_id = excluded.source_task_id,
                    updated_at = excluded.updated_at
            """, (user_id, memory_key, val_str, source_task_id, now))
            conn.commit()

    def get_user_memories(self, user_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM user_memories WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,)
            )
            out = []
            for row in cursor.fetchall():
                item = dict(row)
                try:
                    item["parsed_value"] = json.loads(item["memory_value"])
                except Exception:
                    item["parsed_value"] = item["memory_value"]
                out.append(item)
            return out

    def delete_user_memory(self, user_id: str, memory_key: Optional[str] = None) -> int:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if memory_key:
                cursor.execute(
                    "DELETE FROM user_memories WHERE user_id = ? AND memory_key = ?",
                    (user_id, memory_key)
                )
            else:
                cursor.execute("DELETE FROM user_memories WHERE user_id = ?", (user_id,))
            conn.commit()
            return cursor.rowcount


