"""Re-export sampling from core.solvers for backward compatibility."""

from core.solvers.sampling import (
    SamplingRules,
    InitialSampler,
    _is_high_strength_bolt,
)

__all__ = ["SamplingRules", "InitialSampler", "_is_high_strength_bolt"]
