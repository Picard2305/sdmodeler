"""Synthetic exponential decay; illustrates API mechanics, not empirical validation."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from sdmodeler import (
    DeployBoundary, DifferentiationConfig, DifferentiationMethod, PipelineConfig,
    differentiate, export_fit_results, format_equations, model_from_dict,
    model_to_dict, reliable_candidates, run_fitting_workflow, simulate_forward,
    validate_model,
)


def main():
    time = np.arange(101, dtype=float) * 0.1
    states = np.exp(-0.5 * time)
    derivative = differentiate(states, time, DifferentiationConfig(method=DifferentiationMethod.FINITE_DIFFERENCE))
    np.testing.assert_allclose(derivative.dx[1:-1], -0.5 * states[1:-1], rtol=0.001)
    frame = pd.DataFrame({"x": states}, index=pd.date_range("2026-01-01", periods=len(time), freq="100ms", tz="UTC"))
    config = PipelineConfig.model_validate({
        "ingestion": {"telemetry_source": {"source_type": "csv_export"},
                      "variables": [{"name": "x", "role": "state", "resampling_method": "none"}]},
        "segmentation": {"business_hours_start_utc": 0, "business_hours_end_utc": 23},
        "plant_controller_split": {"x_variables": ["x"], "u_variables": []},
        "differentiation": {"method": "finite_difference"},
        "optimizer": {"sparsity_threshold_grid": [0.001]},
        "validation": {"horizon_minutes": 0.05, "acceptance_threshold": 0.2},
    })
    results = run_fitting_workflow(frame, config, [DeployBoundary("synthetic", frame.index[0])])
    models = reliable_candidates(results)
    assert models, "Expected a reliable synthetic candidate"
    model = model_from_dict(model_to_dict(models[0]))
    forecast = simulate_forward(model, np.array([states[0]]), np.empty((len(time), 0)), 0.1, config.feature_library)
    np.testing.assert_allclose(forecast[:, 0], states, atol=0.03)
    validation = validate_model(model, frame, config.feature_library, config.validation)
    assert validation.applicable and validation.is_reliable
    with TemporaryDirectory() as directory:
        path = Path(directory) / "models.json"
        export_fit_results(results, str(path))
        assert path.is_file()
    print(format_equations(model))


if __name__ == "__main__":
    main()
