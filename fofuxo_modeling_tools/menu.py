# SPDX-License-Identifier: GPL-3.0-or-later

"""Fofuxo entries in Blender's menus: a submenu at the end of the Add Modifier
menu, Align to World in the edit-mesh context, Face and Edge menus, and Circle
and Center Circle in the edit-mesh context and Edge menus, Quick Origin in the
edit-mesh, edit-curve and edit-curves context menus, and Modifiers with Shape Keys in the object Apply menu
(Ctrl+A)."""

import bpy

from .align_world import FOFUXO_OT_align_to_world
from .angle_mirror import FOFUXO_OT_angle_mirror_add
from .apply_shape_keys import FOFUXO_OT_apply_modifiers_shape_keys
from .arabesque import FOFUXO_OT_arabesque_add
from .circle import FOFUXO_OT_center_circle, FOFUXO_OT_circle
from .clip_2d import FOFUXO_OT_clip_2d_add
from .merge_collection import FOFUXO_OT_merge_collection_add
from .offset_2d import FOFUXO_OT_offset_2d_add
from .quick_origin import FOFUXO_OT_quick_origin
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


def draw_align_world_and_circle(self, context):
    draw_align_world(self, context)
    self.layout.operator(FOFUXO_OT_circle.bl_idname, icon='MESH_CIRCLE')
    self.layout.operator(FOFUXO_OT_center_circle.bl_idname, icon='PIVOT_CURSOR')


def draw_quick_origin(self, context):
    self.layout.operator(FOFUXO_OT_quick_origin.bl_idname, icon='OBJECT_ORIGIN')


def draw_context_menu(self, context):
    draw_align_world_and_circle(self, context)
    draw_quick_origin(self, context)


def draw_curve_context_menu(self, context):
    self.layout.separator()
    draw_quick_origin(self, context)


def draw_apply_shape_keys(self, context):
    layout = self.layout
    layout.separator()
    layout.operator(FOFUXO_OT_apply_modifiers_shape_keys.bl_idname, icon='SHAPEKEY_DATA')


# Menu each draw function is added to.
MENU_ENTRIES = (
    ("OBJECT_MT_modifier_add", draw_modifier_menu),
    ("VIEW3D_MT_edit_mesh_context_menu", draw_context_menu),
    ("VIEW3D_MT_edit_curve_context_menu", draw_curve_context_menu),
    ("VIEW3D_MT_edit_curves_context_menu", draw_curve_context_menu),
    ("VIEW3D_MT_edit_mesh_faces", draw_align_world),
    ("VIEW3D_MT_edit_mesh_edges", draw_align_world_and_circle),
    ("VIEW3D_MT_object_apply", draw_apply_shape_keys),
)


def remove_stale_entries(menu):
    """Drop the entries left by another copy of this module: reinstalling the
    add-on in a running Blender can leave them, which doubles an entry or keeps
    one an older version drew with a function of another name."""
    for draw in list(getattr(menu.draw, "_draw_funcs", ())):
        if getattr(draw, "__module__", "").endswith(MODULE_SUFFIX):
            menu.remove(draw)


def add_after_builtin(menu, draw_func):
    """Add draw_func right after the menu's own items, ahead of what other
    add-ons appended: legacy add-ons load before extensions, so a plain
    append would put this entry below theirs."""
    draw_funcs = menu._dyn_ui_initialize()
    builtin = [i for i, draw in enumerate(draw_funcs) if getattr(draw, "__module__", "").startswith("bl_ui")]
    draw_funcs.insert(builtin[-1] + 1 if builtin else len(draw_funcs), draw_func)


classes = (FOFUXO_MT_modifier_add,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    for menu_name, draw_func in MENU_ENTRIES:
        menu = getattr(bpy.types, menu_name)
        remove_stale_entries(menu)
        if draw_func is not draw_modifier_menu:
            add_after_builtin(menu, draw_func)
        else:
            menu.append(draw_func)


def unregister():
    for menu_name, draw_func in reversed(MENU_ENTRIES):
        getattr(bpy.types, menu_name).remove(draw_func)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
