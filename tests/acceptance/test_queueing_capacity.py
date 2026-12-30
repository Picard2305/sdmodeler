from sdmodeler.queueing import configured_capacity, reflected_queue_step


def test_configured_capacity_and_outage():
    assert configured_capacity(18).rate_jobs_per_second == 18
    assert configured_capacity(1 / .055).rate_jobs_per_second == 1 / .055
    assert reflected_queue_step(10, 5, configured_capacity(0).rate_jobs_per_second, 1).queue_depth == 15


def test_configured_capacity_provenance():
    value = configured_capacity(18, source_reference="nominal")
    assert value.kind.value == "CONFIGURED"
    assert value.source_reference == "nominal"
    assert value.run_identities == ()
    assert value.mean_service_seconds is None


def service_runs(values, *, complete=True, eligible=True, kind="MEASURED", run_id="train"):
    from sdmodeler.queueing import DurationSourceKind, RunIdentity, ServiceDurationRun
    identity = RunIdentity(run_id, f"workload-{run_id}")
    run = ServiceDurationRun(identity, values, DurationSourceKind(kind), complete, eligible, "fixture")
    return run, identity


def estimate(values, **kwargs):
    from sdmodeler.queueing import estimate_service_capacity
    run, identity = service_runs(values, **kwargs)
    return estimate_service_capacity([run], fit_cohort=[identity], role="training", source_reference="synthetic")


def test_inverse_mean_capacity():
    import pytest
    for values in ([.04, .05, .06], [.05, .05]):
        result = estimate(values)
        assert result.rate_jobs_per_second == pytest.approx(20)
        assert result.mean_service_seconds == pytest.approx(.05)
        assert result.count == len(values)
        assert result.kind.value == "TRAINING_MEASURED"


def test_capacity_training_provenance():
    import pytest
    from sdmodeler.queueing import estimate_service_capacity, RunIdentity
    run, identity = service_runs([.05], kind="FIFO_INFERRED")
    result = estimate_service_capacity([run], fit_cohort=[identity], role="calibration", source_reference="fixture")
    assert result.kind.value == "CALIBRATION_FIFO_INFERRED"
    assert result.run_identities == (identity,)
    for runs, cohort in [([run, run], [identity]), ([run], [RunIdentity("other", "other")]), ([run], [identity, identity])]:
        with pytest.raises(ValueError):
            estimate_service_capacity(runs, fit_cohort=cohort, role="training", source_reference="fixture")
    for options in ({"complete": False}, {"eligible": False}):
        with pytest.raises(ValueError):
            estimate([.05], **options)


def test_invalid_service_durations():
    import pytest
    for values in ([], [0], [-1], [float("nan")], [float("inf")]):
        with pytest.raises(ValueError):
            estimate(values)
    with pytest.raises(OverflowError):
        estimate([5e-324])
