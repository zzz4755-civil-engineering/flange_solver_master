"""Re-export DE engine from core.solvers for backward compatibility."""

from core.solvers.de_engine import (
    DEConfig,
    DEEngine,
    get_bounds,
    design_vars_to_vec,
    vec_to_design_vars,
)

__all__ = ["DEConfig", "DEEngine", "get_bounds", "design_vars_to_vec", "vec_to_design_vars"]
