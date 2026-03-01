"""Re-export high-rise stiffener check from core.tall_engine for backward compatibility."""

from core.tall_engine.stiffener import check_stiffener_weld

__all__ = ["check_stiffener_weld"]
