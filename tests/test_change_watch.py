from app.core.change_watch import next_interval


def test_next_interval_backs_off_on_slow_checks() -> None:
    assert next_interval(0.01) == 5.0
    assert next_interval(1.0) == 10.0
    assert next_interval(3.0) == 30.0
