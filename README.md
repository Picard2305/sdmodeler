# sdmodeler

Scientific modeling and identification of software dynamical systems.

## Installation

Install the published package from [PyPI](https://pypi.org/project/sdmodeler/):

```sh
python -m pip install sdmodeler
```

For reproducible experiments with this release, pin the version:

```sh
python -m pip install sdmodeler==0.2.0
```

Requires Python 3.13 or newer. The queueing development implementation passed the full installed-wheel suite on Linux and Windows with Python 3.13 and 3.14. See the release workflow for final distribution verification.

## Public Python API

The following top-level imports constitute the provisional public API for the
0.x series. Existing module-level imports remain available. Interfaces may
change before 1.0; numerical behavior is not changed by these re-exports.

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

### API reference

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

## Verify installation

```sh
python -c "import sdmodeler; print(sdmodeler.__file__); print(sdmodeler.__all__)"
python -m sdmodeler --help
python -m pip check
```

Development status: **alpha**. The maintainer verified the 0.1.0 release from TestPyPI and production PyPI on Windows with Python 3.14. The queueing implementation has subsequent cross-platform software test evidence; scientific regression and research-project integration remain deferred. Software tests are not evidence of general empirical predictive validity or production readiness.

## Citation and reproducibility

See [CITATION.cff](CITATION.cff) for citation metadata and the
[CHANGELOG.md](CHANGELOG.md) for release history. Cite the package version and
record the source commit and dependency versions used in each experiment.
The PyPI 0.1.0 distributions were built from source commit
[`e34ccf0`](https://github.com/Picard2305/sdmodeler/commit/e34ccf0d214648fe479f82b869c60869a9e987e4).

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
Third-party dependencies remain subject to their respective licenses.

## Queueing-aware fluid forecasting (0.2.0)

The additive `sdmodeler.queueing` API models a **deterministic fluid approximation
to waiting queue depth**, in job-equivalents, for a single work-conserving station
with constant capacity and unlimited buffer. It is not an exact FIFO simulator:
waiting jobs leave the physical queue on service start, not completion. It does
not predict individual job waiting times or unknown future demand.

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

Arrival rates are nonnegative known input, not a forecast of demand. Offered
requests, accepted/enqueued jobs, service starts and completions are distinct
events. Use CONFIGURED_PROXY for a configured load schedule that is not observed
admission; use RETROSPECTIVE_ADMITTED for retrospectively observed admitted
rates. The output includes immutable time, depth and interval flow arrays and
capacity provenance. A configured rate is not a measured service capacity.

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

Version 0.2.0 adds this module without changing the existing general-model API.
Historical replay and research-project integration remain unverified; the maintainer has approved this alpha release with these limitations. Do not infer a scientifically validated queue model from the software test results.
