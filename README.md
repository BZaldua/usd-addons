# USD Addons

## Description
A bundle of tools designed to optimize production workflows in animation and VFX studios. This project demonstrates the integration of **Universal Scene Description (USD)** with **Blender**, **Autodesk Maya**, **Standalone** mode, and **PySide6**.

## Project Architecture
The architecture decouples DCC-specific APIs (`bpy`, `maya`) from shared Python backends, REST clients, threading workers (`QThread`), and PySide6 user interfaces using the **Strategy / Adapter pattern** (`ams_client/hosts/BaseDCCHost`):

- `ams_client/hosts/base.py` — Abstract `BaseDCCHost` contract and `DCCHostError`.
- `ams_client/hosts/standalone.py` — `StandaloneHost` (opens resolved USDZ in `usdview` if in `PATH`, or reveals it in the OS file explorer; disables active-scene export).
- `ams_client/hosts/blender.py` — `BlenderHost` (isolates `bpy.ops.wm.usd_import` / `usd_export` with `temp_override`).
- `ams_client/hosts/maya.py` — `MayaHost` (isolates `maya.cmds.mayaUSDImport` / `mayaUSDExport`, `mayaUsdProxyShape`, `mayaUsdPlugin` auto-load, and `MQtUtil.mainWindow()` parenting via `shiboken6`).
- `ams_client/hosts/factory.py` — `detect_host(override=None)` runtime auto-detection with dependency injection support for tests and launchers.
- `ams_client/launch_maya.py` — Example startup script for launching `ams_client` inside Autodesk Maya (2025+ / PySide6).

## Modules

- `asset_browser/` — Legacy prototype asset browser.
- `usd_checker/` — USD Sanity Checker (`pxr` rules + PySide6 UI).
- `blender_addon/` — Unified Blender add-on entrypoint (`ams_operator.py` + Sanity Check + `pipeline_tools` TopBar menu), reusing `BlenderHost`.
- `ams_client/` — **Full USD Asset Management API (`usd-ams-api`) Client** implementing all 15 endpoints of `ams-api-spec.md`.
- `docker-compose/` — Local MockServer (`http://localhost:8000`) covering every `usd-ams-api` endpoint, including binary GIF turntable previews, side-by-side diff PNGs, and mock `.usdz` downloads.

## `ams_client` Features

- **Asset Catalog & Creation** (`GET /assets`, `POST /assets`, `GET /assets/types`) with search, asset-type filter chips, pagination, and HTTP `409` conflict feedback.
- **Overview & Resolve** (`GET /preview`, `GET /resolve`, `GET /resolve/manifest`): animated turntable GIF player (`QMovie` with play/pause & frame scrubber), self-contained `.usdz` download (including all variants and proxies) with host-aware action button (**Import into Blender**, **Import into Maya**, or **Open in Folder** / `usdview` in Standalone mode), pre-signed manifest viewer with SHA-256 verification/copy, and a **`variants_manifest` tree** displaying `VariantSets` (`geo`, `shading`), `purpose="render"` Payloads, `purpose="proxy"` `.usdc` References, and `extentsHint`.
- **Versions, Dependencies & Dailies Review** (`GET /departments`, `GET /versions?variant_name=`, `POST /versions/{v}/dependencies`, `PUT /review?variant_name=`): independent variant filtering and columns (`Variant`, `Proxy`), full immutable review history table (locked once `Approved` or `Rejected`), external dependency attachment (textures, UDIMs, sub-layers), and review transitions (`In progress` / `Approved` / `Rejected`).
- **Publish** (`POST /publish`): upload `.usd` / `.usda` / `.usdc` layers with `variant_name`, `generate_proxy` (headless Blender `.usdc` decimator for `model` variants), editable `dependency_paths` table for external dependencies, or **Export from Active Scene** via the active DCC host adapter (automatically disabled in Standalone mode).
- **Dependency Graph & Blast-Radius Impact** (`GET /dependencies/graph`, `GET /impact`): master or department+version selection, `include_tree` toggle, `variant_context` indicator, diamond-DAG (`is_shared`) & cycle visualization, broken-path diagnostics (`unresolved_usd_path`, `missing_in_storage`, `non_portable_path`), and downstream `affected_masters` / `affected_assets` / `affected_scenes`.
- **Version Diff & Side-by-Side Comparison** (`GET /diff`, `GET /diff/image`): aggregate and per-mesh vertex/polygon deltas, optional `?variants=geo:damaged,shading:night` active variant selector, hierarchical prim-tree changes (`added`, `removed`, `type_changed`, `modified`), material & `MaterialBindingAPI` diffs, and labeled side-by-side PNG viewer (`cached`, `preview_frames`, `rendered`, `unavailable`).
- **Async Architecture & Loaders**: Every network call runs on a `QThread` managed by `TaskManager`, displaying a reference-counted `LoadingOverlay` on the active panel.

