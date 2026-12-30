# sdmodeler

Scientific modeling and identification of software dynamical systems.

## Installation (development branch)

```sh
python -m pip install "git+https://github.com/Picard2305/sdmodeler.git@packaging/installable-library"
```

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

Development status: packaging and initial imports have been verified on
Windows. Full scientific regression verification of the public API revision
is pending.

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
Third-party dependencies remain subject to their respective licenses.
