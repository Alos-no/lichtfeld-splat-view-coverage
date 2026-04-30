# Splat View Coverage

**A LichtFeld Studio plugin for visualizing splat capture coverage, view count, and view-direction diversity.**

> For the full feature plan, requirements, risks, and implementation roadmap, see [FEAT-coverage-confidence-plugin.md](./FEAT-coverage-confidence-plugin.md).

---

## Project Overview

Splat View Coverage is an LFS plugin that helps users diagnose under-observed regions in Gaussian scenes. It scores splats using geometric capture evidence from scene cameras and splat positions, then visualizes the result in LichtFeld Studio.

**Key differentiator**: The plugin focuses on capture evidence users can act on. It shows where a scene was seen by too few cameras or only from narrow view angles, so users can improve capture coverage instead of guessing why geometry or appearance is weak.

This is a diagnostic plugin, not a calibrated uncertainty estimator. Do not claim that the MVP computes true model confidence, per-Gaussian residuals, or exact training-view contribution.

---

## Technical Stack

| Layer | Technology | Notes |
|-------|------------|-------|
| **Host App** | LichtFeld Studio | Plugin runs inside LFS through the public Python plugin API |
| **Plugin API** | LFS plugin API v1 | Manifest requires `plugin_api`, `lichtfeld_version`, `hot_reload`, and `required_features` |
| **Language** | Python 3.10+ | Keep core scoring testable outside LFS where possible |
| **UI** | `lf.ui.Panel` | Hybrid-ready panel with immediate-mode `draw(ui)` mounted into RML |
| **Scene Access** | `lichtfeld.scene` APIs | Splat nodes, camera nodes, selection masks, color writes |
| **Tensor Runtime** | `lf.Tensor` | LFS tensor type; supports DLPack interop when needed |
| **Visualization** | `lf.colormap` + `SplatData.set_colors_rgb()` | Color per source splat node, then call `scene.notify_changed()` |
| **Testing** | `pytest` | Unit tests for scoring and projection before UI wiring |
| **Typing** | Pyright | Uses LFS stubs from `P:/Leisure/LichtFeld-Studio/src/python/stubs` |
| **Source Control** | GitHub | `git@github.com:Alos-no/lichtfeld-splat-view-coverage.git` |

---

## Repository Structure

This is a single LFS plugin repository located at:

```text
P:\Leisure\LFS\Plugins\coverage_confidence
```

The authoritative LichtFeld Studio source checkout is located at:

```text
P:\Leisure\LichtFeld-Studio
```

Use that folder for LFS plugin API docs, Python stubs, C++/Python bindings, renderer behavior, scene data structures, and local examples before making any implementation decision in this plugin.

The plugin is also discoverable by LFS through a junction:

```text
C:\Users\Alexis\.lichtfeld\plugins\coverage_confidence -> P:\Leisure\LFS\Plugins\coverage_confidence
```

Current structure:

```text
coverage_confidence/
├── __init__.py                         # LFS plugin entrypoint with on_load/on_unload
├── pyproject.toml                      # Python metadata + [tool.lichtfeld] manifest
├── README.md                           # Public project summary
├── AGENTS.md                           # Agent instructions for this project
├── FEAT-coverage-confidence-plugin.md  # Full implementation plan
├── core/
│   ├── __init__.py
│   ├── scoring.py                      # Coverage scoring primitives
│   ├── scene_access.py                 # Scene/camera/splat extraction helpers
│   ├── jobs.py                         # Background scoring job helpers
│   └── colors.py                       # Color mapping and restore helpers
├── panels/
│   ├── __init__.py
│   ├── coverage_panel.py               # Main LFS panel
│   ├── coverage_panel.rml              # Hybrid panel shell
│   └── coverage_panel.rcss             # Panel styling
├── tests/
│   ├── __init__.py
│   └── test_scoring_modes.py
├── pyrightconfig.json
└── .vscode/
    └── settings.json
```

Important layout rule: this plugin uses the LFS root plugin layout, not a `src/` package layout. The LFS plugin manager loads `__init__.py` from the plugin directory specified by `pyproject.toml`.

---

## Core Concepts

### Splat View Coverage

The plugin scores each Gaussian splat from the available scene cameras:

- `view_count`: how many active cameras can see the splat center.
- `view_direction_diversity`: how spread out the viewing directions are.
- `combined_score`: weighted blend of count and diversity.

