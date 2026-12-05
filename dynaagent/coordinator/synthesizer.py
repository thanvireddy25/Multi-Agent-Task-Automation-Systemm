import logging
import json
import re
from typing import Dict, Any, List, Optional
from agents import Runner
from prompts import synthesize

logger = logging.getLogger("dynaagent.coordinator.synthesizer")

def sanitize_output(text: str) -> str:
    """
    Strips internal prompt leaking, raw system prompt signatures, and secret credentials.
    """
    if not text:
        return ""
    # Redact raw API keys or bearer tokens
    text = re.sub(r'sk-[a-zA-Z0-9_-]{20,}', '[REDACTED_API_KEY]', text)
    text = re.sub(r'Bearer\s+[a-zA-Z0-9._-]{20,}', '[REDACTED_TOKEN]', text)

    # Strip system prompt leaks like "You are an agent..." or "System Prompt:"
    text = re.sub(r'(?i)you are an agent[^\n]*\n?', '', text)
    text = re.sub(r'(?i)system prompt:[^\n]*\n?', '', text)

    return text.strip()

def detect_conflicts(worker_results: List[Dict[str, Any]]) -> List[str]:
    """
    Checks for conflicting claims or status errors across worker outputs.
    """
    conflicts = []
    failed_workers = [r.get("agent", "Worker") for r in worker_results if r.get("status") == "FAILED" or "Error:" in r.get("output", "")]
    if failed_workers:
        conflicts.append(f"Subtask execution encountered failures or errors in: {', '.join(failed_workers)}.")

    return conflicts

class FinalSynthesizer:
    """
    Synthesizes completed worker outputs, task plans, and memory into a single
    coherent, deduplicated, and conflict-resolved final response.
    """
    def __init__(self, coordinator_agent, memory=None):
        self.coordinator_agent = coordinator_agent
        self.memory = memory

    async def synthesize(
        self,
        question: str,
        worker_results: List[Dict[str, Any]],
        task_plan: Optional[List[Dict[str, Any]]] = None,
        memory_snapshot: Optional[str] = None,
        execution_metadata: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None
    ) -> str:
        if not worker_results:
            return "No worker results available to synthesize."

        # Filter and sanitize completed worker outputs
        completed_outputs = []
        for r in worker_results:
            out = sanitize_output(r.get('output', ''))
            if out:
                status_flag = " [FAILED]" if r.get("status") == "FAILED" else ""
                completed_outputs.append(f"- Worker [{r.get('agent', 'Agent')}]{status_flag}: {out}")

        if not completed_outputs:
            return "Execution completed without producing valid output content."

        # Detect potential conflicts or uncertainties
        conflicts = detect_conflicts(worker_results)
        conflict_text = ""
        if conflicts:
            conflict_text = "\n\nWorker Disagreements / Uncertainties:\n" + "\n".join(f"- {c}" for c in conflicts)

        plan_summary = ""
        if task_plan:
            plan_summary = "Subtask Plan Executed:\n" + "\n".join(f"- {st.get('description', st.get('label', ''))}" for st in task_plan)

        combined_input = (
            f"Original Question: {question}\n\n"
            f"{plan_summary}\n\n"
            f"Worker Subtask Results:\n" + "\n".join(completed_outputs) +
            f"\n{conflict_text}\n"
            f"{f'Memory Snapshot:\n{memory_snapshot}' if memory_snapshot else ''}"
        )

        prompt = synthesize(combined_input)

        try:
            res = await Runner.run(self.coordinator_agent, prompt)
            final_output = sanitize_output(res.final_output)

            # Deduplicate repetitive lines
            lines = final_output.split("\n")
            dedup_lines = []
            seen = set()
            for line in lines:
                norm = line.strip().lower()
                if norm and norm in seen and len(norm) > 25:
                    continue
                if norm:
                    seen.add(norm)
                dedup_lines.append(line)

            final_output = "\n".join(dedup_lines)

            # Append conflict uncertainty notice if worker disagreement detected and not mentioned
            if conflicts and "uncertain" not in final_output.lower() and "conflict" not in final_output.lower() and "error" not in final_output.lower():
                final_output += f"\n\n*Note on Uncertainty*: {conflicts[0]}"

        except Exception as e:
            logger.error("Error during final synthesis: %s", e)
            final_output = "\n".join(completed_outputs)

        # Notify Memory & Store in Task History if task_id & memory available
        if task_id and self.memory:
            try:
                self.memory.sqlite.update_task_completion(
                    task_id=task_id,
                    status="COMPLETED",
                    final_answer=final_output,
                    total_tokens=execution_metadata.get("total_tokens", 0) if execution_metadata else 0,
                    cost=execution_metadata.get("cost", 0.0) if execution_metadata else 0.0
                )
                self.memory.log_event(task_id, "SYNTHESIS_COMPLETE", "Final answer synthesis complete and stored in task history.")
            except Exception as ex:
                logger.warning("Could not update task history in memory: %s", ex)

        return final_output

