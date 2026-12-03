"""Turning engine output back into Blender objects."""

import math
from itertools import chain

import bpy
import numpy as np

from . import features
from .source import transform

PLANE_TOLERANCE = 2e-3


class QuadMesh:
    """Engine output: vertex positions and polygons as index tuples."""

    def __init__(self, verts, faces):
        self.verts = verts
        self.faces = faces

    @property
    def quad_count(self):
        return sum(1 for face in self.faces if len(face) == 4)


def _boundary_vertices(vert_count, faces):
    seen = {}
    for face in faces:
        for index, start in enumerate(face):
            end = face[(index + 1) % len(face)]
            key = (start, end) if start < end else (end, start)
            seen[key] = seen.get(key, 0) + 1
    boundary = np.zeros(vert_count, dtype=bool)
    for (start, end), count in seen.items():
        if count == 1:
            boundary[start] = True
            boundary[end] = True
    return boundary


def _project(verts, source):
    bvh = source.bvh
    projected = verts.copy()
    for index, point in enumerate(verts.tolist()):
        location, _, _, _ = bvh.find_nearest(point)
        if location is not None:
            projected[index] = location
    return projected


def _mirror(verts, faces, axis, on_plane):
    """Mirror across a local axis plane, sharing the vertices that lie on it."""
    count = len(verts)
    moving = ~on_plane
    remap = np.arange(count)
    remap[moving] = count + np.arange(int(moving.sum()))
    mirrored = verts[moving].copy()
    mirrored[:, axis] *= -1.0
    remap = remap.tolist()
    flipped = [tuple(remap[index] for index in reversed(face)) for face in faces]
    return np.vstack((verts, mirrored)), faces + flipped


def finalize_geometry(quads, source, settings):
    """Engine space -> object space, with projection and symmetry applied."""
    verts = transform(quads.verts, source.to_local)
    faces = list(quads.faces)

    masks = {}
    if any(source.symmetry):
        boundary = _boundary_vertices(len(verts), faces)
        tolerance = source.size * PLANE_TOLERANCE
        for axis, enabled in enumerate(source.symmetry):
            if enabled:
                masks[axis] = boundary & (np.abs(verts[:, axis]) <= tolerance)

    if settings.project:
        verts = _project(verts, source)

    for axis in sorted(masks):
        on_plane = masks[axis]
        verts[on_plane, axis] = 0.0
        moving = ~on_plane
        verts, faces = _mirror(verts, faces, axis, on_plane)
        for other, mask in masks.items():
            masks[other] = np.concatenate((mask, mask[moving]))
    return verts, faces


def count_poles(vert_count, faces):
    """Interior vertices whose valence is not four."""
    valence = np.zeros(vert_count, dtype=np.int64)
    for face in faces:
        for index in face:
            valence[index] += 1
    boundary = _boundary_vertices(vert_count, faces)
    return int(((valence != 4) & ~boundary & (valence > 0)).sum())


def build_mesh(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    loop_total = np.fromiter((len(face) for face in faces), dtype=np.int32, count=len(faces))
    loop_start = np.zeros(len(faces), dtype=np.int32)
    if len(faces) > 1:
        np.cumsum(loop_total[:-1], out=loop_start[1:])
    loop_verts = np.fromiter(chain.from_iterable(faces), dtype=np.int32, count=int(loop_total.sum()))

    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", np.ascontiguousarray(verts, dtype=np.float32).ravel())
    mesh.loops.add(len(loop_verts))
    mesh.loops.foreach_set("vertex_index", loop_verts)
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", loop_start)
    mesh.polygons.foreach_set("loop_total", loop_total)
    mesh.update(calc_edges=True)
    mesh.validate()
    return mesh


def transfer_materials(mesh, obj, source):
    materials = [slot.material for slot in obj.material_slots]
    if not materials:
        return
    for material in materials:
        mesh.materials.append(material)
    if len(materials) < 2 or source.full_tri_material is None:
        return
    centers = np.empty(len(mesh.polygons) * 3, dtype=np.float32)
    mesh.polygons.foreach_get("center", centers)
    bvh = source.bvh
    tri_material = source.full_tri_material
    indices = np.zeros(len(mesh.polygons), dtype=np.int32)
    for index, point in enumerate(centers.reshape(-1, 3).tolist()):
        _, _, face, _ = bvh.find_nearest(point)
        if face is not None:
            indices[index] = tri_material[face]
    np.clip(indices, 0, len(materials) - 1, out=indices)
    mesh.polygons.foreach_set("material_index", indices)


def apply_shading(mesh, smooth, sharp_angle, size):
    """Smooth shading. ``sharp_angle`` is None when no edge loops were kept hard."""
    if not smooth:
        return
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
    if sharp_angle is not None:
        angle = math.radians(sharp_angle)
        if hasattr(mesh, "set_sharp_from_angle"):
            mesh.set_sharp_from_angle(angle=angle)
            _drop_sharp_fragments(mesh, size)
        elif hasattr(mesh, "use_auto_smooth"):
            mesh.use_auto_smooth = True
            mesh.auto_smooth_angle = angle
    mesh.update()


def _drop_sharp_fragments(mesh, size):
    """Keep sharp shading only on edges that form real lines, not stray pieces."""
    attribute = mesh.attributes.get("sharp_edge")
    if attribute is None:
        return
    sharp = np.zeros(len(mesh.edges), dtype=bool)
    attribute.data.foreach_get("value", sharp)
    indices = np.flatnonzero(sharp)
    if not len(indices):
        return
    edge_verts = np.zeros(len(mesh.edges) * 2, dtype=np.int32)
    mesh.edges.foreach_get("vertices", edge_verts)
    edge_verts = edge_verts.reshape(-1, 2)
    loop_edges = np.zeros(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("edge_index", loop_edges)
    border_edges = np.bincount(loop_edges, minlength=len(mesh.edges)) == 1
    border = set(edge_verts[border_edges].ravel().tolist())
    edge_verts = edge_verts[indices]
    coords = np.zeros(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape(-1, 3)
    lengths = np.linalg.norm(coords[edge_verts[:, 0]] - coords[edge_verts[:, 1]], axis=1)
    kept, _ = features.clean([tuple(pair) for pair in edge_verts.tolist()], lengths.tolist(), size, border)
    sharp[:] = False
    sharp[indices[kept]] = True
    attribute.data.foreach_set("value", sharp)


def create_object(context, original, mesh, name):
    obj = bpy.data.objects.new(name, mesh)
    collections = original.users_collection or (context.scene.collection,)
    for collection in collections:
        collection.objects.link(obj)
    obj.parent = original.parent
    obj.parent_type = original.parent_type
    obj.parent_bone = original.parent_bone
    obj.matrix_parent_inverse = original.matrix_parent_inverse.copy()
    obj.matrix_basis = original.matrix_basis.copy()
    return obj


def unwrap(context, obj):
    """Smart UV Project. Needs Edit Mode, so the object is made active for it."""
    view_layer = context.view_layer
    previous = view_layer.objects.active
    try:
        with context.temp_override(
            object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]
        ):
            view_layer.objects.active = obj
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.003)
            bpy.ops.object.mode_set(mode="OBJECT")
        return True
    except RuntimeError:
        return False
    finally:
        if previous is not None and previous.name in view_layer.objects:
            view_layer.objects.active = previous
