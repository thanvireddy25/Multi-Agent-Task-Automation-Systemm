# DYNAAGENT — Dynamic Multi-Agent AI Orchestration System

**DYNAAGENT** is an enterprise-grade, dynamic multi-agent AI system featuring adaptive Directed Acyclic Graph (DAG) task decomposition, dynamic worker creation, runtime tool generation with AST security inspection, hierarchical multi-layer memory (Redis + SQLite), convergence detection, resource budget enforcement, system-wide observability, and real-time monitoring dashboard.

---

## 1. Project Overview

Complex problem solving requires decomposing multi-step queries into specialized subtasks. Fixed static pipelines fail when tasks evolve dynamically during execution. **DYNAAGENT** solves this through:
- **Adaptive DAG Orchestration**: Dynamically decomposes user queries into topological execution levels.
- **Runtime Dependency Discovery**: Active workers can discover unexpected subtasks during execution and dynamically inject new dependency nodes into the live DAG.
- **Dynamic Tool Generation**: Safe runtime Python code generation and AST validation for missing capabilities.
- **Hierarchical Memory Architecture**: Fast Redis short-term working context paired with SQLite long-term task history, execution metrics, and worker traces.
- **Convergence Detection & Budget Limits**: Prevents runaway rounds when output quality plateaus or budget thresholds are reached.

---

## 2. Architecture

```
                               ┌───────────────────────────────────┐
                               │       React Enterprise UI         │
                               │  Dashboard, Demo, DAG Visualizer  │
                               └─────────────────┬─────────────────┘
                                                 │ HTTP / SSE Stream
                               ┌─────────────────▼─────────────────┐
                               │       FastAPI Backend API         │
                               │ Service Layer, Tasks & Logs API   │
                               └─────────────────┬─────────────────┘
                                                 │
                               ┌─────────────────▼─────────────────┐
                               │         MasterCoordinator         │
                               ├───────────────────────────────────┤
                               │ • Task Analyzer & Complexity      │
                               │ • Adaptive Dynamic DAG            │
                               │ • Dynamic Tool Generator & AST    │
                               │ • Dynamic Worker Generator        │
                               │ • Convergence Detector            │
                               │ • Resource Budget Manager         │
                               │ • Final Synthesizer               │
                               └─────────┬───────────────┬─────────┘
                                         │               │
                     ┌───────────────────▼──┐         ┌──▼──────────────────┐
                     │ Layer 1: Redis Memory│         │Layer 2: SQLite DB   │
                     │  Short & Mid-Term    │         │  Long-Term History  │
                     └──────────────────────┘         └─────────────────────┘
```

---

## 3. Features

- **College Demonstration Mode**: 3 preset academic scenarios demonstrating single-worker execution, parallel research, and dynamic runtime DAG mutation.
- **Adaptive DAG Decomposition**: Converts natural language requests into topological execution levels using NetworkX with cycle prevention.
- **Dynamic Worker Generation**: Instantiates specialized agents on-the-fly with model tier selection (`gpt-5-mini` vs `gpt-5.4`).
- **Dynamic Tool Generator**: Compiles custom Python tools with AST safety validation (`ToolValidator`), blocking forbidden calls (`subprocess`, `os.system`, path traversal).
- **Convergence Detector**: Evaluates worker quality scores, improvement deltas, and output similarity across rounds to prevent unnecessary execution cycles.
- **Resource Budget Manager**: Enforces hard limits on tokens, USD cost, execution time, API calls, and total workers spawned.
- **Hierarchical Memory**: Dual-layer architecture combining Redis working context with SQLite persistent database storage.
- **Real-time Observability**: System-wide event logging, redacted API keys, and Server-Sent Events (SSE) streaming to the frontend.
- **Enterprise SaaS React UI**: Full dashboard, real-time visual DAG inspector, log stream, agent monitor, task history, and demo suite.

---

## 4. Technology Stack

- **Core Engine**: Python 3.12, `openai-agents`, NetworkX
- **Backend API**: FastAPI, Uvicorn, Pydantic v2, AsyncIO
- **Memory & Storage**: Redis (Short/Mid-term), SQLite (Long-term & Persistent DAGs)
- **Frontend Dashboard**: React 18, Vite, Lucide Icons, CSS3 (Vanilla Glassmorphism & Enterprise Theme)
- **Testing**: Pytest, Pytest-AsyncIO, FastAPI TestClient

---

## 5. Installation

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm
- Git

### Quick Setup

```bash
# 1. Clone repository
git clone https://github.com/your-org/dynaagent.git
cd dynaagent

# 2. Set up Python virtual environment
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Install Frontend dependencies
cd frontend
npm install
cd ..
```

---

## 6. Environment Variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Configurable variables in `.env`:

```env
OPENAI_API_KEY=your_openai_api_key_here
REDIS_URL=redis://localhost:6379/0
DYNAAGENT_DB_PATH=dynaagent_memory.db

DEFAULT_MINI_MODEL=gpt-5-mini
DEFAULT_REASONING_MODEL=gpt-5.4

DEFAULT_MAX_TOKENS=50000
DEFAULT_MAX_COST=1.00
DEFAULT_MAX_STEPS=10
DEFAULT_MAX_TIME_SEC=180.0
LOG_LEVEL=INFO
```

---

## 7. Running Backend

Start the FastAPI backend server:

```bash
# Using Python entrypoint
python app.py

# Or directly with Uvicorn
uvicorn dynaagent.api.main:app --host 0.0.0.0 --port 8000 --reload
```

Backend will run at: `http://localhost:8000`  
Swagger API Docs available at: `http://localhost:8000/docs`

---

## 8. Running Frontend

Start the React development server:

```bash
cd frontend
npm run dev
```

