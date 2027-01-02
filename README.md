# USD Addons

## Description
A bundle of tools designed to optimize production workflows in animation and VFX studios. This project demonstrates the integration of **Universal Scene Description (USD)** with **Blender** and **PySide6**.

## Project Architecture
The architecture decouples DCC-specific startup scripts (`bpy`) from shared Python backends, REST clients, threading workers (`QThread`), and PySide6 user interfaces.

## Modules

- `asset_browser/` — Legacy prototype asset browser.
- `usd_checker/` — USD Sanity Checker (`pxr` rules + PySide6 UI).
- `blender_addon/` — Blender add-on entrypoint.
- `ams_client/` — **Full USD Asset Management API (`usd-ams-api`) Client** implementing all 15 endpoints of `ams-api-spec.md`.
- `docker-compose/` — Local MockServer (`http://localhost:8000`) covering every `usd-ams-api` endpoint, including binary GIF turntable previews, side-by-side diff PNGs, and mock `.usdz` downloads.

## `ams_client` Features

- **Asset Catalog & Creation** (`GET /assets`, `POST /assets`, `GET /assets/types`) with search, asset-type filter chips, pagination, and HTTP `409` conflict feedback.
- **Overview & Resolve** (`GET /preview`, `GET /resolve`, `GET /resolve/manifest`): animated turntable GIF player (`QMovie` with play/pause & frame scrubber), self-contained `.usdz` download (including all variants and proxies) with optional **direct import into Blender**, pre-signed manifest viewer with SHA-256 verification/copy, and a **`variants_manifest` tree** displaying `VariantSets` (`geo`, `shading`), `purpose="render"` Payloads, `purpose="proxy"` `.usdc` References, and `extentsHint`.
- **Versions, Dependencies & Dailies Review** (`GET /departments`, `GET /versions?variant_name=`, `POST /versions/{v}/dependencies`, `PUT /review?variant_name=`): independent variant filtering and columns (`Variant`, `Proxy`), full immutable review history table (locked once `Approved` or `Rejected`), external dependency attachment (textures, UDIMs, sub-layers), and review transitions (`In progress` / `Approved` / `Rejected`).
- **Publish** (`POST /publish`): upload `.usd` / `.usda` / `.usdc` layers with `variant_name`, `generate_proxy` (headless Blender `.usdc` decimator for `model` variants), editable `dependency_paths` table for external dependencies, or **export directly from the active Blender scene** via `bpy.ops.wm.usd_export`.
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

Alternatively, to register `ams_client` standalone inside Blender (`TopBar > AMS Pipeline > USD AMS Client`), add the repository root to `sys.path` and call:

```python
import ams_client
ams_client.register()
```

Or zip/link `ams_client` as a standalone Blender add-on directory and enable **USD AMS Client** in *Edit → Preferences → Add-ons*.

## Running Tests

```bash
python -m unittest discover -s ams_client/tests -v
```

## Tech Stack
* **Languages:** Python 3.10+
* **UI:** PySide6 (`QThread`, `QMovie`, `QSplitter`, dark studio QSS)
* **HTTP:** `requests`
* **DCC:** Blender (`bpy` USD import/export bridge)
* **USD Frameworks:** Pixar OpenUSD (via Blender / `usd-ams-api` backend)
