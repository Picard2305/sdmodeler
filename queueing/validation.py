"""Training-only normalization, fixed-grid scoring and fluid accounting diagnostics."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
import math

import numpy as np

from ._inputs import (
    ArrayLike, NonfiniteInputError, checked, finite_number, immutable_array, nonnegative, positive,
    text_identity, time_vector, vector,
)
from .capacity import Capacity, CapacityKind, RunIdentity, validated_cohort
from .reflected import ArrivalKind

ABS_TOL_JOBS = 1e-12
REL_TOL = 1e-12


@dataclass(frozen=True, eq=False)
class TrainingSeries:
    identity: RunIdentity
    time_seconds: ArrayLike
    queue_depth: ArrayLike
    preprocessing_id: str
    source_reference: str
    eligible: bool

    def __post_init__(self):
        if not isinstance(self.identity, RunIdentity):
            raise TypeError("identity must be RunIdentity")
        text_identity(self.preprocessing_id, "preprocessing_id")
        text_identity(self.source_reference, "source_reference")
        if type(self.eligible) is not bool:
            raise TypeError("eligible must be bool")
        time = time_vector(self.time_seconds)
        depth = vector(self.queue_depth, "queue_depth", nonnegative_only=True)
        if len(time) != len(depth):
            raise ValueError("training times and depths must have matching lengths")
        object.__setattr__(self, "time_seconds", time)
        object.__setattr__(self, "queue_depth", depth)


@dataclass(frozen=True)
class TrainingScale:
    mean_jobs: float
    population_sd_jobs: float
    tolerance_jobs: float
    run_identities: tuple[RunIdentity, ...]
    observation_counts: tuple[int, ...]
    time_intervals: tuple[tuple[float, float], ...]
    preprocessing_id: str
    source_references: tuple[str, ...]
    schema_version: str = "run-balanced-population-v1"

    def __post_init__(self):
        for name in ("mean_jobs", "population_sd_jobs", "tolerance_jobs"):
            object.__setattr__(self, name, nonnegative(getattr(self, name), name))
        identities = tuple(self.run_identities)
        if validated_cohort(identities) != identities:
            raise ValueError("training scale identities must be in canonical run-ID order")
        counts = tuple(self.observation_counts)
        intervals = tuple(tuple(interval) for interval in self.time_intervals)
        refs = tuple(self.source_references)
        if not (len(identities) == len(counts) == len(intervals) == len(refs)):
            raise ValueError("training scale provenance fields must match cohort length")
        for count, interval, reference in zip(counts, intervals, refs):
            if type(count) is not int or count <= 0 or len(interval) != 2:
                raise ValueError("invalid training observation count or interval")
            start, end = (finite_number(x, "training interval") for x in interval)
            if end < start or (count > 1 and end == start) or (count == 1 and end != start):
                raise ValueError("invalid training interval")
            text_identity(reference, "source_reference")
        text_identity(self.preprocessing_id, "preprocessing_id")
        if self.schema_version != "run-balanced-population-v1":
            raise ValueError("unsupported normalization schema")
        object.__setattr__(self, "run_identities", identities)
        object.__setattr__(self, "observation_counts", counts)
        object.__setattr__(self, "time_intervals", intervals)
        object.__setattr__(self, "source_references", refs)

    @property
    def defined(self) -> bool:
        return self.population_sd_jobs > self.tolerance_jobs


def fit_training_scale(
    runs: Sequence[TrainingSeries], *, fit_cohort: Sequence[RunIdentity],
    tolerance_jobs: float = 1e-12,
) -> TrainingScale:
    """Run-balanced population SD, computed exclusively from declared training runs."""
    cohort = validated_cohort(fit_cohort)
    tolerance = nonnegative(tolerance_jobs, "tolerance_jobs")
    if not isinstance(runs, (list, tuple)) or not all(isinstance(run, TrainingSeries) for run in runs):
        raise TypeError("runs must contain TrainingSeries records")
    if validated_cohort([run.identity for run in runs]) != cohort:
        raise ValueError("training evidence does not match declared fit cohort")
    if not all(run.eligible for run in runs):
        raise ValueError("normalization requires eligible complete training windows")
    ordered = sorted(runs, key=lambda run: run.identity.run_id)
    if len({run.preprocessing_id for run in ordered}) != 1:
        raise ValueError("training preprocessing identities must match")
    largest = max(float(np.max(run.queue_depth)) for run in ordered)
    if largest == 0:
        mean = sd = 0.0
    else:
        # Scaled, centered moments avoid overflow and cancellation from E[x²]-E[x]².
        normalized = [run.queue_depth / largest for run in ordered]
        center = math.fsum(math.fsum(v) / len(v) for v in normalized) / len(ordered)
        variance = math.fsum(math.fsum((float(x)-center)**2 for x in v) / len(v)
                             for v in normalized) / len(ordered)
        mean = checked(largest * center, "training mean")
        sd = checked(largest * math.sqrt(variance), "training population SD")
    return TrainingScale(mean, sd, tolerance, cohort,
                         tuple(len(run.queue_depth) for run in ordered),
                         tuple((float(run.time_seconds[0]), float(run.time_seconds[-1])) for run in ordered),
                         ordered[0].preprocessing_id, tuple(run.source_reference for run in ordered))


@dataclass(frozen=True)
class RecoverySpec:
    transition_end_seconds: float
    baseline_jobs: float
    tolerance_jobs: float
    stabilization_seconds: float

    def __post_init__(self):
        object.__setattr__(self, "transition_end_seconds", finite_number(
            self.transition_end_seconds, "transition_end_seconds"))
        for name in ("baseline_jobs", "tolerance_jobs", "stabilization_seconds"):
            object.__setattr__(self, name, nonnegative(getattr(self, name), name))
        checked(self.baseline_jobs + self.tolerance_jobs, "recovery threshold")


@dataclass(frozen=True, eq=False)
class EvaluationPlan:
    t0_seconds: float
    dt_seconds: float
    forecast_steps: int
    scale: TrainingScale
    arrival_kind: ArrivalKind
    schedule_id: str
    protocol_id: str
    recovery: RecoverySpec | None = None
    relative_divergence_threshold: float = .2
    time_seconds: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        t0 = finite_number(self.t0_seconds, "t0_seconds")
        dt = positive(self.dt_seconds, "dt_seconds")
        if type(self.forecast_steps) is not int:
            raise TypeError("forecast_steps must be an integer")
        if self.forecast_steps < 0:
            raise ValueError("forecast_steps must be nonnegative")
        if not isinstance(self.scale, TrainingScale):
            raise TypeError("scale must be TrainingScale")
        if not isinstance(self.arrival_kind, ArrivalKind):
            raise TypeError("arrival_kind must be ArrivalKind")
        text_identity(self.schedule_id, "schedule_id")
        text_identity(self.protocol_id, "protocol_id")
        object.__setattr__(self, "t0_seconds", t0)
        object.__setattr__(self, "dt_seconds", dt)
        threshold = nonnegative(self.relative_divergence_threshold, "relative_divergence_threshold")
        object.__setattr__(self, "relative_divergence_threshold", threshold)
        checked(dt * self.forecast_steps, "forecast horizon")
        grid = time_vector([checked(t0 + dt*k, "grid time") for k in range(self.forecast_steps+1)])
        # Floating-point absolute origins must not collapse or severely distort the grid.
        for left, right in zip(grid, grid[1:]):
            # Permit normal rounding at a nonzero origin, but not large distortions.
            rounding = min(math.ulp(float(left)) + math.ulp(float(right)), dt * 1e-6)
            if not math.isclose(float(right)-float(left), dt, rel_tol=1e-12, abs_tol=rounding):
                raise ValueError("fixed uniform grid cannot be represented at this origin")
        object.__setattr__(self, "time_seconds", grid)
        if self.recovery is not None:
            if not isinstance(self.recovery, RecoverySpec):
                raise TypeError("recovery must be RecoverySpec")
            if not grid[0] <= self.recovery.transition_end_seconds <= grid[-1]:
                raise ValueError("recovery transition must be inside the evaluation grid")
            checked(float(grid[-1]) + self.recovery.stabilization_seconds, "recovery stabilization")


class ReasonCode(str, Enum):
    APPLICATION_FAILURE = "APPLICATION_FAILURE"
    WORKLOAD_FAILURE = "WORKLOAD_FAILURE"
    TELEMETRY_FAILURE = "TELEMETRY_FAILURE"
    CLOCK_FAILURE = "CLOCK_FAILURE"
    INVALID_LIFECYCLE = "INVALID_LIFECYCLE"
    INCOMPLETE_HORIZON = "INCOMPLETE_HORIZON"
    UNASSESSED_ELIGIBILITY = "UNASSESSED_ELIGIBILITY"
    INELIGIBLE_EVIDENCE = "INELIGIBLE_EVIDENCE"
    INVALID_OBSERVATION = "INVALID_OBSERVATION"
    GRID_MISMATCH = "GRID_MISMATCH"
    PROVENANCE_MISMATCH = "PROVENANCE_MISMATCH"
    TRAINING_OVERLAP = "TRAINING_OVERLAP"
    PREDICTION_MISSING = "PREDICTION_MISSING"
    INVALID_PREDICTION = "INVALID_PREDICTION"
    NUMERICAL_FAILURE = "NUMERICAL_FAILURE"
    NO_FORECAST_SAMPLES = "NO_FORECAST_SAMPLES"


class EvaluationStatus(str, Enum):
    SCORED = "SCORED"
    INELIGIBLE = "INELIGIBLE"
    PREDICTION_FAILED = "PREDICTION_FAILED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class DiagnosticStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    NOT_REACHED = "NOT_REACHED"
    NOT_DEMONSTRATED = "NOT_DEMONSTRATED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class Eligibility:
    eligible: bool | None
    reason_codes: tuple[ReasonCode, ...]
    evidence_reference: str
    failing_time_seconds: float | None = None

    def __post_init__(self):
        if self.eligible is not None and type(self.eligible) is not bool:
            raise TypeError("eligible must be bool or None")
        codes = tuple(self.reason_codes)
        if not all(isinstance(code, ReasonCode) for code in codes):
            raise TypeError("reason_codes must contain ReasonCode values")
        object.__setattr__(self, "reason_codes", codes)
        text_identity(self.evidence_reference, "evidence_reference")
        if self.failing_time_seconds is not None:
            object.__setattr__(self, "failing_time_seconds", finite_number(
                self.failing_time_seconds, "failing_time_seconds"))


@dataclass(frozen=True)
class PredictionFailure:
    reason_code: ReasonCode
    failing_time_seconds: float | None
    detail: str

    def __post_init__(self):
        if self.reason_code not in (ReasonCode.NUMERICAL_FAILURE, ReasonCode.INVALID_PREDICTION,
                                    ReasonCode.PREDICTION_MISSING, ReasonCode.GRID_MISMATCH):
            raise ValueError("invalid prediction failure reason")
        if self.failing_time_seconds is not None:
            object.__setattr__(self, "failing_time_seconds", finite_number(
                self.failing_time_seconds, "failing_time_seconds"))
        text_identity(self.detail, "detail")


def _capture_vector(values, name):
    """Keep invalid data classifiable without allowing a mutable payload into records."""
    try:
        return vector(values, name), None, None, False
    except (TypeError, ValueError, OverflowError) as exc:
        invalid_index = None
        if isinstance(values, (list, tuple, np.ndarray)) and getattr(values, "ndim", 1) == 1:
            for index, value in enumerate(values):
                try:
                    finite_number(value, name)
                except (TypeError, ValueError, OverflowError):
                    invalid_index = index
                    break
        return None, str(exc), invalid_index, isinstance(exc, (OverflowError, NonfiniteInputError))


@dataclass(frozen=True, eq=False)
class Trajectory:
    identity: RunIdentity
    time_seconds: ArrayLike | None
    queue_depth: ArrayLike | None
    model_id: str | None = None
    arrival_kind: ArrivalKind | None = None
    schedule_id: str | None = None
    evidence_reference: str | None = None
    state_label: str = "WAITING_DEPTH"
    input_errors: tuple[str, ...] = field(init=False, repr=False)
    invalid_index: int | None = field(init=False, repr=False)
    numerical_input_failure: bool = field(init=False, repr=False)

    def __post_init__(self):
        if not isinstance(self.identity, RunIdentity):
            raise TypeError("identity must be RunIdentity")
        time, time_error, time_index, time_numerical = _capture_vector(self.time_seconds, "trajectory time")
        depth, depth_error, depth_index, depth_numerical = _capture_vector(self.queue_depth, "trajectory depth")
        object.__setattr__(self, "time_seconds", time)
        object.__setattr__(self, "queue_depth", depth)
        object.__setattr__(self, "input_errors", tuple(e for e in (time_error, depth_error) if e))
        indices = [i for i in (time_index, depth_index) if i is not None]
        object.__setattr__(self, "invalid_index", min(indices) if indices else None)
        object.__setattr__(self, "numerical_input_failure", time_numerical or depth_numerical)
        for name in ("model_id", "schedule_id", "evidence_reference", "state_label"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")
        if self.arrival_kind is not None and not isinstance(self.arrival_kind, ArrivalKind):
            raise TypeError("arrival_kind must be ArrivalKind or None")


@dataclass(frozen=True)
class Diagnostic:
    status: DiagnosticStatus
    timestamp_seconds: float | None = None
    elapsed_seconds: float | None = None
    reason: str | None = None


@dataclass(frozen=True)
class QueueMetrics:
    mae: float
    rmse: float
    maximum_absolute_error: float
    nrmse: float | None
    normalization_reason: str | None
    negative_prediction_count: int
    observed_peak_jobs: float
    predicted_peak_jobs: float
    observed_peak_time_seconds: float
    predicted_peak_time_seconds: float
    peak_error_jobs: float
    peak_time_error_seconds: float
    observed_recovery: Diagnostic
    predicted_recovery: Diagnostic
    recovery_time_error_seconds: float | None
    divergence: Diagnostic


@dataclass(frozen=True)
class EvaluationResult:
    identity: RunIdentity
    plan: EvaluationPlan
    status: EvaluationStatus
    reason_codes: tuple[ReasonCode, ...]
    details: tuple[str, ...]
    prediction_failed: bool = False
    failing_time_seconds: float | None = None
    metrics: QueueMetrics | None = None


def _overlap(identity: RunIdentity, cohort: Sequence[RunIdentity]) -> bool:
    return any(identity.run_id == other.run_id or
               identity.workload_realization_id == other.workload_realization_id for other in cohort)


def _is_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _grid_failure_time(plan: EvaluationPlan, trajectory: Trajectory) -> float | None:
    expected = plan.time_seconds
    if trajectory.invalid_index is not None and trajectory.invalid_index < len(expected):
        return float(expected[trajectory.invalid_index])
    if trajectory.time_seconds is not None:
        for index, (wanted, actual) in enumerate(zip(expected, trajectory.time_seconds)):
            if wanted != actual:
                return float(expected[index])
        lengths = [len(trajectory.time_seconds)]
        if trajectory.queue_depth is not None:
            lengths.append(len(trajectory.queue_depth))
        if min(lengths) < len(expected):
            return float(expected[min(lengths)])
    return None


def _grid_matches(plan: EvaluationPlan, trajectory: Trajectory) -> bool:
    return (not trajectory.input_errors and np.array_equal(trajectory.time_seconds, plan.time_seconds)
            and len(trajectory.queue_depth) == len(plan.time_seconds))


def _recovery(plan: EvaluationPlan, depth: np.ndarray) -> Diagnostic:
    spec = plan.recovery
    if spec is None:
        return Diagnostic(DiagnosticStatus.NOT_APPLICABLE, reason="no recovery specification")
    threshold = spec.baseline_jobs + spec.tolerance_jobs
    time = plan.time_seconds
    candidate = None
    below = False
    for timestamp, value in zip(time, depth):
        t = float(timestamp)
        if t < spec.transition_end_seconds:
            continue
        if value > threshold:
            candidate = None
            continue
        below = True
        if candidate is None:
            candidate = t
        if t >= candidate + spec.stabilization_seconds:
            return Diagnostic(DiagnosticStatus.CONFIRMED, candidate, candidate-spec.transition_end_seconds)
    return Diagnostic(DiagnosticStatus.NOT_DEMONSTRATED,
                      reason="insufficient stabilization coverage" if below else "no below-threshold sample")


def _divergence(plan: EvaluationPlan, errors: list[float]) -> Diagnostic:
    if not plan.scale.defined:
        return Diagnostic(DiagnosticStatus.NOT_APPLICABLE, reason="undefined training scale")
    limit = plan.relative_divergence_threshold * plan.scale.population_sd_jobs
    # Overflowing the threshold means no finite error can exceed it.
    for t, error in zip(plan.time_seconds[1:], errors):
        if abs(error) > limit:
            return Diagnostic(DiagnosticStatus.CONFIRMED, float(t), float(t)-plan.t0_seconds)
    return Diagnostic(DiagnosticStatus.NOT_REACHED, reason="no threshold crossing")


class _MetricOverflow(OverflowError):
    def __init__(self, message: str, timestamp_seconds: float):
        super().__init__(message)
        self.timestamp_seconds = timestamp_seconds


def _metrics(plan: EvaluationPlan, observed: np.ndarray, predicted: np.ndarray) -> QueueMetrics:
    errors = []
    for t, p, a in zip(plan.time_seconds[1:], predicted[1:], observed[1:]):
        try:
            errors.append(checked(float(p)-float(a), "forecast error"))
        except OverflowError as exc:
            raise _MetricOverflow(str(exc), float(t)) from exc
    largest = max(abs(error) for error in errors)
    if largest:
        scaled = [abs(error)/largest for error in errors]
        mae = checked(largest * (math.fsum(scaled)/len(scaled)), "MAE")
        rmse = checked(largest * math.sqrt(math.fsum(x*x for x in scaled)/len(scaled)), "RMSE")
    else:
        mae = rmse = 0.0
    nrmse = checked(rmse / plan.scale.population_sd_jobs, "NRMSE") if plan.scale.defined else None
    actual_index, predicted_index = int(np.argmax(observed)), int(np.argmax(predicted))
    actual_peak, predicted_peak = float(observed[actual_index]), float(predicted[predicted_index])
    actual_time, predicted_time = float(plan.time_seconds[actual_index]), float(plan.time_seconds[predicted_index])
    actual_recovery, predicted_recovery = _recovery(plan, observed), _recovery(plan, predicted)
    recovery_error = (abs(actual_recovery.elapsed_seconds-predicted_recovery.elapsed_seconds)
                      if actual_recovery.status is predicted_recovery.status is DiagnosticStatus.CONFIRMED else None)
    return QueueMetrics(mae, rmse, largest, nrmse,
                        None if plan.scale.defined else "training scale at or below tolerance",
                        int(np.count_nonzero(predicted[1:] < 0)),
                        actual_peak, predicted_peak, actual_time, predicted_time,
                        abs(checked(predicted_peak-actual_peak, "peak depth error")),
                        abs(checked(predicted_time-actual_time, "peak time error")),
                        actual_recovery, predicted_recovery, recovery_error, _divergence(plan, errors))


def _provenance_reasons(plan: EvaluationPlan, observed: Trajectory, predicted: Trajectory | None,
                        cohort: tuple[RunIdentity, ...], model_capacity: Capacity | None) -> list[ReasonCode]:
    reasons = []
    training = plan.scale.run_identities
    if _overlap(observed.identity, training) or _overlap(observed.identity, cohort):
        reasons.append(ReasonCode.TRAINING_OVERLAP)
    if observed.state_label != "WAITING_DEPTH" or not _is_text(observed.evidence_reference):
        reasons.append(ReasonCode.PROVENANCE_MISMATCH)
    if predicted is not None and (
        predicted.identity != observed.identity or predicted.arrival_kind is not plan.arrival_kind
        or predicted.schedule_id != plan.schedule_id or not _is_text(predicted.model_id)
        or predicted.state_label != "WAITING_DEPTH"
    ):
        reasons.append(ReasonCode.PROVENANCE_MISMATCH)
    if model_capacity is not None:
        if _overlap(observed.identity, model_capacity.run_identities):
            reasons.append(ReasonCode.TRAINING_OVERLAP)
        if model_capacity.kind in (CapacityKind.TRAINING_MEASURED, CapacityKind.TRAINING_FIFO_INFERRED):
            if model_capacity.run_identities != cohort or cohort != training:
                reasons.append(ReasonCode.PROVENANCE_MISMATCH)
        elif model_capacity.kind in (CapacityKind.CALIBRATION_MEASURED, CapacityKind.CALIBRATION_FIFO_INFERRED):
            if model_capacity.run_identities != cohort or any(_overlap(identity, training) for identity in cohort):
                reasons.append(ReasonCode.PROVENANCE_MISMATCH)
        elif cohort:
            reasons.append(ReasonCode.PROVENANCE_MISMATCH)
    elif cohort != training and not (not cohort and predicted is not None and predicted.model_id == "empty_queue_baseline"):
        reasons.append(ReasonCode.PROVENANCE_MISMATCH)
    return reasons


def evaluate_queue_trajectory(
    plan: EvaluationPlan, observed: Trajectory, predicted: Trajectory | None, *,
    eligibility: Eligibility, model_capacity: Capacity | None = None,
    model_training_cohort: Sequence[RunIdentity],
    prediction_failure: PredictionFailure | None = None,
) -> EvaluationResult:
    """Score only matching complete known-input forecasts; never fit or repair inputs."""
    if not isinstance(plan, EvaluationPlan) or not isinstance(observed, Trajectory) or not isinstance(eligibility, Eligibility):
        raise TypeError("plan, observed and eligibility must be their declared record types")
    if predicted is not None and not isinstance(predicted, Trajectory):
        raise TypeError("predicted must be Trajectory or None")
    if model_capacity is not None and not isinstance(model_capacity, Capacity):
        raise TypeError("model_capacity must be Capacity or None")
    if prediction_failure is not None and not isinstance(prediction_failure, PredictionFailure):
        raise TypeError("prediction_failure must be PredictionFailure or None")
    cohort = validated_cohort(model_training_cohort, allow_empty=True)
    reasons = list(eligibility.reason_codes)
    details = list(observed.input_errors)
    if eligibility.eligible is None:
        reasons.append(ReasonCode.UNASSESSED_ELIGIBILITY)
    elif not eligibility.eligible and not reasons:
        reasons.append(ReasonCode.INELIGIBLE_EVIDENCE)
    if not _grid_matches(plan, observed):
        reasons.append(ReasonCode.INVALID_OBSERVATION if observed.input_errors else ReasonCode.GRID_MISMATCH)
    elif np.any(observed.queue_depth < 0):
        reasons.append(ReasonCode.INVALID_OBSERVATION)
    reasons.extend(_provenance_reasons(plan, observed, predicted, cohort, model_capacity))
    ineligible = bool(reasons)
    failed = prediction_failure is not None
    failing_time = eligibility.failing_time_seconds
    if prediction_failure is not None:
        reasons.append(prediction_failure.reason_code)
        details.append(prediction_failure.detail)
        failing_time = prediction_failure.failing_time_seconds
    elif predicted is None:
        failed = True
        reasons.append(ReasonCode.PREDICTION_MISSING)
    elif not _grid_matches(plan, predicted):
        failed = True
        reasons.append(ReasonCode.INVALID_PREDICTION if predicted.input_errors else ReasonCode.GRID_MISMATCH)
        if predicted.numerical_input_failure:
            reasons.append(ReasonCode.NUMERICAL_FAILURE)
        failing_time = _grid_failure_time(plan, predicted)
        details.extend(predicted.input_errors)
    if ineligible or failed:
        status = EvaluationStatus.INELIGIBLE if ineligible else EvaluationStatus.PREDICTION_FAILED
        return EvaluationResult(observed.identity, plan, status, tuple(dict.fromkeys(reasons)),
                                tuple(details), failed, failing_time)
    if plan.forecast_steps == 0:
        return EvaluationResult(observed.identity, plan, EvaluationStatus.NOT_APPLICABLE,
                                (ReasonCode.NO_FORECAST_SAMPLES,), ())
    try:
        metrics = _metrics(plan, observed.queue_depth, predicted.queue_depth)
    except OverflowError as exc:
        return EvaluationResult(observed.identity, plan, EvaluationStatus.PREDICTION_FAILED,
                                (ReasonCode.NUMERICAL_FAILURE,), (str(exc),), True,
                                getattr(exc, "timestamp_seconds", None))
    return EvaluationResult(observed.identity, plan, EvaluationStatus.SCORED, (), (), metrics=metrics)


@dataclass(frozen=True, eq=False)
class ConservationAudit:
    passed: bool
    first_violating_interval: int | None
    balance_residuals: np.ndarray
    capacity_residuals: np.ndarray
    removal_residuals: np.ndarray
    unused_residuals: np.ndarray
    violations: tuple[tuple[str, ...], ...]
    initial_depth_valid: bool
    absolute_tolerance_jobs: float = ABS_TOL_JOBS
    relative_tolerance: float = REL_TOL


def _tolerance(*terms: float) -> float:
    return ABS_TOL_JOBS + REL_TOL * max(abs(term) for term in terms)


def audit_fluid_conservation(
    time: ArrayLike, arrival_rates: ArrayLike, service_capacity: float,
    queue_depth: ArrayLike, removals: ArrayLike, unused_capacity: ArrayLike,
) -> ConservationAudit:
    """Audit independently supplied fluid flows, not actual job lifecycle conservation."""
    times = time_vector(time)
    rates = vector(arrival_rates, "arrival_rates", nonnegative_only=True)
    depths = vector(queue_depth, "queue_depth")
    removed = vector(removals, "removals")
    unused = vector(unused_capacity, "unused_capacity")
    capacity = nonnegative(service_capacity, "service_capacity")
    if not (len(depths) == len(times) and len(rates) == len(removed) == len(unused) == len(times)-1):
        raise ValueError("conservation records must align with interval and state grids")
    balances, bounds, work_conservation, unused_residuals, violations = [], [], [], [], []
    for k, (q, next_q, rate, d, u) in enumerate(zip(depths, depths[1:], rates, removed, unused)):
        q, next_q, rate, d, u = map(float, (q, next_q, rate, d, u))
        dt = float(times[k+1])-float(times[k])
        arrivals = checked(rate*dt, "interval arrivals")
        available = checked(capacity*dt, "interval capacity")
        work = checked(q + arrivals, "available work")
        expected_removal = min(work, available)
        balance = checked((next_q-q)-(arrivals-d), "balance residual")
        bound = max(0.0, checked(d-available, "capacity bound"), checked(d-work, "work bound"))
        removal_residual = checked(d-expected_removal, "removal residual")
        unused_residual = checked(u-(available-d), "unused residual")
        issue = []
        if q < 0 or next_q < 0:
            issue.append("negative_depth")
        if d < 0 or u < 0:
            issue.append("negative_flow")
        if abs(balance) > _tolerance(q, next_q, arrivals, d):
            issue.append("balance")
        if (d-available > _tolerance(d, available) or d-work > _tolerance(d, work)):
            issue.append("capacity_or_available_work")
        if abs(removal_residual) > _tolerance(d, expected_removal):
            issue.append("work_conservation")
        if abs(unused_residual) > _tolerance(u, available, d):
            issue.append("unused_capacity")
        balances.append(balance)
        bounds.append(bound)
        work_conservation.append(removal_residual)
        unused_residuals.append(unused_residual)
        violations.append(tuple(issue))
    initial_valid = bool(depths[0] >= 0)
    first = next((i for i, issues in enumerate(violations) if issues), None)
    return ConservationAudit(initial_valid and first is None, first, immutable_array(balances),
                             immutable_array(bounds), immutable_array(work_conservation),
                             immutable_array(unused_residuals), tuple(violations), initial_valid)