Frontend application will run at: `http://localhost:3000` (or `http://localhost:5173`)

To build the production bundle:

```bash
cd frontend
npm run build
```

---

## 9. Redis Setup

Redis provides Layer 1 short/mid-term memory and working context.

```bash
# Linux / macOS (Homebrew or package manager)
redis-server

# Docker
docker run -d --name dynaagent-redis -p 6379:6379 redis:alpine
```

*Note: If Redis is unavailable, DYNAAGENT automatically detects connection failures and seamlessly activates in-memory fallback storage.*

---

## 10. Database Setup

DYNAAGENT uses SQLite (`dynaagent_memory.db`) for Layer 2 long-term memory, DAG nodes, task history, tool registries, and audit logs.
Database tables and WAL mode migrations initialize automatically upon startup. No manual SQL scripts required.

---

## 11. Example Tasks

1. **Simple Task (Single Worker)**:
   > "Calculate compound interest on $5,000 at 6% annual rate for 4 years."

2. **Research Task (Parallel Workers)**:
   > "Compare the advantages and disadvantages of electric vehicles."

3. **Multi-Step Task (Dependencies)**:
   > "Compare PostgreSQL vs MongoDB for high-throughput enterprise SaaS applications."

4. **Dynamic Dependency Discovery Task**:
   > "Evaluate peak holiday traffic scalability for our e-commerce checkout platform."

---

## 12. API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | System health check and memory status |
| `POST` | `/api/tasks` | Submit new task execution request |
| `GET` | `/api/tasks` | List all task history records |
| `GET` | `/api/tasks/{task_id}` | Get full task details, DAG nodes, and logs |
| `GET` | `/api/tasks/{task_id}/status` | Get real-time status and budget metrics |
| `GET` | `/api/tasks/{task_id}/agents` | Get active & historical worker records |
| `GET` | `/api/tasks/{task_id}/dag` | Get DAG nodes, edges, and parallel levels |
| `GET` | `/api/tasks/{task_id}/history` | Get persistent task session history |
| `GET` | `/api/tasks/{task_id}/logs` | Get execution event logs for task |
| `POST` | `/api/tasks/{task_id}/stop` | Stop running task execution |
| `GET` | `/api/demo/scenarios` | List College Demo scenarios |
| `POST` | `/api/demo/run` | Execute College Demo scenario |
| `GET` | `/api/stream/{task_id}` | Real-time Server-Sent Events (SSE) log stream |
| `GET` | `/api/agents` | List monitoring info for all workers |
| `GET` | `/api/tools` | List registered and active tools |

---

## 13. Testing

Run the full Pytest test suite (99 tests across 22 test modules):

```bash
# Run all unit, integration, security, E2E, and demo tests
python -m pytest

# Run specific test suites
python -m pytest tests/test_e2e.py
python -m pytest tests/test_demo.py
python -m pytest tests/test_security_hardening.py
```

---

## 14. Project Structure

```
DynaAgent/
├── dynaagent/                  # Core Python Package
│   ├── agents/                 # Dynamic Worker Generator & Lifecycle Manager
│   ├── api/                    # FastAPI App, Routes, & Task Service
│   ├── budget/                 # Resource Budget Manager & Limits
│   ├── convergence/            # Convergence Detector (Quality & Stopping Criteria)
│   ├── coordinator/            # MasterCoordinator Controller & FinalSynthesizer
│   ├── dag/                    # Adaptive Dynamic DAG & Task Analyzer
│   ├── demo/                   # College Demo Mode Scenarios & Executable Engine
│   ├── memory/                 # Hierarchical Memory (Redis + SQLite)
│   ├── schemas/                # Pydantic Schemas & Data Models
│   ├── tools/                  # Base Tools, Dynamic Tool Generator, & AST Validator
│   └── utils/                  # Config & Logging Utilities
├── frontend/                   # Enterprise SaaS React Frontend (Vite)
│   ├── src/
│   │   ├── components/         # Dashboard, DemoMode, TaskExecution, DAGVisualizer, etc.
│   │   ├── App.jsx             # Main Application Tab Navigation
│   │   └── index.css           # Modern Enterprise SaaS Design Tokens & Utility CSS
│   └── package.json
├── tests/                      # Pytest Test Suite (99 test cases)
│   ├── test_api.py             # FastAPI Endpoints Tests
│   ├── test_budget.py          # Resource Budget Manager Tests
│   ├── test_convergence.py     # Convergence Detector Tests
│   ├── test_coordinator.py     # MasterCoordinator Unit Tests
│   ├── test_dag.py             # NetworkX DAG & Topological Order Tests
│   ├── test_demo.py            # College Demo Scenarios & API Tests
│   ├── test_dynamic_dag.py     # Dynamic Node Injection Tests
│   ├── test_e2e.py             # Phase 20 End-to-End Scenarios 1-10 Tests
│   ├── test_lifecycle.py       # Worker Lifecycle & Auto-Retire Tests
│   ├── test_memory.py          # Memory Integration Tests
│   ├── test_observability.py   # Event Logging & Secret Redaction Tests
│   ├── test_security_hardening.py # AST Security Validator Tests
│   ├── test_sqlite_memory.py   # Long-term SQLite Persistence Tests
│   └── test_synthesizer.py     # Final Answer Synthesis Tests
├── app.py                      # Backend Server Entrypoint (Uvicorn wrapper)
├── core.py                     # Backward-Compatible Wrapper Class
├── main.py                     # Command-Line Interface (CLI) Entrypoint
├── prompts.py                  # Master Prompts for Router, Analyzer, Work, Synthesize
├── requirements.txt            # Python Dependencies
├── .env.example                # Environment Variable Template
└── README.md                   # Project Documentation
```