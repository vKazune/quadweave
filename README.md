# QuadWeave

Automatic quad remeshing for Blender. Select a mesh, press one button, and
get a new all-quad mesh with clean edge flow. The original is never changed.

![Inputs on the left, QuadWeave results beside them](docs/preview.png)

- **Quad or triangle target** — set a count and the result lands within a
  few percent of it.
- **Organic and Hard Surface** — smooth flow for sculpts, hard edge loops
  along sharp edges for props.
- **Symmetry** on X, Y and Z, mirrored exactly.
- **Edge loop control** — follow marked sharp edges, UV seams, creases and
  material borders.
- **Adaptive and painted density** — smaller quads where the shape needs
  them, or where you paint them.
- **LODs in one run**, with quad and triangle counts listed up front.
- **Fast second tries** — the surface analysis is kept, so changing the
  count on the same object takes a couple of seconds.
- **Detail back on top** — one button adds Subdivision and Shrinkwrap so the
  clean mesh picks up the sculpted detail.
- Materials are carried over, UVs can be unwrapped, and the result is
  projected onto the original surface.

Blender 4.2 or newer, on Windows, Linux and macOS.

## Install

### With updates (recommended)

1. In Blender open **Edit > Preferences > Get Extensions**. If Blender asks,
   allow online access.
2. Open the **Repositories** drop-down in the top-right corner, press **+**
   and choose **Add Remote Repository**.
3. Paste this address and confirm:

   ```
   https://github.com/vKazune/quadweave/releases/latest/download/index.json
   ```

4. Search for **QuadWeave** in the extensions list and press **Install**.

New versions then show up as updates in the same list.

### From a zip

Download `quadweave-<version>.zip` from the
[latest release](https://github.com/vKazune/quadweave/releases/latest), then
in **Get Extensions** open the menu in the top-right corner and choose
**Install from Disk**.

## Use

1. Select one or more mesh objects in Object Mode, or stay in Sculpt Mode on
   the object you are sculpting.
2. Open the sidebar (**N**) and the **QuadWeave** tab.
3. Set the target, pick **Organic** or **Hard Surface**, and press
   **Quad Remesh**. It is also in the Object and Sculpt menus.

The full guide to every setting is in
[addon/quadweave/README.md](addon/quadweave/README.md).

## How it works

QuadWeave is a Blender front end for the QuadWild remeshing engine with the
Bi-MDF solver, two research projects published as open source:

- N. Pietroni, S. Nuvoli, T. Alderighi, P. Cignoni, M. Tarini,
  *Reliable Feature-Line Driven Quad-Remeshing*, SIGGRAPH 2021.
- M. Heistermann, J. Warnett, D. Bommes, *Min-Deviation-Flow in Bi-directed
  Graphs for T-Mesh Quantization*, SIGGRAPH 2023.

The add-on sends the mesh to the engine, which runs as a separate program,
and builds the result back into Blender.

## Repository layout

| Folder | Contents |
| --- | --- |
| `addon/quadweave` | The Blender add-on (Python) |
| `engine` | Build recipe for the engine and the few source files changed from upstream |
| `third_party` | The engine's sources at the exact versions that are built |
| `tools` | Packaging: builds the zip and the update feed |
| `tests` | Engine and add-on tests that run in CI on Windows, Linux and macOS |

| `Thank you` | Thanks for reading btw |

## Building

Every push builds the engine for all platforms, packages the add-on, and
runs it in Blender on Windows, Linux and macOS.

To publish a new version:

1. Raise `version` in `addon/quadweave/blender_manifest.toml` (and in
   `bl_info` in `__init__.py`), and add a section to `CHANGELOG.md`.
2. Push to `main`.
3. On the **Actions** tab open **Build**, press **Run workflow**, tick
   **Publish a release** and run it.

When every test has passed, the release is created with the zip and the
update feed attached, and it is then installed once more through the
public address to confirm users will get it. Blender shows the new version
as an update.

GitHub's macOS runners are sometimes in short supply, and a macOS job can
be cancelled without ever starting. That is not a failure of the build:
open the run on the Actions tab and choose **Re-run failed jobs**.

To build locally, see [engine/BUILDING.md](engine/BUILDING.md), then:

```
pip install bpy
python tools/package.py --bin <folder with one sub-folder per platform> --out dist
```

## Licence

GPL-3.0-or-later. The engine and its libraries keep their own licences,
listed in [addon/quadweave/THIRD_PARTY.md](addon/quadweave/THIRD_PARTY.md).

QuadWeave is an independent project and is not affiliated with Exoside's
Quad Remesher.
