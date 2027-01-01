import numpy as np
import pytest
from sdmodeler.queueing import ArrivalKind, simulate_reflected_network

@pytest.mark.parametrize("rates", [np.array([[1]],dtype=object),np.array([[True]]),[[1],[2]],[[1,2]],[[1,2],[3]],[[1j]]])
def test_bad_rate_matrix(rates):
    with pytest.raises((ValueError,TypeError)):
        simulate_reflected_network([0,1],rates,[1],[[0]],[0],arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,schedule_id="fixture")
