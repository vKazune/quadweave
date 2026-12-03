# QuadWeave

Automatic quad remeshing for Blender. Select a mesh, press one button, and
get a new all-quad mesh with clean edge flow. The original object is never
changed.

Blender 4.2 or newer, on Windows, Linux and macOS.

## Install

With updates: in **Edit > Preferences > Get Extensions**, open the
**Repositories** drop-down, press **+**, choose **Add Remote Repository**
and paste

```
https://github.com/vKazune/quadweave/releases/latest/download/index.json
```

Then install **QuadWeave** from the extensions list. New versions show up
there as updates.

From a zip: in **Get Extensions**, open the menu in the top-right corner,
choose **Install from Disk** and pick `quadweave-<version>.zip`.

The panel is in the 3D Viewport sidebar (press **N**), on the **QuadWeave**
tab.

## Use

1. In Object Mode, select one or more mesh objects. (From Sculpt Mode it
   works on the object you are sculpting.)
2. Set **Target Quads** and pick **Organic** or **Hard Surface**.
3. Press **Quad Remesh**. It is also in the Object and Sculpt menus.

A new object named `<name>_quad` appears in place, with its wireframe
shown, and the original is hidden. Progress shows in the panel; **Esc** or
**Cancel** stops it.

Two buttons appear once there is a result:

- **Swap with Original** flips between the remesh and its source so you can
  compare them in place.
- **Subdivide + Shrinkwrap** adds a Subdivision Surface and a Shrinkwrap
  onto the original. The clean mesh keeps its topology and picks the fine
  detail back up, ready for baking or a Multires workflow.

Changing only the quad count, density or result options and remeshing the
same object again is fast: the surface analysis is kept and only the quads
are rebuilt.

## Settings

**Target Quads / Triangles** — two views of the same target; use
whichever your budget is given in. **/2** and **x2** halve and double it.
The result lands within a few percent. Each
shape has a lowest count its layout can reach; if you ask for less, you get
that lowest count and a note in the panel.

**Organic / Hard Surface** — a starting point. Organic ignores sharp edges
and uses adaptive quad sizes. Hard Surface keeps sharp edges as edge loops
and uses even quad sizes.

**Symmetry X / Y / Z** — remeshes the positive half and mirrors it across
the object's local axis, so the result is exactly symmetric.

### Quad Size

- **Adaptive Size** — smaller quads where the surface bends, larger ones
  where it is flat.
- **Painted Density** — press **Paint Density** and paint in Weight Paint
  mode. Red (1.0) makes quads smaller, blue (0.0) larger, green (0.5)
  leaves them unchanged. Density changes from one region of the layout to
  the next, so paint broad areas rather than fine detail.
- **Paint Range** — how strong the painted effect is.

### Edge Loops

- **Detect Sharp Edges** and **Angle** — edges sharper than the angle
  become hard edge loops. For bevelled parts, lower the angle until the
  bevel edges are caught (20 to 25 works for most bevels). On soft or
  sculpted shapes, where only pieces of each edge are that sharp, the
  pieces are ignored and the flow follows the surface; the panel tells you
  when that happened. To force loops there, mark the edges and use
  **Follow**.
- **Follow: Marked Sharp, UV Seams, Creases, Material Borders** — edge
  loops run along the edges you marked, including on smooth surfaces.

### Result

- **Project to Original** — snaps the new vertices onto the original
  surface.
- **Shade Smooth**, **Keep Materials**, **Unwrap UVs**, **Show Wireframe**,
  **Hide Original**.

### LODs

**Extra LODs** builds lighter versions in the same run (`_LOD0`, `_LOD1`,
…). The panel lists the quad and triangle count of each level. LOD1 and
up are created hidden.

### Advanced

- **Detail** — resolution of the surface analysis. Raise it when small
  shapes get lost; it takes longer.
- **Use Modifiers** — remesh what you see, modifiers included.
- **Clean Input** — merge duplicate vertices and drop loose geometry first.
- **Simplify Dense Input** — meshes above the triangle budget are decimated
  before analysis. Projection puts the result back on the full-detail
  surface.
- **Align Poles**, **Size Fidelity** — fine-tuning of the layout solver.

## Tips

- Dense sculpts work: a one-million-triangle mesh takes about a minute.
- Flat, single-sided sheets with square corners come out distorted. Give
  them thickness (Solidify) first.
- Meshes with self-intersections, interior faces or non-manifold edges can
  fail. **Mesh > Clean Up** in Edit Mode fixes most of them.
- If a remesh fails, the panel shows the reason and a **Copy Engine Log**
  button.

## Preferences

**Edit > Preferences > Add-ons > QuadWeave**: custom engine folder, cache
folder, time limit, and a button to clear the cache.

## Licence and credits

QuadWeave is free software under the GNU General Public License v3 or
later. See `LICENSE` and `THIRD_PARTY.md`.

The remeshing engine is QuadWild with the Bi-MDF solver:

- N. Pietroni, S. Nuvoli, T. Alderighi, P. Cignoni, M. Tarini,
  *Reliable Feature-Line Driven Quad-Remeshing*, SIGGRAPH 2021.
- M. Heistermann, J. Warnett, D. Bommes, *Min-Deviation-Flow in Bi-directed
  Graphs for T-Mesh Quantization*, SIGGRAPH 2023.

QuadWeave is an independent project and is not affiliated with Exoside's
Quad Remesher.
