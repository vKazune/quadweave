import time

import bpy

from . import engine, pipeline, preferences
from .source import DENSITY_GROUP, ensure_density_group


class Runtime:
    """What the panel shows while a remesh runs and after it ends."""

    def __init__(self):
        self.running = False
        self.cancel_requested = False
        self.progress = 0.0
        self.message = ""
        self.results = []
        self.error = ""
        self.log_path = ""

    def reset(self):
        self.cancel_requested = False
        self.progress = 0.0
        self.message = ""
        self.results = []
        self.error = ""


runtime = Runtime()

# Sculpt Mode is where most remeshing starts, so the operator leaves it itself.
REMESH_MODES = {"OBJECT", "SCULPT"}


def _redraw(context):
    wm = context.window_manager
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _targets(context):
    objects = [obj for obj in context.selected_objects if obj.type == "MESH"]
    active = context.view_layer.objects.active
    if not objects and active is not None and active.type == "MESH":
        objects = [active]
    return objects


class QUADWEAVE_OT_remesh(bpy.types.Operator):
    bl_idname = "quadweave.remesh"
    bl_label = "Quad Remesh"
    bl_description = "Build a new all-quad mesh from every selected mesh object. The originals are left untouched"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode in REMESH_MODES and not runtime.running and bool(_targets(context))

    def _begin(self, context):
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        prefs = preferences.get(context)
        try:
            engine.find_binaries(prefs.engine_dir)
        except engine.EngineError as error:
            self.report({"ERROR"}, str(error))
            return False
        settings = pipeline.snapshot(context.scene.quadweave)
        self._queue = [
            pipeline.RemeshJob(
                context,
                obj,
                settings,
                engine_dir=prefs.engine_dir,
                cache_dir=prefs.cache_dir,
                timeout=prefs.timeout_minutes * 60.0,
            )
            for obj in _targets(context)
        ]
        self._total = len(self._queue)
        self._done = 0
        self._job = None
        self._steps = None
        self._failures = []
        runtime.reset()
        runtime.running = True
        return True

    def _advance(self, context):
        """Run one step. Returns False once every job has finished."""
        if self._job is None:
            if not self._queue:
                return False
            self._job = self._queue.pop(0)
            self._steps = self._job.run()
        job = self._job
        try:
            next(self._steps)
        except StopIteration:
            runtime.results.append(job.stats)
            self._finish_job()
        except (pipeline.JobError, engine.EngineError) as error:
            self._failures.append("%s: %s" % (job.object_name, error))
            runtime.log_path = job.log_path
            self._finish_job()
        except Exception as error:
            self._failures.append("%s: unexpected error (%s)" % (job.object_name, error))
            runtime.log_path = job.log_path
            job.cancel()
            self._finish_job()
            import traceback

            traceback.print_exc()
        else:
            prefix = "%s  " % job.object_name if self._total > 1 else ""
            runtime.message = prefix + job.message
            runtime.progress = (self._done + job.progress) / self._total
        return True

    def _finish_job(self):
        self._done += 1
        self._job = None
        self._steps = None
        runtime.progress = self._done / self._total

    def _end(self, context, cancelled=False):
        if self._job is not None:
            self._job.cancel()
            if self._steps is not None:
                self._steps.close()
        runtime.running = False
        runtime.cancel_requested = False
        runtime.error = "  ".join(self._failures)
        created = [stats.lods[0]["name"] for stats in runtime.results if stats.lods]
        if created and not cancelled:
            for obj in context.selected_objects:
                obj.select_set(False)
            for name in created:
                obj = context.scene.objects.get(name)
                if obj is not None:
                    obj.select_set(True)
                    context.view_layer.objects.active = obj
        for failure in self._failures:
            self.report({"ERROR"}, failure)
        if cancelled:
            self.report({"WARNING"}, "Remesh cancelled")
        elif runtime.results:
            total = sum(stats.quads for stats in runtime.results)
            self.report({"INFO"}, "Remeshed %d object(s), %d quads" % (len(runtime.results), total))
        _redraw(context)

    def execute(self, context):
        if not self._begin(context):
            return {"CANCELLED"}
        try:
            while self._advance(context):
                time.sleep(0.02)
        finally:
            self._end(context)
        return {"FINISHED"} if runtime.results else {"CANCELLED"}

    def invoke(self, context, event):
        if bpy.app.background:
            return self.execute(context)
        if not self._begin(context):
            return {"CANCELLED"}
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.1, window=context.window)
        wm.modal_handler_add(self)
        _redraw(context)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "ESC" or runtime.cancel_requested:
            context.window_manager.event_timer_remove(self._timer)
            self._end(context, cancelled=True)
            return {"CANCELLED"}
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        if not self._advance(context):
            context.window_manager.event_timer_remove(self._timer)
            self._end(context)
            return {"FINISHED"} if runtime.results else {"CANCELLED"}
        _redraw(context)
        return {"PASS_THROUGH"}


class QUADWEAVE_OT_cancel(bpy.types.Operator):
    bl_idname = "quadweave.cancel"
    bl_label = "Cancel"
    bl_description = "Stop the running remesh"

    @classmethod
    def poll(cls, context):
        return runtime.running

    def execute(self, context):
        runtime.cancel_requested = True
        return {"FINISHED"}


class QUADWEAVE_OT_paint_density(bpy.types.Operator):
    bl_idname = "quadweave.paint_density"
    bl_label = "Paint Density"
    bl_description = "Create the density vertex group if needed and switch to Weight Paint. Paint towards 1 for smaller quads and towards 0 for larger ones"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        obj = context.view_layer.objects.active
        return obj is not None and obj.type == "MESH" and context.mode == "OBJECT"

    def execute(self, context):
        obj = context.view_layer.objects.active
        ensure_density_group(obj)
        context.scene.quadweave.use_painted_density = True
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        return {"FINISHED"}