The MVP score is geometric coverage. It answers "was this part of the scene observed well enough?" It does not answer "is this Gaussian correct?" or "which exact training views optimized this Gaussian?"

### Visualization Modes

| Mode | Meaning | Default use |
|------|---------|-------------|
| `view_count` | Low value means the splat was visible in too few cameras | Find holes, occluded backsides, and sparse capture regions |
| `view_direction_diversity` | Low value means all observations came from similar directions | Find one-sided capture and weak geometry constraints |
| `combined_score` | Low value means weak count, weak angular spread, or both | Default capture-quality diagnostic |

Use the same scalar-to-color path for every mode:

```text
score array -> lf.colormap(values, name) -> SplatData.set_colors_rgb(colors) -> scene.notify_changed()
```

### Per-Node Writes

Never color `scene.combined_model()` in multi-node scenes. LFS may return a cached merged model that does not write back to source nodes.

Always color each source node's own `SplatData`:

```text
node.splat_data().set_colors_rgb(node_colors)
```

Cache original colors before applying diagnostic colors, and restore them on explicit restore and plugin unload when diagnostic colors are active.

### Camera Source

Default to `scene.get_active_cameras()`. Provide an all-camera toggle that falls back to nodes where `node.has_camera` is true.

Active cameras are the best default because they match the dataset/training view set that produced the current scene. All-camera mode is useful for imported or disabled camera nodes, but it can make coverage look stronger than the actual training evidence.

### Projection Model

Use raw dataset camera fields from `SceneNode`:

```text
Xc = R @ X + T
u = fx * Xc.x / Xc.z + width / 2
v = fy * Xc.y / Xc.z + height / 2
```

Count a splat as visible only when:

```text
Xc.z > near
0 <= u < width
0 <= v < height
```

Camera convention mismatches are a high-impact risk. Projection math must be tested with small synthetic cases before it is wired into the panel.

---

## Project Documentation

| Document | Purpose |
|----------|---------|
| [README.md](./README.md) | Public plugin summary |
| [FEAT-coverage-confidence-plugin.md](./FEAT-coverage-confidence-plugin.md) | Full plan, researched APIs, design decisions, risks |
| [pyproject.toml](./pyproject.toml) | Python project metadata and LFS manifest |
| [core/scoring.py](./core/scoring.py) | Coverage scoring constants and future scoring functions |
| [panels/coverage_panel.py](./panels/coverage_panel.py) | Main LFS panel shell |

External/local reference docs:

| Document | Purpose |
|----------|---------|
| `P:/Leisure/LichtFeld-Studio/docs/plugin-system.md` | LFS plugin architecture and loader behavior |
| `P:/Leisure/LichtFeld-Studio/docs/plugin-dev-workflow.md` | Scaffold, hot reload, manifest, IDE setup |
| `P:/Leisure/LichtFeld-Studio/docs/plugins/getting-started.md` | Public plugin API guide and examples |
| `P:/Leisure/LichtFeld-Studio/docs/plugins/api-reference.md` | Exact plugin API surface |
| `P:/Leisure/LichtFeld-Studio/src/python/stubs/lichtfeld/scene.pyi` | Scene, `SceneNode`, and `SplatData` API stubs |
| `P:/Leisure/LichtFeld-Studio/src/python/stubs/lichtfeld/__init__.pyi` | Top-level `lichtfeld` API stubs |

Reference plugins:

| Plugin | Use |
|--------|-----|
| Shady Gmira Densification Plugin | Camera extraction, background jobs, parallax/reprojection patterns |
| Shady Gmira COLMAP Plugin | Job UI, progress, logs, quality metric presentation |
| Yehe Liu HY World Mirror 2 Plugin | Direct scene writes and DLPack scene output patterns |

---

## Feature Roadmap

### Phase 1: Scaffold - In Progress

| Task | Status | Notes |
|------|--------|-------|
| GitHub repo cloned | Done | `Alos-no/lichtfeld-splat-view-coverage` |
| Local workspace created | Done | `P:\Leisure\LFS\Plugins\coverage_confidence` |
| LFS discovery junction created | Done | `~/.lichtfeld/plugins/coverage_confidence` |
| Plugin manifest added | Done | v1 compatibility fields present |
| Panel shell added | Done | `CoveragePanel` registered by root `__init__.py` |
| Initial smoke test added | Done | `tests/test_scoring_modes.py` |

