# sdmodeler

Scientific modeling and identification of software dynamical systems.

## Installation

Install the published package from [PyPI](https://pypi.org/project/sdmodeler/):

```sh
python -m pip install sdmodeler
```

For reproducible experiments with the initial release, pin the version:

```sh
python -m pip install sdmodeler==0.1.0
```

Requires Python 3.13 or newer. The initial release was smoke-tested on Windows with Python 3.14; Python 3.13 is declared but has not been verified in the release smoke tests.

## Public Python API

The following top-level imports constitute the provisional public API for the
0.1 series. Existing module-level imports remain available. Interfaces may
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

Development status: **alpha**. The maintainer verified installation from TestPyPI
and production PyPI and passed the public API smoke test on Windows with Python 3.14.
Full scientific regression verification remains deferred; passing a smoke test
is not evidence of general numerical validity or production readiness.

## Citation and reproducibility

See [CITATION.cff](CITATION.cff) for citation metadata and the
[CHANGELOG.md](CHANGELOG.md) for release history. Cite the package version and
record the source commit and dependency versions used in each experiment.
The PyPI 0.1.0 distributions were built from source commit
[`e34ccf0`](https://github.com/Picard2305/sdmodeler/commit/e34ccf0d214648fe479f82b869c60869a9e987e4).

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
Third-party dependencies remain subject to their respective licenses.
