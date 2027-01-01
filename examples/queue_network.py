"""Synthetic open tandem network; not measured software telemetry."""
from sdmodeler.queueing import ArrivalKind, audit_network_conservation, simulate_reflected_network


def main():
    result = simulate_reflected_network(
        time=[0, 1, 2],
        external_arrival_rates=[[20, 0], [20, 0]],
        service_capacities=[15, 10],
        routing_matrix=[[0, 1], [0, 0]],
        initial_queues=[0, 0],
        arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,
        schedule_id="synthetic-tandem",
    )
    audit = audit_network_conservation(
        result.time_seconds, result.external_arrival_rates, result.capacity_spec,
        result.routing_matrix, result.queue_depth, result.interval_removal,
        result.interval_unused, result.interval_routed_arrivals, result.interval_exits,
    )
    assert audit.passed
    print(result.queue_depth.tolist())


if __name__ == "__main__":
    main()
