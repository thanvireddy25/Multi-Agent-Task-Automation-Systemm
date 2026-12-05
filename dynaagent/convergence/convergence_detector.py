import json
import logging
from typing import Dict, Any, List, Optional
from enum import Enum
import numpy as np

logger = logging.getLogger("dynaagent.convergence")

class ConvergenceStatus(str, Enum):
    CONTINUE = "CONTINUE"
    CONVERGED = "CONVERGED"
    MAX_ROUNDS = "MAX_ROUNDS"
    BUDGET_LIMIT = "BUDGET_LIMIT"

class ConvergenceDetector:
    """
    Evaluates candidate worker results across execution rounds to detect convergence
    and prevent unnecessary additional worker generations.

    Tracked Metrics:
    - result quality score
    - improvement over previous score
    - score variance across sliding window
    - round number
    - number of active workers
    - previous score

    Configurable parameters:
    - sliding_window: number of recent rounds to evaluate variance
    - convergence_threshold: target score threshold for completion
    - min_improvement: minimum required score increase per round
    - max_rounds: maximum execution rounds permitted
    """
    def __init__(
        self,
        sliding_window: int = 3,
        convergence_threshold: float = 0.85,
        min_improvement: float = 0.01,
        max_rounds: int = 5
    ):
        self.sliding_window = sliding_window
        self.convergence_threshold = convergence_threshold
        self.min_improvement = min_improvement
        self.max_rounds = max_rounds

        self.history: List[Dict[str, Any]] = []
        self.latest_status: Dict[str, Any] = {}

    def reset(self):
        self.history.clear()
        self.latest_status.clear()

    def _calculate_heuristic_quality(self, round_results: List[Dict[str, Any]]) -> float:
        if not round_results:
            return 0.0

        valid_outputs = [r.get("output", "").strip() for r in round_results if r.get("output")]
        if not valid_outputs:
            return 0.0

        error_count = sum(1 for r in round_results if "Error:" in r.get("output", "") or r.get("status") == "FAILED")
        error_penalty = (error_count / len(round_results)) * 0.5

        avg_len = sum(len(o) for o in valid_outputs) / len(valid_outputs)
        length_score = min(1.0, avg_len / 200.0) * 0.5

        return max(0.0, min(1.0, 0.5 + length_score - error_penalty))

    def evaluate_round(
        self,
        round_number: int,
        round_results: List[Dict[str, Any]],
        max_rounds: Optional[int] = None,
        budget_exceeded: bool = False,
        quality_score: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Evaluates current execution round against historical metrics.
        Returns one of: CONTINUE, CONVERGED, MAX_ROUNDS, BUDGET_LIMIT.
        """
        effective_max_rounds = max_rounds if max_rounds is not None else self.max_rounds

        # 1. Budget Exceeded Check
        if budget_exceeded:
            return {
                "status": ConvergenceStatus.BUDGET_LIMIT,
                "converged": True,
                "reason": "Execution halted due to resource budget limit.",
                "round_number": round_number,
                "quality_score": 0.0,
                "improvement": 0.0,
                "variance": 0.0
            }

        # 2. Max Rounds Check
        if round_number >= effective_max_rounds:
            return {
                "status": ConvergenceStatus.MAX_ROUNDS,
                "converged": True,
                "reason": f"Reached maximum allowed execution rounds ({effective_max_rounds}).",
                "round_number": round_number,
                "quality_score": quality_score if quality_score is not None else 1.0,
                "improvement": 0.0,
                "variance": 0.0
            }

        # 3. Compute Quality Score & Track History
        computed_score = quality_score if quality_score is not None else self._calculate_heuristic_quality(round_results)
        previous_score = self.history[-1]["quality_score"] if self.history else 0.0
        improvement = computed_score - previous_score
        num_workers = len(round_results)

        round_record = {
            "round_number": round_number,
            "number_of_workers": num_workers,
            "quality_score": computed_score,
            "previous_score": previous_score,
            "improvement": improvement
        }
        self.history.append(round_record)

        # 4. Compute Variance over Sliding Window
        recent_scores = [h["quality_score"] for h in self.history[-self.sliding_window:]]
        variance = float(np.var(recent_scores)) if len(recent_scores) > 1 else 0.0
        round_record["variance"] = variance

        # 5. Convergence Decision Logic
        status = ConvergenceStatus.CONTINUE
        reason = "Results are progressing."

        if round_number > 1:
            if abs(improvement) < self.min_improvement:
                status = ConvergenceStatus.CONVERGED
                reason = f"Improvement ({improvement:.4f}) is below minimum threshold ({self.min_improvement})."
            elif len(recent_scores) >= self.sliding_window and variance < 0.0001:
                status = ConvergenceStatus.CONVERGED
                reason = f"Sliding window variance ({variance:.6f}) is below stability threshold."
            elif computed_score >= self.convergence_threshold and improvement < self.min_improvement:
                status = ConvergenceStatus.CONVERGED
                reason = f"Quality score ({computed_score:.2f}) reached threshold ({self.convergence_threshold}) with no significant gain."

        is_converged = status in (ConvergenceStatus.CONVERGED, ConvergenceStatus.MAX_ROUNDS, ConvergenceStatus.BUDGET_LIMIT)

        res = {
            "status": status,
            "converged": is_converged,
            "reason": reason,
            "round_number": round_number,
            "number_of_workers": num_workers,
            "quality_score": round(computed_score, 4),
            "previous_score": round(previous_score, 4),
            "improvement": round(improvement, 4),
            "variance": round(variance, 6)
        }
        self.latest_status = res
        return res

    def check_heuristic_convergence(
        self,
        current_round: int,
        max_rounds: int,
        round_results: List[Dict[str, Any]],
        previous_results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        return self.evaluate_round(
            round_number=current_round,
            round_results=round_results,
            max_rounds=max_rounds
        )

    def parse_judge_response(self, text: str) -> Dict[str, Any]:
        if not text:
            return {"done": False, "note": "Empty evaluation output"}

        try:
            if "{" in text and "}" in text:
                start = text.find("{")
                end = text.rfind("}") + 1
                data = json.loads(text[start:end])
                return {
                    "done": bool(data.get("done", False)),
                    "note": data.get("note", ""),
                    "confidence": float(data.get("confidence", 0.9 if data.get("done") else 0.4))
                }
        except Exception as e:
            logger.warning("Failed to parse judge response: %s", e)

        return {"done": False, "note": "Unparseable judge output"}

