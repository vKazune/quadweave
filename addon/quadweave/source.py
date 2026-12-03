"""Turning a Blender object into the triangle soup the engine consumes."""

import hashlib
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import features

DENSITY_GROUP = "QuadWeave Density"
ENGINE_SIZE = 4.0
AXES = (Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)))


class SourceError(RuntimeError):
    pass


class SourceMesh:
    """Snapshot of the input surface.

    ``verts``/``tris`` are the cleaned, triangulated (and, with symmetry,
    halved) surface in object space. ``full_*`` is the same surface before
    it was cut for symmetry; projection and material lookups use that.
    """

    def __init__(self):
        self.verts = None
        self.tris = None
        self.features = []
        self.full_verts = None
        self.full_tris = None
        self.full_tri_material = None
        self.full_weights = None
        self.to_engine = np.identity(4)
        self.to_local = np.identity(4)
        self.symmetry = (False, False, False)
        self.size = 1.0
        self.flat_sheet = False
        self.soft_edges = False
        self._bvh = None

    @property
    def bvh(self):
        if self._bvh is None:
            self._bvh = BVHTree.FromPolygons(self.full_verts.tolist(), self.full_tris.tolist())
        return self._bvh

    def engine_verts(self):
        return transform(self.verts, self.to_engine)

    def digest(self, extra):
        sha = hashlib.sha1()
        sha.update(np.ascontiguousarray(np.round(self.engine_verts(), 6)).tobytes())
        sha.update(np.ascontiguousarray(self.tris).tobytes())
        sha.update(repr(sorted(self.features)).encode())
        sha.update(repr(extra).encode())
        return sha.hexdigest()[:20]


def transform(points, matrix):
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def _crease_layer(bm):
    layer = bm.edges.layers.float.get("crease_edge")
    if layer is None and hasattr(bm.edges.layers, "crease"):
        layer = bm.edges.layers.crease.active
    return layer


def _evaluated_bmesh(context, obj, apply_modifiers):
    bm = bmesh.new()
    if apply_modifiers:
        depsgraph = context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            bm.from_mesh(mesh)
        finally:
            evaluated.to_mesh_clear()
    else:
        bm.from_mesh(obj.data)
    return bm


def _simplify(context, bm, budget):
    """Collapse-decimate through a throwaway object; bmesh has no decimator."""
    ratio = budget / max(len(bm.faces), 1)
    mesh = bpy.data.meshes.new("quadweave_tmp")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("quadweave_tmp", mesh)
    context.scene.collection.objects.link(obj)
    try:
        modifier = obj.modifiers.new("Decimate", "DECIMATE")
        modifier.ratio = ratio
        modifier.use_collapse_triangulate = True
        depsgraph = context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(depsgraph)
        result = bmesh.new()
        reduced = evaluated.to_mesh()
        try:
            result.from_mesh(reduced)
        finally:
            evaluated.to_mesh_clear()
    finally:
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)
    return result


