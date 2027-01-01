import pytest
from sdmodeler.queueing.routing import validate_routing

def test_exit_reachability_and_tiny_fraction():
    _,e=validate_routing([[0,1],[1-2**-52,0]])
    assert e.tolist()==[0,2**-52]
    with pytest.raises(ValueError):
        validate_routing([[0,1,0],[1,0,0],[0,0,0]])
    with pytest.raises(ValueError):
        validate_routing([[1,2**-52],[0,0]])
