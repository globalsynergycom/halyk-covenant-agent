from agent.run import run_with_deferred_retry


def test_failed_scenario_is_retried_after_primary_pass():
    calls = []
    attempts = {"first": 0}

    def evaluate(scenario_id):
        calls.append(scenario_id)
        if scenario_id == "first" and attempts["first"] == 0:
            attempts["first"] += 1
            raise RuntimeError("temporary failure")
        return f"ok-{scenario_id}"

    results = run_with_deferred_retry(["first", "second"], evaluate)
    assert calls == ["first", "second", "first"]
    assert results == {"second": "ok-second", "first": "ok-first"}
