"""Configured and training-derived effective fluid-service capacity."""
from dataclasses import dataclass
from enum import Enum
from collections.abc import Sequence
import math
from typing import Literal

import numpy as np

from ._inputs import ArrayLike, checked, nonnegative, positive, text_identity, vector


@dataclass(frozen=True)
class RunIdentity:
    run_id: str
    workload_realization_id: str

    def __post_init__(self):
        text_identity(self.run_id, "run_id")
        text_identity(self.workload_realization_id, "workload_realization_id")


def validated_cohort(identities: Sequence[RunIdentity], *, allow_empty: bool = False) -> tuple[RunIdentity, ...]:
    if not isinstance(identities, (list, tuple)):
        raise TypeError("fit_cohort must be a sequence of RunIdentity")
    if not all(isinstance(identity, RunIdentity) for identity in identities):
        raise TypeError("fit_cohort must contain RunIdentity values")
    if not identities and not allow_empty:
        raise ValueError("fit_cohort must not be empty")
    if len({identity.run_id for identity in identities}) != len(identities):
        raise ValueError("duplicate run ID in fit cohort")
    return tuple(sorted(identities, key=lambda identity: identity.run_id))


class CapacityKind(str, Enum):
    CONFIGURED = "CONFIGURED"
    TRAINING_MEASURED = "TRAINING_MEASURED"
    TRAINING_FIFO_INFERRED = "TRAINING_FIFO_INFERRED"
    CALIBRATION_MEASURED = "CALIBRATION_MEASURED"
    CALIBRATION_FIFO_INFERRED = "CALIBRATION_FIFO_INFERRED"


@dataclass(frozen=True)
class Capacity:
    rate_jobs_per_second: float
    kind: CapacityKind
    source_reference: str
    run_identities: tuple[RunIdentity, ...] = ()
    count: int | None = None
    mean_service_seconds: float | None = None

    def __post_init__(self):
        object.__setattr__(self, "rate_jobs_per_second", nonnegative(
            self.rate_jobs_per_second, "rate_jobs_per_second"
        ))
        if not isinstance(self.kind, CapacityKind):
            raise TypeError("kind must be CapacityKind")
        text_identity(self.source_reference, "source_reference")
        object.__setattr__(self, "run_identities", validated_cohort(self.run_identities, allow_empty=True))
        if self.kind is CapacityKind.CONFIGURED and (
            self.run_identities or self.count is not None or self.mean_service_seconds is not None
        ):
            raise ValueError("configured capacity cannot claim training evidence")
        if self.kind is not CapacityKind.CONFIGURED:
            if not self.run_identities or type(self.count) is not int or self.count < len(self.run_identities):
                raise ValueError("estimated capacity requires run identities and positive count")
            mean = positive(self.mean_service_seconds, "mean_service_seconds")
            object.__setattr__(self, "mean_service_seconds", mean)
            if self.rate_jobs_per_second != checked(1.0 / mean, "estimated capacity"):
                raise ValueError("estimated capacity must equal reciprocal mean duration")


def configured_capacity(rate_jobs_per_second: float, *, source_reference: str = "caller-configured") -> Capacity:
    """Represent a supplied rate without implying that it was measured."""
    return Capacity(rate_jobs_per_second, CapacityKind.CONFIGURED, source_reference)


class DurationSourceKind(str, Enum):
    MEASURED = "MEASURED"
    FIFO_INFERRED = "FIFO_INFERRED"


@dataclass(frozen=True, eq=False)
class ServiceDurationRun:
    identity: RunIdentity
    durations_seconds: ArrayLike
    source_kind: DurationSourceKind
    complete: bool
    eligible: bool
    source_reference: str

    def __post_init__(self):
        if not isinstance(self.identity, RunIdentity):
            raise TypeError("identity must be RunIdentity")
        if not isinstance(self.source_kind, DurationSourceKind):
            raise TypeError("source_kind must be DurationSourceKind")
        if type(self.complete) is not bool or type(self.eligible) is not bool:
            raise TypeError("complete and eligible must be bool")
        text_identity(self.source_reference, "source_reference")
        values = vector(self.durations_seconds, "durations_seconds", nonnegative_only=True)
        if not len(values) or np.any(values <= 0):
            raise ValueError("service durations must be nonempty and positive")
        object.__setattr__(self, "durations_seconds", values)


def estimate_service_capacity(
    runs: Sequence[ServiceDurationRun], *,
    fit_cohort: Sequence[RunIdentity], role: Literal["training", "calibration"],
    source_reference: str,
) -> Capacity:
    """Estimate reciprocal pooled mean of complete, eligible, declared service durations.

    Training and independent calibration are provenance labels, not proof of data quality.
    """
    cohort = validated_cohort(fit_cohort)
    if role not in ("training", "calibration"):
        raise ValueError("role must be training or calibration")
    text_identity(source_reference, "source_reference")
    if not isinstance(runs, (list, tuple)) or not all(isinstance(run, ServiceDurationRun) for run in runs):
        raise TypeError("runs must contain ServiceDurationRun records")
    if validated_cohort([run.identity for run in runs]) != cohort:
        raise ValueError("duration evidence does not match declared fit cohort")
    if not all(run.complete and run.eligible for run in runs):
        raise ValueError("duration evidence must be complete and eligible")
    kinds = {run.source_kind for run in runs}
    if len(kinds) != 1:
        raise ValueError("cannot mix measured and inferred duration evidence")
    largest = max(float(np.max(run.durations_seconds)) for run in runs)
    count = sum(len(run.durations_seconds) for run in runs)
    scaled_sum = math.fsum(float(value) / largest for run in runs for value in run.durations_seconds)
    mean = checked(largest * (scaled_sum / count), "mean service duration")
    if mean == 0:
        raise OverflowError("positive mean service duration underflowed")
    capacity = checked(1.0 / mean, "estimated capacity")
    kind = CapacityKind(f"{role.upper()}_{next(iter(kinds)).value}")
    return Capacity(capacity, kind, source_reference, cohort, count, mean)
