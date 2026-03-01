"""Re-export high-rise flange check from core.tall_engine for backward compatibility."""

from core.tall_engine.flange import check_flange_bending

__all__ = ["check_flange_bending"]
