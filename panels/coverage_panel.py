"""Main panel for the Splat View Coverage plugin."""

from pathlib import Path

import lichtfeld as lf


class CoveragePanel(lf.ui.Panel):
    """Panel shell for coverage scoring and visualization."""

    id = "coverage_confidence.coverage_panel"
    label = "Splat View Coverage"
    space = lf.ui.PanelSpace.MAIN_PANEL_TAB
    order = 100
    template = str(Path(__file__).resolve().with_name("coverage_panel.rml"))

    def __init__(self):
        self.mode = "combined_score"
        self.target_views = 8
        self.use_all_cameras = False
        self.threshold = 0.35

    def draw(self, ui):
        ui.heading("Splat View Coverage")
        ui.text_disabled("Geometric capture coverage diagnostic for Gaussian splats.")

        ui.separator()
        ui.label(f"Mode: {self.mode}")
        ui.label(f"Target views: {self.target_views}")
        ui.label(f"Camera source: {'all cameras' if self.use_all_cameras else 'active cameras'}")
        ui.label(f"Threshold: {self.threshold:.2f}")

        ui.separator()
        ui.text_disabled("Scoring engine and scene writes will be added next.")
