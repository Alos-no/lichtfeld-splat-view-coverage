from core.scoring import (
    COMBINED_SCORE,
    VIEW_COUNT,
    VIEW_DIRECTION_DIVERSITY,
    VISUALIZATION_MODES,
)


def test_visualization_modes_are_declared():
    assert VISUALIZATION_MODES == (
        VIEW_COUNT,
        VIEW_DIRECTION_DIVERSITY,
        COMBINED_SCORE,
    )