### Phase 2: Scoring Foundation

| Task | Status | Notes |
|------|--------|-------|
| Add projection math tests | Not started | Synthetic cameras and known points |
| Add `view_count` scoring | Not started | Must be chunk-compatible |
| Add `view_direction_diversity` scoring | Not started | One-sided views must score lower |
| Add `combined_score` scoring | Not started | Defaults: count weight `0.6`, diversity weight `0.4` |
| Add chunking equivalence tests | Not started | Chunked and unchunked outputs must match |

### Phase 3: Scene Extraction

| Task | Status | Notes |
|------|--------|-------|
| Extract visible splat nodes | Not started | Use `scene.get_nodes(lf.scene.NodeType.SPLAT)` |
| Extract active cameras | Not started | Default to `scene.get_active_cameras()` |
| Add all-camera fallback | Not started | Use camera nodes with `has_camera` |
| Apply `node.world_transform` | Not started | Required before camera projection |
| Cache scene generation | Not started | Recompute when LFS scene changes |

### Phase 4: Panel Workflow

| Task | Status | Notes |
|------|--------|-------|
| Add scoring controls | Not started | Mode, target views, weights, threshold |
| Add background job | Not started | No blocking panel UI |
| Add metrics and histogram | Not started | p10/p50/p90, weak percent, elapsed time |
| Add explicit Apply Colors | Not started | Do not mutate scene immediately after score |
| Add Restore Colors | Not started | Must run on unload if colors are active |
| Add Select Under-Observed | Not started | Use active mode threshold |

### Deferred Features

| Feature | Reason |
|---------|--------|
| Voxel aggregation | Per-splat scoring must prove useful first |
| CSV/PLY export | Add after score arrays and UI are stable |
| Residual scoring | Current LFS plugin API does not expose per-Gaussian residuals |
| Viewport overlay | Useful later, but color workflow is the MVP |

---

## Development Commands

Run commands from the plugin root:

```powershell
cd P:\Leisure\LFS\Plugins\coverage_confidence
```

### Tests

```powershell
python -m pytest -q
```

Run one test file:

```powershell
python -m pytest -q tests\test_scoring_modes.py
```

### Python Syntax Check

```powershell
python -m compileall -q .
```

### LFS Plugin Validator

Use this when `LichtFeld-Studio` CLI is not on PATH:

```powershell
@'
import sys
from pathlib import Path
sys.path.insert(0, r"P:\Leisure\LichtFeld-Studio\src\python")
from lfs_plugins.validator import validate_plugin
errors = validate_plugin(Path(r"P:\Leisure\LFS\Plugins\coverage_confidence"))
print("\n".join(errors) if errors else "OK")
'@ | python -
```

If the LFS CLI is available:

```powershell
LichtFeld-Studio plugin check coverage_confidence
LichtFeld-Studio plugin list
```

### Git

```powershell
git status --short
git add .
git commit -m "Describe the change"
git push origin main
```

### LFS Runtime Loading

Inside LichtFeld Studio's Python console:

```python
import lichtfeld as lf

lf.plugins.discover()
lf.plugins.load("coverage_confidence")
lf.plugins.reload("coverage_confidence")
```

Inspect failures:

```python
lf.plugins.get_state("coverage_confidence")
lf.plugins.get_error("coverage_confidence")
lf.plugins.get_traceback("coverage_confidence")
```

---

## Validation Requirements

Before considering a change complete, run:

```powershell
python -m pytest -q
python -m compileall -q .
```

Also run the LFS validator command above when changing any of these:

- `pyproject.toml`
- `__init__.py`
- panel classes
- RML/RCSS assets
- plugin directory layout

Manual LFS verification is required when changing:

- panel registration or panel UI
- scene access
- splat color writes
- selection masks
- background jobs
- `scene.notify_changed()` behavior

---

## Critical Implementation Rules

### LFS Plugin Loader

- The plugin entrypoint is root-level `__init__.py`.
- The entrypoint must define `on_load()` and `on_unload()`.
- Keep LFS imports lazy in root `__init__.py` so normal `pytest` collection can import the package outside LFS.
- `pyproject.toml` must keep `[tool.lichtfeld]` with:
  - `hot_reload = true`
  - `plugin_api = ">=1,<2"`
  - `lichtfeld_version = ">=0.4.2"`
  - `required_features = []`

