from decimal import Decimal, localcontext
import numpy as np
import pytest
from sdmodeler.queueing import reflected_queue_step


def test_reflection_invariants():
    rng = np.random.default_rng(42)
    with localcontext() as context:
        context.prec = 80
        for q, rate, capacity, dt in zip(rng.uniform(0, 10000, 1000),
                                        rng.uniform(0, 1000, 1000),
                                        rng.uniform(0, 1000, 1000),
                                        rng.uniform(.001, 100, 1000)):
            result = reflected_queue_step(q, rate, capacity, dt)
            qd, ld, md, td = map(lambda v: Decimal.from_float(float(v)), (q, rate, capacity, dt))
            available = qd + ld * td
            removal = min(available, md * td)
            expected = available - removal
            assert result.queue_depth >= 0
            assert result.queue_depth == pytest.approx(float(expected), rel=1e-12, abs=1e-12)
            assert 0 <= result.effective_removal <= result.available_capacity
            assert result.effective_removal == pytest.approx(float(removal), rel=1e-12, abs=1e-12)
            assert result.unused_capacity == pytest.approx(float(md*td-removal), rel=1e-12, abs=1e-12)
            assert reflected_queue_step(q+1, rate, capacity, dt).queue_depth >= result.queue_depth
            assert reflected_queue_step(q, rate+1, capacity, dt).queue_depth >= result.queue_depth
            assert reflected_queue_step(q, rate, capacity+1, dt).queue_depth <= result.queue_depth


def test_subdivision_and_cancellation():
    for q, rate, capacity in [(10, 10, 18), (3, 10, 18), (0, 25, 18), (1, 1e16, 1e16)]:
        whole = reflected_queue_step(q, rate, capacity, 1).queue_depth
        half = reflected_queue_step(q, rate, capacity, .5).queue_depth
        assert reflected_queue_step(half, rate, capacity, .5).queue_depth == pytest.approx(whole, rel=1e-12, abs=1e-12)
    assert reflected_queue_step(1, 1e16, 1e16, 1).queue_depth == 1


def test_audit_accepts_independent_decimal_reference_flows():
    from sdmodeler.queueing import audit_fluid_conservation

    rng = np.random.default_rng(42)
    with localcontext() as context:
        context.prec = 80
        for _ in range(1000):
            q, rate, mu, dt = map(float, (rng.uniform(0, 10000), rng.uniform(0, 1000),
                                        rng.uniform(0, 1000), rng.uniform(.001, 100)))
            qd, ld, md, td = map(Decimal.from_float, (q, rate, mu, dt))
            work = qd + ld * td
            capacity = md * td
            outflow = min(work, capacity)
            audit = audit_fluid_conservation(
                [0, dt], [rate], mu, [q, float(work-outflow)],
                [float(outflow)], [float(capacity-outflow)],
            )
            assert audit.passed, (q, rate, mu, dt, audit.violations)
