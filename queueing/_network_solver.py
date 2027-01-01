"""Conservative active-set interval solver with exact rational certification."""
from fractions import Fraction
import math

import numpy as np


class NetworkNumericalError(ArithmeticError):
    """A coupled interval could not be certified; no partial forecast is returned."""


def _fraction(value):
    return Fraction(float(value))


def _float(value, name):
    try:
        result = float(value)
    except OverflowError as exc:
        raise OverflowError(f"{name} is not representable as float64") from exc
    if not math.isfinite(result) or (value and result == 0.0):
        raise OverflowError(f"{name} is not representable as float64")
    return result


def _solve_exact(matrix, rhs):
    """Use a certified NumPy candidate, otherwise exact pivoted elimination."""
    n = len(rhs)
    if not n:
        return []
    # A modest condition guard is not itself a proof. The candidate is
    # accepted only if it solves the represented rational system exactly.
    try:
        a = np.array(matrix, dtype=float)
        b = np.array(rhs, dtype=float)
        if np.all(np.isfinite(b)) and np.linalg.cond(a)*np.finfo(float).eps <= 1e-8:
            candidate = [_fraction(x) for x in np.linalg.solve(a,b)]
            if all(sum(v*x for v,x in zip(row,candidate)) == y for row,y in zip(matrix,rhs)):
                return candidate
    except (np.linalg.LinAlgError, OverflowError, ValueError):
        pass
    # Rational fallback handles near-closed routing and cancellation without
    # an approximate active-set decision. No external runtime dependency.
    rows = [list(row)+[y] for row,y in zip(matrix,rhs)]
    for j in range(n):
        pivot = max(range(j,n), key=lambda i: abs(rows[i][j]))
        if not rows[pivot][j]:
            raise NetworkNumericalError("singular active set")
        rows[j], rows[pivot] = rows[pivot], rows[j]
        for i in range(j+1,n):
            ratio = rows[i][j]/rows[j][j]
            if ratio:
                for k in range(j,n+1):
                    rows[i][k] -= ratio*rows[j][k]
    result = [Fraction(0)]*n
    for i in range(n-1,-1,-1):
        result[i]=(rows[i][-1]-sum(rows[i][j]*result[j] for j in range(i+1,n)))/rows[i][i]
    return result


def rational_routing(p):
    return tuple(tuple(_fraction(v) for v in row) for row in p)


def solve_interval(q, a, mu, h, p):
    """Solve the integrated work-conserving fixed point, using exact inputs.

    Every active-set expansion is monotone in exact arithmetic. For open P,
    the submatrix systems are nonsingular M-matrices. At most N additions
    are possible. Fraction arithmetic is local to a step, not retained
    across intervals, to bound growth of rational denominators over time.
    """
    n=len(q)
    duration=_fraction(h)
    depth=list(map(_fraction,q))
    A=[_fraction(v)*duration for v in a]
    C=[_fraction(v)*duration for v in mu]
    # Fail early if even a gross external/capacity mass is unrepresentable.
    for value in A+C:
        _float(value,"interval gross mass")
    B=[x+y for x,y in zip(depth,A)]
    D=C.copy()
    underfed=set()
    def incoming(d):
        return [sum(p[j][i]*d[j] for j in range(n)) for i in range(n)]
    for _ in range(n+1):
        R=incoming(D)
        new={i for i in range(n) if B[i]+R[i]<C[i]}-underfed
        if not new:
            break
        underfed.update(new)
        v=sorted(underfed)
        s=[i for i in range(n) if i not in underfed]
        matrix=[[(Fraction(int(i==j))-p[j][i]) for j in v] for i in v]
        rhs=[B[i]+sum(p[j][i]*C[j] for j in s) for i in v]
        for i,value in zip(v,_solve_exact(matrix,rhs)):
            D[i]=value
    else:
        raise NetworkNumericalError("active-set expansion exceeded station count")
    R=incoming(D)
    end=[B[i]+R[i]-D[i] for i in range(n)]
    U=[C[i]-D[i] for i in range(n)]
    X=[(1-sum(p[i]))*D[i] for i in range(n)]
    if any(D[i] != min(C[i],B[i]+R[i]) or min(D[i],end[i],U[i],X[i])<0 for i in range(n)):
        raise NetworkNumericalError("uncertified complementarity or nonnegative mass")
    if sum(end)-sum(depth)!=sum(A)-sum(X):
        raise NetworkNumericalError("uncertified network conservation")
    return tuple([_float(x,name) for x in vals] for name,vals in (
        ("queue endpoint",end),("external arrivals",A),("capacity",C),
        ("routed arrivals",R),("removal",D),("exits",X),("unused capacity",U)))
