# Feature: Splat View Coverage

## Status: Implementation Ready

## 1. Overview & Requirements

Build an external LichtFeld Studio plugin that diagnoses how well parts of a Gaussian scene were observed during capture/training. The plugin should score scene regions or individual splats using capture evidence such as number of contributing cameras, view direction diversity, parallax/baseline, and optional training/image residuals, then expose the result as an interactive visualization.

Explicit requirements:

- Implement as an LFS plugin first, not a core C++ feature.
- Use LFS source and local plugin APIs as the authoritative implementation reference.
- Identify useful LFS data and API hooks for cameras, gaussians, scene state, rendering, selection, overlays, and Python UI.
- Use one or two public LFS plugins as implementation references, preferring experienced authors such as Shady or Yehe.
- Produce a planning document only; do not implement plugin code in this pass.

Success criteria:

- A user can run the plugin on an open scene and see which splats or regions are weakly observed.
- The first version works without modifying LFS core if the current plugin API exposes enough scene/camera/gaussian data.
- The plan states fallback paths when the plugin API lacks required camera visibility, residual, or color override access.
- The implementation roadmap names concrete files and tests for a future plugin repo.

Scope boundaries:

- No implementation in this planning pass.
- No promise to solve recapture automatically; the plugin is a diagnostic tool.
- Synthetic view generation is out of scope for MVP.
- True per-training-view contribution tracking is out of scope unless LFS already exposes it to plugins.

Initial ambiguity:

- Whether the first plugin should color splats directly, draw an overlay, or export a diagnostic map depends on the public Python API surface.
- Whether residual-based scoring is feasible depends on access to images, cameras, rendered views, and model output from Python.
- Whether voxel scoring or per-splat scoring is preferable depends on available tensor and camera APIs.

## 2. Codebase Analysis - Landscape

Primary plugin architecture:

- Plugins are Python packages under `~/.lichtfeld/plugins/<name>` with `pyproject.toml` and an `on_load()` / `on_unload()` entrypoint. Local docs: `docs/plugin-system.md`, `docs/plugin-dev-workflow.md`, `docs/plugins/getting-started.md`, and `docs/plugins/api-reference.md`.
- The v1 manifest is strict in current docs: `[tool.lichtfeld]` must include `hot_reload`, `plugin_api`, `lichtfeld_version`, and `required_features`. Public reference plugins may still use older fields, so the new plugin should follow the repo-local v1 contract.
- `lf.ui.Panel` is the right UI surface. For this plugin, a hybrid panel is justified because the workflow has settings, progress, histograms, and actions. The built-in example `docs/plugins/examples/full_plugin/` is directly relevant.
- Long-running scoring should follow Shady's plugin pattern: start a background job, keep immutable run settings, update progress/status under a lock, and apply scene mutations back from panel `on_update()` on the UI thread.

Relevant LFS APIs already exposed to plugins:

- Scene and splats: `lf.get_scene()`, `scene.combined_model()`, `scene.training_model()`, `scene.get_nodes()`, `scene.get_active_cameras()`, `scene.set_selection_mask()`, `scene.notify_changed()`, and `SplatData` tensor views in `src/python/stubs/lichtfeld/scene.pyi`.
- Splat attributes: `SplatData.means_raw`, `get_means()`, `get_opacity()`, `get_scaling()`, `get_rotation()`, `get_colors_rgb()`, and `set_colors_rgb()` are enough to compute scores and apply a diagnostic colormap.
- Camera data: `SceneNode.has_camera`, `camera_R`, `camera_T`, `camera_focal_x`, `camera_focal_y`, `camera_width`, `camera_height`, `image_path`, `mask_path`, and `load_mask()` are exposed on scene nodes. `scene.get_active_cameras()` filters enabled training cameras.
- Rendering helpers: `lf.compute_screen_positions(rotation, translation, width, height, fov)` returns `[N, 2]` projected Gaussian positions, and invalid/off-screen values are marked by the renderer with large negative coordinates. `lf.render_view()` can render diagnostic thumbnails or residual previews.
- Color visualization: `lf.colormap(values, "jet")` maps normalized `[N]` tensors to `[N,3]` colors. `SplatData.set_colors_rgb()` writes those colors back into SH0, and `scene.notify_changed()` is required to redraw.
- Selection and overlays: `scene.set_selection_mask(mask)` can select low-confidence splats. `lf.add_draw_handler()` / `ViewportDrawContext.draw_*` can draw a non-destructive overlay if mutating splat color is too invasive.
- Dependencies: `lf.Tensor` supports DLPack, and tests in `tests/python/test_tensor_pytorch_interop.py` cover PyTorch interop. A plugin can depend on `torch` or `numpy`, but MVP should work with `lf.Tensor` + small NumPy reductions to avoid heavy installation.

