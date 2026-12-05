# Multi-Agent Task Automation System

An intelligent task automation platform that uses multiple AI agents to break down complex user requests, coordinate tasks, execute workflows, and monitor execution through an interactive dashboard.

## Overview

The **Multi-Agent Task Automation System** is designed to automate complex tasks through coordinated AI agents.

Instead of handling an entire request through a single execution process, the system analyzes the user's request, breaks it into smaller tasks, organizes dependencies, and coordinates their execution.

The platform combines an AI-powered backend with a React-based frontend to provide task management, execution monitoring, and memory inspection.

## Key Features

- **Intelligent Task Analysis:** Analyzes user prompts and converts them into structured tasks.
- **Dynamic Task Planning:** Creates a Directed Acyclic Graph (DAG) to represent task dependencies.
- **Multi-Agent Coordination:** Coordinates specialized agents to manage and execute tasks.
- **Parallel Execution:** Executes independent tasks concurrently when dependencies allow.
- **Task Lifecycle Management:** Tracks task creation, execution, and completion.
- **Budget Management:** Monitors execution budgets and resource constraints.
- **Convergence Detection:** Evaluates execution progress and determines when tasks have reached a completion state.
- **Memory Management:** Maintains contextual information using hierarchical memory, Redis, and SQLite components.
- **Authentication:** Provides user authentication and task isolation.
- **Interactive Dashboard:** Visualizes task execution, agent activity, DAG workflows, and live logs.

## Tech Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, Vite, CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| Memory | Redis, Hierarchical Memory |
| Workflow Management | Dynamic DAG |
| API Communication | REST APIs |
| Testing | Pytest |

## System Architecture

The system follows a modular architecture with the following major components:

1. **User Interface:** Accepts user prompts and displays task execution information.
2. **API Layer:** Handles frontend requests and communicates with backend services.
3. **Task Analyzer:** Understands requests and identifies individual tasks.
4. **Coordinator:** Organizes tasks and manages agent execution.
5. **DAG Manager:** Builds and maintains task dependencies.
6. **Agent Execution Layer:** Manages task execution and lifecycle.
7. **Memory Layer:** Stores and retrieves relevant execution context.
8. **Monitoring Layer:** Tracks execution progress and provides dashboard updates.

## Project Structure

```text
Multi-Agent-Task-Automation-System/
│
├── dynaagent/
│   ├── agents/
│   ├── api/
│   ├── auth/
│   ├── budget/
│   ├── convergence/
│   ├── coordinator/
│   ├── dag/
│   ├── demo/
│   ├── execution/
│   ├── memory/
│   ├── schemas/
│   ├── tools/
│   └── utils/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   └── utils/
│   ├── package.json
│   └── vite.config.js
│
├── tests/
├── app.py
├── core.py
├── main.py
├── prompts.py
├── tools.py
├── requirements.txt
├── pytest.ini
├── .env.example
└── README.md
```

## Getting Started

### Prerequisites

Make sure you have the following installed:

- Python 3.10 or later (use the version supported by your dependencies)
- Node.js and npm
- Git
- Redis, if using the Redis-backed memory functionality
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/thanvireddy25/Multi-Agent-Task-Automation-Systemm.git

cd Multi-Agent-Task-Automation-Systemm
```

### 2. Backend Setup

Create and activate a virtual environment.

**Windows:**

```powershell
python -m venv venv
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Environment Configuration

Create your local environment file using `.env.example` as a reference.

```powershell
Copy-Item .env.example .env
```

Configure the required environment variables, including your Gemini API key and any database or Redis settings specified in `.env.example`.

Do not commit your `.env` file or expose API keys publicly.

### 4. Start the Backend

From the project root:

```bash
uvicorn dynaagent.api.main:app --host 0.0.0.0 --port 8000 --reload
```

The backend API will be available at:

```text
http://localhost:8000
```

FastAPI interactive API documentation:

```text
http://localhost:8000/docs
```

### 5. Frontend Setup

Open a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local frontend URL displayed in your terminal.

## Running Tests

From the project root, activate your Python virtual environment and execute:

```bash
pytest
```

## Future Enhancements

- Improved agent collaboration and communication.
- Advanced task scheduling and prioritization.
- Enhanced execution analytics and monitoring.
- Support for additional AI models and integrations.
- More robust memory retrieval and optimization.

## Acknowledgment

This project builds upon an initial code foundation provided by **Bharath Addaraju**. The system has subsequently been extended and modified with additional backend functionality, AI integration, authentication, workflow management, and frontend features.

## Contributors

Developed as a collaborative project by a team of four.

---

**Project:** Multi-Agent Task Automation System  
**Repository:** [GitHub](https://github.com/thanvireddy25/Multi-Agent-Task-Automation-Systemm)
