"""Synthetic acceptance criteria QN-001–016."""
import numpy as np
import pytest

from sdmodeler.queueing import ArrivalKind, configured_capacity, simulate_reflected_queue

def forecast(time, rates, capacity, routing, initial):
    from sdmodeler.queueing import simulate_reflected_network
    return simulate_reflected_network(time, rates, capacity, routing, initial,
        arrival_kind=ArrivalKind.ADMITTED_SCHEDULE, schedule_id="synthetic")

def test_single_node_matches_scalar():
    time = [0, 1, 3, 3.5, 5]
    rates = [10, 25, 0, 18]
    s = simulate_reflected_queue(time, rates, 18, arrival_kind=ArrivalKind.ADMITTED_SCHEDULE, schedule_id="synthetic")
    r = forecast(time, [[v] for v in rates], [18], [[0]], [0])
    for scalar, network in [("queue_depth","queue_depth"), ("interval_arrivals","interval_external_arrivals"),
                            ("interval_capacity","interval_capacity"), ("interval_removal","interval_removal"),
                            ("interval_unused","interval_unused")]:
        np.testing.assert_array_equal(getattr(s, scalar), getattr(r, network)[:,0])
    assert forecast([0,1], [[1e16]], [1e16], [[0]], [1]).queue_depth[-1,0] == 1

def test_independent_nodes_match_scalar():
    r = forecast([0, 1, 3], [[4,1],[0,7]], [2,3], [[0,0],[0,0]], [0,0])
    np.testing.assert_array_equal(r.queue_depth, [[0,0],[2,0],[0,8]])

@pytest.mark.parametrize("time,rates,capacity,routing,initial", [
    ([],[],[1],[[0]],[0]), ([0,0],[[1]],[1],[[0]],[0]),
    ([0,1],[[True]],[1],[[0]],[0]), ([0,1],[["1"]],[1],[[0]],[0]),
    ([0,1],[[float("nan")]],[1],[[0]],[0]), ([0,1],[[1j]],[1],[[0]],[0]),
    ([0,1],[[1]],[float("inf")],[[0]],[0]), ([0,1],[[1]],[1],[[0]],[-1]),
    ([0,1],[],[1],[[0]],[0]), ([0,1],[[1,2]],[1],[[0]],[0]),
    ([0,1],[[1]],[1],[],[0]), ([0,1],[[1]],[1],[[0,0]],[0]),
])
def test_invalid_inputs(time,rates,capacity,routing,initial):
    with pytest.raises((ValueError,TypeError)):
        forecast(time,rates,capacity,routing,initial)

def test_immutable_deterministic_result():
    a=np.array([[3.]]); p=np.array([[0.]])
    r=forecast([0,1],a,[1],p,[0])
    r2=forecast([0,1],a,[1],p,[0])
    a[0,0]=8; p[0,0]=.5
    np.testing.assert_array_equal(r.queue_depth,r2.queue_depth)
    for arr in (r.queue_depth,r.routing_matrix,r.external_arrival_rates,r.sampled_peak_queue_depth):
        with pytest.raises(ValueError):
            arr.setflags(write=True)
    assert r.external_arrival_rates[0,0]==3 and r.routing_matrix[0,0]==0

def test_left_interval_capacity_change():
    c=configured_capacity(2,source_reference="synthetic")
    r=forecast([0,1,3],[[3],[3]],[[c],[4]],[[0]],[0])
    np.testing.assert_array_equal(r.queue_depth,[[0],[1],[0]])
    assert r.capacity_spec[0][0] is c
    assert r.schedule_id=="synthetic"

def test_zero_horizon():
    r=forecast([2],[],[3],[[0]],[4])
    assert r.queue_depth.tolist()==[[4]]
    assert r.interval_removal.shape==(0,1)
    assert r.capacity_spec[0].rate_jobs_per_second==3

def test_no_capacity_banking():
    r=forecast([0,1,2],[[0],[10]],[3],[[0]],[0])
    assert r.queue_depth.tolist()==[[0],[0],[7]]
    assert r.interval_unused.tolist()==[[3],[0]]

def test_routing_contract():
    forecast([0,1],[[1,0]],[2,2],[[0,1],[0,0]],[0,0])
    for p in ([[0,1.1],[0,0]], [[0,-.1],[0,0]], [[0,1],[1,0]], [[1,0],[0,0]]):
        with pytest.raises(ValueError):
            forecast([0,1],[[1,0]],[2,2],p,[0,0])

def test_tandem_analytical():
    r=forecast([0,10],[[20,0]],[15,10],[[0,1],[0,0]],[0,0])
    np.testing.assert_allclose(r.queue_depth[-1],[50,50])
    np.testing.assert_allclose(r.interval_removal[0],[150,100])
    np.testing.assert_allclose(r.interval_exits[0],[0,100])

def test_branching():
    r=forecast([0,2],[[10,0,0]],[10,5,3],[[0,.6,.4],[0,0,0],[0,0,0]],[0,0,0])
    np.testing.assert_allclose(r.queue_depth[-1],[0,2,2])

