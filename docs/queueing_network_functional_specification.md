# Network functional specification

Approved design baseline: 9eff6210 (0.2.0). Implemented for version 0.3.0.

## 2. Functional specification

The notation used here follows the [technical specification, §3.1](queueing_network_technical_specification.md#31-model). Station indices are zero-based; $`N`$ is the number of stations and $`M`$ the number of time intervals.

### Actors and intended use

A researcher or engineer supplies known arrival and capacity schedules, initial waiting-depth vector and routing fractions for $`N\geq 1`$ stations. The system returns sampled waiting-depth and gross interval mass-flow records, suitable for reproducible experiments, bottleneck analysis and verification. It does not estimate future arrivals or infer network topology.

### Required behavior and boundary

* Single-class, deterministic, work-conserving fluid, unlimited waiting buffers, independent supplied station capacities, static routing matrix, instantaneous fractional routing (no duplication).
* Supports independent stations, tandem, branching, merging, and open feedback including self-loops. Every node must have a positive-probability path to an external exit. Reject closed communicating classes even if initially empty; closed networks are deferred. Row sums satisfy $`\sum_{j=0}^{N-1}P_{ij}\leq 1`$; missing row mass exits the network. No renormalization.
* Time is in seconds; queue state is divisible job-equivalents; rates are job-equivalents/sec; interval amounts are job-equivalents. Given nonnegative finite inputs; time grid strict increasing, irregular allowed, one-point horizon allowed.
* External arrival rates are admitted schedules, configured proxies, or retrospective admitted evidence as labeled by existing ArrivalKind; one label per network schedule. Do not represent removals as observed completions. All initial state supplied explicitly.
* Constant or piecewise-constant capacities specified on the same grid as arrival rates. Control index $`k`$ applies to $`[t_k,t_{k+1})`$. No extrapolation, interpolation, hidden broadcasting of arrival schedules, or implicit future observations.
* Simulation is deterministic, no random states or mutable global state; immutable input snapshots and outputs. A failed numerical horizon raises an explicit error identifying the interval and does not return silently truncated or repaired forecasts.
* Independent conservation audit accepts independently supplied state and flow arrays; detects corrupt records and indicates first violating interval/node and violation kind. No causal or scientific conclusion from passing a mass-balance test.
* Existing scalar APIs, legacy general simulation conventions and behavior must remain backward compatible.
* Out of scope: finite buffers, blocking, dropped traffic, fork/join duplication, exact FIFO/service latency, in-service state, real transit delay, stochastic arrivals/services, shared resources, time-varying routing, learned routing, calibration orchestration, autoscaling, network optimization, CLI and production claims.

### Public interface

```python
from sdmodeler.queueing import (
    ArrivalKind, configured_capacity, simulate_reflected_network,
    NetworkForecastResult, NetworkConservationAudit,
    NetworkNumericalError, audit_network_conservation,
)

result = simulate_reflected_network(
    time=[0., 1., 2.],
    external_arrival_rates=[[20., 0.], [20., 0.]],
    service_capacities=[configured_capacity(15), configured_capacity(10)],
    routing_matrix=[[0., 1.], [0., 0.]],
    initial_queues=[0., 0.],
    arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,
    schedule_id="synthetic-tandem",
)
# expected queue_depth = [[0,0],[5,5],[10,10]]
```

Function signature: `simulate_reflected_network(time, external_arrival_rates, service_capacities, routing_matrix, initial_queues, *, arrival_kind: ArrivalKind, schedule_id: str) -> NetworkForecastResult`.

$`N`$ is inferred from the routing shape; $`M`$ is the length of `time` minus one. Rates have shape $`(M,N)`$, initial depth shape $`(N,)`$, and routing shape $`(N,N)`$. Service capacities either a flat length-$`N`$ sequence of float or existing Capacity records (constant), or explicit nested $`M\times N`$ schedule of these types. Numeric NumPy arrays allowed, object arrays rejected; mixed records accepted as Python lists/tuples. Empty schedule arrays must have shape $`(0,N)`$; empty Python lists accepted as zero-row schedules only for $`M=0`$, with $`N`$ independently known. Constant capacity metadata still retained on zero-duration forecast. No implicit scalar broadcast. Numeric floats become configured_capacity records; keep supplied record metadata, and immutable normalized capacity specification (constant tuple or interval tuple of tuples). Scalar and matrix validation must reject booleans, complex, strings, nonfinite values, ragged arrays, unsupported types, nonrepresentable magnitudes.

Frozen NetworkForecastResult (eq=False) fields:
| Field | Shape / meaning |
|---|---|
| time_seconds | $`(M+1,)`$ |
| queue_depth | $`(M+1,N)`$, includes initial state |
| routing_matrix | $`(N,N)`$, rows origin, columns destination |
| external_arrival_rates, capacity_rates | $`(M,N)`$ |
| interval_external_arrivals, interval_capacity | $`(M,N)`$ |
| interval_routed_arrivals, interval_removal, interval_exits, interval_unused | $`(M,N)`$, exits indexed by origin |
| capacity_spec | immutable constant or scheduled Capacity records |
| arrival_kind, schedule_id | supplied provenance |
| solver_method | documented versioned solver identifier |
| roundoff_adjustments | immutable $`(M,N)`$ signed queue-endpoint corrections, all zero unless explicitly certified and recorded |
| time_unit, queue_unit, rate_unit | seconds, jobs, jobs/second |
| sampled_peak_queue_depth | $`(N,)`$, maximum of sampled state only |

Derived average departure rates can be calculated as $`\mathbf{D}_k/h_k`$, not pointwise rates, where $`\mathbf{D}_k`$ denotes the interval removals (`interval_removal`) and $`h_k=t_{k+1}-t_k`$. No full $`M\times N\times N`$ routed tensor: origin-to-destination amounts are $`(\mathbf{D}_k)_i P_{ij}`$, reconstructable on demand. See [equations (7)–(8)](queueing_network_technical_specification.md#32-conservative-interval-solve). Every array is an owned immutable byte-backed snapshot, including derived fields if returned. No user-supplied solver tuning in first release; numerical limits are documented and tested.

Independent audit signature: `audit_network_conservation(time, external_arrival_rates, service_capacities, routing_matrix, queue_depth, removals, unused_capacity, routed_arrivals, exits) -> NetworkConservationAudit`. See [audit equations (11)–(12)](queueing_network_technical_specification.md#34-audit-equations). Same schedule shape contract; no initial_queues argument because provided state includes the initial row. For shape/type-invalid records raise; finite but negative predicted values are retained and flagged. Report per-node and per-interval balance, capacity bound, work-conservation, routed-arrival, exit and unused-capacity residuals; network-wide interval and cumulative mass residual, initial_depth_valid, passed, all violations, first violating interval and node (None for network-only violations), and documented tolerances. Audit must recompute from independent inputs; never call simulator to produce the expected trajectory.
