import numpy as np
import pytest

from sdmodeler.queueing import (
    ArrivalKind, EvaluationPlan, RunIdentity, TrainingSeries, fit_training_scale,
)


def test_training_arrays_copied_and_strict_cohort():
    identity = RunIdentity("train", "w")
    raw = np.array([1., 3.])
    series = TrainingSeries(identity, [0, 1], raw, "raw", "fixture", True)
    raw[:] = 99
    np.testing.assert_array_equal(series.queue_depth, [1, 3])
    with pytest.raises(ValueError):
        series.queue_depth.setflags(write=True)
    with pytest.raises(ValueError):
        fit_training_scale([series], fit_cohort=[RunIdentity("other", "other")])
    with pytest.raises(ValueError):
        fit_training_scale([series, series], fit_cohort=[identity])
    scale = fit_training_scale([series], fit_cohort=[identity])
    assert scale.population_sd_jobs == 1
    with pytest.raises(ValueError):
        EvaluationPlan(1e16, 1, 2, scale, ArrivalKind.ADMITTED_SCHEDULE, "s", "fixture")


def test_large_training_scale_is_stable():
    identity = RunIdentity("train", "w")
    series = TrainingSeries(identity, [0, 1], [0, 1e308], "raw", "fixture", True)
    scale = fit_training_scale([series], fit_cohort=[identity])
    assert scale.mean_jobs == pytest.approx(5e307)
    assert scale.population_sd_jobs == pytest.approx(5e307)


def test_representable_subsecond_fixed_grid_at_nonzero_origin():
    identity = RunIdentity("train", "w")
    scale = fit_training_scale([TrainingSeries(identity, [0, 1], [0, 2], "p", "f", True)],
                               fit_cohort=[identity])
    plan = EvaluationPlan(100, .001, 3, scale, ArrivalKind.ADMITTED_SCHEDULE, "s", "fixture")
    np.testing.assert_array_equal(plan.time_seconds, [100 + .001*k for k in range(4)])