Existing local examples to reuse:

- `docs/plugins/examples/full_plugin/__init__.py` shows class registration, tool registration, and a capability.
- `docs/plugins/examples/full_plugin/panels/analyzer_panel.py` already filters gaussians by opacity/scale, selects matching gaussians, and uses `scene.set_selection_mask()`.
- `docs/plugins/examples/scene_tools.py` shows scene graph reads, splat tensor access, and selection by tensor mask.

MCP status:

- `.mcp.json` defines a `lichtfeld` bridge through `scripts/lichtfeld_mcp_bridge.py`, and `docs/docs/development/mcp/` documents the discovery-first flow.
- No MCP resources are currently registered in this Codex session, so this plan uses repo docs/source plus public plugin repos.

## 3. Codebase Analysis - Deep Dive

Data path for the MVP:

1. Collect visible splat nodes with `scene.get_nodes(lf.scene.NodeType.SPLAT)` and `scene.is_node_effectively_visible(node.id)`.
2. For each node, read `node.splat_data().get_means()` and apply `node.world_transform` before camera projection. This avoids the `combined_model()` writeback problem for multi-node scenes.
3. Collect cameras from `scene.get_active_cameras()` when training data exists; fall back to every node where `node.has_camera` is true.
4. Project splat centers with raw dataset camera data: `Xc = R @ X + T`, `u = fx * Xc.x / Xc.z + width/2`, `v = fy * Xc.y / Xc.z + height/2`. This matches the pattern in Shady's Densification plugin, which builds `K`, `P`, and camera centers from `node.camera_R`, `node.camera_T`, and focal fields.
5. Count only points with `Xc.z > near`, `0 <= u < width`, and `0 <= v < height`. Optional mask support can sample `node.load_mask()` but should default off until performance is measured.
6. Accumulate per-splat:
   - `view_count`: number of cameras that see the splat center.
   - `view_diversity`: `1 - ||sum(unit(camera_center - point))|| / view_count`; near zero means all evidence came from one direction.
   - `parallax_hint`: use the same view-direction spread as the MVP parallax proxy; true baseline triangulation needs point-track data that splats do not retain.
   - `opacity`: optional display filter from `SplatData.get_opacity()`, not a coverage signal by itself.
7. Normalize into a confidence score in `[0,1]`, then compute an under-observed score as `1 - confidence`.
8. Apply colors per source node with `SplatData.set_colors_rgb(chunk_colors)` and `scene.notify_changed()`.
9. Preserve original colors per node so the plugin can restore them on disable/unload.

Why per-node color writes matter:

- `src/core/scene.cpp` returns the original model for a single visible splat node, but builds `cached_combined_` for multiple visible splat nodes.
- `SplatData.set_colors_rgb()` writes SH0 on the object it receives. If the object is `cached_combined_`, the source nodes are not updated.
- The plugin should only use the combined order for selection/statistics. It should color each node's own `SplatData`.

Useful implementation details from source:

- `src/python/lfs/py_splat_data.cpp` encodes RGB through SH0 using `rgb -> (rgb - 0.5) / SH_C0`. Use `get_colors_rgb()` and `set_colors_rgb()` instead of touching `sh0_raw` directly.
- `src/rendering/rasterizer/rasterization/src/forward.cu` uses `-10000.0` as invalid screen-position sentinel and treats values below `-1000.0` as invalid. If the plugin uses `lf.compute_screen_positions()` later, filter those values.
- `src/python/lfs/py_rendering.cpp` converts visualizer poses to rasterizer cameras for `render_view()` and `compute_screen_positions()`. Scene camera nodes expose raw dataset world-to-camera matrices, so manual projection is simpler for source-camera coverage.
- `src/python/stubs/lichtfeld/io.pyi` exposes `lf.io.save_ply(..., extra_attributes=...)`. A later export feature can write `coverage_score`, `view_count`, and `view_diversity` per Gaussian without changing LFS core.

