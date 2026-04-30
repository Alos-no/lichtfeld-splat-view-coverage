from dataclasses import FrozenInstanceError

import pytest

from core.scoring import (
    COMBINED_SCORE,
    VIEW_COUNT,
    VIEW_DIRECTION_DIVERSITY,
    VISUALIZATION_MODES,
    CameraBatch,
    CoverageScores,
    CoverageSettings,
)


def test_default_coverage_settings_match_mvp_plan():
    settings = CoverageSettings()

    assert settings.target_views == 8
    assert settings.count_weight == pytest.approx(0.6)
    assert settings.diversity_weight == pytest.approx(0.4)
    assert settings.mode == COMBINED_SCORE
    assert settings.supported_modes == VISUALIZATION_MODES


def test_coverage_settings_are_immutable():
    settings = CoverageSettings()

    with pytest.raises(FrozenInstanceError):
        settings.target_views = 12


def test_camera_batch_stores_projection_inputs():
    camera = CameraBatch(
        rotation=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        translation=(0.0, 0.0, 0.0),
        focal_x=500.0,
        focal_y=500.0,
        width=1000,
        height=800,
        center=(0.0, 0.0, 0.0),
        name="cam_001",
    )

    assert camera.focal_x == pytest.approx(500.0)
    assert camera.focal_y == pytest.approx(500.0)
    assert camera.width == 1000
    assert camera.height == 800
    assert camera.center == (0.0, 0.0, 0.0)
    assert camera.name == "cam_001"


def test_coverage_scores_keep_raw_and_normalized_values():
    scores = CoverageScores(
        view_count=(0, 2, 8),
        count_score=(0.0, 0.5, 1.0),
        view_direction_diversity=(0.0, 0.25, 0.75),
        combined_score=(0.0, 0.4, 0.9),
    )

    assert scores.for_mode(VIEW_COUNT) == (0.0, 0.5, 1.0)
    assert scores.for_mode(VIEW_DIRECTION_DIVERSITY) == (0.0, 0.25, 0.75)
    assert scores.for_mode(COMBINED_SCORE) == (0.0, 0.4, 0.9)


def test_coverage_scores_reject_unknown_mode():
    scores = CoverageScores(
        view_count=(),
        count_score=(),
        view_direction_diversity=(),
        combined_score=(),
    )

    with pytest.raises(ValueError, match="Unsupported visualization mode"):
        scores.for_mode("bad_mode")
