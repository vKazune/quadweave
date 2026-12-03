import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty

PRESETS = {
    "ORGANIC": {"detect_angle": False, "sharp_angle": 35.0, "adaptive_density": 0.5},
    "HARD_SURFACE": {"detect_angle": True, "sharp_angle": 25.0, "adaptive_density": 0.0},
}


def _apply_preset(self, context):
    for name, value in PRESETS[self.preset].items():
        setattr(self, name, value)


def _get_triangles(self):
    return self.target_quads * 2


def _set_triangles(self, value):
    self.target_quads = max(value // 2, 20)


class QuadWeaveSettings(bpy.types.PropertyGroup):
    target_quads: IntProperty(
        name="Target Quads",
        description="Approximate number of quads in the result",
        default=5000,
        min=20,
        soft_max=100000,
        max=2000000,
    )
    target_triangles: IntProperty(
        name="Triangles",
        description="The same target as a triangle budget, for game engines that count triangles. Two triangles per quad",
        min=40,
        soft_max=200000,
        max=4000000,
        get=_get_triangles,
        set=_set_triangles,
    )
    preset: EnumProperty(
        name="Surface",
        description="Starting point for the settings below",
        items=(
            ("ORGANIC", "Organic", "Characters, creatures and sculpts: smooth flow, denser quads where the surface bends"),
            ("HARD_SURFACE", "Hard Surface", "Props, weapons and vehicles: edge loops follow sharp edges"),
        ),
        default="ORGANIC",
        update=_apply_preset,
    )

    adaptive_density: FloatProperty(
        name="Adaptive Size",
        description="Smaller quads in curved areas and larger quads in flat ones. 0 keeps all quads the same size",
        default=0.5,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
    )
    use_painted_density: BoolProperty(
        name="Painted Density",
        description="Use the 'QuadWeave Density' vertex group: weight 1 is densest, 0 is coarsest, 0.5 is unchanged",
        default=False,
    )
    density_range: FloatProperty(
        name="Paint Range",
        description="How many times denser a fully painted area is than an unpainted one",
        default=4.0,
        min=1.5,
        max=16.0,
    )

    detect_angle: BoolProperty(
        name="Detect Sharp Edges",
        description="Keep edges sharper than the angle as hard edge loops",
        default=False,
    )
    sharp_angle: FloatProperty(
        name="Angle",
        description="Edges whose faces meet at more than this angle count as sharp",
        default=35.0,
        min=5.0,
        max=120.0,
    )
    use_sharp: BoolProperty(
        name="Marked Sharp",
        description="Run edge loops along edges marked sharp",
        default=False,
    )
    use_seams: BoolProperty(
        name="UV Seams",
        description="Run edge loops along UV seams",
        default=False,
    )
    use_creases: BoolProperty(
        name="Creases",
        description="Run edge loops along creased edges",
        default=False,
    )
    use_materials: BoolProperty(
        name="Material Borders",
        description="Run edge loops along the borders between materials",
        default=False,
    )

    symmetry_x: BoolProperty(name="X", description="Mirror the +X half across the object's local X axis", default=False)
    symmetry_y: BoolProperty(name="Y", description="Mirror the +Y half across the object's local Y axis", default=False)
    symmetry_z: BoolProperty(name="Z", description="Mirror the +Z half across the object's local Z axis", default=False)

    project: BoolProperty(
        name="Project to Original",
        description="Snap the new vertices onto the original surface so no volume is lost",
        default=True,
    )
    shade_smooth: BoolProperty(
        name="Shade Smooth",
        description="Smooth shading, with edges above the sharp angle kept hard",
        default=True,
    )
    transfer_materials: BoolProperty(
        name="Keep Materials",
        description="Copy material slots and assign each new face the material of the surface beneath it",
        default=True,
    )
    unwrap_uvs: BoolProperty(
        name="Unwrap UVs",
        description="Create a Smart UV Project unwrap on the result",
        default=False,
    )
    show_wireframe: BoolProperty(
        name="Show Wireframe",
        description="Draw the wireframe on the result so the new topology is visible straight away",
        default=True,
    )
    hide_original: BoolProperty(
        name="Hide Original",
        description="Hide the source object when the result is ready. It is never modified or deleted",
        default=True,
    )

    lod_count: IntProperty(
        name="Extra LODs",
        description="Additional, lighter versions built from the same analysis",
        default=0,
        min=0,
        max=6,
    )
    lod_ratio: FloatProperty(
        name="LOD Ratio",
        description="Quad count of each LOD relative to the previous one",
        default=0.5,
        min=0.1,
        max=0.9,
        subtype="FACTOR",
    )

    detail: EnumProperty(
        name="Detail",
        description="Resolution of the surface analysis. Higher levels follow smaller shapes and take longer",
        items=(
            ("NORMAL", "Normal", "Fast. Right for most models"),
            ("HIGH", "High", "About twice the analysis resolution and roughly twice the time"),
            ("ULTRA", "Very High", "About four times the analysis resolution; expect several times the wait"),
        ),
        default="NORMAL",
    )
    apply_modifiers: BoolProperty(
        name="Use Modifiers",
        description="Remesh the object as it appears with its modifiers applied",
        default=True,
    )
    clean_input: BoolProperty(
        name="Clean Input",
        description="Merge duplicate vertices and drop loose or zero-area geometry before remeshing",
        default=True,
    )
    simplify_input: BoolProperty(
        name="Simplify Dense Input",
        description="Decimate very dense meshes before analysis. Much faster, and projection restores the shape",
        default=True,
    )
    simplify_budget: IntProperty(
        name="Triangle Budget",
        description="Meshes above this triangle count are decimated down to it first",
        default=200000,
        min=10000,
        max=5000000,
    )
    alpha: FloatProperty(
        name="Size Fidelity",
        description="Higher values keep quad sizes closer to the target; lower values favour fewer irregular vertices",
        default=0.005,
        min=0.001,
        max=0.2,
        precision=3,
    )
    align_singularities: BoolProperty(
        name="Align Poles",
        description="Line up irregular vertices with each other for longer, straighter edge loops",
        default=True,
    )

    show_density: BoolProperty(default=True)
    show_features: BoolProperty(default=True)
    show_output: BoolProperty(default=False)
    show_lods: BoolProperty(default=False)
    show_advanced: BoolProperty(default=False)


def register():
    bpy.utils.register_class(QuadWeaveSettings)
    bpy.types.Scene.quadweave = PointerProperty(type=QuadWeaveSettings)
    bpy.types.Object.quadweave_source = PointerProperty(
        type=bpy.types.Object,
        name="Remeshed From",
        description="The object this mesh was remeshed from",
    )


def unregister():
    del bpy.types.Object.quadweave_source
    del bpy.types.Scene.quadweave
    bpy.utils.unregister_class(QuadWeaveSettings)
