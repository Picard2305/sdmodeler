# AI-assisted usage guide

This guide documents the 0.3.0 contracts of sdmodeler, an alpha Python library for mathematical
modeling of software telemetry. It is equally useful to human developers.
Install the version under investigation rather than assuming the latest branch
matches an installed distribution. The 0.3.0 release is published; main-branch documentation may include unreleased improvements.

```sh
python -m pip install sdmodeler==0.3.0
python -m pip check
```

Python 3.13 or newer is required by [pyproject.toml](../pyproject.toml).
The network implementation passed Linux and Windows verification with 3.13 and 3.14. Final distribution checks are tracked separately.

## Choose the appropriate API

| Task or search intent | Public entry point | Authoritative implementation |
| --- | --- | --- |
| Estimate derivatives from sampled states | `sdmodeler.differentiate` | [differentiation.py](../identification/differentiation.py) |
| Fit equations to canonical software telemetry | `sdmodeler.run_fitting_workflow` | [workflow.py](../identification/workflow.py) |
| Simulate an already fitted dynamical model | `sdmodeler.simulate_forward` | [validation.py](../validation.py) |
| Validate candidate model against a segment | `sdmodeler.validate_model` | [validation.py](../validation.py) |
| Print equations, select reliable candidates, serialize models | `format_equations`, `reliable_candidates`, `model_to_dict`, `model_from_dict`, `export_fit_results` from `sdmodeler` | [reporting.py](../reporting.py) |
| Forecast fluid waiting queue depth for a known schedule | `sdmodeler.queueing.simulate_reflected_queue` | [reflected.py](../queueing/reflected.py) |
| Forecast an open fluid network | `sdmodeler.queueing.simulate_reflected_network` | [network.py](../queueing/network.py) |
| Audit independently supplied network flow arrays | `sdmodeler.queueing.audit_network_conservation` | [network_validation.py](../queueing/network_validation.py) |
| Estimate or configure constant service capacity | `configured_capacity`, `estimate_service_capacity` from `sdmodeler.queueing` | [capacity.py](../queueing/capacity.py) |
| Freeze training normalization and evaluate held-out trajectories | `fit_training_scale`, `evaluate_queue_trajectory` from `sdmodeler.queueing` | [queueing/validation.py](../queueing/validation.py) |
| Check independent fluid removal and unused capacity | `sdmodeler.queueing.audit_fluid_conservation` | [queueing/validation.py](../queueing/validation.py) |

Use the [JSON API index](public-api.json) for public names, source-derived signatures, parameter types, scientific constraints, and related examples. See the [index format and maintenance guide](public-api-index.md).
The installed version's `__all__` and implementation are authoritative;
names that happen to be importable from implementation modules are not
necessarily supported top-level APIs.

To inspect actual signatures and export names rather than guess:

```sh
python -c "import sdmodeler, sdmodeler.queueing as q; print(sdmodeler.__all__); print(q.__all__)"
python -c "from inspect import signature; from sdmodeler.queueing import simulate_reflected_queue; print(signature(simulate_reflected_queue))"
```

## Offline quickstart

Run [examples/queue_forecast.py](../examples/queue_forecast.py) from a repository
checkout after installing the package:

```sh
python examples/queue_forecast.py
```

Expected output: `[0.0, 0.0, 14.0, 5.0, 5.0]`. No cloud account, telemetry
service, credentials or external dataset is required.

The example is deterministic and synthetic. It does not estimate unknown
future arrivals, individual waiting times or empirical accuracy.

### Queue forecast inputs and outputs

- `time`: finite strictly increasing times in seconds.
- `arrival_rates`: one finite nonnegative rate (jobs/second) per interval,
  so its length is exactly `len(time) - 1`.
- `service_capacity`: a `Capacity` record or nonnegative scalar rate
  (a scalar is treated as configured, not measured).
- `initial_queue`: nonnegative waiting depth in job-equivalents.
- `arrival_kind`: required `ArrivalKind` enum, not a raw string.
- `schedule_id`: required nonempty schedule identifier.
- Result: `ForecastResult` with immutable arrays
  `time_seconds`, `queue_depth`, `interval_arrivals`, `interval_capacity`,
  `interval_removal`, `interval_unused`, and `arrival_rates`, alongside
  arrival and capacity provenance.

Rates apply to the interval beginning at the corresponding time index.
Depth is a waiting-depth approximation, not total system occupancy; service
starts remove waiting jobs. Gross flows are in job-equivalents. See
[reflected.py](../queueing/reflected.py) and [acceptance tests](../tests/acceptance/).