class QUADWEAVE_OT_reset_density(bpy.types.Operator):
    bl_idname = "quadweave.reset_density"
    bl_label = "Reset Density"
    bl_description = "Set the painted density of the active object back to neutral everywhere"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        obj = context.view_layer.objects.active
        return (
            obj is not None
            and obj.type == "MESH"
            and context.mode == "OBJECT"
            and DENSITY_GROUP in obj.vertex_groups
        )

    def execute(self, context):
        obj = context.view_layer.objects.active
        group = obj.vertex_groups[DENSITY_GROUP]
        group.add(range(len(obj.data.vertices)), 0.5, "REPLACE")
        obj.data.update()
        return {"FINISHED"}


class QUADWEAVE_OT_scale_target(bpy.types.Operator):
    bl_idname = "quadweave.scale_target"
    bl_label = "Scale Target"
    bl_description = "Halve or double the target count"
    bl_options = {"INTERNAL"}

    factor: bpy.props.FloatProperty(default=2.0)

    def execute(self, context):
        settings = context.scene.quadweave
        settings.target_quads = max(int(round(settings.target_quads * self.factor)), 20)
        return {"FINISHED"}


def find_pair(context):
    """(result, source) for the active object, whichever of the two it is."""
    obj = context.view_layer.objects.active
    if obj is None:
        return None, None
    if obj.quadweave_source is not None:
        return obj, obj.quadweave_source
    for candidate in reversed(context.scene.objects[:]):
        if candidate.quadweave_source == obj:
            return candidate, obj
    return None, None


class QUADWEAVE_OT_swap_original(bpy.types.Operator):
    bl_idname = "quadweave.swap_original"
    bl_label = "Swap with Original"
    bl_description = "Flip between the remeshed object and the one it came from, to compare them in place"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        if context.mode != "OBJECT":
            return False
        result, source = find_pair(context)
        return result is not None and source is not None and source.name in context.view_layer.objects

    def execute(self, context):
        result, source = find_pair(context)
        showing_result = context.view_layer.objects.active == result
        shown, hidden = (source, result) if showing_result else (result, source)
        hidden.hide_set(True)
        shown.hide_set(False)
        for obj in context.selected_objects:
            obj.select_set(False)
        shown.select_set(True)
        context.view_layer.objects.active = shown
        return {"FINISHED"}


class QUADWEAVE_OT_add_detail(bpy.types.Operator):
    bl_idname = "quadweave.add_detail"
    bl_label = "Subdivide + Shrinkwrap"
    bl_description = "Add a Subdivision Surface and a Shrinkwrap onto the original, so the clean mesh picks the fine detail back up without changing its topology"
    bl_options = {"REGISTER", "UNDO"}

    levels: bpy.props.IntProperty(
        name="Levels",
        description="Subdivision levels",
        default=2,
        min=1,
        max=5,
    )

    @classmethod
    def poll(cls, context):
        obj = context.view_layer.objects.active
        return context.mode == "OBJECT" and obj is not None and obj.type == "MESH" and obj.quadweave_source is not None

    def execute(self, context):
        obj = context.view_layer.objects.active
        subdivision = obj.modifiers.get("QuadWeave Subdivision") or obj.modifiers.new("QuadWeave Subdivision", "SUBSURF")
        subdivision.levels = self.levels
        subdivision.render_levels = self.levels
        shrinkwrap = obj.modifiers.get("QuadWeave Shrinkwrap") or obj.modifiers.new("QuadWeave Shrinkwrap", "SHRINKWRAP")
        shrinkwrap.target = obj.quadweave_source
        shrinkwrap.wrap_method = "NEAREST_SURFACEPOINT"
        return {"FINISHED"}


class QUADWEAVE_OT_copy_log(bpy.types.Operator):
    bl_idname = "quadweave.copy_log"
    bl_label = "Copy Engine Log"
    bl_description = "Copy the engine output of the last failed remesh to the clipboard"

    @classmethod
    def poll(cls, context):
        return bool(runtime.log_path)

    def execute(self, context):
        try:
            with open(runtime.log_path, "r", errors="replace") as handle:
                text = handle.read()
        except OSError:
            self.report({"WARNING"}, "The log is no longer available")
            return {"CANCELLED"}
        context.window_manager.clipboard = "QuadWeave on %s\n%s" % (engine.describe_platform(), text[-20000:])
        self.report({"INFO"}, "Engine log copied")
        return {"FINISHED"}


CLASSES = (
    QUADWEAVE_OT_remesh,
    QUADWEAVE_OT_cancel,
    QUADWEAVE_OT_paint_density,
    QUADWEAVE_OT_reset_density,
    QUADWEAVE_OT_scale_target,
    QUADWEAVE_OT_swap_original,
    QUADWEAVE_OT_add_detail,
    QUADWEAVE_OT_copy_log,
)


def _menu_entry(self, context):
    self.layout.separator()
    self.layout.operator(QUADWEAVE_OT_remesh.bl_idname, icon="MESH_GRID")


MENUS = ("VIEW3D_MT_object", "VIEW3D_MT_sculpt")


@bpy.app.handlers.persistent
def _on_file_loaded(_filepath):
    """Opening a file ends a running modal operator without calling it again."""
    runtime.running = False
    runtime.reset()


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    for name in MENUS:
        menu = getattr(bpy.types, name, None)
        if menu is not None:
            menu.append(_menu_entry)
    bpy.app.handlers.load_post.append(_on_file_loaded)


def unregister():
    if _on_file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_file_loaded)
    for name in MENUS:
        menu = getattr(bpy.types, name, None)
        if menu is not None:
            menu.remove(_menu_entry)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    runtime.running = False
