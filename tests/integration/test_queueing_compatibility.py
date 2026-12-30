import numpy as np
from types import SimpleNamespace

import sdmodeler
from sdmodeler.config import FeatureLibraryConfig, FeatureLibraryTier
from sdmodeler.validation import normalized_rmse, simulate_forward


def test_existing_api_compatibility():
    assert sdmodeler.simulate_forward is simulate_forward
    assert sdmodeler.validate_model is not None
    assert sdmodeler.run_fitting_workflow is not None
    assert normalized_rmse(np.array([10., 10.]), np.array([8., 12.])) == 2
    # General RK4 uses the input attached to the interval's ending index.
    config = FeatureLibraryConfig(enabled_tiers=[FeatureLibraryTier.TIER_1_LINEAR_DOMAIN])
    config.tier1.domain_terms = ["1"]
    model = SimpleNamespace(x_variables=["q"], u_variables=["u"], coefficients=np.array([[0., 0., 1.]]))
    trajectory = simulate_forward(model, np.array([0.]), np.array([[0.], [30.], [0.]]), 1., config)
    np.testing.assert_allclose(trajectory[:, 0], [0, 30, 30])