What is not exposed enough for MVP:

- There is no direct per-Gaussian "which training views contributed" buffer in the public plugin API.
- There is no per-splat residual or per-camera residual buffer exposed to plugins. The training context exposes current/global loss and buffers, not residuals indexed by Gaussian.
- COLMAP `points3D` has track length and reprojection error, but trained splats are not guaranteed to keep a stable mapping to original sparse points after densification and pruning.

Recommended MVP behavior:

- Compute a geometric capture-coverage diagnostic, not a true training-confidence estimate.
- Call it "Coverage" or "Observed From" in UI to avoid implying calibrated uncertainty.
- Include one button to "Select Under-Observed" using the combined score order, and one button to restore original colors.
- Cache the latest score arrays with a scene generation id; recompute when `AppState.scene_generation` changes.

## 4. External Research

Public LFS plugin references:

- Primary reference 1: Shady Gmira's Densification Plugin (`https://github.com/shadygm/Lichtfeld-Densification-Plugin`, HEAD `0dc7aaa9340c3c656e21ec77ee29413d4a860cd4`).
  - The public LFS registry lists it as "Dense initialization plugin" with tags `training densification quality`, by Shady Gmira, compatible with plugin API `>=1,<2`.
  - It is the closest implementation reference because it reads LFS camera nodes directly, supports selected-camera ROI mode, uses parallax/reprojection thresholds, runs a background job, previews/imports results on the UI thread, and calls `scene.notify_changed()`.
  - Files inspected: `panels/densification.py`, `densify.py`, `core/selection.py`, `core/geometry.py`, and `core/pipeline.py`.

- Primary reference 2: Shady Gmira's COLMAP Reconstruction Plugin (`https://github.com/shadygm/Lichtfeld-COLMAP-Plugin`, HEAD `12ac46c21bc6ffa03612a47f44643709e3955b1c`).
  - The public LFS registry lists it as "Run sparse COLMAP SfM reconstruction directly inside LichtFeld Studio" and explicitly mentions quality metrics and progress feedback.
  - It is useful for UI/job structure and for capture-quality metrics: it computes total reconstructed points, mean/median/p90 reprojection error, shows progress/logs, and loads the resulting dataset through `lf.load_file(dataset_dir, is_dataset=True)`.
  - Files inspected: `panels/main_panel.py`, `pyproject.toml`, and `README.md`.

- Secondary reference: Yehe Liu's HY World Mirror 2 plugin (`https://github.com/lyehe/Lichtfeld-HYWorld2-Plugin`, HEAD `acf27625f89ba1a47dc1086647bacd5fa5997ff2`).
  - Useful for direct scene output patterns: `core/direct_output.py` uses `scene.add_splat()`, `scene.add_camera()`, `scene.add_point_cloud()`, `lf.Tensor.from_dlpack()`, `scene.notify_changed()`, and `lf.prepare_training_from_scene()`.
  - Less directly related than Shady's two plugins because it generates scenes rather than diagnosing capture coverage.

Relevant external method notes:

- COLMAP `points3D.txt` stores each 3D point with `ERROR` and a `TRACK[]` list of `(IMAGE_ID, POINT2D_IDX)`, and COLMAP documents the error as reprojection error in pixels after global bundle adjustment. This is useful for a future sparse-point coverage overlay, but not enough to score trained splats directly.
- PUP 3D-GS frames pruning as sensitivity to reconstruction error on training views. That supports the idea that useful confidence needs training-view information, but the MVP should not claim the same because plugin-accessible LFS data does not expose per-Gaussian training residuals.
- Public plugin registry language confirms plugins can extend LFS with panels, operators, tools, overlays, workflow capabilities, isolated dependencies, and compatibility-aware versions.

Implications for this plugin:

- Follow Shady's job/panel pattern rather than a one-shot blocking operator.
- Use LFS camera nodes and scene tensors directly; avoid requiring users to reselect dataset folders.
- Keep the first scoring model geometric and explainable.
- Defer residual-based confidence unless a later LFS API exposes per-camera rendered-vs-ground-truth errors or per-Gaussian training contribution.

