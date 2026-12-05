import json
import logging
from typing import Dict, Any, List, Optional
from pydantic import ValidationError

from agents import Runner
from dynaagent.schemas.models import AtomicSubtask, StructuredTaskPlan
from dynaagent.utils.config import settings

logger = logging.getLogger("dynaagent.dag.analyzer")

TASK_DECOMPOSITION_PROMPT = """
You are an expert Task Decomposition Analyzer for DYNAAGENT.
Decompose the following complex user task into atomic subtasks structured as a Directed Acyclic Graph (DAG).

User Request: "{question}"

Instructions:
1. Decompose the request into 1 to 6 focused, atomic subtasks.
2. For simple chat, greetings, or direct single-step queries, return exactly 1 subtask.
3. Subtask IDs MUST be simple format: task_1, task_2, task_3...
4. Set required_skill based on task domain (e.g. "Web Research", "Math Analysis", "Data Comparison", "Summary Synthesis").
5. Set priority to "HIGH", "MEDIUM", or "LOW".
6. Set dependencies as a list of subtask IDs that MUST complete before the current subtask begins.
7. Set tools_required from available tools (e.g., ["search"], ["calculator"], []).
8. Set estimated_complexity to "LOW", "MEDIUM", or "HIGH".
9. Ensure dependencies form a valid Acyclic Graph (no circular references).

Return ONLY valid JSON matching this exact structure:
{{
  "subtasks": [
    {{
      "task_id": "task_1",
      "description": "Research EV acquisition and operational costs",
      "required_skill": "Market Research",
      "priority": "HIGH",
      "dependencies": [],
      "expected_output": "Comprehensive EV cost breakdown",
      "tools_required": ["search"],
      "estimated_complexity": "MEDIUM"
    }}
  ]
}}
"""

class TaskAnalyzer:
    """
    Decomposes natural language user requests into dynamic, atomic subtask plans.
    Validates plans using Pydantic schemas and safely handles malformed outputs.
    """
    def __init__(self, coordinator_agent=None):
        self.coordinator_agent = coordinator_agent

    def get_prompt(self, question: str) -> str:
        return TASK_DECOMPOSITION_PROMPT.format(question=question)

    async def analyze(self, question: str) -> StructuredTaskPlan:
        """
        Dynamically generates and validates a structured task plan for the given user request.
        """
        if not self.coordinator_agent:
            return self._fallback_plan(question, "No coordinator agent provided")

        prompt = self.get_prompt(question)
        try:
            result = await Runner.run(self.coordinator_agent, prompt)
            raw_text = result.final_output
            return self.parse_and_validate(raw_text, question)
        except Exception as e:
            logger.error("LLM task decomposition failed: %s", e)
            return self._fallback_plan(question, str(e))

    def parse_and_validate(self, raw_text: str, question: str) -> StructuredTaskPlan:
        """
        Parses JSON text and validates against AtomicSubtask Pydantic model.
        Safely handles malformed plans.
        """
        if not raw_text or "{" not in raw_text or "}" not in raw_text:
            return self._fallback_plan(question, "Raw output does not contain JSON structure")

        try:
            start = raw_text.find("{")
            end = raw_text.rfind("}") + 1
            json_str = raw_text[start:end]
            data = json.loads(json_str)

            raw_subtasks = data.get("subtasks", [])
            if not raw_subtasks or not isinstance(raw_subtasks, list):
                return self._fallback_plan(question, "JSON contains no valid subtasks list")

            validated_subtasks: List[AtomicSubtask] = []
            for item in raw_subtasks:
                if not isinstance(item, dict):
                    continue
                # Normalize keys if legacy key names were used by LLM
                item["task_id"] = item.get("task_id") or item.get("id") or f"task_{len(validated_subtasks)+1}"
                item["description"] = item.get("description") or item.get("label") or item.get("instructions") or "Execute subtask"

                try:
                    subtask_model = AtomicSubtask.model_validate(item)
                    validated_subtasks.append(subtask_model)
                except ValidationError as ve:
                    logger.warning("Subtask validation failed for item %s: %s", item, ve)

            if not validated_subtasks:
                return self._fallback_plan(question, "All subtasks failed schema validation")

            return StructuredTaskPlan(
                user_query=question,
                subtasks=validated_subtasks,
                is_valid=True
            )

        except json.JSONDecodeError as jde:
            logger.warning("JSON decode error during plan parsing: %s", jde)
            return self._fallback_plan(question, f"Invalid JSON formatting: {str(jde)}")
        except Exception as ex:
            logger.error("Unexpected error during plan validation: %s", ex)
            return self._fallback_plan(question, str(ex))

    def parse_decomposition(self, raw_text: str, question: str) -> List[Dict[str, Any]]:
        """
        Backward compatibility helper returning list of dicts for DAG module.
        """
        plan = self.parse_and_validate(raw_text, question)
        out = []
        for st in plan.subtasks:
            d = st.model_dump()
            d["id"] = st.task_id
            d["label"] = st.description
            d["agent_name"] = f"{st.required_skill.replace(' ', '')}Agent"
            d["role"] = st.required_skill
            d["instructions"] = f"{st.description}. Expected output: {st.expected_output}"
            d["tools"] = st.tools_required
            d["model"] = settings.DEFAULT_MINI_MODEL
            out.append(d)
        return out

    def _fallback_plan(self, question: str, reason: str) -> StructuredTaskPlan:
        logger.info("Generating safe fallback task plan for query '%s'. Reason: %s", question, reason)
        fallback_subtask = AtomicSubtask(
            task_id="task_1",
            description=f"Process user task: {question}",
            required_skill="General Assistant",
            priority="HIGH",
            dependencies=[],
            expected_output="Direct answer to user request",
            tools_required=["calculator", "search"],
            estimated_complexity="LOW"
        )
        return StructuredTaskPlan(
            user_query=question,
            subtasks=[fallback_subtask],
            is_valid=False,
            error_message=reason
        )
