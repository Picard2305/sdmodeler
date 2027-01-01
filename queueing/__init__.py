"""Additive public API for deterministic fluid queueing."""
from ._inputs import ArrayLike
from .capacity import (
    Capacity, CapacityKind, DurationSourceKind, RunIdentity, ServiceDurationRun,
    configured_capacity, estimate_service_capacity,
)
from .reflected import (
    ArrivalKind, ForecastResult, StepResult, reflected_queue_step, simulate_reflected_queue,
)
from .validation import (
    ConservationAudit, Diagnostic, DiagnosticStatus, Eligibility, EvaluationPlan,
    EvaluationResult, EvaluationStatus, PredictionFailure, QueueMetrics, ReasonCode,
    RecoverySpec, TrainingScale, TrainingSeries, Trajectory, audit_fluid_conservation,
    evaluate_queue_trajectory, fit_training_scale,
)

from .network import NetworkForecastResult, simulate_reflected_network
from ._network_solver import NetworkNumericalError
from .network_validation import NetworkConservationAudit, audit_network_conservation

__all__ = [
    "ArrayLike", "Capacity", "CapacityKind", "DurationSourceKind", "RunIdentity",
    "ServiceDurationRun", "configured_capacity", "estimate_service_capacity",
    "ArrivalKind", "ForecastResult", "StepResult", "reflected_queue_step",
    "simulate_reflected_queue", "ConservationAudit", "Diagnostic", "DiagnosticStatus",
    "Eligibility", "EvaluationPlan", "EvaluationResult", "EvaluationStatus",
    "PredictionFailure", "QueueMetrics", "ReasonCode", "RecoverySpec", "TrainingScale",
    "TrainingSeries", "Trajectory", "audit_fluid_conservation", "evaluate_queue_trajectory",
    "fit_training_scale",
    "NetworkForecastResult", "simulate_reflected_network", "NetworkNumericalError",
    "NetworkConservationAudit", "audit_network_conservation",
]
