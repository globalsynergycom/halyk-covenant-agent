from agent.scoring import _actual_factor


def test_actual_factor():
    assert _actual_factor(100, 100) == 1
    assert round(_actual_factor(102.5, 100), 6) == 0.5
    assert _actual_factor(105, 100) == 0
