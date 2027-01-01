"""Shared validation for the queueing public boundary."""
from __future__ import annotations

import math
from typing import TypeAlias

import numpy as np

ArrayLike: TypeAlias = list[int | float] | tuple[int | float, ...] | np.ndarray


class NonfiniteInputError(ValueError):
    """An input represents NaN or infinity rather than a finite quantity."""


def finite_number(value, name: str) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(
        value, (int, float, np.integer, np.floating)
    ):
        raise TypeError(f"{name} must be a real numeric scalar")
    try:
        result = float(value)
    except OverflowError as exc:
        raise OverflowError(f"{name} is not representable as float64") from exc
    if not math.isfinite(result):
        if isinstance(value, np.floating) and np.isfinite(value):
            raise OverflowError(f"{name} is not representable as float64")
        raise NonfiniteInputError(f"{name} must be finite")
    return result


def nonnegative(value, name: str) -> float:
    number = finite_number(value, name)
    if number < 0:
        raise ValueError(f"{name} must be nonnegative")
    return max(0.0, number)


def positive(value, name: str) -> float:
    number = finite_number(value, name)
    if number <= 0:
        raise ValueError(f"{name} must be positive")
    return number


def checked(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise OverflowError(f"{name} is not representable as float64")
    return value


def text_identity(value, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value.strip():
        raise ValueError(f"{name} must be nonempty")
    return value


def immutable_array(values) -> np.ndarray:
    """An owned immutable byte buffer prevents even setflags(write=True)."""
    return np.frombuffer(np.asarray(values, dtype=np.float64).tobytes(), dtype=np.float64)


def vector(values: ArrayLike, name: str, *, nonnegative_only: bool = False) -> np.ndarray:
    if isinstance(values, np.ndarray):
        if values.ndim != 1:
            raise ValueError(f"{name} must be one-dimensional")
        if values.dtype.kind not in "iuf":
            raise TypeError(f"{name} must contain real numbers")
    elif not isinstance(values, (list, tuple)):
        raise TypeError(f"{name} must be a list, tuple, or one-dimensional array")
    convert = nonnegative if nonnegative_only else finite_number
    return immutable_array([convert(value, f"{name}[{index}]") for index, value in enumerate(values)])


def time_vector(values: ArrayLike, name: str = "time") -> np.ndarray:
    time = vector(values, name)
    if not len(time):
        raise ValueError(f"{name} must not be empty")
    for previous, current in zip(time, time[1:]):
        if current <= previous:
            raise ValueError(f"{name} must be strictly increasing")
        checked(float(current) - float(previous), "elapsed interval")
    return time


def immutable_ndarray(values) -> np.ndarray:
    """Preserve shape with the same immutable byte-buffer contract as vectors."""
    array = np.asarray(values, dtype=np.float64)
    return immutable_array(array).reshape(array.shape)


def matrix(values, name: str, shape: tuple[int, int], *, nonnegative_only=False) -> np.ndarray:
    """Validate each number before float coercion; reject ragged/object arrays."""
    if isinstance(values, np.ndarray):
        if values.ndim != 2 or values.shape != shape:
            raise ValueError(f"{name} must have shape {shape}")
        if values.dtype.kind not in "iuf":
            raise TypeError(f"{name} must contain real numbers")
    elif not isinstance(values, (list, tuple)):
        raise TypeError(f"{name} must be a sequence or two-dimensional array")
    if len(values) != shape[0]:
        raise ValueError(f"{name} must have shape {shape}")
    rows = [vector(row, f"{name}[{i}]", nonnegative_only=nonnegative_only)
            for i, row in enumerate(values)]
    if any(len(row) != shape[1] for row in rows):
        raise ValueError(f"{name} must have shape {shape}")
    return immutable_ndarray(np.asarray(rows).reshape(shape))