### Arrival and capacity provenance

| Evidence | Use |
| --- | --- |
| Known admitted schedule | `ArrivalKind.ADMITTED_SCHEDULE` |
| Configured load that is not observed admission | `ArrivalKind.CONFIGURED_PROXY` |
| Retrospectively observed admitted rates | `ArrivalKind.RETROSPECTIVE_ADMITTED` |
| Supplied capacity rate | `configured_capacity` |
| Eligible complete positive service durations | `estimate_service_capacity` with a declared `fit_cohort`, role and source reference |

Measured and FIFO-inferred service duration evidence have distinct labels.
Do not manufacture observations or treat a provenance label as proof.

## Reflected network API (0.3.0)

Use [the network example](../examples/queue_network.py), [functional specification](queueing_network_functional_specification.md) and [technical specification](queueing_network_technical_specification.md). The network uses row-origin static substochastic routing with an exit reachable from each station, immutable interval-by-node controls, and exact-rational certification of the coupled work-conserving solve. It preserves fluid waiting-depth semantics, not physical completion or transit timing. Do not infer release availability from checkout exports.

## General telemetry modeling

The [README](../README.md#modeling-examples) shows differentiation and
configuration-driven model fitting. Differentiation accepts a NumPy array
of shape (samples,) or (samples, states) and matching time array and returns
a `DifferentiationResult` with `dx`, method and parameters.

Fitting requires a caller-supplied pandas DataFrame with a uniform datetime
index and state/control columns required by the configuration. Run the self-contained [synthetic modeling quickstart](../examples/public_api_quickstart.py) and [queue evaluation example](../examples/queue_evaluation.py) to exercise the APIs offline. Their fixtures are not empirical telemetry. Do not invent the input schema or fill scientific choices merely to make code run.

### Machine-readable configuration schema

Generate the schema from the installed Pydantic model:

```sh
python -c "import json; from sdmodeler import PipelineConfig; print(json.dumps(PipelineConfig.model_json_schema(), indent=2))" > pipeline_config.schema.json
```

Schema generation reflects the installed version; custom runtime validators
may enforce additional requirements. Validate a real supplied configuration
with `PipelineConfig.from_file(path)` (JSON, or YAML with optional PyYAML).
Call `config.assert_ready_for_production_run()` before using production data;
the Python fitting workflow does not do so automatically.

`run_fitting_workflow` returns a list of `FitResult` records containing
candidate models and validation results, rather than a single winning model.
`validate_model` mutates the model's validation fields. Keep the fitted
feature library configuration for `simulate_forward`. The legacy RK4
simulation uses the control at the interval's ending index; the fluid queue
API uses the rate at the beginning index. Never silently interchange these
conventions.

## Scientific evaluation checklist

- Specify the model, units, sampling and event semantics.
- Establish training/independent calibration eligibility from real evidence.
- Keep held-out runs and workload realizations disjoint from fitting data.
- Use `fit_training_scale` only on declared eligible training runs to obtain
  the frozen run-balanced population standard deviation.
- Use a fixed uniform `EvaluationPlan`; exclude initialization from error
  metrics. Check the returned status and diagnostics, not just an error number.
- Preserve negative comparator predictions and failed or ineligible trajectories.
  Do not silently replace missing/undefined errors or use held-out scales.
- Report the package version, source revision, dependency versions, workload
  provenance and exact evaluation protocol.

See the [evaluation implementation](../queueing/validation.py) for exact
constructor requirements and [changelog](../CHANGELOG.md) for scientific
limitations. Do not claim exact FIFO, stochastic or discrete-event queueing,
waiting-time distributions, production readiness or independent empirical
validation of the released model. Tests establish specified implementation
behavior, not accuracy on every real software system.

## Developer verification

For focused local tests, in an isolated environment from a checkout:

```sh
python -m pip install ".[dev]"
python -m pytest -q -rs tests/acceptance tests/unit tests/property
```

These checks do not substitute for complete installed-distribution checks.
The [release workflow](../.github/workflows/release.yml) builds and checks
a wheel and source distribution. The dedicated installed-wheel integration
test requires `SDMODELER_WHEEL_PYTHON` to point to a fresh environment's
interpreter; without it, the test skips. Follow the actual workflow and
report skips, failures and unused platform coverage.

For repository changes, see [AGENTS.md](../AGENTS.md). For versioning and publication, see [the release procedure](release.md).
