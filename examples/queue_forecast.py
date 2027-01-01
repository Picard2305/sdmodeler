"""Offline synthetic fluid waiting-depth example for sdmodeler 0.3.0.

Install the 0.3.0 checkout or published distribution before running. This is not empirical validation.
"""

from sdmodeler.queueing import ArrivalKind, configured_capacity, simulate_reflected_queue


def main() -> None:
    result = simulate_reflected_queue(
        time=[0, 1, 3, 3.5, 5],
        arrival_rates=[10, 25, 0, 18],
        service_capacity=configured_capacity(18.0),
        initial_queue=0,
        arrival_kind=ArrivalKind.ADMITTED_SCHEDULE,
        schedule_id="synthetic-irregular-001",
    )
    expected = [0, 0, 14, 5, 5]
    actual = result.queue_depth.tolist()
    if actual != expected:
        raise AssertionError(f"Expected {expected}, got {actual}")
    print(actual)


if __name__ == "__main__":
    main()