## 5. Design Decisions

### Decision 1: Build a panel-driven diagnostic plugin, not a core feature

Recommendation: create an external Python plugin with one `lf.ui.Panel`, one background scoring job, and optional scene color/selection actions.

Options considered:

| Option | Pros | Cons | Recommendation |
| --- | --- | --- | --- |
| External plugin | Fast iteration, isolated dependencies, matches MrNeRF's suggestion, no LFS core rebuild | Limited to exposed Python APIs | Use for MVP |
| Core C++ feature | Could access renderer internals and training buffers | Higher review burden, less portable, slower iteration | Defer until the plugin proves useful |
| Pure overlay only | Non-destructive and easy to disable | Harder to inspect individual splats and export scores | Support later as optional mode |

### Decision 2: Score per splat first, voxel aggregation second

Recommendation: compute per-splat scores and optionally aggregate them into voxel statistics for histograms or selection.

Per-splat scoring fits the current API because `SplatData.get_means()`, `SplatData.set_colors_rgb()`, and `scene.set_selection_mask()` already operate on Gaussian tensors. Voxel scoring can hide thin geometry and needs extra decisions about voxel size, so it should be an analysis view built from the per-splat scores.

### Decision 3: Use geometric coverage for MVP

Recommendation: MVP score should combine camera visibility count, view-direction diversity, and a simple parallax/baseline proxy.

Residual-based confidence should be deferred because current plugin APIs do not expose per-Gaussian residuals or the set of training images that contributed to each splat. A future version can add residual previews by rendering selected cameras with `lf.render_view()` and comparing them to `SceneNode.image_path`, but that will be camera/image-level evidence rather than direct per-splat residuals.

Proposed MVP score:

```text
count_score = clamp(log1p(view_count) / log1p(target_views), 0, 1)
diversity_score = 1 - norm(sum(view_dirs)) / max(view_count, 1)
confidence = count_weight * count_score + diversity_weight * diversity_score
under_observed = 1 - confidence
```

Default weights: `count_weight = 0.6`, `diversity_weight = 0.4`, `target_views = 8`. These should be UI controls because indoor object scans and outdoor scenes need different thresholds.

Visualization modes:

| Mode | Per-splat value | Color meaning | Best use |
| --- | --- | --- | --- |
| `view_count` | `count_score = clamp(log1p(view_count) / log1p(target_views), 0, 1)` | Low color means seen by too few cameras; high color means enough camera hits | Find holes, occluded backsides, and areas captured by too few photos |
| `view_direction_diversity` | `diversity_score = 1 - norm(sum(view_dirs)) / max(view_count, 1)` | Low color means all cameras saw the splat from similar directions; high color means cameras surround it more evenly | Find one-sided capture and weak geometry constraints |
| `combined_score` | weighted score from count and diversity | Low color means under-observed by either too few views or too little angular spread | Default mode for capture-quality diagnosis |

The UI should show the same colormap scale for all modes: red/yellow for weak coverage and blue/green for stronger coverage, with an optional invert toggle if users prefer heatmap semantics. The histogram and "Select Under-Observed" threshold should operate on whichever mode is currently active.

### Decision 4: Mutate colors with explicit restore

Recommendation: score first, then require an explicit "Apply Colors" action that calls `SplatData.set_colors_rgb()` per source splat node while caching original colors in memory until restore/unload.

This gives users the immediate "color the splats with that" workflow from the original idea. The plugin should also expose "Select Under-Observed" so users can inspect or edit weak regions without permanently saving diagnostic colors.

### Decision 5: Use active training cameras by default

Recommendation: use `scene.get_active_cameras()` by default and provide an "All Cameras" toggle that falls back to every camera node with `has_camera`.

Active cameras are the best default because they match the dataset/training view set that produced the current scene. The all-camera mode is useful for imported or disabled camera nodes, but it should be opt-in because it can make coverage look stronger than the actual training evidence.

### Decision 6: Keep v1 per-splat and defer voxel/export extras

Recommendation: v1 should stay per-splat with histogram/statistics only; voxel aggregation and CSV/PLY export should be follow-up features.

