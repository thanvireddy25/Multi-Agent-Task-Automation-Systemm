def codegen(spec):
    return f"""
    Generate a complete working Python function for this tool:
    Name: {spec["name"]}
    Description: {spec["description"]}
    Free preference: {spec.get("free", True)}
    Auth mode: {spec.get("auth", "none")}
    Source: {spec.get("source", "")}
    Env key: {spec.get("env", "")}
    Requirements:
    - Function MUST have proper type hints like: def {spec["name"]}(city: str) -> str:
    - All parameters need type hints (use str, int, float as needed)
    - Return type must be -> str
    - Prefer free public APIs or no-auth endpoints first
    - Only use an API key if there is no good free option
    - If an API key is needed, read it from os.getenv() and never hardcode secrets
    - Include all imports inside the function (import requests, import os, import json)
    - Handle errors with try/except and return error messages as strings
    - Use os.getenv() for API keys if needed
    Return ONLY the Python function code, no decorator, no explanations, no markdown.
    """

def route(question):
    return f"""
    Decide if this user task should be answered directly by the coordinator or sent into the research workflow:
    {question}
    Use direct=true for greetings, casual chat, simple direct answers, and tasks that do not need tools or specialist agents.
    Use direct=false for research, analysis, multi-step tasks, tool use, or specialist work.
    Return ONLY valid JSON in this exact format:
    {{"direct": true, "answer": "short direct reply"}}
    or
    {{"direct": false, "answer": ""}}
    """

def analyze(question):
    return f"""
    Analyze if we need to create new tools for: {question}
    Current tools: calculator (for math), search (for web search)
    Use tools only when the task clearly needs external data or a special API.
    Do NOT create tools for greetings, casual chat, writing help, general reasoning, summaries, or tasks that current tools already handle.
    Prefer free public APIs, open data, or no-auth endpoints first.
    Only choose an API-key service if there is no good free alternative.
    Create specialized API tools for: weather data, stock prices, news, currency rates, etc.
    Web search is INEFFICIENT for real-time data. Use APIs instead.
    Examples:
    - Weather query -> prefer a free weather source first
    - Stock price -> prefer a free market data source first
    - News -> prefer a free news or RSS source first
    - Greeting like "hello" -> no new tools
    Return ONLY valid JSON:
    {{"needs_new_tools": true/false, "tools": [{{"name": "tool_name", "description": "What the tool does", "free": true, "auth": "none", "source": "provider name", "env": ""}}]}}"""

def planner(question):
    return f"""
    Analyze this task and determine what specialized agents are needed: {question}.
    Make sure the Names are Single Word like WebSearchAgent, MathAgent...
    For greetings, casual chat, and simple direct questions, use exactly one no-tool agent like ChatAgent.
    Do not create specialist agents unless the task really needs specialization.
    Assign only the needed tools to each agent from: calculator, search, or newly created tools.
    Set maxrounds as an upper limit only. The coordinator may stop early if the work is enough.
    Select appropriate model for each agent:
    - Normal agents for simple chat, summarization, web lookup, and routine tool use -> gpt-5-mini
    - Intelligent agents for hard reasoning, deep analysis, judging, or synthesis -> gpt-5.4
    Return ONLY valid JSON in this exact format:
    {{"agents":[{{"name":"AgentName","role":"RoleDescription","instructions":"What agent should do","model":"gpt-5-mini","tools":["search"]}}],"plan":["step1","step2"],"maxrounds":2}}
    """

def work(name, role, question, mem, rnd):
    return f"""
    You are {name}, a {role}.
    Round: {rnd}
    Task: {question}

    Shared context from coordinator:
    {mem}

    Rules:
    - Focus on your role and assigned tools
    - Reuse useful facts from shared context
    - Add new useful work only
    - If another agent should use a fact, say it clearly
    - Answer the current task directly
    - Do NOT introduce yourself
    - Do NOT say you are ready to help
    - Do NOT ask the user what they want next
    Return ONLY plain text.
    """

def note(question, results, rnd):
    return f"""
    You are coordinating agents for this task: {question}
    Round finished: {rnd}

    Agent results:
    {results}

    Create a short shared note for the next round.
    Include:
    - agreed facts
    - missing gaps
    - what each agent should focus on next
    Return ONLY plain text.
    """

def judge(question, results, rnd):
    return f"""
    You are coordinating agents for this task: {question}
    Round finished: {rnd}

    Agent results and tool traces:
    {results}

    Decide if the work is already good enough for the final answer.
    Mark done=true only if the results directly answer the user's actual request.
    If the agents only introduced themselves, asked follow-up questions without need, or failed to use needed tools, mark done=false.
    Return ONLY valid JSON in this exact format:
    {{"done": true, "note": ""}}
    or
    {{"done": false, "note": "short shared note for the next round"}}
    """

def synthesize(results):
    return f"""Based on these agent results, provide ONLY the final answer in plain text.
Answer the user's actual request directly.
Do NOT introduce yourself.
Do NOT say you are ready to help.
Do NOT ask what the user wants next unless the task truly cannot be completed without missing information.

Agent results:
{results}

Final answer:"""