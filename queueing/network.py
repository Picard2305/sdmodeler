"""Known-input deterministic fluid waiting-depth networks."""
from dataclasses import dataclass

import numpy as np

from ._inputs import immutable_ndarray, matrix, text_identity, time_vector, vector
from .capacity import Capacity, configured_capacity
from .reflected import ArrivalKind, reflected_queue_step
from .routing import validate_routing
from ._network_solver import NetworkNumericalError, rational_routing, solve_interval


def _capacity_grid(values, m, n):
    if isinstance(values, np.ndarray):
        if values.dtype.kind not in "iuf":
            raise TypeError("service_capacities arrays must contain real numbers")
        if values.ndim not in (1, 2):
            raise ValueError("service_capacities must be a vector or matrix")
        if values.ndim == 2 and values.shape != (m, n):
            raise ValueError("capacity schedule must match interval and station counts")
    elif not isinstance(values, (tuple, list)):
        raise TypeError("service_capacities must be a sequence or array")

    def row(items):
        if len(items) != n:
            raise ValueError("capacity vector must have one value per station")
        return tuple(v if isinstance(v, Capacity) else configured_capacity(v) for v in items)

    scheduled = (isinstance(values, np.ndarray) and values.ndim == 2 or
                 len(values) == 0 or isinstance(values[0], (tuple, list, np.ndarray)))
    if scheduled:
        if len(values) != m:
            raise ValueError("capacity schedule must have one row per interval")
        if not all(isinstance(v, (tuple, list, np.ndarray)) for v in values):
            raise ValueError("capacity schedule must be rectangular")
        spec = tuple(row(v) for v in values)
        rows = spec
    else:
        spec = row(values)
        rows = (spec,) * m
    rates = immutable_ndarray(np.array([[v.rate_jobs_per_second for v in r] for r in rows]).reshape(m,n))
    return spec, rates


@dataclass(frozen=True, eq=False)
class NetworkForecastResult:
    time_seconds: np.ndarray
    queue_depth: np.ndarray
    routing_matrix: np.ndarray
    external_arrival_rates: np.ndarray
    capacity_rates: np.ndarray
    interval_external_arrivals: np.ndarray
    interval_capacity: np.ndarray
    interval_routed_arrivals: np.ndarray
    interval_removal: np.ndarray
    interval_exits: np.ndarray
    interval_unused: np.ndarray
    roundoff_adjustments: np.ndarray
    capacity_spec: tuple
    arrival_kind: ArrivalKind
    schedule_id: str
    solver_method: str = "active-set-v1"

    def __post_init__(self):
        for name in ("time_seconds", "queue_depth", "routing_matrix", "external_arrival_rates",
                     "capacity_rates", "interval_external_arrivals", "interval_capacity",
                     "interval_routed_arrivals", "interval_removal", "interval_exits",
                     "interval_unused", "roundoff_adjustments"):
            object.__setattr__(self, name, immutable_ndarray(getattr(self, name)))

    @property
    def sampled_peak_queue_depth(self):
        return immutable_ndarray(np.max(self.queue_depth, axis=0))

    @property
    def time_unit(self):
        return "seconds"

    @property
    def queue_unit(self):
        return "jobs"

    @property
    def rate_unit(self):
        return "jobs/second"


def simulate_reflected_network(time, external_arrival_rates, service_capacities, routing_matrix,
                               initial_queues, *, arrival_kind: ArrivalKind,
                               schedule_id: str) -> NetworkForecastResult:
    """Simulate a known schedule; each row applies to [time[k], time[k+1])."""
    times = time_vector(time)
    p, _ = validate_routing(routing_matrix)
    coupled = bool(np.any(p))
    exact_routing = rational_routing(p) if coupled else None
    n, m = len(p), len(times)-1
    a = matrix(external_arrival_rates, "external_arrival_rates", (m,n), nonnegative_only=True)
    spec, mu = _capacity_grid(service_capacities, m, n)
    initial = vector(initial_queues, "initial_queues", nonnegative_only=True)
    if len(initial) != n:
        raise ValueError("initial_queues must have one entry per station")
    if not isinstance(arrival_kind, ArrivalKind):
        raise TypeError("arrival_kind must be ArrivalKind")
    text_identity(schedule_id, "schedule_id")
    q = np.empty((m+1,n))
    q[0] = initial
    arrivals, capacity, routed, removal, exits, unused, adjustments = (
        np.zeros((m,n)) for _ in range(7))
    for k in range(m):
        h = float(times[k+1])-float(times[k])
        try:
            if coupled:
                (q[k+1],arrivals[k],capacity[k],routed[k],removal[k],exits[k],unused[k]) = solve_interval(
                    q[k], a[k], mu[k], h, exact_routing)
                continue
            for i in range(n):
                step = reflected_queue_step(q[k,i], a[k,i], mu[k,i], h)
                q[k+1,i] = step.queue_depth
                arrivals[k,i] = step.arrivals
                capacity[k,i] = step.available_capacity
                removal[k,i] = exits[k,i] = step.effective_removal
                unused[k,i] = step.unused_capacity
        except NetworkNumericalError as exc:
            raise NetworkNumericalError(f"interval {k}: {exc}") from exc
        except OverflowError as exc:
            raise OverflowError(f"interval {k}: {exc}") from exc
    return NetworkForecastResult(times,q,p,a,mu,arrivals,capacity,routed,removal,exits,
                                 unused,adjustments,spec,arrival_kind,schedule_id)
