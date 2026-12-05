import os
import sqlite3
import time
import uuid
from unittest.mock import patch

import jwt
import pytest
from fastapi.testclient import TestClient

from dynaagent.api.main import app, task_service
from dynaagent.auth.security import (
    AUTH_COOKIE_NAME,
    create_access_token,
    hash_password,
    verify_password,
)
from dynaagent.coordinator.coordinator import MasterCoordinator
from dynaagent.memory.hierarchical_memory import HierarchicalMemory
from dynaagent.memory.redis_memory import RedisMemoryManager
from dynaagent.memory.sqlite_memory import SQLiteMemoryManager
from dynaagent.utils.config import settings


@pytest.fixture
def isolated_env(tmp_path):
    """Provides a clean temporary SQLite + Redis fallback memory bound to the FastAPI app."""
    db_file = str(tmp_path / "auth_test.db")
    orig_memory = task_service.coordinator.memory
    orig_synthesizer_mem = task_service.coordinator.synthesizer.memory
    orig_tool_mem = task_service.coordinator.tool_generator.memory
    orig_owners = dict(task_service.task_owners)

    mem = HierarchicalMemory(redis_url="redis://invalid_host:6379/0", sqlite_path=db_file)
    task_service.coordinator.memory = mem
    task_service.coordinator.synthesizer.memory = mem
    task_service.coordinator.tool_generator.memory = mem
    task_service.task_owners.clear()

    from dynaagent.auth import set_auth_memory
    set_auth_memory(mem)

    yield mem

    task_service.coordinator.memory = orig_memory
    task_service.coordinator.synthesizer.memory = orig_synthesizer_mem
    task_service.coordinator.tool_generator.memory = orig_tool_mem
    task_service.task_owners = orig_owners
    set_auth_memory(orig_memory)


def _register_and_login(client: TestClient, full_name: str, email: str, password: str):
    reg_res = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_data = reg_res.json()
    assert reg_data["message"] == "Account created successfully! Please log in to continue."
    # Signup must NOT issue an access token or set an auth cookie
    assert "access_token" not in reg_data
    assert AUTH_COOKIE_NAME not in reg_res.cookies

    login_res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login_res.status_code == 200, login_res.text
    login_data = login_res.json()
    assert "access_token" in login_data
    assert "hashed_password" not in login_data["user"]
    return login_data["user"], login_data["access_token"]


def test_signup_requires_manual_login_and_hashes_password(isolated_env):
    client = TestClient(app)

    # 1. Mismatched confirm_password rejected
    bad_pw_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Tester",
            "email": "alice@example.com",
            "password": "Password123",
            "confirm_password": "Password999",
        },
    )
    assert bad_pw_res.status_code == 400

    # 2. Successful registration returns confirmation without JWT/cookie
    reg_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Tester",
            "email": "Alice@Example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["message"] == "Account created successfully! Please log in to continue."
    assert "access_token" not in reg_data
    assert AUTH_COOKIE_NAME not in reg_res.cookies
    assert reg_data["user"]["email"] == "alice@example.com"
    assert "hashed_password" not in reg_data["user"]

    # Client is still unauthenticated after signup
    me_before_login = client.get("/api/auth/me")
    assert me_before_login.status_code == 401

    # 3. Password is stored securely hashed with bcrypt (not plaintext)
    stored_user = isolated_env.sqlite.get_user_by_email("alice@example.com")
    assert stored_user is not None
    assert stored_user["hashed_password"] != "Password123"
    assert stored_user["hashed_password"].startswith("$2")
    assert verify_password("Password123", stored_user["hashed_password"]) is True
    assert verify_password("WrongPass123", stored_user["hashed_password"]) is False

    # 4. Duplicate email prevented
    dup_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Duplicate",
            "email": "alice@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert dup_res.status_code == 409

    # 5. Wrong password rejected on login
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # 6. Manual login succeeds and grants access
    login_res = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password123"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "alice@example.com"


