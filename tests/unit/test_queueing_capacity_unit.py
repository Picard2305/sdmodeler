import pytest
from sdmodeler.queueing import (
    DurationSourceKind, RunIdentity, ServiceDurationRun, estimate_service_capacity,
)


def test_pooled_duration_mean_is_not_run_balanced():
    a, b = RunIdentity("a", "x"), RunIdentity("b", "x")
    first = ServiceDurationRun(a, [.02], DurationSourceKind.MEASURED, True, True, "a")
    second = ServiceDurationRun(b, [.04, .04, .04], DurationSourceKind.MEASURED, True, True, "b")
    options = dict(fit_cohort=[a, b], role="training", source_reference="fixture")
    forward = estimate_service_capacity([first, second], **options)
    reverse = estimate_service_capacity([second, first], **options)
    assert forward == reverse
    assert forward.mean_service_seconds == pytest.approx(.035)
    inferred = ServiceDurationRun(b, [.04], DurationSourceKind.FIFO_INFERRED, True, True, "b")
    with pytest.raises(ValueError, match="mix"):
        estimate_service_capacity([first, inferred], **options)
