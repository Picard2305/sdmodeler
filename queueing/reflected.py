"""Deterministic single-station reflected fluid waiting-depth approximation."""
from dataclasses import dataclass
from enum import Enum

import numpy as np

from ._inputs import (ArrayLike, checked, immutable_array, nonnegative, positive,
                      text_identity, time_vector, vector)
from .capacity import Capacity, configured_capacity


@dataclass(frozen=True)
class StepResult:
    queue_depth: float
    arrivals: float
    available_capacity: float
    effective_removal: float
    unused_capacity: float


def reflected_queue_step(
    queue_depth: float, arrival_rate: float, service_capacity: float, dt: float
) -> StepResult:
    """Advance one constant-rate interval; all returned fields are job-equivalents."""
    depth = nonnegative(queue_depth, "queue_depth")
    rate = nonnegative(arrival_rate, "arrival_rate")
    capacity = nonnegative(service_capacity, "service_capacity")
    duration = positive(dt, "dt")
    arrivals = checked(rate * duration, "interval arrivals")
    available_capacity = checked(capacity * duration, "interval capacity")
    available_work = checked(depth + arrivals, "available work")
    removal = min(available_work, available_capacity)
    # Net rate first preserves a small backlog even when large gross flows balance.
    change = checked((rate - capacity) * duration, "net fluid change")
    endpoint = max(0.0, checked(depth + change, "queue endpoint"))
    return StepResult(endpoint, arrivals, available_capacity, removal, available_capacity - removal)


class ArrivalKind(str, Enum):
    ADMITTED_SCHEDULE = "ADMITTED_SCHEDULE"
    CONFIGURED_PROXY = "CONFIGURED_PROXY"
    RETROSPECTIVE_ADMITTED = "RETROSPECTIVE_ADMITTED"


@dataclass(frozen=True, eq=False)
class ForecastResult:
    time_seconds: np.ndarray
    queue_depth: np.ndarray
    interval_arrivals: np.ndarray
    interval_capacity: np.ndarray
    interval_removal: np.ndarray
    interval_unused: np.ndarray
    arrival_rates: np.ndarray
    arrival_kind: ArrivalKind
    schedule_id: str
    capacity: Capacity

    @property
    def time_unit(self) -> str:
        return "seconds"

    @property
    def queue_unit(self) -> str:
        return "jobs"

    @property
    def rate_unit(self) -> str:
        return "jobs/second"

    def __post_init__(self):
        for name in ("time_seconds", "queue_depth", "interval_arrivals",
                     "interval_capacity", "interval_removal", "interval_unused", "arrival_rates"):
            object.__setattr__(self, name, immutable_array(getattr(self, name)))


def simulate_reflected_queue(
    time: ArrayLike, arrival_rates: ArrayLike, service_capacity: Capacity | float,
    initial_queue: float = 0.0, *, arrival_kind: ArrivalKind, schedule_id: str,
) -> ForecastResult:
    """Forecast known-input fluid depth. Rate k applies to [time[k], time[k+1])."""
    times = time_vector(time)
    rates = vector(arrival_rates, "arrival_rates", nonnegative_only=True)
    if len(rates) != len(times) - 1:
        raise ValueError("arrival_rates must contain exactly one value per time interval")
    if not isinstance(arrival_kind, ArrivalKind):
        raise TypeError("arrival_kind must be ArrivalKind")
    text_identity(schedule_id, "schedule_id")
    capacity = service_capacity if isinstance(service_capacity, Capacity) else configured_capacity(service_capacity)
    depths = [nonnegative(initial_queue, "initial_queue")]
    arrivals, available, removals, unused = [], [], [], []
    for index, rate in enumerate(rates):
        duration = float(times[index + 1]) - float(times[index])
        step = reflected_queue_step(depths[-1], rate, capacity.rate_jobs_per_second, duration)
        depths.append(step.queue_depth)
        arrivals.append(step.arrivals)
        available.append(step.available_capacity)
        removals.append(step.effective_removal)
        unused.append(step.unused_capacity)
    return ForecastResult(times, depths, arrivals, available, removals, unused, rates,
                          arrival_kind, schedule_id, capacity)