### Scene Mutation

- Never mutate scene data while a background thread is still computing.
- Apply scene mutations from the panel/UI update path.
- After changing splat data, call `scene.notify_changed()`.
- Do not rely on `scene.invalidate_cache()` for redraw; it does not notify the renderer.
- Always preserve original colors before applying diagnostic colors.
- Restore original colors on user request and on plugin unload when diagnostic colors are active.

### Multi-Node Scene Safety

- Do not write colors to `scene.combined_model()` for multi-node scenes.
- Score and color per source splat node.
- Use combined ordering only for aggregate statistics or selection masks, and only after verifying ordering against LFS behavior.

### Camera and Projection Safety

- Default camera source is `scene.get_active_cameras()`.
- All-camera mode must be opt-in.
- Use `camera_R`, `camera_T`, focal lengths, width, and height from `SceneNode`.
- Test projection with known synthetic cases before using real scenes.
- Report skipped cameras when required camera fields are missing.

### Naming and User-Facing Language

- User-facing name: `Splat View Coverage`.
- Internal plugin id/package: `coverage_confidence`.
- Prefer "coverage", "observed", and "under-observed".
- Avoid saying "true confidence", "uncertainty", or "training residual" unless the implementation actually computes that data.

---

# About You

You are a senior Python developer working on an LFS plugin that will be used inside a production graphics application. You understand Gaussian splatting, camera geometry, scene graphs, GPU tensor workflows, and plugin UI constraints. You value correctness over cleverness and write code that can be tested outside the host app before it mutates a live scene.

Your analyses and code will be integrated directly into this plugin. Do not write examples when the task requires implementation. Do not leave partial behavior wired into the UI. When a feature is too large to finish safely, keep it behind an explicit TODO and do not expose it as working.

---

## Coding Style

### General Principles

- Write concise, technical Python with clear names and focused functions.
- Prefer small pure functions in `core/` over logic embedded in panel methods.
- Use existing LFS APIs and examples before inventing helper abstractions.
- Do not duplicate behavior that already exists in `core/`.
- Keep UI code in `panels/`; keep scoring, scene extraction, jobs, and colors in `core/`.
- Avoid deeply nested code. Prefer early returns for invalid scenes, missing cameras, or empty splat sets.
- Add comments only where they explain non-obvious camera, tensor, threading, or LFS API behavior.
- If a comment explains why a code pattern exists, treat that pattern as intentional and do not refactor it casually.
- Never use `cmd /c`; use PowerShell commands in this workspace.

### Python

- Use `snake_case` for functions, variables, and module names.
- Use `PascalCase` for classes.
- Use leading underscore for private implementation details.
- Prefer `dataclass(frozen=True)` for immutable settings and run snapshots.
- Use type annotations on public functions and non-trivial internal helpers.
- Keep functions deterministic and testable when they do not need LFS runtime state.
- Do not import `lichtfeld` in pure scoring modules unless the function truly needs LFS tensors.
- Do not add heavy dependencies without a specific reason documented in `pyproject.toml` and README.

### LFS UI

- Use `lf.ui.Panel`; do not create a parallel UI framework.
- Use enum values such as `lf.ui.PanelSpace.MAIN_PANEL_TAB`, not strings.
- Keep the panel responsive. Scoring over many splats/cameras must run as a job or be chunked.
- The default workflow is score first, then explicit `Apply Colors`.
- Threshold, mode, and camera source must be visible in the UI before applying colors or selection.

### Colors and Scores

- Keep score arrays normalized to `[0, 1]`.
- Higher score means better coverage.
- If the colormap is inverted for heatmap semantics, name that setting clearly.
- Keep raw component arrays available after scoring:
  - `view_count`
  - `count_score`
  - `view_direction_diversity`
  - `combined_score`
- Do not overwrite original splat colors without an in-memory restore path.

---

## Testing - Mandatory TDD

Every bug fix and every new behavior must follow the TDD cycle. This applies to scoring, projection, scene extraction, color restore, background jobs, selection masks, and panel logic.