def test_logout_revokes_token_and_handles_expired_tokens(isolated_env):
    client = TestClient(app)
    user, token = _register_and_login(client, "Bob Builder", "bob@example.com", "BuilderPass1")

    # Protected route succeeds before logout
    res_ok = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_ok.status_code == 200

    # Logout revokes token
    logout_res = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_res.status_code == 200

    # Using revoked token is rejected
    res_after = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_after.status_code == 401

    # Expired token rejected with 401
    expired_payload = {
        "sub": user["id"],
        "email": user["email"],
        "jti": uuid.uuid4().hex,
        "iat": int(time.time()) - 7200,
        "exp": int(time.time()) - 3600,
        "type": "access",
    }
    expired_token = jwt.encode(expired_payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    res_exp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert res_exp.status_code == 401


def test_multi_user_task_conversation_and_memory_isolation(isolated_env, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    client_a = TestClient(app)
    client_b = TestClient(app)
    anon_client = TestClient(app)

    user_a, token_a = _register_and_login(client_a, "User Alpha", "alpha@example.com", "AlphaPass1")
    user_b, token_b = _register_and_login(client_b, "User Beta", "beta@example.com", "BetaPass1")

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Each user creates a task
    task_a_res = client_a.post("/api/tasks", json={"question": "Calculate 25 * 48."}, headers=headers_a)
    assert task_a_res.status_code == 200
    task_a_id = task_a_res.json()["task_id"]

    task_b_res = client_b.post("/api/tasks", json={"question": "Explain quantum computing to a beginner."}, headers=headers_b)
    assert task_b_res.status_code == 200
    task_b_id = task_b_res.json()["task_id"]

    # 2. Task listing is strictly isolated
    list_a = client_a.get("/api/tasks", headers=headers_a).json()["tasks"]
    list_b = client_b.get("/api/tasks", headers=headers_b).json()["tasks"]
    ids_a = {t["id"] for t in list_a}
    ids_b = {t["id"] for t in list_b}

    assert task_a_id in ids_a and task_b_id not in ids_a
    assert task_b_id in ids_b and task_a_id not in ids_b

    # Anonymous client cannot see registered users' tasks
    list_anon = anon_client.get("/api/tasks").json()["tasks"]
    ids_anon = {t["id"] for t in list_anon}
    assert task_a_id not in ids_anon and task_b_id not in ids_anon

    # 3. Direct API access to another user's task is forbidden (403) and unauthenticated is 401
    for suffix in ["", "/status", "/agents", "/dag", "/history", "/logs"]:
        assert client_b.get(f"/api/tasks/{task_a_id}{suffix}", headers=headers_b).status_code == 403
        assert anon_client.get(f"/api/tasks/{task_a_id}{suffix}").status_code == 401
    assert client_b.post(f"/api/tasks/{task_a_id}/stop", headers=headers_b).status_code == 403
    assert client_b.delete(f"/api/tasks/{task_a_id}", headers=headers_b).status_code == 403

    # 4. Conversations isolation
    conv_a = client_a.post("/api/conversations", json={"title": "Alpha Secret Chat"}, headers=headers_a)
    assert conv_a.status_code == 201
    conv_a_id = conv_a.json()["conversation"]["id"]

    msg_a = client_a.post(
        f"/api/conversations/{conv_a_id}/messages",
        json={"question": "Calculate 25 * 48."},
        headers=headers_a,
    )
    assert msg_a.status_code == 200
    assert msg_a.json()["assistant_message"]["content"]

    assert client_b.get(f"/api/conversations/{conv_a_id}", headers=headers_b).status_code == 403
    assert client_b.post(
        f"/api/conversations/{conv_a_id}/messages",
        json={"question": "Hijack"},
        headers=headers_b,
    ).status_code == 403
    assert client_b.delete(f"/api/conversations/{conv_a_id}", headers=headers_b).status_code == 403
    assert len(client_b.get("/api/conversations", headers=headers_b).json()["conversations"]) == 0

    # 5. Redis & SQLite AI memory isolation
    client_a.post("/api/memory", json={"key": "coding_pref", "value": "Alpha likes Rust"}, headers=headers_a)
    client_b.post("/api/memory", json={"key": "coding_pref", "value": "Beta likes Go"}, headers=headers_b)

    mem_a = client_a.get("/api/memory", headers=headers_a).json()
    mem_b = client_b.get("/api/memory", headers=headers_b).json()

    assert mem_a["redis_namespace"] == f"user:{user_a['id']}:memory"
    assert mem_b["redis_namespace"] == f"user:{user_b['id']}:memory"
    assert mem_a["memory"]["notes"]["coding_pref"] == "Alpha likes Rust"
    assert mem_b["memory"]["notes"]["coding_pref"] == "Beta likes Go"

    ctx_a = isolated_env.get_user_ai_context(user_a["id"])
    ctx_b = isolated_env.get_user_ai_context(user_b["id"])
    assert "Alpha likes Rust" in ctx_a and "Beta likes Go" not in ctx_a
    assert "Beta likes Go" in ctx_b and "Alpha likes Rust" not in ctx_b


def test_redis_user_namespace_fallback():
    mem = RedisMemoryManager(redis_url="redis://invalid_host:6379/0")
    mem.save_user_memory("u1", {"notes": {"lang": "Python"}})
    mem.save_user_memory("u2", {"notes": {"lang": "TypeScript"}})
    mem.save_user_tasks("u1", [{"id": "t1"}])
    mem.save_user_conversations("u1", [{"id": "c1"}])

    assert mem.get_user_memory("u1") == {"notes": {"lang": "Python"}}
    assert mem.get_user_memory("u2") == {"notes": {"lang": "TypeScript"}}
    assert mem.get_user_tasks("u1") == [{"id": "t1"}]
    assert mem.get_user_tasks("u2") == []
    assert mem.get_user_conversations("u1") == [{"id": "c1"}]
    assert mem.get_user_conversations("u2") == []

    mem.delete_user_namespace("u1")
    assert mem.get_user_memory("u1") == {}
    assert mem.get_user_memory("u2") == {"notes": {"lang": "TypeScript"}}


@pytest.mark.asyncio
async def test_gemini_integration_uses_isolated_user_context(tmp_path, monkeypatch):
    db_file = str(tmp_path / "gemini_iso.db")
    coord = MasterCoordinator(redis_url="redis://invalid_host:6379/0", sqlite_path=db_file)
    coord.memory.sqlite.create_user("u_gem_1", "Gem User 1", "g1@example.com", hash_password("Pass1234"))
    coord.memory.sqlite.create_user("u_gem_2", "Gem User 2", "g2@example.com", hash_password("Pass1234"))

    coord.memory.save_user_memory_note("u_gem_1", "favorite_stack", "FastAPI + Postgres")
    coord.memory.save_user_memory_note("u_gem_2", "favorite_stack", "Django + MongoDB")

    captured_prompts = []

    def fake_gemini_generate(prompt, system_instruction=None, model=None):
        captured_prompts.append(prompt)
        if "classify its execution complexity" in prompt:
            return '{"complexity": "DIRECT_RESPONSE", "direct_answer": "Tailored response for Gem User 1."}'
        return "Gemini synthesized response"

    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")

    with patch("dynaagent.coordinator.coordinator.gemini_provider.is_configured", return_value=True), \
         patch("dynaagent.coordinator.coordinator.gemini_provider.generate", side_effect=fake_gemini_generate):
        res = await coord.execute("What stack do I prefer?", task_id="gem_task_1", user_id="u_gem_1")

    assert res["status"] == "COMPLETED"
    assert "Tailored response" in res["final_answer"]
    assert any("FastAPI + Postgres" in p for p in captured_prompts)
    assert all("Django + MongoDB" not in p for p in captured_prompts)


def test_sqlite_safe_migration_preserves_existing_tasks(tmp_path):
    db_file = str(tmp_path / "legacy_v2.db")
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    cur.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY, updated_at REAL NOT NULL);")
    cur.execute("""
        CREATE TABLE tasks (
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
    cur.execute(
        "INSERT INTO tasks (id, question, status, final_answer, created_at) VALUES (?, ?, ?, ?, ?)",
        ("legacy_task_1", "Legacy question", "COMPLETED", "Legacy answer", time.time()),
    )
    cur.execute("INSERT INTO schema_version (version, updated_at) VALUES (2, ?)", (time.time(),))
    conn.commit()
    conn.close()

    # Initialize SQLiteMemoryManager -> should safely migrate to v3 without losing legacy_task_1
    mgr = SQLiteMemoryManager(db_path=db_file)
    task = mgr.get_task("legacy_task_1")
    assert task is not None
    assert task["question"] == "Legacy question"
    assert task["final_answer"] == "Legacy answer"
    assert task["user_id"] is None
