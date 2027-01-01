# Agent instructions for sdmodeler

sdmodeler is alpha scientific Python software for system identification,
numerical differentiation, forward simulation, and deterministic fluid queue
forecasting from software telemetry. The scientific scope is in
[README.md](README.md); for usage and exact entry points, start with
[docs/agent-guide.md](docs/agent-guide.md).

## Repository navigation

- [llms.txt](llms.txt): concise documentation index for AI-assisted retrieval.
- [docs/public-api.json](docs/public-api.json): machine-readable public export index
  for the documented package version; source `__all__` is authoritative.
- [config.py](config.py): Pydantic configuration and runtime validators.
- [identification/](identification/), [validation.py](validation.py),
  [reporting.py](reporting.py): general modeling workflow.
- [queueing/](queueing/): independent deterministic fluid queueing API.
- [examples/queue_forecast.py](examples/queue_forecast.py): offline synthetic
  quickstart.
- [tests/](tests/): acceptance, unit, property and integration checks.

The checkout root maps to the installed `sdmodeler` package via
[pyproject.toml](pyproject.toml); do not invent a nested `sdmodeler/` source
directory. Use Python 3.13 or newer as declared by the package.

## Working method

- Inspect the actual public signatures and existing tests before changing code.
  Do not infer an undocumented API from similarly named external libraries.
- For behavioral changes, identify acceptance criteria, add a failing regression
  or acceptance test, implement the smallest change, and run focused tests followed
  by the applicable suite. Preserve mathematical and interface compatibility.
- Use synthetic, explicitly labeled fixtures unless real telemetry is supplied
  and authorized. Never fabricate workload evidence, timestamps, capacity or
  validation results.
- Preserve the distinction between software verification and empirical predictive
  validation. Never claim production readiness from synthetic tests.
- Keep documentation, public export index, and version-specific examples aligned
  when changing the public API or releasing a new version.
- Report all commands actually run, failures, skips, and unresolved limitations.

## Scientific contracts

- The scalar queueing API (introduced in 0.2.0) describes a deterministic single-station, constant-capacity,
  unlimited-buffer fluid approximation to *waiting depth* (job-equivalents).
  The network API (introduced in 0.3.0) uses open, static fractional routing of instantaneous
  fluid removals, not service completions. Neither model is exact FIFO or stochastic.
  See the [network specification](docs/queueing_network_technical_specification.md).
- Queue rate inputs are nonnegative and known for each half-open interval
  `[time[k], time[k+1])`. Keep arrival, admission, service start and completion
  distinct; do not reinterpret a configured schedule as measured admission.
- The legacy general RK4 simulation uses the control at the interval's ending
  index; see [compatibility test](tests/integration/test_queueing_compatibility.py).
  Do not silently apply the queueing convention to it.
- Keep training/calibration and held-out workload realizations disjoint.
  Freeze training-only normalization; do not use held-out queue or completion
  measurements to fit capacity, tune a model, or repair its predictions.
- Preserve invalid predictions and explicit eligibility/failure diagnostics.
  Do not hide failed horizons, clip comparator predictions, or replace undefined
  metrics with plausible numbers.
- The general fitting workflow validates a trailing segment window, not an
  independent experiment. Before production-data use, call
  `PipelineConfig.assert_ready_for_production_run()` with factual answers;
  this readiness check is not proof of production readiness.

## Verification

See the [agent guide](docs/agent-guide.md) for local smoke commands and
[release workflow](.github/workflows/release.yml) for installed-wheel verification.
The installation test can skip outside a dedicated installed-wheel environment;
report that skip, and do not label a partial run as full release verification.
Do not publish a release or change production infrastructure as part of an
ordinary documentation or code change. Follow [the release procedure](docs/release.md);
production publication requires separate maintainer approval and explicit version confirmation.