Per-splat scoring is enough to validate the diagnostic value and keeps the first repo focused. Voxel aggregation and export are useful once the scoring arrays and UI are stable.

### Decision 7: Follow Shady's job/panel pattern

Recommendation: copy the structure, not the code, from Shady's Densification and COLMAP plugins: a panel owns UI state, starts a background job, polls status/progress, and applies scene mutations from panel update callbacks.

This avoids blocking LFS while projecting millions of splats across cameras. It also matches the existing plugin ecosystem better than a blocking operator.

## 6. Implementation Plan

Target GitHub repo name: `lichtfeld-splat-view-coverage`.

Local workspace: `P:\Leisure\LFS\Plugins\coverage_confidence`.

Actual plugin layout is the LFS root plugin layout:

```text
coverage_confidence/
  __init__.py
  pyproject.toml
  AGENTS.md
  FEAT-coverage-confidence-plugin.md
  core/
    scoring.py
    scene_access.py
    jobs.py
    colors.py
  panels/
    coverage_panel.py
    coverage_panel.rml
    coverage_panel.rcss
  tests/
    test_scoring_modes.py
```

### TDD Execution Protocol

Every implementation step below must use this sequence:

```text
1. Red: add or update the smallest test that specifies the behavior.
2. Run the targeted test and confirm it fails for the expected reason.
3. Green: implement the smallest complete code change that makes that test pass.
4. Run the targeted test and confirm it passes.
5. Refactor: clean up duplication or naming without changing behavior.
6. Run `python -m pytest -q` before marking the step complete.
```

Record the result under the step before checking it off:

```text
TDD record:
- Red: <command + failure summary>
- Green: <command + passing summary>
- Refactor: <summary or "none">
```

No production scoring, projection, scene extraction, color, job, selection, or panel behavior should be implemented before the failing test for that behavior has been written and observed failing. Documentation-only edits and manual LFS validation are the only exceptions.

### Step 0: Baseline Workspace

- [x] Clone `git@github.com:Alos-no/lichtfeld-splat-view-coverage.git` into `P:\Leisure\LFS\Plugins\coverage_confidence`.
- [x] Add root LFS plugin scaffold with `pyproject.toml`, `__init__.py`, `panels/`, `core/`, and `tests/`.
- [x] Add discovery junction from `C:\Users\Alexis\.lichtfeld\plugins\coverage_confidence` to the P-drive workspace.
- [x] Add `AGENTS.md`, README, Pyright config, and initial scoring-mode smoke test.
- [x] Commit the scaffold before feature work:
  ```powershell
  git add .
  git commit -m "Scaffold Splat View Coverage plugin"
  git push origin main
  ```

### Step 1: Lock Down Pure Scoring Types

- [x] TDD Red: add failing settings/result tests before editing `core/scoring.py`.
- [x] Create immutable settings/result types in `core/scoring.py`:
  - `CoverageSettings`
  - `CameraBatch`
  - `CoverageScores`
- [x] Add tests in `tests/test_scoring.py` for default settings:
  - `target_views == 8`
  - count weight `0.6`
  - diversity weight `0.4`
  - supported modes are `view_count`, `view_direction_diversity`, `combined_score`
- [x] Keep this module free of `lichtfeld` imports so it can run in normal `pytest`.

TDD record:

- Red: `python -m pytest -q tests\test_scoring.py tests\test_scoring_modes.py` failed with `ImportError: cannot import name 'CameraBatch' from 'core.scoring'`.
- Green: `python -m pytest -q tests\test_scoring.py tests\test_scoring_modes.py` passed with `6 passed`.
- Refactor: none.

Done gate: `python -m pytest -q tests\test_scoring.py tests\test_scoring_modes.py`.

### Step 2: Implement Projection With Tests First

- [ ] TDD Red: add failing tests in `tests/test_projection.py` for:
  - point centered in front of the camera projects to image center
  - point behind the camera is invalid
  - point outside image bounds is invalid
  - focal length changes projected pixel offset as expected
- [ ] Implement `project_points(camera, points_world)` in `core/scoring.py`.
- [ ] Use dataset camera convention from the LFS plan: `Xc = R @ X + T`, then pixel projection with `fx`, `fy`, width, and height.

Done gate: projection tests pass and expected pixel values use exact values or tight numeric tolerances.

