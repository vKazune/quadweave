# SPDX-License-Identifier: GPL-3.0-or-later

bl_info = {
    "name": "QuadWeave",
    "author": "vKazune",
    "version": (1, 1, 0),
    "blender": (4, 2, 0),
    "location": "3D Viewport > Sidebar > QuadWeave",
    "description": "Automatic quad remeshing with clean edge flow",
    "category": "Mesh",
}

from . import operators, panel, preferences, properties

MODULES = (preferences, properties, operators, panel)


def register():
    for module in MODULES:
        module.register()


def unregister():
    for module in reversed(MODULES):
        module.unregister()