## Running Standalone

1. Start the mock API server (or connect to a real `usd-ams-api` instance):
   ```bash
   cd docker-compose
   docker compose up -d
   ```
2. Launch the client:
   ```bash
   python -m ams_client
   ```
   (Use **Settings** in the toolbar to configure API URL, default author/reviewer, local cache dir, timeouts, and SHA-256 verification.)

## Requirements & Installation in Blender

`ams_client` uses Blender's built-in `bpy` USD operators (`wm.usd_export`, `wm.usd_import`). The only third-party Python packages required inside Blender's bundled Python are **`PySide6`** and **`requests`** (Pillow is **not** required on the client side because Qt decodes GIF/PNG natively).

Install them into Blender's Python interpreter:

```powershell
# Windows (adjust Blender version/path as needed)
"C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe" -m pip install PySide6 requests
```

```bash
# Linux / macOS
/path/to/blender/5.2/python/bin/python3 -m pip install PySide6 requests
```

To use it inside the unified **Pipeline Tools** add-on (`blender_addon`), build/install the extension package (which bundles `usd_checker/` and `ams_client/` inside `pipeline_tools/`, e.g. via `.github/workflows/build-blender-addon.yaml`). Once enabled in Blender, both tools appear under:

- **TopBar → Pipeline tools → Sanity Check**
- **TopBar → Pipeline tools → USD AMS Client**

All Blender add-on registration lives exclusively inside `blender_addon/` (`ams_operator.py` and `__init__.py`), keeping `ams_client/` completely free of Blender add-on metadata.

## Running in Autodesk Maya

`MayaHost` targets **Maya 2025+** (PySide6 + `shiboken6`) and uses the bundled `mayaUsdPlugin`. Install `requests` into Maya's Python interpreter (`mayapy`) if not already present:

```powershell
# Windows (adjust Maya version/path as needed)
"C:\Program Files\Autodesk\Maya2025\bin\mayapy.exe" -m pip install requests
```

Then run from Maya's **Script Editor (Python)** or a Shelf button:

```python
import sys
sys.path.insert(0, r"C:/path/to/usd-addons")
from ams_client.launch_maya import launch_in_maya
launch_in_maya()
```

`MayaHost` automatically loads `mayaUsdPlugin` on demand and parents the PySide6 window to Maya's main `QWidget` via `maya.OpenMayaUI.MQtUtil.mainWindow()` and `shiboken6.wrapInstance`.

## Running Tests

```bash
python -m unittest discover -s ams_client/tests -v
```

## Tech Stack
* **Languages:** Python 3.10+
* **UI:** PySide6 (`QThread`, `QMovie`, `QSplitter`, dark studio QSS)
* **HTTP:** `requests`
* **DCC:** Blender (`bpy`) & Autodesk Maya (`maya.cmds` / `mayaUsdPlugin`) via `BaseDCCHost` adapters + Standalone OS mode
* **USD Frameworks:** Pixar OpenUSD (via Blender / `usd-ams-api` backend)
