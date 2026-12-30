import math
import numpy as np
import pytest

from sdmodeler.queueing import ArrivalKind, RunIdentity


def training_scale(values=(0, 8), tolerance=1e-12):
    from sdmodeler.queueing import TrainingSeries, fit_training_scale
    identity = RunIdentity("train", "training-workload")
    series = TrainingSeries(identity, list(range(len(values))), values, "raw-fixture", "training-fixture", True)
    return fit_training_scale([series], fit_cohort=[identity], tolerance_jobs=tolerance)


def evaluation(actual, predicted, *, time=None, predicted_time=None, scale=None,
               recovery=None, eligibility=None, forecast_steps=None, failure=None,
               model_cohort=None):
    from sdmodeler.queueing import EvaluationPlan, Eligibility, Trajectory, evaluate_queue_trajectory
    scale = training_scale() if scale is None else scale
    time = list(range(len(actual))) if time is None else time
    steps = len(time)-1 if forecast_steps is None else forecast_steps
    identity = RunIdentity("test", "test-workload")
    plan = EvaluationPlan(0, 1, steps, scale, ArrivalKind.ADMITTED_SCHEDULE,
                          "schedule", "synthetic", recovery=recovery)
    observation = Trajectory(identity, time, actual, evidence_reference="fixture-observation")
    prediction = (None if predicted is None else
                  Trajectory(identity, time if predicted_time is None else predicted_time, predicted,
                             model_id="sparse", arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,
                             schedule_id="schedule"))
    return evaluate_queue_trajectory(
        plan, observation, prediction,
        eligibility=Eligibility(True, (), "fixture") if eligibility is None else eligibility,
        model_training_cohort=scale.run_identities if model_cohort is None else model_cohort,
        prediction_failure=failure,
    )


def test_metrics_reference():
    result = evaluation([0, 4, 6], [0, 2, 8])
    assert result.status.value == "SCORED"
    metrics = result.metrics
    assert metrics.mae == metrics.rmse == metrics.maximum_absolute_error == 2
    assert metrics.nrmse == .5
    assert metrics.peak_error_jobs == 2
    assert metrics.peak_time_error_seconds == 0


def test_peak_ties_and_negative_diagnostics():
    result = evaluation([3, 3, 0, 0], [4, 4, -2, 0])
    metrics = result.metrics
    assert metrics.observed_peak_time_seconds == metrics.predicted_peak_time_seconds == 0
    assert metrics.negative_prediction_count == 1
    assert metrics.mae == pytest.approx(1)
    assert metrics.peak_error_jobs == 1


def test_sampled_recovery():
    from sdmodeler.queueing import RecoverySpec
    recovery = RecoverySpec(1, 0, 0, 2)
    result = evaluation([4, 1, 0, 0, 0], [4, 0, 1, 0, 0], recovery=recovery)
    assert result.metrics.observed_recovery.timestamp_seconds == 2
    assert result.metrics.observed_recovery.elapsed_seconds == 1
    assert result.metrics.predicted_recovery.status.value == "NOT_DEMONSTRATED"
    assert result.metrics.recovery_time_error_seconds is None
    assert evaluation([0, 1], [0, 1]).metrics.observed_recovery.status.value == "NOT_APPLICABLE"


def test_divergence_diagnostic():
    scale = training_scale((0, 20))
    result = evaluation([0, 0, 0], [0, 2, 3], scale=scale)
    assert result.metrics.divergence.elapsed_seconds == 2
    assert evaluation([0, 0, 0], [0, 2, 2], scale=scale).metrics.divergence.status.value == "NOT_REACHED"


def test_run_balanced_population_scale():
    from sdmodeler.queueing import TrainingSeries, fit_training_scale
    a, b = RunIdentity("a", "w"), RunIdentity("b", "w")
    result = fit_training_scale([
        TrainingSeries(a, [0, 1], [0, 2], "prep", "a", True),
        TrainingSeries(b, [0, 1, 2, 3], [4, 4, 4, 4], "prep", "b", True),
    ], fit_cohort=[a, b])
    assert result.mean_jobs == pytest.approx(2.5)
    assert result.population_sd_jobs == pytest.approx(math.sqrt(2.75))
    assert result.observation_counts == (2, 4)
    assert result.time_intervals == ((0, 1), (0, 3))
    assert result.preprocessing_id == "prep"


