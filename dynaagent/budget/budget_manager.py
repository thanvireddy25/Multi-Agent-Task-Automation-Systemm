import time
import logging
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger("dynaagent.budget")

MODEL_COST_PER_1K_TOKENS = {
    "gpt-5-mini": 0.00015,
    "gpt-5.4": 0.0025,
    "gpt-4o": 0.0025,
    "gpt-4o-mini": 0.00015,
    "default": 0.0005,
}

class BudgetExceededException(Exception):
    """Exception raised when execution exceeds allocated budget limits."""
    pass

class BudgetManager:
    """
    Manages and enforces resource budget limits for DynaAgent:
    - Maximum execution time (seconds)
    - Maximum active concurrent workers
    - Maximum total cumulative workers spawned
    - Maximum API/LLM call count
    - Maximum estimated token usage
    - Maximum estimated USD cost
    - Maximum execution steps/rounds
    """
    def __init__(
        self,
        max_tokens: int = 50000,
        max_cost: float = 1.00,
        max_steps: int = 10,
        max_time_sec: float = 180.0,
        max_active_workers: int = 10,
        max_total_workers: int = 50,
        max_api_calls: int = 100
    ):
        self.max_tokens = max_tokens
        self.max_cost = max_cost
        self.max_steps = max_steps
        self.max_time_sec = max_time_sec
        self.max_active_workers = max_active_workers
        self.max_total_workers = max_total_workers
        self.max_api_calls = max_api_calls

        self.current_tokens = 0
        self.current_cost = 0.0
        self.current_steps = 0
        self.current_api_calls = 0
        self.current_active_workers = 0
        self.total_workers_spawned = 0
        self.start_time = time.time()

    def reset(self):
        self.current_tokens = 0
        self.current_cost = 0.0
        self.current_steps = 0
        self.current_api_calls = 0
        self.current_active_workers = 0
        self.total_workers_spawned = 0
        self.start_time = time.time()

    def record_usage(self, model: str = "gpt-5-mini", tokens_used: int = 500):
        rate = MODEL_COST_PER_1K_TOKENS.get(model, MODEL_COST_PER_1K_TOKENS["default"])
        cost = (tokens_used / 1000.0) * rate

        self.current_tokens += tokens_used
        self.current_cost += cost
        self.current_api_calls += 1

        self.check_total_budget(raise_error=True)

    def record_api_call(self, model: str = "gpt-5-mini", tokens_used: int = 500):
        self.record_usage(model=model, tokens_used=tokens_used)

    def record_worker_spawn(self):
        self.check_worker_budget(raise_error=True)
        self.current_active_workers += 1
        self.total_workers_spawned += 1

    def record_worker_completion(self):
        if self.current_active_workers > 0:
            self.current_active_workers -= 1

    def increment_step(self):
        self.current_steps += 1
        self.check_total_budget(raise_error=True)

    def elapsed_time(self) -> float:
        return time.time() - self.start_time

    # --- Specific Budget Check Methods ---

    def check_worker_budget(self, active_workers_count: Optional[int] = None, raise_error: bool = True) -> bool:
        active = active_workers_count if active_workers_count is not None else self.current_active_workers
        if active + 1 > self.max_active_workers:
            msg = f"Active worker limit exceeded: {active + 1}/{self.max_active_workers}"
            if raise_error:
                raise BudgetExceededException(msg)
            return False
        if self.total_workers_spawned + 1 > self.max_total_workers:
            msg = f"Total worker limit exceeded: {self.total_workers_spawned + 1}/{self.max_total_workers}"
            if raise_error:
                raise BudgetExceededException(msg)
            return False
        return True

    def check_api_budget(self, raise_error: bool = True) -> bool:
        if self.current_api_calls > self.max_api_calls:
            msg = f"API call limit exceeded: {self.current_api_calls}/{self.max_api_calls}"
            if raise_error:
                raise BudgetExceededException(msg)
            return False
        if self.current_tokens > self.max_tokens:
            msg = f"Token budget exceeded: {self.current_tokens}/{self.max_tokens}"
            if raise_error:
                raise BudgetExceededException(msg)
            return False
        if self.current_cost > self.max_cost:
            msg = f"Cost budget exceeded: ${self.current_cost:.4f}/${self.max_cost:.2f}"
            if raise_error:
                raise BudgetExceededException(msg)
            return False
        return True


    def check_time_budget(self, raise_error: bool = True) -> bool:
        elapsed = self.elapsed_time()
        if elapsed >= self.max_time_sec:
            msg = f"Time budget exceeded: {elapsed:.1f}s/{self.max_time_sec:.1f}s"
            if raise_error:
                raise BudgetExceededException(msg)
            return False
        return True

    def check_total_budget(self, raise_error: bool = True) -> bool:
        if not self.check_time_budget(raise_error=raise_error):
            return False
        if not self.check_api_budget(raise_error=raise_error):
            return False
        if self.current_steps > self.max_steps:
            msg = f"Step limit exceeded: {self.current_steps}/{self.max_steps}"
            if raise_error:
                raise BudgetExceededException(msg)
            return False
        return True

    def check_limits(self):
        """Backward compatibility alias for check_total_budget(raise_error=True)."""
        self.check_total_budget(raise_error=True)

    def is_budget_exceeded(self) -> Tuple[bool, Optional[str]]:
        try:
            self.check_total_budget(raise_error=True)
            return False, None
        except BudgetExceededException as ex:
            return True, str(ex)

    def get_summary(self) -> Dict[str, Any]:
        exceeded, reason = self.is_budget_exceeded()
        return {
            "tokens_used": self.current_tokens,
            "max_tokens": self.max_tokens,
            "cost_usd": round(self.current_cost, 6),
            "max_cost": self.max_cost,
            "api_calls": self.current_api_calls,
            "max_api_calls": self.max_api_calls,
            "active_workers": self.current_active_workers,
            "max_active_workers": self.max_active_workers,
            "total_workers_spawned": self.total_workers_spawned,
            "max_total_workers": self.max_total_workers,
            "steps_completed": self.current_steps,
            "steps_executed": self.current_steps,
            "max_steps": self.max_steps,
            "elapsed_sec": round(self.elapsed_time(), 2),
            "elapsed_time_sec": round(self.elapsed_time(), 2),
            "max_time_sec": self.max_time_sec,
            "is_exceeded": exceeded,
            "exceeded_reason": reason,
            "budget_remaining_pct": round(
                max(0.0, 1.0 - (self.current_tokens / max(1, self.max_tokens))) * 100, 1
            )
        }

