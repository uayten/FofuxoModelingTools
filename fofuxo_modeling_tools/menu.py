# SPDX-License-Identifier: GPL-3.0-or-later

"""Fofuxo submenu at the end of the Add Modifier menu."""

import bpy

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
        layout.operator(FOFUXO_OT_merge_collection_add.bl_idname, icon='OUTLINER_COLLECTION')
        layout.operator(FOFUXO_OT_spherical_bend_add.bl_idname, icon='SPHERECURVE')
        layout.operator(FOFUXO_OT_arabesque_add.bl_idname, icon='CURVE_BEZCURVE')
        layout.operator(FOFUXO_OT_offset_2d_add.bl_idname, icon='MOD_OUTLINE')
        layout.operator(FOFUXO_OT_shadow_2d_add.bl_idname, icon='MOD_OPACITY')
        layout.operator(FOFUXO_OT_clip_2d_add.bl_idname, icon='MOD_BOOLEAN')
        layout.operator(FOFUXO_OT_weight_fit_add.bl_idname, icon='MOD_DATA_TRANSFER')


def draw_modifier_menu(self, context):
    self.layout.menu(FOFUXO_MT_modifier_add.bl_idname)


def remove_stale_entries():
    """Drop an entry left by another copy of this module: reinstalling the
    add-on in a running Blender can leave one, which doubles the submenu."""
    add_menu = bpy.types.OBJECT_MT_modifier_add
    for draw in list(getattr(add_menu.draw, "_draw_funcs", ())):
        if draw.__name__ == draw_modifier_menu.__name__ and draw.__module__.endswith(MODULE_SUFFIX):
            add_menu.remove(draw)


classes = (FOFUXO_MT_modifier_add,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    remove_stale_entries()
    bpy.types.OBJECT_MT_modifier_add.append(draw_modifier_menu)


def unregister():
    bpy.types.OBJECT_MT_modifier_add.remove(draw_modifier_menu)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
