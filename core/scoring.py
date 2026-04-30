"""Coverage scoring primitives.

The implementation will start here so projection and scoring behavior can be
tested before the panel mutates a live LichtFeld scene.
"""

from dataclasses import dataclass
from typing import Any

VIEW_COUNT = "view_count"
VIEW_DIRECTION_DIVERSITY = "view_direction_diversity"
COMBINED_SCORE = "combined_score"

VISUALIZATION_MODES = (
    VIEW_COUNT,
    VIEW_DIRECTION_DIVERSITY,
    COMBINED_SCORE,
)


@dataclass(frozen=True)
class CoverageSettings:
    """User-tunable scoring settings for a coverage run."""

    target_views: int = 8
    count_weight: float = 0.6
    diversity_weight: float = 0.4
    mode: str = COMBINED_SCORE
    supported_modes: tuple[str, ...] = VISUALIZATION_MODES


@dataclass(frozen=True)
class CameraBatch:
    """Projection inputs copied from an LFS camera node."""

    rotation: Any
    translation: Any
    focal_x: float
    focal_y: float
    width: int
    height: int
    center: Any | None = None
    name: str = ""


@dataclass(frozen=True)
class CoverageScores:
    """Raw and normalized score arrays for a splat batch."""

    view_count: Any
    count_score: Any
    view_direction_diversity: Any
    combined_score: Any

    def for_mode(self, mode: str) -> Any:
        if mode == VIEW_COUNT:
            return self.count_score
        if mode == VIEW_DIRECTION_DIVERSITY:
            return self.view_direction_diversity
        if mode == COMBINED_SCORE:
            return self.combined_score
        raise ValueError(f"Unsupported visualization mode: {mode}")
