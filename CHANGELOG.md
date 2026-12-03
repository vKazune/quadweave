# Changelog

## 1.1.1

Better results on soft and sculpted shapes.

- **Hard Surface no longer chases broken edges.** On shapes with rounded or
  lumpy edges, angle detection only caught pieces of each edge, and forcing
  loops along the pieces gave swirls, uneven quads and patchy sharp
  shading. Detected edges are now cleaned up, and when they are too
  fragmentary to trust the flow follows the surface instead. The panel
  says when that happened.
- **Smoother flow on uneven surfaces.** The flow follows the overall shape
  rather than every small bump, which removes stray poles on flat-ish,
  lumpy areas.
- Edge loops you mark by hand now also work on open meshes and together
  with symmetry.

## 1.1.0

- macOS builds, for Apple silicon and Intel.
- Triangle budget next to the quad target, and buttons to halve or double it.
- **Swap with Original** flips between the remesh and its source in place.
- **Subdivide + Shrinkwrap** puts the fine detail of the original back on
  the clean mesh without changing its topology.
- The result shows its wireframe straight away.
- Quad Remesh is in the Object and Sculpt menus.
- Updates arrive through Blender once the QuadWeave repository is added.

## 1.0.0

- First version: quad count target, Organic and Hard Surface presets,
  symmetry, adaptive and painted density, edge loops along marked edges,
  LODs, projection, material transfer, UV unwrap.