@pytest.mark.parametrize("values", [(0, 0), (0, 2e-12)])
def test_undefined_normalization(values):
    scale = training_scale(values)
    result = evaluation([0, 4, 6], [0, 2, 8], scale=scale)
    assert result.status.value == "SCORED"
    assert result.metrics.mae == result.metrics.rmse == 2
    assert result.metrics.nrmse is None
    assert result.metrics.normalization_reason
    assert result.metrics.divergence.status.value == "NOT_APPLICABLE"


@pytest.mark.parametrize("actual,time", [([0, 1], [0, 1, 2]), ([0, 1, 2], [0, 1, 1]),
                                         ([0, 1, 2], [0, .5, 2]), ([0, float("nan"), 2], [0, 1, 2]),
                                         ([0, -1, 2], [0, 1, 2])])
def test_ineligible_evaluation_grid(actual, time):
    result = evaluation(actual, [0, 1, 2], time=time, forecast_steps=2)
    assert result.status.value == "INELIGIBLE"
    assert result.metrics is None


def test_prediction_failure_report():
    from sdmodeler.queueing import PredictionFailure, ReasonCode
    invalid = evaluation([0, 1, 2], [0, float("inf"), 2])
    assert invalid.status.value == "PREDICTION_FAILED"
    assert invalid.failing_time_seconds == 1
    assert invalid.metrics is None
    result = evaluation([0, 1, 2], None, failure=PredictionFailure(ReasonCode.NUMERICAL_FAILURE, 1, "overflow"))
    assert result.prediction_failed and result.failing_time_seconds == 1
    assert result.metrics is None
    assert evaluation([0, 1, 2], [0, 1, 2], predicted_time=[0, 1, 3]).status.value == "PREDICTION_FAILED"


def test_evaluation_statuses():
    from sdmodeler.queueing import Eligibility, ReasonCode
    assert evaluation([0], [0]).status.value == "NOT_APPLICABLE"
    assert evaluation([0, 1], [0, 1], eligibility=Eligibility(None, (), "unknown")).status.value == "INELIGIBLE"
    failed = evaluation([0, 1], [0, float("nan")], eligibility=Eligibility(False, (ReasonCode.APPLICATION_FAILURE,), "failed"))
    assert failed.status.value == "INELIGIBLE"
    assert ReasonCode.APPLICATION_FAILURE in failed.reason_codes
    assert failed.prediction_failed


def test_independent_conservation_audit():
    from sdmodeler.queueing import audit_fluid_conservation
    base = dict(time=[0, 1, 2], arrival_rates=[10, 25], service_capacity=18,
                queue_depth=[3, 0, 7], removals=[13, 18], unused_capacity=[5, 0])
    assert audit_fluid_conservation(**base).passed
    for key, value in (("queue_depth", [3, 1, 7]), ("removals", [12, 18]),
                       ("unused_capacity", [4, 0]), ("removals", [-1, 18])):
        result = audit_fluid_conservation(**(base | {key: value}))
        assert not result.passed
        assert result.first_violating_interval == 0
    # An internally balanced but non-work-conserving trajectory still fails.
    assert not audit_fluid_conservation([0, 1], [10], 18, [3, 1], [12], [6]).passed


def test_scoring_arithmetic_overflow_reports_known_sample():
    result = evaluation([0, 1, 1e308], [0, 1, -1e308])
    assert result.status.value == "PREDICTION_FAILED"
    assert result.failing_time_seconds == 2


def test_nonfinite_prediction_has_numerical_failure_reason():
    from sdmodeler.queueing import ReasonCode
    result = evaluation([0, 1], [0, float("nan")])
    assert ReasonCode.NUMERICAL_FAILURE in result.reason_codes


def test_capacity_bound_not_hidden_by_gross_backlog():
    from sdmodeler.queueing import audit_fluid_conservation
    result = audit_fluid_conservation([0, 1], [0], 1, [1e16, 1e16], [2], [-1])
    assert "capacity_or_available_work" in result.violations[0]
