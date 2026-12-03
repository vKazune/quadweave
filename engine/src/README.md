# Modified entry points

These two files are copies of upstream QuadWild Bi-MDF sources
(https://github.com/cgg-bern/quadwild-bimdf, GPL-3.0) with small changes.

`quadwild_main.cpp` — from `quadwild/quadwild.cpp`
- Windows error mode: a crash exits with an error code instead of opening
  a blocking dialog, because the engine runs as a hidden child process.

`quad_from_patches_main.cpp` — from `components/quad_from_patches/main.cpp`
- Same Windows error mode change.
- Reads an optional `<mesh>.sizes` file next to the input mesh: one edge
  length multiplier per patch. This is what drives adaptive and painted
  quad density.

`feature_patch.inc` — inserted into a build-tree copy of
`components/field_computation/mesh_manager.h`
- Explicitly supplied feature edges are no longer discarded when they lie
  on a smooth part of the surface. Upstream removes every feature flatter
  than 25 degrees, which is correct for detected edges but not for edges
  the user marked. For detected edges the cut-off now follows the detection
  angle when that is set below 25 degrees.

`field_patch.inc` — also inserted into the copy of `mesh_manager.h`
- `QUADWEAVE_FIELD_CURVATURE` (0 to 1) and `QUADWEAVE_FIELD_RING` (1 to 12)
  override how strongly the flow field follows curvature and over how many
  rings of faces curvature is estimated, where no feature lines force the
  flow. Upstream uses 0.3 and 3, which follows small bumps closely enough to
  put stray poles on lumpy, flat-ish surfaces. Without the variables the
  upstream values apply.

`detail_patch.inc` — prepended to a build-tree copy of
`components/field_computation/AutoRemesher.h`
- `QUADWEAVE_DETAIL` (environment variable, edge length factor between 0.2
  and 4) scales the resolution of the internal working mesh. Values below 1
  capture finer shapes and take longer.
- The working edge length has a lower bound (about 20000 triangles before
  the detail factor). Upstream derives it from the enclosed volume, which
  is close to zero for flat or thin open surfaces; with the `Volume()` fix
  below that would otherwise ask for an edge length of zero.

`components/field_computation/triangle_mesh_type.h` (one-line fix in a
build-tree copy)
- `Volume()` accumulated into an uninitialised variable. The value feeds
  the choice of working-mesh resolution, so results could differ from run
  to run and between platforms, and a NaN there disabled the internal
  remeshing altogether. It now starts from zero.

The patching itself happens in `CMakeLists.txt` (`qw_patch_header`), which
stops with an error if upstream changes the lines it anchors on.
