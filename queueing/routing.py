"""Static row-origin fractional routing for open fluid networks."""
from fractions import Fraction

import numpy as np

from ._inputs import matrix, immutable_ndarray


def validate_routing(values):
    if not isinstance(values, (list, tuple, np.ndarray)):
        raise TypeError("routing_matrix must be a sequence or array")
    if isinstance(values, np.ndarray) and values.ndim != 2:
        raise ValueError("routing_matrix must be two-dimensional")
    n = len(values)
    if not n:
        raise ValueError("routing_matrix must contain at least one station")
    p = matrix(values, "routing_matrix", (n, n), nonnegative_only=True)
    # Exact represented binary fractions prevent a rounded row sum from
    # concealing superunit routing or a genuinely positive exit.
    exits = [1 - sum(Fraction(float(v)) for v in row) for row in p]
    if any(e < 0 for e in exits):
        raise ValueError("routing row sum must not exceed one")
    reachable = {i for i, e in enumerate(exits) if e > 0}
    frontier = list(reachable)
    while frontier:
        j = frontier.pop()
        for i in np.flatnonzero(p[:, j] > 0):
            if i not in reachable:
                reachable.add(i)
                frontier.append(i)
    if len(reachable) != n:
        raise ValueError("every station must have a positive-fraction path to an exit")
    return p, immutable_ndarray([float(e) for e in exits])
