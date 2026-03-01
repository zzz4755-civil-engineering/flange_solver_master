"""Re-export GA engine from core.solvers for backward compatibility."""

from core.solvers.ga_engine import (
    GAConfig,
    GAEngine,
    GAResult,
    repair_construction,
)

__all__ = ["GAConfig", "GAEngine", "GAResult", "repair_construction"]
