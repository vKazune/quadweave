import bpy
from bpy.props import IntProperty, StringProperty

from . import engine, pipeline


class QUADWEAVE_OT_clear_cache(bpy.types.Operator):
    bl_idname = "quadweave.clear_cache"
    bl_label = "Clear Cache"
    bl_description = "Delete the stored surface analyses. The next remesh of each object starts from scratch"

    def execute(self, context):
        removed = pipeline.clear_cache(get(context).cache_dir)
        self.report({"INFO"}, "Removed %d cached analyses" % removed)
        return {"FINISHED"}


class QuadWeavePreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    engine_dir: StringProperty(
        name="Custom Engine Folder",
        description="Folder containing your own build of the quadwild and quad_from_patches executables. Leave empty to use the bundled ones",
        subtype="DIR_PATH",
        default="",
    )
    cache_dir: StringProperty(
        name="Cache Folder",
        description="Where surface analyses are stored between runs. Leave empty to use the system temp folder",
        subtype="DIR_PATH",
        default="",
    )
    timeout_minutes: IntProperty(
        name="Time Limit (minutes)",
        description="Stop the engine if a single stage runs longer than this",
        default=30,
        min=1,
        max=600,
    )

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.prop(self, "engine_dir")
        layout.prop(self, "cache_dir")
        layout.prop(self, "timeout_minutes")
        row = layout.row()
        row.operator(QUADWEAVE_OT_clear_cache.bl_idname, icon="TRASH")
        try:
            engine.find_binaries(self.engine_dir)
            layout.label(text="Engine ready (%s)" % engine.platform_tag(), icon="CHECKMARK")
        except engine.EngineError as error:
            column = layout.column()
            column.alert = True
            column.label(text="Engine not available for %s" % engine.platform_tag(), icon="ERROR")
            column.label(text=str(error)[:120])


def get(context):
    return context.preferences.addons[__package__].preferences


def register():
    bpy.utils.register_class(QUADWEAVE_OT_clear_cache)
    bpy.utils.register_class(QuadWeavePreferences)


def unregister():
    bpy.utils.unregister_class(QuadWeavePreferences)
    bpy.utils.unregister_class(QUADWEAVE_OT_clear_cache)
