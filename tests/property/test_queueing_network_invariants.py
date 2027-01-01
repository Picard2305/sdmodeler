"""Seeded tests using an independent continuous depletion-event oracle."""
from fractions import Fraction as F
from itertools import combinations

import numpy as np

from sdmodeler.queueing import ArrivalKind, audit_network_conservation, simulate_reflected_network

def simulate(t,a,c,p,q):
    return simulate_reflected_network(t,a,c,p,q,arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,schedule_id="synthetic")

def det(a):
    if not a:
        return F(1)
    return sum((-1)**j*v*det([row[:j]+row[j+1:] for row in a[1:]]) for j,v in enumerate(a[0]))

def instantaneous(q,a,c,p):
    """Enumerate empty station regimes and use Cramer's rule, not active-set code."""
    n=len(q)
    empty=[i for i in range(n) if not q[i]]
    for size in range(len(empty)+1):
        for v in combinations(empty,size):
            s=[i for i in range(n) if i not in v]
            mat=[[F(i==j)-p[j][i] for j in v] for i in v]
            rhs=[a[i]+sum(p[j][i]*c[j] for j in s) for i in v]
            d=c.copy()
            for k,i in enumerate(v):
                d[i]=det([row[:k]+[y]+row[k+1:] for row,y in zip(mat,rhs)])/det(mat)
            incoming=[a[i]+sum(p[j][i]*d[j] for j in range(n)) for i in range(n)]
            if all(0<=d[i]<=c[i] and (q[i]>0 or d[i]==min(c[i],incoming[i])) for i in range(n)):
                return d,[incoming[i]-d[i] for i in range(n)]
    raise AssertionError("no instantaneous regime")

def event_oracle(q,a,c,p,h):
    q,a,c=[list(map(F,v)) for v in (q,a,c)]
    p=[list(map(F,row)) for row in p]
    h=F(h); n=len(q); total=[F(0)]*n
    for _ in range(n+2):
        if not h:
            return np.array(q,float),np.array(total,float)
        d,slope=instantaneous(q,a,c,p)
        step=min([h]+[-q[i]/slope[i] for i in range(n) if q[i]>0 and slope[i]<0])
        q=[q[i]+step*slope[i] for i in range(n)]
        total=[total[i]+step*d[i] for i in range(n)]
        h-=step
    raise AssertionError("event oracle failed to finish")

def fixtures():
    rng=np.random.default_rng(2401)
    for n in (1,2,3):
        for _ in range(35):
            # Binary rational fractions: positive exit at every node.
            p=rng.integers(0,3,size=(n,n))/8
            q=rng.integers(0,9,size=n)/2
            a=rng.integers(0,9,size=n)/2
            c=rng.integers(0,9,size=n)/2
            h=float(rng.choice([.25,.5,1,2]))
            yield n,p,q,a,c,h

def test_event_oracle_and_network_invariants():
    for n,p,q,a,c,h in fixtures():
        r=simulate([0,h],[a],c,p,q)
        expected,d=event_oracle(q.tolist(),a.tolist(),c.tolist(),p.tolist(),h)
        np.testing.assert_allclose(r.queue_depth[-1],expected,rtol=1e-12,atol=1e-12)
        np.testing.assert_allclose(r.interval_removal[0],d,rtol=1e-12,atol=1e-12)
        assert np.all(r.queue_depth>=0) and np.all(r.interval_removal<=r.interval_capacity)
        audit=audit_network_conservation([0,h],[a],c,p,[q,expected],[d],
            [np.asarray(c)*h-d],[p.T@d],[(1-p.sum(axis=1))*d])
        assert audit.passed, audit.violations

def test_permutation_equivariance():
    for n,p,q,a,c,h in fixtures():
        i=np.arange(n)[::-1]
        r=simulate([0,h],[a],c,p,q)
        perm=simulate([0,h],[a[i]],c[i],p[np.ix_(i,i)],q[i])
        np.testing.assert_allclose(perm.queue_depth,r.queue_depth[:,i],atol=1e-12)
        np.testing.assert_allclose(perm.interval_removal,r.interval_removal[:,i],atol=1e-12)
