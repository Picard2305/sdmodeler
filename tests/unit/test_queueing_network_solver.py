from fractions import Fraction as F
from sdmodeler.queueing._network_solver import _solve_exact

def test_certified_rational_fallback():
    # Solution is non-dyadic, so float-only equality cannot certify it.
    assert _solve_exact([[F(3,4)]],[F(1)])==[F(4,3)]
