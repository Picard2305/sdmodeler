"""Synthetic disjoint training and held-out evaluation, not empirical telemetry."""
import numpy as np

from sdmodeler.queueing import (
    ArrivalKind, DurationSourceKind, Eligibility, EvaluationPlan, EvaluationStatus,
    RunIdentity, ServiceDurationRun, TrainingSeries, Trajectory,
    audit_fluid_conservation, estimate_service_capacity, evaluate_queue_trajectory,
    fit_training_scale, simulate_reflected_queue,
)


def main():
    train = RunIdentity("train", "train-workload")
    held_out = RunIdentity("test", "test-workload")
    cohort = [train]
    capacity = estimate_service_capacity(
        [ServiceDurationRun(train, [0.04, 0.05, 0.06], DurationSourceKind.MEASURED,
                            True, True, "synthetic duration fixture")],
        fit_cohort=cohort, role="training", source_reference="synthetic fixture",
    )
    scale = fit_training_scale(
        [TrainingSeries(train, [0, 1], [0, 8], "raw", "synthetic fixture", True)],
        fit_cohort=cohort,
    )
    plan = EvaluationPlan(0, 1, 2, scale, ArrivalKind.ADMITTED_SCHEDULE, "synthetic-schedule", "synthetic-protocol")
    forecast = simulate_reflected_queue(
        plan.time_seconds, [24, 22], capacity, arrival_kind=plan.arrival_kind, schedule_id=plan.schedule_id,
    )
    audit = audit_fluid_conservation(
        forecast.time_seconds, forecast.arrival_rates, capacity.rate_jobs_per_second,
        forecast.queue_depth, forecast.interval_removal, forecast.interval_unused,
    )
    assert audit.passed
    evaluation = evaluate_queue_trajectory(
        plan, Trajectory(held_out, [0, 1, 2], [0, 4, 6], evidence_reference="synthetic reference"),
        Trajectory(held_out, forecast.time_seconds, forecast.queue_depth, model_id="reflected",
                   arrival_kind=forecast.arrival_kind, schedule_id=forecast.schedule_id),
        eligibility=Eligibility(True, (), "synthetic fixture"), model_capacity=capacity,
        model_training_cohort=cohort,
    )
    assert evaluation.status is EvaluationStatus.SCORED
    np.testing.assert_allclose(forecast.queue_depth, [0, 4, 6])
    assert evaluation.metrics.rmse == 0
    print(f"Capacity: {capacity.rate_jobs_per_second}, training SD: {scale.population_sd_jobs}, RMSE: {evaluation.metrics.rmse}")


if __name__ == "__main__":
    main()
