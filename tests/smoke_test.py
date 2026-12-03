"""Install the packaged zip into a clean Blender profile and remesh with it.

    python tests/smoke_test.py dist/quadweave-<version>.zip

Run it with a Python that has Blender's module (``pip install bpy``). Set
BLENDER_USER_RESOURCES to an empty folder first so nothing of your own
Blender setup is touched.
"""

import math
import os
import sys

import bpy  # isort: skip - must come first, it makes bmesh importable
import bmesh


def polygon_sizes(obj):
    sizes = {}
    for polygon in obj.data.polygons:
        sizes[polygon.loop_total] = sizes.get(polygon.loop_total, 0) + 1
    return sizes


def boundary_edges(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    count = sum(1 for edge in bm.edges if len(edge.link_faces) != 2)
    bm.free()
    return count


def select_only(obj):
    for other in bpy.context.scene.objects:
        other.hide_set(False)
        other.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def remesh(obj, target, **settings):
    from importlib import import_module

    runtime = import_module(ADDON + ".operators").runtime
    props = bpy.context.scene.quadweave
    props.target_quads = target
    for name, value in settings.items():
        setattr(props, name, value)
    select_only(obj)
    outcome = bpy.ops.quadweave.remesh("EXEC_DEFAULT")
    assert outcome == {"FINISHED"}, "%s: %s %s" % (obj.name, outcome, runtime.error)
    result = bpy.context.view_layer.objects.active
    assert result is not obj and result.quadweave_source == obj
    sizes = polygon_sizes(result)
    assert set(sizes) == {4}, "%s: not all quads: %s" % (obj.name, sizes)
    return result, sizes[4]


def close_to(count, target, tolerance=0.15):
    return abs(count - target) <= target * tolerance


def main():
    global ADDON
    archive = os.path.abspath(sys.argv[-1])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.extensions.package_install_files(
        filepath=archive, repo="user_default", enable_on_install=True
    ) == {"FINISHED"}
    modules = [addon.module for addon in bpy.context.preferences.addons if addon.module.endswith(".quadweave")]
    assert len(modules) == 1, modules
    ADDON = modules[0]
    assert hasattr(bpy.types, "QUADWEAVE_PT_main")
    props = bpy.context.scene.quadweave

    bpy.ops.mesh.primitive_monkey_add()
    monkey = bpy.context.object
    monkey.modifiers.new("Subdivision", "SUBSURF").levels = 1
    result, count = remesh(monkey, 3000)
    assert close_to(count, 3000), count
    print("organic: %d quads" % count)

    result, count = remesh(monkey, 1500)
    assert close_to(count, 1500), count
    print("reused analysis: %d quads" % count)

    result, count = remesh(monkey, 3000, symmetry_x=True, lod_count=1)
    mirrored = {(round(-v.co.x, 5), round(v.co.y, 5), round(v.co.z, 5)) for v in result.data.vertices}
    original = {(round(v.co.x, 5), round(v.co.y, 5), round(v.co.z, 5)) for v in result.data.vertices}
    assert mirrored == original, "symmetry result is not mirrored exactly"
    assert bpy.context.scene.objects.get("Suzanne_LOD1") is not None
    print("symmetry + LOD: %d quads" % count)
    props.symmetry_x = False
    props.lod_count = 0

    props.preset = "HARD_SURFACE"
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, depth=3)
    cylinder = bpy.context.object
    result, count = remesh(cylinder, 1200)
    assert close_to(count, 1200), count
    assert boundary_edges(result) == 0, "hard surface result is not watertight"
    rim = sum(1 for v in result.data.vertices if abs(abs(v.co.z) - 1.5) < 1e-3 and abs(math.hypot(v.co.x, v.co.y) - 1.0) < 1e-2)
    assert rim >= 40, "cylinder rims were not kept as edge loops (%d rim vertices)" % rim
    print("hard surface: %d quads, %d rim vertices" % (count, rim))

    # A lumpy box with soft edges: angle detection only catches pieces of
    # each edge. The pieces must be dropped, leaving the eight poles of a
    # plain box and no swirls on the faces.
    bpy.ops.mesh.primitive_cube_add(size=1)
    box = bpy.context.object
    box.scale = (1, 1, 2)
    bpy.ops.object.transform_apply(scale=True)
    box.modifiers.new("Bevel", "BEVEL").width = 0.04
    voxel = box.modifiers.new("Remesh", "REMESH")
    voxel.mode = "VOXEL"
    voxel.voxel_size = 0.02
    texture = bpy.data.textures.new("Lumps", "CLOUDS")
    texture.noise_scale = 0.6
    lumps = box.modifiers.new("Displace", "DISPLACE")
    lumps.texture = texture
    lumps.strength = 0.03
    lumps.texture_coords = "GLOBAL"
    smooth = box.modifiers.new("Smooth", "SMOOTH")
    smooth.iterations = 8
    bpy.ops.object.convert(target="MESH")
    soft, count = remesh(box, 1200)
    from importlib import import_module

    poles = import_module(ADDON + ".operators").runtime.results[-1].poles
    assert close_to(count, 1200), count
    assert poles <= 8, "soft box has %d poles; expected the 8 corners only" % poles
    print("soft box: %d quads, %d poles" % (count, poles))

    select_only(result)
    assert bpy.ops.quadweave.add_detail() == {"FINISHED"}
    assert bpy.ops.quadweave.swap_original() == {"FINISHED"}
    assert bpy.context.view_layer.objects.active == cylinder

    print("smoke test ok: Blender %s, %s" % (bpy.app.version_string, sys.platform))


if __name__ == "__main__":
    main()
    # Blender's Python module can crash while the interpreter shuts down,
    # after everything has passed. Leave before it gets the chance.
    sys.stdout.flush()
    os._exit(0)
