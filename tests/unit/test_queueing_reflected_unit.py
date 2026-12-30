import pytest
from sdmodeler.queueing import reflected_queue_step


def test_fractional_step():
    assert reflected_queue_step(0, 2.5, 1, .5).queue_depth == .75


def test_gross_flow_overflow_detected_before_clipping():
    with pytest.raises(OverflowError):
        reflected_queue_step(1e308, 1e308, 1e308, 1)
