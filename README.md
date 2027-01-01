# sdmodeler

[![PyPI](https://img.shields.io/pypi/v/sdmodeler)](https://pypi.org/project/sdmodeler/)
[![Python](https://img.shields.io/pypi/pyversions/sdmodeler)](https://pypi.org/project/sdmodeler/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

**Scientific Python tools for discovering, simulating, and validating dynamical
models of software systems from telemetry.**

How does a software system respond when request arrivals change? When does a
queue accumulate, and when does it drain? Can observed telemetry be explained
by a useful differential equation?

sdmodeler brings together sparse system identification, numerical
differentiation, forward simulation, and deterministic fluid queue forecasting
to investigate these questions. It is intended for researchers and engineers
studying software performance and dynamical systems.

**Status:** Alpha research software. Version 0.3.0 adds deterministic reflected
queueing networks. Cross-platform software verification of the network
implementation has passed; independent empirical predictive validation remains pending.

## Installation

Install from [PyPI](https://pypi.org/project/sdmodeler/) using Python 3.13 or newer:

```sh
python -m pip install sdmodeler
```

For reproducible experiments, pin the published version 0.3.0:

```sh
python -m pip install sdmodeler==0.3.0
```

## Quickstart: Forecast a software queue

This self-contained example needs no cloud credentials or external dataset.
Consider a single work-conserving station with a configured fluid service
capacity of 18 jobs per second. Given a synthetic schedule of admitted job
arrival rates, forecast waiting queue depth at five observation times.

```python
from sdmodeler.queueing import ArrivalKind, configured_capacity, simulate_reflected_queue

capacity = configured_capacity(18.0)  # jobs/s
result = simulate_reflected_queue(
    time=[0, 1, 3, 3.5, 5],  # seconds
    arrival_rates=[10, 25, 0, 18],  # jobs/s; one rate per half-open interval
    service_capacity=capacity,
    initial_queue=0,
    arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,
    schedule_id="synthetic-irregular-001",
)
assert result.queue_depth.tolist() == [0, 0, 14, 5, 5]
```

The expected waiting-depth trajectory is:

| Time (seconds) | Waiting depth (job-equivalents) |
| ---: | ---: |
| 0 | 0 |
| 1 | 0 |
| 3 | 14 |
| 3.5 | 5 |
| 5 | 5 |

The queue grows while arrivals exceed capacity, drains when capacity exceeds
arrivals, and cannot fall below zero.

For constant rates over each interval, the reflected fluid model is

```math
q_{k+1} = \max\left(0,\ q_k + (\lambda_k - \mu)\Delta t_k\right).
```

Here, $q_k$ is waiting depth in job-equivalents, $\lambda_k$ is the known
arrival rate over the interval, $\mu$ is constant service capacity, and
$\Delta t_k$ is the interval duration in seconds.

This is a synthetic demonstration of the mathematical implementation, not
evidence of forecast accuracy on production telemetry. See
[queueing assumptions and API](#queueing-assumptions-and-api) for details.

## Quickstart: Reflected queueing networks (0.3.0)

Version 0.3.0 adds a deterministic open, single-class fluid network model.
The network API is not available in 0.2.0. Run
[examples/queue_network.py](examples/queue_network.py) after installing 0.3.0
or the corresponding checkout.

```python
from sdmodeler.queueing import ArrivalKind, simulate_reflected_network

r = simulate_reflected_network(
    [0, 1, 2], [[20, 0], [20, 0]], [15, 10],
    [[0, 1], [0, 0]], [0, 0],
    arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,
    schedule_id="synthetic-tandem",
)
assert r.queue_depth.tolist() == [[0, 0], [5, 5], [10, 10]]
```

Rows of the routing matrix describe origins; the unassigned row fraction
exits. The model supports tandem, branching, merging, and open feedback;
closed communicating classes are rejected. Rates apply to half-open grid
intervals. Capacity can be a constant per-node vector or interval-by-node
schedule. The network routes fluid removals instantaneously, not physical
service completions. No job identities, transit delays, FIFO times, stochastic
execution, or empirical predictive accuracy are implied. Sampled peaks may
miss intermediate peaks.

See the [functional specification](docs/queueing_network_functional_specification.md),
[technical specification](docs/queueing_network_technical_specification.md)
and [requirements traceability](docs/requirements_traceability.md).

## What can sdmodeler do?

| Capability | Use |
| --- | --- |
| Numerical differentiation | Estimate derivatives from sampled time series. |
| Sparse system identification | Fit candidate dynamical models to configured telemetry. |
| Forward simulation | Simulate fitted models from initial conditions and control inputs. |
| Model validation | Evaluate candidate models and report validation results. |
| Fluid queue forecasting | Predict approximate waiting depth given a known arrival schedule and constant capacity. |
| Reflected queueing networks | Forecast interconnected waiting depths with routing, feedback and time-dependent capacity. |
| Network conservation auditing | Check local and global material balance from independently supplied arrays. |
| Capacity estimation | Estimate fluid service capacity from eligible training or independent calibration service durations. |
| Queue trajectory evaluation | Compare predictions on a fixed grid using training-only normalization and explicit diagnostics. |
| Model persistence | Serialize fitted models and export model results to JSON. |

### Where it fits

- **[PySINDy](https://github.com/dynamicslab/pysindy)** provides general-purpose
  sparse system identification and is a dependency of sdmodeler. sdmodeler
  applies these methods within a software-telemetry modeling workflow.
- **[SimPy](https://simpy.readthedocs.io/)** supports process-based discrete-event
  simulation. sdmodeler's current queueing module instead provides a deterministic
  fluid approximation; it does not replace an exact FIFO or discrete-event simulator.
- **[SciPy](https://scipy.org/)** provides general scientific numerical algorithms.
  sdmodeler concentrates on modeling and validating software-system behavior.

## Modeling examples

### Numerical differentiation

```python
import numpy as np
from sdmodeler import differentiate, DifferentiationConfig, DifferentiationMethod

t = np.linspace(0.0, 2.0, 201)
x = np.exp(-2.0 * t)
config = DifferentiationConfig(method=DifferentiationMethod.FINITE_DIFFERENCE)
result = differentiate(x, t, config)
print(result.dx[:5])
print(result.method, result.params)
```

The input is a one-dimensional state series or a two-dimensional array
(samples by states), with a matching time array. The result includes the
estimated derivatives and method metadata.

### Fit telemetry models

Given a canonical pandas telemetry DataFrame `df` with a uniform datetime
index and the state/control columns required by your configuration:

```python
from sdmodeler import (
    PipelineConfig, run_fitting_workflow, reliable_candidates, format_equations,
)

config = PipelineConfig.from_file("config.json")
results = run_fitting_workflow(df, config)
for model in reliable_candidates(results):
    print(*format_equations(model), sep="\n")
```

The workflow returns a list of FitResult objects, each containing candidate
models and validation results. It does not select a single winning model.
Validation within this workflow uses a trailing window of the segment; it
is not a substitute for independent held-out experiments. Call
`config.assert_ready_for_production_run()` before using production data;
the Python fitting workflow does not perform that readiness check itself.

The telemetry fitting example requires a caller-provided telemetry DataFrame
and a valid configuration file; it is not a standalone quickstart.

## Public Python API

The following top-level imports constitute the provisional public API for the
0.x series. Existing module-level imports remain available. Interfaces may
change before 1.0; numerical behavior is not changed by these re-exports.

### General modeling API

| Area | Public names |
| --- | --- |
| Differentiation | differentiate, DifferentiationConfig, DifferentiationMethod, DifferentiationResult |
| Fitting | PipelineConfig, DeployBoundary, run_fitting_workflow, FitResult, CandidateResult, FittedModel |
| Simulation and validation | FeatureLibraryConfig, ValidationConfig, ValidationResult, simulate_forward, validate_model |
| Reporting and persistence | format_equations, reliable_candidates, model_to_dict, model_from_dict, export_fit_results |

`simulate_forward(model, initial_x, u_trajectory, dt, feature_library_config)`
uses RK4 with the existing control-sampling convention. Use the same feature
configuration as the fitted model. `validate_model` updates the model's
validation fields in place. `model_to_dict` and `model_from_dict` serialize
and reconstruct fitted models. `export_fit_results` exports model sets to
JSON; its default includes reliable and unvalidated Tier 3 candidates.

Other module-level functions and classes remain accessible but are not
designated as part of the top-level API.

### Queueing assumptions and API

The additive `sdmodeler.queueing` API introduced in 0.2.0 models a
**deterministic fluid approximation to waiting queue depth**, in
job-equivalents, for a single work-conserving station with constant capacity
and unlimited buffer. It is not an exact FIFO simulator: waiting jobs leave
the physical queue on service start, not completion. It does not predict
individual job waiting times or unknown future demand.

Arrival rates are nonnegative known input, not a forecast of demand. Offered
requests, accepted/enqueued jobs, service starts and completions are distinct
events. Use CONFIGURED_PROXY for a configured load schedule that is not observed
admission; use RETROSPECTIVE_ADMITTED for retrospectively observed admitted
rates. The output includes immutable time, depth and interval flow arrays and
capacity provenance. A configured rate is not a measured service capacity.

- `simulate_reflected_network` models an open network using static fractional routing and known capacity schedules.
- `audit_network_conservation` checks independently supplied network flow and depth records.
- `reflected_queue_step` computes the reflected endpoint and gross flow amounts.
- `estimate_service_capacity` uses the pooled inverse mean of complete positive
  service durations from explicitly declared training or independent calibration
  executions. Measured and FIFO-inferred durations remain separately labeled.
- `fit_training_scale` computes a frozen run-balanced training population SD.
- `evaluate_queue_trajectory` evaluates a complete fixed uniform grid, excluding
  initialization from errors; it reports invalid observations, numerical
  prediction failures, undefined normalization and sampled diagnostics explicitly.
  It does not recompute scale from held-out observations or clip negative
  comparator predictions.
- `audit_fluid_conservation` checks independently supplied fluid removal and
  unused-capacity records against the interval balance and capacity bounds.
  This is not empirical verification of discrete lifecycle events.

The public records and enums are exported from `sdmodeler.queueing`. Research
callers remain responsible for proving run eligibility and identity, clock
alignment, correct input semantics, disjoint workloads and artifact provenance.
Scientific validation requires a separately approved held-out experiment;
synthetic tests and mathematical identities do not establish accuracy on real
software. Historical evaluation-normalized NRMSE remains in the legacy API.

## Verification and scientific limitations

The [0.2.0 release workflow](https://github.com/Picard2305/sdmodeler/actions/runs/52739058109)
successfully verified the release distributions on Linux and Windows with
Python 3.13 and 3.14. The installed-wheel suite required at least 73 tests
with zero skips. Source distribution installation and smoke checks also passed.

Verify your own installation:

```sh
python -c "import sdmodeler; print(sdmodeler.__file__); print(sdmodeler.__all__)"
python -m sdmodeler --help
python -m pip check
```

Version 0.2.0 introduced the scalar queueing module. Version 0.3.0 adds the
network API without changing the existing scalar and general-model APIs.
The [network verification workflow](https://github.com/Picard2305/sdmodeler/actions/runs/53081295580)
passed all four OS/Python combinations before release preparation. The
[0.3.0 release workflow](https://github.com/Picard2305/sdmodeler/actions/runs/53083840448)
verified the release distributions. Historical replay, scientific regression,
research-project integration, and independent held-out empirical predictive
validation remain unverified or deferred. The published releases are alpha software.

Software tests and mathematical identities are not evidence of general empirical
predictive validity or production readiness. The earlier 0.1.0 release was
verified by the maintainer from TestPyPI and production PyPI on Windows with
Python 3.14.

See the [release workflow](.github/workflows/release.yml) and
[CHANGELOG.md](CHANGELOG.md) for verification details and release history.

## Documentation and support

- [AI-assisted usage guide](docs/agent-guide.md): public API selection, configuration schema and scientific contracts.
- [Machine-readable public API index](docs/public-api.json), including signatures, types, scientific constraints and example links; [index format and maintenance](docs/public-api-index.md); [LLM documentation index](llms.txt).
- [Runnable queue forecast example](examples/queue_forecast.py).
- [Runnable network forecast example](examples/queue_network.py).
- [Runnable general modeling quickstart](examples/public_api_quickstart.py) and [held-out queue evaluation example](examples/queue_evaluation.py).
- [Release procedure](docs/release.md).
- [Repository agent instructions](AGENTS.md).
- [Public Python API](#public-python-api)
- [Queueing assumptions and API](#queueing-assumptions-and-api)
- [Release history](CHANGELOG.md)
- [GitHub releases](https://github.com/Picard2305/sdmodeler/releases)
- [Report an issue or suggest an example](https://github.com/Picard2305/sdmodeler/issues)

When reporting a numerical or modeling issue, include the package version,
Python version, platform, input data or a minimal reproducible example,
configuration, and expected versus observed behavior.

## Citation and reproducibility

See [CITATION.cff](CITATION.cff) for citation metadata and the
[CHANGELOG.md](CHANGELOG.md) for release history. Cite the package version and
record the source commit and dependency versions used in each experiment.
The PyPI 0.1.0 distributions were built from source commit
[`e34ccf0`](https://github.com/Picard2305/sdmodeler/commit/e34ccf0d214648fe479f82b869c60869a9e987e4).

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
Third-party dependencies remain subject to their respective licenses.
