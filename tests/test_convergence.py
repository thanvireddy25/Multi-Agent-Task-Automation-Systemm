import pytest
from dynaagent.convergence.convergence_detector import ConvergenceDetector, ConvergenceStatus

def test_convergence_rapid_improvement():
    cd = ConvergenceDetector(min_improvement=0.05, max_rounds=10)
    
    # Round 1: score = 0.3
    res1 = cd.evaluate_round(round_number=1, round_results=[{"output": "short"}], quality_score=0.3)
    assert res1["status"] == ConvergenceStatus.CONTINUE
    assert res1["improvement"] == 0.3

    # Round 2: score = 0.7 (improvement = +0.4 > min_improvement)
    res2 = cd.evaluate_round(round_number=2, round_results=[{"output": "medium content"}], quality_score=0.7)
    assert res2["status"] == ConvergenceStatus.CONTINUE
    assert res2["improvement"] == 0.4
    assert res2["converged"] is False


def test_convergence_stable_results():
    cd = ConvergenceDetector(min_improvement=0.01, max_rounds=10)

    # Round 1
    cd.evaluate_round(round_number=1, round_results=[{"output": "sample output"}], quality_score=0.8)
    
    # Round 2: identical score (improvement = 0.0)
    res2 = cd.evaluate_round(round_number=2, round_results=[{"output": "sample output"}], quality_score=0.8)
    assert res2["status"] == ConvergenceStatus.CONVERGED
    assert res2["converged"] is True
    assert res2["improvement"] == 0.0


def test_convergence_small_improvement():
    cd = ConvergenceDetector(min_improvement=0.05, max_rounds=10)

    # Round 1: score = 0.80
    cd.evaluate_round(round_number=1, round_results=[{"output": "text"}], quality_score=0.80)

    # Round 2: score = 0.82 (improvement = 0.02 < min_improvement 0.05)
    res2 = cd.evaluate_round(round_number=2, round_results=[{"output": "text updated"}], quality_score=0.82)
    assert res2["status"] == ConvergenceStatus.CONVERGED
    assert res2["converged"] is True


def test_convergence_no_improvement():
    cd = ConvergenceDetector(min_improvement=0.01, max_rounds=10)

    cd.evaluate_round(round_number=1, round_results=[{"output": "res1"}], quality_score=0.75)
    
    # Round 2: no improvement (same score)
    res2 = cd.evaluate_round(round_number=2, round_results=[{"output": "res2"}], quality_score=0.75)
    assert res2["status"] == ConvergenceStatus.CONVERGED
    assert res2["converged"] is True


def test_convergence_oscillating_results():
    cd = ConvergenceDetector(sliding_window=3, min_improvement=0.02, max_rounds=10)

    # Round 1: score = 0.4
    cd.evaluate_round(round_number=1, round_results=[{"output": "r1"}], quality_score=0.4)

    # Round 2: score = 0.7 (large jump +0.3)
    res2 = cd.evaluate_round(round_number=2, round_results=[{"output": "r2"}], quality_score=0.7)
    assert res2["status"] == ConvergenceStatus.CONTINUE

    # Round 3: score = 0.5 (drop)
    cd.evaluate_round(round_number=3, round_results=[{"output": "r3"}], quality_score=0.5)

    # Round 4: score = 0.8 (large jump +0.3 > min_improvement)
    res4 = cd.evaluate_round(round_number=4, round_results=[{"output": "r4"}], quality_score=0.8)
    assert res4["status"] == ConvergenceStatus.CONTINUE
    assert res4["improvement"] == 0.3



def test_convergence_maximum_rounds():
    cd = ConvergenceDetector(max_rounds=3)

    cd.evaluate_round(round_number=1, round_results=[{"output": "r1"}], quality_score=0.2)
    cd.evaluate_round(round_number=2, round_results=[{"output": "r2"}], quality_score=0.5)

    # Round 3 reaches max_rounds=3
    res3 = cd.evaluate_round(round_number=3, round_results=[{"output": "r3"}], quality_score=0.7)
    assert res3["status"] == ConvergenceStatus.MAX_ROUNDS
    assert res3["converged"] is True


def test_convergence_budget_exceeded():
    cd = ConvergenceDetector(max_rounds=10)

    res = cd.evaluate_round(
        round_number=2,
        round_results=[{"output": "r2"}],
        budget_exceeded=True
    )
    assert res["status"] == ConvergenceStatus.BUDGET_LIMIT
    assert res["converged"] is True
