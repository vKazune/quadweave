"""The remesh job: prepare, run the engine stages, build the result.

A job is a generator that the operator advances from a timer. It yields
whenever an engine stage is still running, so Blender stays responsive
and every bpy call happens on the main thread.
"""

import math
import os
import shutil
import tempfile
import time
import types

from . import density, engine, meshio, result
from .source import SourceError, build_source

ENGINE_REVISION = "qw-bimdf-8"
COUNT_TOLERANCE = 0.04
MAX_ATTEMPTS = 3
CACHE_KEEP = 10
CACHE_MAX_AGE = 3 * 24 * 3600


class JobError(RuntimeError):
    pass


def snapshot(props):
    """Freeze a property group so later UI edits cannot affect a running job."""
    values = {}
    for name in props.bl_rna.properties.keys():
        if name not in ("rna_type", "name", "target_triangles"):
            values[name] = getattr(props, name)
    return types.SimpleNamespace(**values)


def cache_root(custom=""):
    if custom:
        return os.path.abspath(os.path.expanduser(custom))
    return os.path.join(tempfile.gettempdir(), "quadweave")


def clear_cache(custom=""):
    root = cache_root(custom)
    removed = 0
    if os.path.isdir(root):
        for name in os.listdir(root):
            shutil.rmtree(os.path.join(root, name), ignore_errors=True)
            removed += 1
    return removed


def _prune_cache(root, keep):
    try:
        entries = [os.path.join(root, name) for name in os.listdir(root)]
    except OSError:
        return
    entries = [path for path in entries if os.path.isdir(path) and path != keep]
    entries.sort(key=os.path.getmtime, reverse=True)
    now = time.time()
    for position, path in enumerate(entries):
        if position >= CACHE_KEEP or now - os.path.getmtime(path) > CACHE_MAX_AGE:
            shutil.rmtree(path, ignore_errors=True)


class JobStats:
    def __init__(self):
        self.name = ""
        self.quads = 0
        self.other_faces = 0
        self.verts = 0
        self.poles = 0
        self.seconds = 0.0
        self.cached = False
        self.lods = []
        self.warnings = []


