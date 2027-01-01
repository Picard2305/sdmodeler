"""Independent audits of supplied network fluid records, not job lifecycles."""
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from ._inputs import immutable_ndarray, matrix, time_vector
from .network import _capacity_grid
from .routing import validate_routing
from .validation import ABS_TOL_JOBS, REL_TOL


@dataclass(frozen=True, eq=False)
class NetworkConservationAudit:
    passed: bool
    first_violating_interval: int | None
    first_violating_node: int | None
    balance_residuals: np.ndarray
    capacity_residuals: np.ndarray
    removal_residuals: np.ndarray
    unused_residuals: np.ndarray
    routed_residuals: np.ndarray
    exit_residuals: np.ndarray
    network_balance_residuals: np.ndarray
    cumulative_balance_residual: float
    violations: tuple
    initial_depth_valid: bool
    absolute_tolerance_jobs: float = ABS_TOL_JOBS
    relative_tolerance: float = REL_TOL


def audit_network_conservation(time, external_arrival_rates, service_capacities, routing_matrix,
                               queue_depth, removals, unused_capacity, routed_arrivals,
                               exits) -> NetworkConservationAudit:
    """Audit independently supplied arrays; do not solve or repair the trajectory."""
    times=time_vector(time)
    p,_=validate_routing(routing_matrix)
    m,n=len(times)-1,len(p)
    a=matrix(external_arrival_rates,"external_arrival_rates",(m,n),nonnegative_only=True)
    _,mu=_capacity_grid(service_capacities,m,n)
    q=matrix(queue_depth,"queue_depth",(m+1,n))
    d,u,r,x=(matrix(v,name,(m,n)) for v,name in (
        (removals,"removals"),(unused_capacity,"unused_capacity"),
        (routed_arrivals,"routed_arrivals"),(exits,"exits")))
    balances,bounds,work,unused,routes,departures=(np.zeros((m,n)) for _ in range(6))
    net=np.zeros(m)
    issues=[]
    F=lambda v: Fraction(float(v))
    P=[[F(v) for v in row] for row in p]
    total_A=total_X=Fraction(0)
    gross=Fraction(0)
    initial_valid=bool(np.all(q[0]>=0))

    def exceeds(residual,*terms):
        return abs(residual)>F(ABS_TOL_JOBS)+F(REL_TOL)*max(map(abs,terms),default=Fraction(0))

    for k in range(m):
        h=F(float(times[k+1])-float(times[k]))
        A=[F(v)*h for v in a[k]]
        C=[F(v)*h for v in mu[k]]
        Q=list(map(F,q[k])); Q1=list(map(F,q[k+1]))
        D=list(map(F,d[k])); U=list(map(F,u[k]))
        R=list(map(F,r[k])); X=list(map(F,x[k]))
        for i in range(n):
            implied_r=sum(P[j][i]*D[j] for j in range(n))
            implied_x=(1-sum(P[i]))*D[i]
            available=Q[i]+A[i]+R[i]
            errors=(Q1[i]-Q[i]-A[i]-R[i]+D[i],
                    max(Fraction(0),D[i]-C[i],D[i]-available),
                    D[i]-min(C[i],available),U[i]-(C[i]-D[i]),
                    R[i]-implied_r,X[i]-implied_x)
            for array,value in zip((balances,bounds,work,unused,routes,departures),errors):
                array[k,i]=float(value)
            codes=[]
            if min(Q[i],Q1[i])<0:
                codes.append("negative_depth")
            if min(D[i],U[i],R[i],X[i])<0:
                codes.append("negative_flow")
            for code,resid,terms in zip(
                    ("balance","capacity_or_available_work","work_conservation","unused_capacity","routing","exit"),
                    errors,((Q1[i],Q[i],A[i],R[i],D[i]),(D[i],C[i],available),
                            (D[i],min(C[i],available)),(U[i],C[i],D[i]),
                            (R[i],implied_r),(X[i],implied_x))):
                if exceeds(resid,*terms):
                    codes.append(code)
            if codes:
                issues.append((k,i,tuple(codes)))
        residual=sum(Q1)-sum(Q)-sum(A)+sum(X)
        net[k]=float(residual)
        if exceeds(residual,sum(Q1),sum(Q),sum(A),sum(X)):
            issues.append((k,None,("network_balance",)))
        total_A+=sum(A); total_X+=sum(X)
        gross+=sum(map(abs,A))+sum(map(abs,X))
    cumulative=sum(map(F,q[-1]))-sum(map(F,q[0]))-total_A+total_X
    if m and abs(cumulative)>F(ABS_TOL_JOBS)*m+F(REL_TOL)*max(gross,sum(map(F,q[0])),sum(map(F,q[-1]))):
        issues.append((m-1,None,("cumulative_balance",)))
    first=issues[0] if issues else (None,None,())
    return NetworkConservationAudit(initial_valid and not issues,first[0],first[1],
        *(immutable_ndarray(v) for v in (balances,bounds,work,unused,routes,departures,net)),
        float(cumulative),tuple(issues),initial_valid)