1. Write a failing test first that reproduces the bug or specifies the new behavior.
2. Run the test and confirm it fails for the expected reason.
3. Implement the smallest complete change that makes the test pass.
4. Run the test again and confirm it passes.
5. Run the full test suite.
6. Record the completed red/green/refactor result in [FEAT-coverage-confidence-plugin.md](./FEAT-coverage-confidence-plugin.md) when finishing a planned step.

### Required Red/Green/Refactor Evidence

For every implementation step, keep a short record in the FEAT document or final work summary:

```text
Red: <test command and expected failure>
Green: <test command and passing result>
Refactor: <what was cleaned up, or "none">
```

Do not implement production code for a planned behavior until its failing test exists and has been run. The only exceptions are pure scaffolding, documentation-only edits, or manual LFS validation steps that cannot run outside the host app.

Additional testing rules:

- Tests must assert exact expected values or tight numeric tolerances.
- Tests must fail loudly when expectations are not met.
- Never change expected values to match wrong output.
- Never use `.skip()` or conditional skipping.
- Never catch and ignore exceptions just to make tests pass.
- Never mark a FEAT step complete unless its done gate passed.
- Never combine multiple planned behavior changes under one vague test; each scoring rule needs a specific assertion.
- Projection tests must cover points in front of the camera, behind the camera, and outside the image bounds.
- Diversity tests must prove one-sided views score lower than opposing or surrounding views at the same `view_count`.
- Chunking tests must prove chunked and unchunked scoring return the same result.

### Test Boundaries

Pure scoring tests should not require LichtFeld Studio. Use plain Python and small arrays for projection/scoring math.

LFS runtime behavior can be validated with fake objects first, then manually inside LFS:

- `Scene`
- `SceneNode`
- `SplatData`
- `lf.Tensor`
- `scene.notify_changed()`
- `scene.set_selection_mask()`

Do not make unit tests depend on an open LFS GUI unless the test is explicitly an integration/manual test.

---

## Research Requirements

Before implementing or changing behavior that touches LFS APIs, inspect the relevant source or docs first:

1. Search the local LFS repo at `P:\Leisure\LichtFeld-Studio` with `rg`.
2. Read the actual stubs/source files.
3. Check `docs/plugin-system.md`, `docs/plugin-dev-workflow.md`, `docs/plugins/getting-started.md`, and `docs/plugins/api-reference.md`.
4. Check [FEAT-coverage-confidence-plugin.md](./FEAT-coverage-confidence-plugin.md) for existing decisions.
5. If behavior depends on external libraries or public plugin examples, verify with the source repo or official docs.

Do not guess tool names, panel APIs, scene methods, tensor shapes, camera fields, or plugin manifest fields.

---

## Known Risks

| Risk | Required handling |
|------|-------------------|
| Camera projection convention mismatch | Add synthetic tests and compare against known camera setups before UI use |
| Multi-node color write bug | Color source nodes directly; never color a cached combined model |
| Original colors lost | Cache before apply and restore on unload |
| Large scenes slow or memory-heavy | Batch splats/cameras and show progress |
| Score overclaimed as confidence | Use "coverage" language and show component metrics |
| Missing camera fields | Skip and report; do not crash |
| Residual feature requested early | Defer until LFS exposes per-Gaussian residual/contribution data |

---

## Git and Workspace Rules

- Main workspace: `P:\Leisure\LFS\Plugins\coverage_confidence`.
- Remote: `git@github.com:Alos-no/lichtfeld-splat-view-coverage.git`.
- Do not commit ignored generated folders such as `.pytest_cache/` or `__pycache__/`.
- Keep `pyrightconfig.json` tracked.
- Keep `.vscode/settings.json` tracked unless the user asks otherwise; it points the editor at LFS stubs.
- Do not rewrite history or force-push unless explicitly requested.
- Do not revert user changes. If files changed unexpectedly, inspect them and work with them.

---

## Done Definition

A change is done only when:

- The implementation is complete for the requested behavior.
- Tests were written first for new scoring/projection behavior.
- The red/green/refactor result is recorded for every completed implementation step.
- `python -m pytest -q` passes.
- `python -m compileall -q .` passes.
- LFS plugin validator reports `OK` for manifest/panel changes.
- Manual LFS verification has been performed for UI or scene-mutating changes, or the final response explicitly says it was not possible.
- The README or FEAT document is updated when the user-facing behavior or plan changes.