class RemeshJob:
    def __init__(self, context, obj, settings, engine_dir="", cache_dir="", timeout=1800.0):
        self.context = context
        self.object_name = obj.name
        self.settings = settings
        self.engine_dir = engine_dir
        self.cache_dir = cache_dir
        self.timeout = timeout
        self.progress = 0.0
        self.message = "Preparing"
        self.stats = JobStats()
        self.objects = []
        self.workdir = ""
        self._process = None
        self._run_index = 0

    @property
    def log_path(self):
        return os.path.join(self.workdir, "engine.log") if self.workdir else ""

    def cancel(self):
        if self._process is not None:
            self._process.kill()
            self._process = None

    def _object(self):
        obj = self.context.scene.objects.get(self.object_name)
        if obj is None or obj.type != "MESH":
            raise JobError("'%s' is no longer available" % self.object_name)
        return obj

    def _stage(self, args, low, high, expected, env=None):
        process = engine.EngineProcess(args, self.workdir, self.log_path, env)
        self._process = process
        try:
            while True:
                code = process.poll()
                if code is not None:
                    return code, process
                if process.elapsed > self.timeout:
                    raise JobError("The engine did not finish within %d minutes" % (self.timeout // 60))
                self.progress = low + (high - low) * (1.0 - math.exp(-process.elapsed / expected))
                yield
        finally:
            if self._process is not None:
                self._process.kill()
                self._process = None

    def _prepare(self, source, prep_exe):
        settings = self.settings
        detail = engine.DETAIL_FACTORS[settings.detail]
        digest = source.digest((detail, engine.FIELD_CURVATURE, engine.FIELD_RING, ENGINE_REVISION))
        root = cache_root(self.cache_dir)
        self.workdir = os.path.join(root, digest)
        os.makedirs(self.workdir, exist_ok=True)
        _prune_cache(root, self.workdir)

        marker = os.path.join(self.workdir, "prep.ok")
        if os.path.exists(marker):
            os.utime(self.workdir, None)
            self.stats.cached = True
            return

        meshio.write_obj(os.path.join(self.workdir, "mesh.obj"), source.engine_verts(), source.tris)
        engine.write_prep_config(self.workdir)
        args = [prep_exe, "mesh.obj", "2", "prep.txt"]
        if source.features:
            meshio.write_sharp(os.path.join(self.workdir, "mesh.sharp"), source.features)
            args.append("mesh.sharp")

        self.message = "Analysing surface flow"
        expected = (6.0 + len(source.tris) / 20000.0) / detail ** 2
        env = {
            "QUADWEAVE_DETAIL": "%g" % detail,
            "QUADWEAVE_FIELD_CURVATURE": "%g" % engine.FIELD_CURVATURE,
            "QUADWEAVE_FIELD_RING": "%d" % engine.FIELD_RING,
        }
        code, process = yield from self._stage(args, 0.08, 0.70, expected, env)
        outputs = ("mesh_rem_p0.obj", "mesh_rem_p0.patch", "mesh_rem_p0.corners")
        if code != 0 or not all(os.path.exists(os.path.join(self.workdir, name)) for name in outputs):
            raise JobError(
                "The engine could not analyse this mesh: %s. Meshes with holes in odd "
                "places, self-intersections or non-manifold edges are the usual cause."
                % process.failure_text(code)
            )
        with open(marker, "w") as handle:
            handle.write(ENGINE_REVISION)

    def _quadrangulate(self, quad_exe, target, initial_scale, low, high):
        settings = self.settings
        scale = initial_scale
        best = None
        span = (high - low) / MAX_ATTEMPTS
        for attempt in range(MAX_ATTEMPTS):
            self._run_index += 1
            engine.write_quad_config(self.workdir, scale, settings.alpha, settings.align_singularities)
            output = os.path.join(
                self.workdir, "mesh_rem_p0_%d_quadrangulation_smooth.obj" % self._run_index
            )
            if os.path.exists(output):
                os.remove(output)
            args = [quad_exe, "mesh_rem_p0.obj", str(self._run_index), "main.txt"]
            start = low + span * attempt
            code, process = yield from self._stage(args, start, start + span, 3.0)
            if code != 0 or not os.path.exists(output):
                raise JobError("The engine could not build the quad layout: %s" % process.failure_text(code))
            verts, faces = meshio.read_obj(output)
            if not faces:
                raise JobError("The engine returned an empty mesh")
            count = len(faces)
            error = abs(count - target) / target
            if best is None or error < best[0]:
                best = (error, result.QuadMesh(verts, faces))
            if error <= COUNT_TOLERANCE:
                break
            corrected = scale * math.sqrt(count / target)
            if abs(corrected - scale) / scale < 0.01:
                break
            scale = corrected
        return best[1]

    def run(self):
        started = time.monotonic()
        settings = self.settings
        obj = self._object()
        self.stats.name = obj.name
        prep_exe, quad_exe = engine.find_binaries(self.engine_dir)

        self.message = "Reading mesh"
        self.progress = 0.02
        yield
        try:
            source = build_source(self.context, obj, settings)
        except SourceError as error:
            raise JobError(str(error))
        if source.soft_edges:
            self.stats.warnings.append("Edges are too soft to detect reliably; following the surface instead")
        if source.flat_sheet:
            self.stats.warnings.append("Flat open sheets often come out distorted; add thickness first")
        self.progress = 0.08
        yield

        yield from self._prepare(source, prep_exe)

        self.message = "Building quads"
        self.progress = 0.70
        yield
        verts, tris = meshio.read_tri_obj(os.path.join(self.workdir, "mesh_rem_p0.obj"))
        if not len(tris):
            raise JobError("The engine produced no working mesh")
        patches = meshio.read_patches(os.path.join(self.workdir, "mesh_rem_p0.patch"))
        sizes_path = os.path.join(self.workdir, "mesh_rem_p0.sizes")
        multipliers = density.patch_multipliers(source, verts, tris, patches, settings)
        if multipliers is None:
            if os.path.exists(sizes_path):
                os.remove(sizes_path)
        else:
            meshio.write_sizes(sizes_path, multipliers)

        area = float(meshio.triangle_areas(verts, tris).sum())
        edge = meshio.mean_edge_length(verts, tris)
        mirror_factor = 2 ** sum(1 for enabled in source.symmetry if enabled)

        levels = [settings.target_quads]
        if settings.lod_count > 0:
            for level in range(1, settings.lod_count + 1):
                levels.append(max(int(round(settings.target_quads * settings.lod_ratio ** level)), 8))

        meshes = []
        span = 0.22 / len(levels)
        for index, level_target in enumerate(levels):
            if len(levels) > 1:
                self.message = "Building quads (LOD %d of %d)" % (index, len(levels) - 1)
            target = max(level_target / mirror_factor, 4.0)
            initial = math.sqrt(area / target) / edge
            low = 0.70 + span * index
            quads = yield from self._quadrangulate(quad_exe, target, initial, low, low + span)
            meshes.append((level_target, quads))

        self.message = "Finishing"
        self.progress = 0.93
        yield
        obj = self._object()
        base_name = obj.name
        for index, (level_target, quads) in enumerate(meshes):
            final_verts, final_faces = result.finalize_geometry(quads, source, settings)
            if len(levels) > 1:
                name = "%s_LOD%d" % (base_name, index)
            else:
                name = "%s_quad" % base_name
            mesh = result.build_mesh(name, final_verts, final_faces)
            if settings.transfer_materials:
                result.transfer_materials(mesh, obj, source)
            result.apply_shading(mesh, settings.shade_smooth, settings.sharp_angle if source.features else None, source.size)
            new_object = result.create_object(self.context, obj, mesh, name)
            new_object.quadweave_source = obj
            if settings.show_wireframe:
                new_object.show_wire = True
                new_object.show_all_edges = True
            if settings.unwrap_uvs and not result.unwrap(self.context, new_object):
                self.stats.warnings.append("UV unwrap failed for %s" % name)
            quad_total = sum(1 for face in final_faces if len(face) == 4)
            entry = {
                "name": new_object.name,
                "target": level_target,
                "quads": quad_total,
                "other": len(final_faces) - quad_total,
                "verts": len(final_verts),
            }
            self.stats.lods.append(entry)
            self.objects.append(new_object.name)
            if index == 0:
                self.stats.quads = quad_total
                self.stats.other_faces = entry["other"]
                self.stats.verts = len(final_verts)
                self.stats.poles = result.count_poles(len(final_verts), final_faces)
                if abs(quad_total - level_target) / level_target > 0.12:
                    self.stats.warnings.append(
                        "Closest layout to %d quads was %d" % (level_target, quad_total)
                    )
            yield

        self.context.view_layer.update()
        for name in self.objects[1:]:
            lod = self.context.scene.objects.get(name)
            if lod is not None:
                lod.hide_set(True)
        if settings.hide_original:
            obj.hide_set(True)
        self.stats.seconds = time.monotonic() - started
        self.progress = 1.0
        self.message = "Done"