def test_merging():
    r=forecast([0,1],[[4,6,0]],[4,6,7],[[0,0,1],[0,0,1],[0,0,0]],[0,0,0])
    np.testing.assert_allclose(r.queue_depth[-1],[0,0,3])

def test_nonnegative_work_conserving():
    r=forecast([0,.5,1],[[0,0],[0,0]],[2,1],[[0,1],[0,0]],[1,0])
    np.testing.assert_allclose(r.queue_depth,[[1,0],[0,.5],[0,0]])
    assert np.all(r.interval_removal<=r.interval_capacity)
    assert np.all(r.queue_depth>=0)

def audit(r, **changes):
    from sdmodeler.queueing import audit_network_conservation
    kwargs=dict(time=r.time_seconds,external_arrival_rates=r.external_arrival_rates,
                service_capacities=r.capacity_spec,routing_matrix=r.routing_matrix,
                queue_depth=r.queue_depth,removals=r.interval_removal,unused_capacity=r.interval_unused,
                routed_arrivals=r.interval_routed_arrivals,exits=r.interval_exits)
    kwargs.update(changes)
    return audit_network_conservation(**kwargs)

def test_network_audit_and_corruption():
    r=forecast([0,1],[[20,0]],[15,10],[[0,1],[0,0]],[0,0])
    assert audit(r).passed
    for field in ("queue_depth","removals","unused_capacity","routed_arrivals","exits"):
        v=np.array({"queue_depth":r.queue_depth,"removals":r.interval_removal,"unused_capacity":r.interval_unused,
                    "routed_arrivals":r.interval_routed_arrivals,"exits":r.interval_exits}[field],copy=True)
        v[-1,0]+=1
        a=audit(r,**{field:v})
        assert not a.passed and a.first_violating_interval==0
    a=audit(forecast([0],[],[1],[[0]],[0]),queue_depth=[[-1]])
    assert not a.passed and not a.initial_depth_valid

def test_feedback_analytical():
    r=forecast([0,1],[[4,0]],[10,10],[[0,1],[.5,0]],[0,0])
    np.testing.assert_allclose(r.interval_removal,[[8,8]])
    np.testing.assert_allclose(r.interval_exits,[[0,4]])
    np.testing.assert_allclose(r.queue_depth,[[0,0],[0,0]])
    assert audit(r).passed

def test_self_loop():
    r=forecast([0,1],[[4]],[10],[[.5]],[0])
    assert r.interval_removal[0,0]==8
    assert r.interval_exits[0,0]==4

def test_no_phantom_circulation():
    r=forecast([0,1],[[0,0]],[10,10],[[0,1],[.5,0]],[0,0])
    assert not np.any(r.interval_removal)
    assert not np.any(r.queue_depth)

def test_near_closed_and_precision():
    p=1-2**-45
    r=forecast([0,1],[[1-p]],[2],[[p]],[0])
    assert r.interval_removal[0,0]==1
    assert r.interval_exits[0,0]==1-p
    assert audit(r).passed
    # Small backlog alongside huge, balanced routed flows.
    r=forecast([0,1],[[1e16,0]],[1e16,1e16],[[0,1],[0,0]],[1,1])
    np.testing.assert_array_equal(r.queue_depth[-1],[1,1])

def test_numeric_fail_closed():
    with pytest.raises(OverflowError,match="interval 0"):
        forecast([0,2],[[1e308,0]],[1,1],[[0,1],[0,0]],[0,0])

def test_constant_control_subdivision():
    for p,a,mu,q in (([[0,1],[0,0]],[0,0],[2,1],[1,0]),
                     ([[0,1],[.5,0]],[1,0],[2,3],[1,.5])):
        coarse=forecast([0,1],[a],mu,p,q)
        for m in (2,4,8):
            fine=forecast(np.linspace(0,1,m+1),[a]*m,mu,p,q)
            np.testing.assert_allclose(coarse.queue_depth[-1],fine.queue_depth[-1],atol=1e-12)
            np.testing.assert_allclose(coarse.interval_removal[0],fine.interval_removal.sum(axis=0),atol=1e-12)

def test_ramp_convergence():
    errors=[]
    for m in (8,16,32,64):
        t=np.linspace(0,1,m+1)
        result=forecast(t,[[4,0]]*m,[[1+x,1] for x in t[:-1]],[[0,1],[0,0]],[0,0])
        expected=np.column_stack((3*t-t*t/2,t*t/2))
        error=np.max(np.abs(result.queue_depth-expected))
        assert error==pytest.approx(1/(2*m),abs=1e-12)
        errors.append(error)
    np.testing.assert_allclose(np.log2(np.array(errors[:-1])/errors[1:]),1,atol=.05)

def test_provenance_labels():
    from sdmodeler.queueing import simulate_reflected_network
    for kind in ArrivalKind:
        r=simulate_reflected_network([0,1],[[1]],[1],[[0]],[0],arrival_kind=kind,schedule_id="synthetic")
        assert r.arrival_kind is kind
    with pytest.raises(TypeError):
        simulate_reflected_network([0,1],[[1]],[1],[[0]],[0],arrival_kind="ADMITTED_SCHEDULE",schedule_id="s")
