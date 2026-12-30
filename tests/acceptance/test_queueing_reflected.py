import math

import numpy as np
import pytest

from sdmodeler.queueing import reflected_queue_step


def test_overload_step():
    assert reflected_queue_step(10, 25, 18, 1).queue_depth == 17


@pytest.mark.parametrize("rate,capacity", [(18, 18), (0, 0)])
def test_balanced_and_idle_step(rate, capacity):
    assert reflected_queue_step(10, rate, capacity, 1).queue_depth == 10


@pytest.mark.parametrize("q,expected", [(3, 0), (0, 0), (10, 2)])
def test_empty_boundary(q, expected):
    assert reflected_queue_step(q, 10, 18, 1).queue_depth == expected


@pytest.mark.parametrize("q,rate,expected", [(3, 10, (0, 10, 18, 13, 5)), (10, 25, (17, 25, 18, 18, 0))])
def test_fluid_accounting(q, rate, expected):
    step = reflected_queue_step(q, rate, 18, 1)
    assert (step.queue_depth, step.arrivals, step.available_capacity,
            step.effective_removal, step.unused_capacity) == expected


@pytest.mark.parametrize("args", [(-1, 0, 0, 1), (0, -1, 0, 1), (0, 1, -1, 1),
                                   (0, 1, 1, 0), (0, 1, 1, -1), (math.nan, 1, 1, 1),
                                   (0, math.inf, 1, 1), (True, 1, 1, 1),
                                   (0, "1", 1, 1), (0, 1j, 1, 1)])
def test_invalid_numeric_inputs(args):
    with pytest.raises((TypeError, ValueError)):
        reflected_queue_step(*args)


def test_overflow_fails_closed():
    with pytest.raises(OverflowError):
        reflected_queue_step(0, 1e308, 0, 2)


def forecast(time, rates, capacity=18, initial_queue=0):
    from sdmodeler.queueing import ArrivalKind, simulate_reflected_queue
    return simulate_reflected_queue(time, rates, capacity, initial_queue,
                                   arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,
                                   schedule_id="synthetic")


def test_deterministic_fractional_forecast():
    time = np.array([0, .5])
    rates = np.array([2.5])
    first = forecast(time, rates, 1)
    second = forecast(time, rates, 1)
    np.testing.assert_array_equal(first.queue_depth, [0, .75])
    np.testing.assert_array_equal(first.queue_depth, second.queue_depth)
    np.testing.assert_array_equal(time, [0, .5])
    np.testing.assert_array_equal(rates, [2.5])
    time[1] = 7
    rates[0] = 77
    np.testing.assert_array_equal(first.time_seconds, [0, .5])
    np.testing.assert_array_equal(first.arrival_rates, [2.5])
    with pytest.raises(ValueError):
        first.queue_depth[1] = 9


def test_unused_capacity_not_banked():
    result = forecast([0, 1, 2], [0, 30])
    np.testing.assert_array_equal(result.queue_depth, [0, 0, 12])
    np.testing.assert_array_equal(result.interval_unused, [18, 0])


def test_left_interval_control():
    np.testing.assert_array_equal(forecast([0, 1, 2], [0, 30]).queue_depth, [0, 0, 12])


def test_overload_recovery_schedule():
    np.testing.assert_array_equal(forecast([0, 30, 60, 90], [8, 22, 8]).queue_depth, [0, 0, 120, 0])


def test_rate_count_and_transition():
    np.testing.assert_array_equal(forecast([0, 1, 2], [10, 25], 20).queue_depth, [0, 0, 5])
    with pytest.raises(ValueError):
        forecast([0, 1, 2], [10])


@pytest.mark.parametrize("time,rates", [([0, 0], [1]), ([1, 0], [1]), ([], []), ([0, 1], []),
                                      ([0, 1], [[1]]), ([0, 1], [float("nan")])])
def test_grid_input_boundaries(time, rates):
    with pytest.raises((TypeError, ValueError)):
        forecast(time, rates)
    result = forecast([2], [], initial_queue=4)
    np.testing.assert_array_equal(result.queue_depth, [4])
    assert len(result.interval_arrivals) == 0


def test_irregular_intervals():
    result = forecast([0, 1, 3, 3.5, 5], [10, 25, 0, 18])
    np.testing.assert_array_equal(result.queue_depth, [0, 0, 14, 5, 5])


def test_forecast_provenance():
    from sdmodeler.queueing import ArrivalKind, configured_capacity, simulate_reflected_queue
    c = configured_capacity(18, source_reference="nominal")
    for kind in ArrivalKind:
        result = simulate_reflected_queue([0, 1], [20], c, arrival_kind=kind, schedule_id="schedule")
        assert result.arrival_kind is kind
        assert result.schedule_id == "schedule"
        assert result.capacity == c
        assert result.time_unit == "seconds"
        assert result.queue_unit == "jobs"
    with pytest.raises((TypeError, ValueError)):
        simulate_reflected_queue([0, 1], [20], c, arrival_kind="offered", schedule_id="schedule")