def _clean(bm, epsilon):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=epsilon)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=epsilon)
    loose_edges = [edge for edge in bm.edges if not edge.link_faces]
    if loose_edges:
        bmesh.ops.delete(bm, geom=loose_edges, context="EDGES")
    loose_verts = [vert for vert in bm.verts if not vert.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")


def _triangulate(bm):
    faces = [face for face in bm.faces if len(face.verts) > 3]
    if faces:
        bmesh.ops.triangulate(bm, faces=faces)


def _arrays(bm):
    bm.verts.index_update()
    bm.faces.index_update()
    verts = np.array([vert.co[:] for vert in bm.verts], dtype=np.float64).reshape(-1, 3)
    tris = np.array([[vert.index for vert in face.verts] for face in bm.faces], dtype=np.int64).reshape(-1, 3)
    return verts, tris


def _collect_features(bm, settings, size):
    """Feature edges for the engine as (kind, face, edge-in-face), plus a flag.

    Marked edges are always used. Edges detected by angle are cleaned first,
    and dropped altogether when they only catch fragments of soft edges; the
    flag reports that.
    """
    crease = _crease_layer(bm) if settings.use_creases else None
    threshold = math.radians(settings.sharp_angle)
    marked = []
    detected = []
    for edge in bm.edges:
        faces = edge.link_faces
        if len(faces) != 2:
            continue
        if (
            (settings.use_sharp and not edge.smooth)
            or (settings.use_seams and edge.seam)
            or (crease is not None and edge[crease] > 0.0)
            or (settings.use_materials and faces[0].material_index != faces[1].material_index)
        ):
            marked.append(edge)
        elif settings.detect_angle and edge.calc_face_angle(0.0) > threshold:
            detected.append(edge)

    soft = False
    if detected:
        bm.verts.index_update()
        pairs = [(edge.verts[0].index, edge.verts[1].index) for edge in detected]
        lengths = [edge.calc_length() for edge in detected]
        border = {vert.index for edge in bm.edges if edge.is_boundary for vert in edge.verts}
        kept, reliable = features.clean(pairs, lengths, size, border)
        soft = not reliable
        detected = [detected[index] for index in kept]

    chosen = marked + detected
    if chosen:
        # With an explicit list the engine no longer adds open borders on
        # its own, and those must stay feature lines.
        chosen.extend(edge for edge in bm.edges if edge.is_boundary)
    found = []
    for edge in chosen:
        face = edge.link_faces[0]
        for index, loop in enumerate(face.loops):
            if loop.edge is edge:
                found.append((1 if edge.is_convex else 0, face.index, index))
                break
    return found, soft


def has_manual_features(settings):
    return settings.use_sharp or settings.use_seams or settings.use_creases or settings.use_materials


def _is_flat_sheet(bm):
    """An open surface whose faces all lie in one plane."""
    if not any(edge.is_boundary for edge in bm.edges):
        return False
    reference = None
    for face in bm.faces:
        normal = face.normal
        if normal.length_squared == 0.0:
            continue
        if reference is None:
            reference = normal.copy()
        elif abs(normal.dot(reference)) < 0.9998:
            return False
    return reference is not None


def build_source(context, obj, settings):
    bm = _evaluated_bmesh(context, obj, settings.apply_modifiers)
    try:
        if not bm.faces:
            raise SourceError("'%s' has no faces to remesh" % obj.name)

        box = [Vector(corner) for corner in obj.bound_box]
        local_size = max((box[6] - box[0]).length, 1e-12)
        epsilon = local_size * 1e-7

        if settings.clean_input:
            _clean(bm, epsilon)
        _triangulate(bm)

        if settings.simplify_input and len(bm.faces) > settings.simplify_budget:
            bm = _simplify(context, bm, settings.simplify_budget)
            _triangulate(bm)

        if not bm.faces:
            raise SourceError("'%s' has no usable faces after cleanup" % obj.name)

        source = SourceMesh()
        source.symmetry = (settings.symmetry_x, settings.symmetry_y, settings.symmetry_z)
        bm.normal_update()
        source.flat_sheet = _is_flat_sheet(bm)
        source.full_verts, source.full_tris = _arrays(bm)
        source.full_tri_material = np.array([face.material_index for face in bm.faces], dtype=np.int64)

        if settings.use_painted_density:
            group = obj.vertex_groups.get(DENSITY_GROUP)
            layer = bm.verts.layers.deform.active
            if group is not None and layer is not None:
                index = group.index
                source.full_weights = np.array(
                    [vert[layer].get(index, 0.5) for vert in bm.verts], dtype=np.float64
                )

        for axis, enabled in enumerate(source.symmetry):
            if not enabled:
                continue
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(
                bm,
                geom=geom,
                dist=epsilon,
                plane_co=(0.0, 0.0, 0.0),
                plane_no=AXES[axis],
                clear_inner=True,
            )
            for vert in bm.verts:
                if abs(vert.co[axis]) <= epsilon * 4.0:
                    vert.co[axis] = 0.0
            _triangulate(bm)
        if any(source.symmetry):
            if not bm.faces:
                raise SourceError(
                    "Nothing of '%s' lies on the positive side of the symmetry plane" % obj.name
                )
            bm.normal_update()

        source.verts, source.tris = _arrays(bm)
        if has_manual_features(settings) or settings.detect_angle:
            source.features, source.soft_edges = _collect_features(bm, settings, local_size)
    finally:
        bm.free()

    matrix = np.array(obj.matrix_world, dtype=np.float64)
    if abs(np.linalg.det(matrix[:3, :3])) < 1e-12:
        matrix = np.identity(4)
    world = transform(source.full_verts, matrix)
    low = world.min(axis=0)
    high = world.max(axis=0)
    diagonal = float(np.linalg.norm(high - low))
    if diagonal <= 0.0:
        raise SourceError("'%s' has no size" % obj.name)
    scale = ENGINE_SIZE / diagonal
    normalise = np.identity(4)
    normalise[:3, :3] *= scale
    normalise[:3, 3] = -(low + high) * 0.5 * scale
    source.to_engine = normalise @ matrix
    source.to_local = np.linalg.inv(source.to_engine)
    source.size = local_size
    return source


def ensure_density_group(obj):
    group = obj.vertex_groups.get(DENSITY_GROUP)
    if group is None:
        group = obj.vertex_groups.new(name=DENSITY_GROUP)
        group.add(range(len(obj.data.vertices)), 0.5, "REPLACE")
    obj.vertex_groups.active_index = group.index
    return group
