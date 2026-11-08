# SPDX-License-Identifier: GPL-3.0-or-later

"""Fofuxo entries in Blender's menus: a submenu at the end of the Add Modifier
menu, and Align to World in the edit-mesh context, Face and Edge menus."""

import bpy

from .align_world import FOFUXO_OT_align_to_world
from .angle_mirror import FOFUXO_OT_angle_mirror_add
from .arabesque import FOFUXO_OT_arabesque_add
from .clip_2d import FOFUXO_OT_clip_2d_add
from .merge_collection import FOFUXO_OT_merge_collection_add
from .offset_2d import FOFUXO_OT_offset_2d_add
from .shadow_2d import FOFUXO_OT_shadow_2d_add
from .spherical_bend import FOFUXO_OT_spherical_bend_add
from .weight_fit import FOFUXO_OT_weight_fit_add

# End of this module's name, whichever repository the add-on is installed in.
MODULE_SUFFIX = "fofuxo_modeling_tools.menu"


class FOFUXO_MT_modifier_add(bpy.types.Menu):
    bl_idname = "FOFUXO_MT_modifier_add"
    bl_label = "Fofuxo"

    def draw(self, context):
        layout = self.layout
        layout.operator(FOFUXO_OT_angle_mirror_add.bl_idname, icon='MOD_MIRROR')
        layout.operator(FOFUXO_OT_merge_collection_add.bl_idname, icon='OUTLINER_COLLECTION')
        layout.operator(FOFUXO_OT_spherical_bend_add.bl_idname, icon='SPHERECURVE')
        layout.operator(FOFUXO_OT_arabesque_add.bl_idname, icon='CURVE_BEZCURVE')
        layout.operator(FOFUXO_OT_offset_2d_add.bl_idname, icon='MOD_OUTLINE')
        layout.operator(FOFUXO_OT_shadow_2d_add.bl_idname, icon='MOD_OPACITY')
        layout.operator(FOFUXO_OT_clip_2d_add.bl_idname, icon='MOD_BOOLEAN')
        layout.operator(FOFUXO_OT_weight_fit_add.bl_idname, icon='MOD_DATA_TRANSFER')


def draw_modifier_menu(self, context):
    self.layout.menu(FOFUXO_MT_modifier_add.bl_idname)


def draw_align_world(self, context):
    layout = self.layout
    layout.separator()
    layout.operator(FOFUXO_OT_align_to_world.bl_idname, icon='ORIENTATION_GLOBAL')


# Menu each draw function is appended to.
MENU_ENTRIES = (
    ("OBJECT_MT_modifier_add", draw_modifier_menu),
    ("VIEW3D_MT_edit_mesh_context_menu", draw_align_world),
    ("VIEW3D_MT_edit_mesh_faces", draw_align_world),
    ("VIEW3D_MT_edit_mesh_edges", draw_align_world),
)


def remove_stale_entries(menu, draw_func):
    """Drop an entry left by another copy of this module: reinstalling the
    add-on in a running Blender can leave one, which doubles the entry."""
    for draw in list(getattr(menu.draw, "_draw_funcs", ())):
        if draw.__name__ == draw_func.__name__ and draw.__module__.endswith(MODULE_SUFFIX):
            menu.remove(draw)


classes = (FOFUXO_MT_modifier_add,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    for menu_name, draw_func in MENU_ENTRIES:
        menu = getattr(bpy.types, menu_name)
        remove_stale_entries(menu, draw_func)
        menu.append(draw_func)


def unregister():
    for menu_name, draw_func in reversed(MENU_ENTRIES):
        getattr(bpy.types, menu_name).remove(draw_func)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
