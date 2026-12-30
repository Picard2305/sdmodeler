import pytest
from sdmodeler.queueing import reflected_queue_step


def test_scalar_conversion_and_error_contract():
    with pytest.raises(TypeError):
        reflected_queue_step(0, "4", 2, 1)
    with pytest.raises(ValueError):
        reflected_queue_step(0, float("inf"), 2, 1)
    with pytest.raises(OverflowError):
        reflected_queue_step(0, 1, 0, 10**1000)


def test_vector_types_and_copy():
    import numpy as np
    from sdmodeler.queueing import ArrivalKind, simulate_reflected_queue
    kwargs = dict(arrival_kind=ArrivalKind.ADMITTED_SCHEDULE, schedule_id="fixture")
    for rates in ([True], ["2"], [1j], np.array([1], dtype=object)):
        with pytest.raises(TypeError):
            simulate_reflected_queue([0, 1], rates, 1, **kwargs)
    result = simulate_reflected_queue([0, 1], [2], 1, **kwargs)
    with pytest.raises(ValueError):
        result.queue_depth.setflags(write=True)
