import time
import pytest
from dynaagent.budget.budget_manager import BudgetManager, BudgetExceededException

def test_budget_token_limit():
    bm = BudgetManager(max_tokens=1000)
    bm.record_usage(model="gpt-5-mini", tokens_used=500)
    assert bm.current_tokens == 500

    with pytest.raises(BudgetExceededException):
        bm.record_usage(model="gpt-5-mini", tokens_used=600)


def test_budget_cost_limit():
    bm = BudgetManager(max_cost=0.001)
    with pytest.raises(BudgetExceededException):
        bm.record_usage(model="gpt-5.4", tokens_used=10000)


def test_budget_step_limit():
    bm = BudgetManager(max_steps=2)
    bm.increment_step()
    bm.increment_step()
    with pytest.raises(BudgetExceededException):
        bm.increment_step()


def test_budget_active_workers_limit():
    bm = BudgetManager(max_active_workers=2)
    bm.record_worker_spawn()
    bm.record_worker_spawn()
    assert bm.current_active_workers == 2

    # Third active worker should trigger budget exceeded
    with pytest.raises(BudgetExceededException):
        bm.record_worker_spawn()

    # Complete one worker, then spawn should succeed
    bm.record_worker_completion()
    assert bm.current_active_workers == 1
    bm.record_worker_spawn()
    assert bm.current_active_workers == 2


def test_budget_total_workers_limit():
    bm = BudgetManager(max_active_workers=5, max_total_workers=3)
    bm.record_worker_spawn()
    bm.record_worker_completion()
    bm.record_worker_spawn()
    bm.record_worker_completion()
    bm.record_worker_spawn()
    bm.record_worker_completion()

    # 4th total spawn exceeds max_total_workers
    with pytest.raises(BudgetExceededException):
        bm.record_worker_spawn()


def test_budget_api_calls_limit():
    bm = BudgetManager(max_api_calls=2)
    bm.record_api_call(tokens_used=10)
    assert bm.check_api_budget(raise_error=False) is True

    bm.record_api_call(tokens_used=10)
    with pytest.raises(BudgetExceededException):
        bm.record_api_call(tokens_used=10)

    assert bm.check_api_budget(raise_error=False) is False


def test_budget_execution_time_limit():
    bm = BudgetManager(max_time_sec=0.1)
    time.sleep(0.15)

    with pytest.raises(BudgetExceededException):
        bm.check_time_budget(raise_error=True)

    assert bm.check_time_budget(raise_error=False) is False


def test_budget_summary_and_status():
    bm = BudgetManager(max_tokens=5000, max_cost=0.50, max_api_calls=10, max_active_workers=3)
    bm.record_worker_spawn()
    bm.record_api_call(model="gpt-5-mini", tokens_used=1000)

    summary = bm.get_summary()
    assert summary["tokens_used"] == 1000
    assert summary["api_calls"] == 1
    assert summary["active_workers"] == 1
    assert summary["is_exceeded"] is False
    assert summary["exceeded_reason"] is None