### Step 3: Implement View Count

- [ ] TDD Red: add failing tests where known points are visible to `0`, `1`, and multiple cameras.
- [ ] Implement `compute_view_counts(cameras, points_world, chunk_size=...)`.
- [ ] Count only points with positive depth and in-bounds pixels.
- [ ] Return both raw `view_count` and normalized `count_score`.

Done gate: view-count tests pass and `count_score` clamps to `[0, 1]`.

### Step 4: Implement View-Direction Diversity

- [ ] TDD Red: add failing tests proving:
  - one-sided camera directions produce low diversity
  - opposing cameras produce higher diversity
  - zero visible views produce diversity `0`
- [ ] Implement view direction accumulation from camera center to splat position.
- [ ] Use `1 - norm(sum(view_dirs)) / max(view_count, 1)` for `view_direction_diversity`.

Done gate: same `view_count` but better angular spread produces higher diversity.

### Step 5: Implement Combined Score And Mode Selection

- [ ] TDD Red: add failing tests for weighted combined score.
- [ ] TDD Red: add tests for active visualization value selection by mode.
- [ ] Implement:
  - `combined_score = count_weight * count_score + diversity_weight * diversity_score`
  - `under_observed = 1 - active_score`
- [ ] Keep `combined_score` as the default panel mode.

Done gate: mode selection returns the expected array for all three modes.

### Step 6: Add Chunking Equivalence

- [ ] TDD Red: add tests comparing full scoring to chunked scoring for points and cameras.
- [ ] Implement splat chunking first.
- [ ] Add camera chunking only if memory pressure requires it.
- [ ] Ensure chunked and unchunked outputs are identical within numeric tolerance.

Done gate: chunking tests pass for uneven chunk sizes.

### Step 7: Implement LFS Scene Extraction Boundary

- [ ] TDD Red: add fake-object tests before implementing each scene extraction helper.
- [ ] Implement `core/scene_access.py` with small adapter functions:
  - `get_visible_splat_nodes(scene)`
  - `extract_splat_points(node)`
  - `extract_active_cameras(scene)`
  - `extract_all_cameras(scene)`
- [ ] Keep LFS-specific imports in this boundary module, not in pure scoring tests.
- [ ] Add fake-object tests for scene extraction without launching LFS.
- [ ] Apply `node.world_transform` before scoring.

Done gate: fake-scene tests cover visible/hidden splat nodes, active-camera default, and all-camera fallback.

### Step 8: Implement Color Cache And Restore

- [ ] TDD Red: add fake `SplatData` tests before implementing color helpers.
- [ ] Implement `core/colors.py` helpers:
  - cache original per-node RGB
  - map active score to colors
  - apply colors per source node
  - restore colors per source node
- [ ] Add fake `SplatData` tests proving colors are applied to source nodes only.
- [ ] Do not color `scene.combined_model()`.

Done gate: tests prove original colors survive apply/restore.

### Step 9: Add Background Job Wrapper

- [ ] TDD Red: add job lifecycle tests before implementing the job wrapper.
- [ ] Implement `core/jobs.py` with a small scoring job object:
  - immutable settings snapshot
  - progress fields
  - cancellation flag
  - result/error fields
- [ ] Keep scene mutations out of the worker thread.
- [ ] Follow Shady plugin pattern: worker computes, panel applies results.

Done gate: job tests cover success, failure, and cancellation state.

### Step 10: Wire Panel Controls

- [ ] TDD Red: add panel-state tests with fake dependencies before wiring controls.
- [ ] Update `panels/coverage_panel.py` with controls for:
  - mode
  - target views
  - count/diversity weights
  - threshold
  - active cameras vs all cameras
  - score/run/cancel
  - apply colors
  - restore colors
  - select under-observed
- [ ] Display metrics after scoring:
  - splats scored
  - cameras used
  - skipped cameras
  - percent under threshold
  - p10/p50/p90 active score
  - elapsed time
- [ ] Keep scoring and color application separate.

Done gate: panel imports inside LFS, validator passes, and no action mutates scene before explicit apply.

### Step 11: Selection Mask

