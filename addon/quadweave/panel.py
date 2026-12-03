import bpy

from .operators import REMESH_MODES, find_pair, runtime
from .source import DENSITY_GROUP


def _section(layout, settings, flag, title):
    box = layout.box()
    row = box.row(align=True)
    opened = getattr(settings, flag)
    row.prop(settings, flag, text="", emboss=False, icon="DOWNARROW_HLT" if opened else "RIGHTARROW")
    row.label(text=title)
    return box if opened else None


class QUADWEAVE_PT_main(bpy.types.Panel):
    bl_idname = "QUADWEAVE_PT_main"
    bl_label = "QuadWeave"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "QuadWeave"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.quadweave

        if runtime.running:
            column = layout.column(align=True)
            if hasattr(column, "progress"):
                column.progress(factor=min(max(runtime.progress, 0.0), 1.0), text=runtime.message or "Working")
            else:
                column.label(text="%s  %d%%" % (runtime.message or "Working", runtime.progress * 100))
            column.operator("quadweave.cancel", icon="CANCEL")
            layout.label(text="Esc also cancels", icon="INFO")
            return

        column = layout.column(align=True)
        column.scale_y = 1.6
        column.operator("quadweave.remesh", icon="MESH_GRID")
        if context.mode not in REMESH_MODES:
            layout.label(text="Remesh from Object or Sculpt Mode", icon="INFO")

        column = layout.column(align=True)
        row = column.row(align=True)
        row.prop(settings, "target_quads")
        row.operator("quadweave.scale_target", text="/2").factor = 0.5
        row.operator("quadweave.scale_target", text="x2").factor = 2.0
        column.prop(settings, "target_triangles")
        column.separator()
        row = column.row(align=True)
        row.prop(settings, "preset", expand=True)

        row = layout.row(align=True)
        row.label(text="Symmetry")
        row.prop(settings, "symmetry_x", toggle=True)
        row.prop(settings, "symmetry_y", toggle=True)
        row.prop(settings, "symmetry_z", toggle=True)

        box = _section(layout, settings, "show_density", "Quad Size")
        if box is not None:
            column = box.column(align=True)
            column.prop(settings, "adaptive_density", slider=True)
            column.separator()
            column.prop(settings, "use_painted_density")
            sub = column.column(align=True)
            sub.active = settings.use_painted_density
            sub.prop(settings, "density_range")
            row = column.row(align=True)
            row.operator("quadweave.paint_density", icon="BRUSH_DATA")
            row.operator("quadweave.reset_density", text="", icon="LOOP_BACK")
            obj = context.view_layer.objects.active
            if settings.use_painted_density and obj is not None and obj.type == "MESH":
                if DENSITY_GROUP not in obj.vertex_groups:
                    column.label(text="Nothing painted on this object yet", icon="INFO")

        box = _section(layout, settings, "show_features", "Edge Loops")
        if box is not None:
            column = box.column(align=True)
            row = column.row(align=True)
            row.prop(settings, "detect_angle")
            sub = row.row(align=True)
            sub.active = settings.detect_angle
            sub.prop(settings, "sharp_angle", text="")
            column.separator()
            column.label(text="Follow:")
            grid = column.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
            grid.prop(settings, "use_sharp", toggle=True)
            grid.prop(settings, "use_seams", toggle=True)
            grid.prop(settings, "use_creases", toggle=True)
            grid.prop(settings, "use_materials", toggle=True)

        box = _section(layout, settings, "show_output", "Result")
        if box is not None:
            column = box.column(align=True)
            column.prop(settings, "project")
            column.prop(settings, "shade_smooth")
            column.prop(settings, "transfer_materials")
            column.prop(settings, "unwrap_uvs")
            column.prop(settings, "show_wireframe")
            column.prop(settings, "hide_original")

        box = _section(layout, settings, "show_lods", "LODs")
        if box is not None:
            column = box.column(align=True)
            column.prop(settings, "lod_count")
            sub = column.column(align=True)
            sub.active = settings.lod_count > 0
            sub.prop(settings, "lod_ratio", slider=True)
            if settings.lod_count > 0:
                counts = [settings.target_quads]
                for level in range(1, settings.lod_count + 1):
                    counts.append(max(int(round(settings.target_quads * settings.lod_ratio ** level)), 8))
                column.label(text="Quads: " + ", ".join("{:,}".format(count) for count in counts))
                column.label(text="Triangles: " + ", ".join("{:,}".format(count * 2) for count in counts))

        box = _section(layout, settings, "show_advanced", "Advanced")
        if box is not None:
            column = box.column(align=True)
            column.prop(settings, "detail")
            column.separator()
            column.prop(settings, "apply_modifiers")
            column.prop(settings, "clean_input")
            column.prop(settings, "simplify_input")
            sub = column.column(align=True)
            sub.active = settings.simplify_input
            sub.prop(settings, "simplify_budget")
            column.separator()
            column.prop(settings, "align_singularities")
            column.prop(settings, "alpha")

        if context.mode == "OBJECT" and find_pair(context)[0] is not None:
            column = layout.column(align=True)
            column.operator("quadweave.swap_original", icon="ARROW_LEFTRIGHT")
            column.operator("quadweave.add_detail", icon="MOD_SUBSURF")

        if runtime.error:
            box = layout.box()
            column = box.column(align=True)
            column.alert = True
            column.label(text="Remesh failed", icon="ERROR")
            for line in _wrap(runtime.error, 44):
                column.label(text=line)
            box.operator("quadweave.copy_log", icon="COPYDOWN")

        for stats in runtime.results:
            box = layout.box()
            column = box.column(align=True)
            column.label(text=stats.name, icon="CHECKMARK")
            for entry in stats.lods:
                text = "{:,} quads  ·  {:,} tris  ·  {:,} verts".format(
                    entry["quads"], entry["quads"] * 2 + entry["other"], entry["verts"]
                )
                column.label(text=text)
            detail = "{:,} poles  ·  {:.1f}s".format(stats.poles, stats.seconds)
            if stats.cached:
                detail += "  ·  reused analysis"
            column.label(text=detail)
            for warning in stats.warnings:
                column.label(text=warning, icon="INFO")


def _wrap(text, width):
    lines = []
    current = ""
    for word in text.split():
        if current and len(current) + len(word) + 1 > width:
            lines.append(current)
            current = word
        else:
            current = (current + " " + word).strip()
    if current:
        lines.append(current)
    return lines[:8]


def register():
    bpy.utils.register_class(QUADWEAVE_PT_main)


def unregister():
    bpy.utils.unregister_class(QUADWEAVE_PT_main)
