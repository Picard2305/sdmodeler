import numpy as np
import pytest

from sdmodeler.queueing import (
    ArrivalKind, DurationSourceKind, Eligibility, EvaluationPlan, ReasonCode,
    RunIdentity, ServiceDurationRun, TrainingSeries, Trajectory,
    estimate_service_capacity, evaluate_queue_trajectory, fit_training_scale,
    simulate_reflected_queue,
)


def setup_workflow():
    train = RunIdentity("train", "train-workload")
    duration = ServiceDurationRun(train, [.04, .05, .06], DurationSourceKind.MEASURED, True, True, "fixture")
    capacity = estimate_service_capacity([duration], fit_cohort=[train], role="training", source_reference="fixture")
    scale = fit_training_scale([TrainingSeries(train, [0, 1], [0, 8], "raw", "fixture", True)],
                               fit_cohort=[train])
    plan = EvaluationPlan(0, 1, 2, scale, ArrivalKind.ADMITTED_SCHEDULE, "s", "fixture")
    forecast = simulate_reflected_queue(plan.time_seconds, [24, 22], capacity,
                                        arrival_kind=plan.arrival_kind, schedule_id=plan.schedule_id)
    return train, capacity, scale, plan, forecast


def evaluate(identity, actual, plan, forecast, capacity, cohort):
    return evaluate_queue_trajectory(
        plan, Trajectory(identity, [0, 1, 2], actual, evidence_reference="synthetic"),
        Trajectory(identity, forecast.time_seconds, forecast.queue_depth,
                   model_id="reflected", arrival_kind=forecast.arrival_kind,
                   schedule_id=forecast.schedule_id),
        eligibility=Eligibility(True, (), "synthetic"), model_capacity=capacity,
        model_training_cohort=cohort,
    )


def test_forecast_observation_isolation():
    train, capacity, scale, plan, forecast = setup_workflow()
    identity = RunIdentity("test", "test-workload")
    observations = np.array([0., 4., 6.])
    first = evaluate(identity, observations, plan, forecast, capacity, [train])
    observations[:] = [0, 2, 8]
    second = evaluate(identity, observations, plan, forecast, capacity, [train])
    np.testing.assert_array_equal(forecast.queue_depth, [0, 4, 6])
    assert capacity.rate_jobs_per_second == 20
    assert scale.population_sd_jobs == 4
    assert first.metrics.rmse == 0
    assert second.metrics.rmse == 2


def test_holdout_overlap_rejected():
    train, capacity, scale, plan, forecast = setup_workflow()
    for identity in (train, RunIdentity("unseen-id", train.workload_realization_id)):
        result = evaluate(identity, [0, 4, 6], plan, forecast, capacity, [train])
        assert result.status.value == "INELIGIBLE"
        assert ReasonCode.TRAINING_OVERLAP in result.reason_codes
        assert result.metrics is None


def test_frozen_normalization():
    train, capacity, scale, plan, forecast = setup_workflow()
    with pytest.raises(AttributeError):
        scale.population_sd_jobs = 200
    result = evaluate(RunIdentity("test", "test-workload"), [0, 4, 6], plan, forecast,
                      capacity, [RunIdentity("other", "other")])
    assert result.status.value == "INELIGIBLE"
    assert ReasonCode.PROVENANCE_MISMATCH in result.reason_codes