- [ ] TDD Red: add mask construction tests before wiring LFS selection.
- [ ] Implement "Select Under-Observed" using the active mode threshold.
- [ ] Verify ordering for scene-level mask construction.
- [ ] If combined ordering is ambiguous, select per-node only after confirming LFS selection mask supports that path; otherwise defer selection and document the blocker.

Done gate: manual LFS test selects the same splats that are colored weak in the active mode.

### Step 12: Manual LFS Validation

- [ ] Load plugin in LFS:
  ```python
  import lichtfeld as lf
  lf.plugins.discover()
  lf.plugins.load("coverage_confidence")
  ```
- [ ] Test with a scene that has active cameras and one visible splat node.
- [ ] Test with a scene that has multiple visible splat nodes.
- [ ] Verify score, apply colors, restore colors, reload plugin, and unload plugin.
- [ ] Record any camera convention mismatch in this FEAT doc before continuing.

Done gate: LFS viewport updates after `scene.notify_changed()` and restore returns original colors.

### Step 13: Documentation And First Release Commit

- [ ] Update README with install/use steps and screenshots only after the panel works.
- [ ] Update this FEAT doc with completed steps and any changed decisions.
- [ ] Confirm every completed implementation step includes a TDD record.
- [ ] Run:
  ```powershell
  python -m pytest -q
  python -m compileall -q .
  ```
- [ ] Run LFS validator from AGENTS.md.
- [ ] Commit and push:
  ```powershell
  git add .
  git commit -m "Implement splat view coverage MVP"
  git push origin main
  ```

## 7. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Score is mistaken for true model confidence | Medium | Medium | Name UI "Coverage" and show component metrics separately |
| Camera projection convention mismatch | Medium | High | Reuse Shady's camera extraction pattern and validate against simple known camera setups |
| Multi-node scenes get colored incorrectly | Medium | High | Never color `scene.combined_model()`; color each source node's `SplatData` |
| Large scenes are slow or memory-heavy | High | Medium | Batch splats and cameras, show progress, and allow cancellation |
| Original colors are lost | Low | High | Cache colors before first apply, restore on unload, and warn before recompute if colors changed |
| Residual scoring is requested early | Medium | Medium | Keep it out of MVP and document exact missing API: per-Gaussian residual/contribution |
| Masks and image dimensions vary | Medium | Low | Make mask use optional and report skipped cameras/masks |
| Plugin API changes before release | Low | Medium | Follow repo-local v1 manifest and avoid relying on undocumented internals |

## 8. Open Questions

1. What default threshold should mark a splat as under-observed: low `view_count`, low combined `confidence`, or either condition?
2. Should the default colormap read as weak-to-strong coverage, or should it use an inverted heatmap where hot colors mean danger?
3. What initial `target_views` value should ship for common LFS captures: `6`, `8`, or user-configured only?

## References

- LFS plugin registry: https://lichtfeld.io/plugins/
- LFS plugin system docs: `docs/plugin-system.md`
- LFS plugin development workflow: `docs/plugin-dev-workflow.md`
- LFS plugin getting started: `docs/plugins/getting-started.md`
- LFS plugin API reference: `docs/plugins/api-reference.md`
- Full plugin example: `docs/plugins/examples/full_plugin/`
- Scene tools example: `docs/plugins/examples/scene_tools.py`
- Python scene stubs: `src/python/stubs/lichtfeld/scene.pyi`
- Python rendering stubs: `src/python/stubs/lichtfeld/__init__.pyi`
- Splat color bindings: `src/python/lfs/py_splat_data.cpp`
- Combined model behavior: `src/core/scene.cpp`
- Rendering bindings: `src/python/lfs/py_rendering.cpp`
- Coordinate conventions: `src/rendering/include/rendering/coordinate_conventions.hpp`
- Rasterizer screen-position sentinel: `src/rendering/rasterizer/rasterization/src/forward.cu`
- Shady Gmira Densification Plugin: https://github.com/shadygm/Lichtfeld-Densification-Plugin
- Shady Gmira COLMAP Plugin: https://github.com/shadygm/Lichtfeld-COLMAP-Plugin
- Yehe Liu HY World Mirror 2 Plugin: https://github.com/lyehe/Lichtfeld-HYWorld2-Plugin
- COLMAP output format: https://colmap.github.io/legacy/3.12/format.html
- PUP 3D-GS paper page: https://pup3dgs.github.io/
