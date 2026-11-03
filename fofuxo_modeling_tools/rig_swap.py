# SPDX-License-Identifier: GPL-3.0-or-later

"""Swap Rig: move cloth from one rig to another with the same bone names.

A garment made for one MetaHuman body comes with its own rig, whose bones
share their names with every other MetaHuman rig but sit elsewhere. A panel
in the old rig's Armature tab, turned on from its header, poses each bone of
the old rig onto the bone of the same name in the new rig, at rest. The cloth,
still deformed by the old rig, shows in the new proportions with the weights
it was made with; turning it off puts the old rig back at rest. Strength takes
the bones part of the way, and the pose can then be adjusted by hand.

Apply bakes the pose into every mesh the old rig deforms, shape keys
included, and hands them to the new rig: its child, deformed by it.

A height scale goes on the old rig object beforehand, by hand. The bones keep
that scale when posed, so the cloth keeps the width it was scaled to and only
its parts move.
"""

import math

import bpy
import numpy as np
from mathutils import Matrix

from .weight_fit import key_coords, mesh_coords, pinned, to_world

# A bone turned further than this from its match is taken as pointing another
# way by convention, not as the body being different, and only moves: a
# near-zero bone of an imported rig can come flipped.
MAX_TURN = math.radians(90.0)

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Swap Rig", "Trocar de Rig"),
        ("New Rig", "Rig Novo"),
        ("Move Helper Bones", "Mover Ossos Auxiliares"),
    )},
}


def repose(settings, context):
    """Pose the rig for the settings' current values, or put it at rest."""
    rig = settings.id_data
    if settings.enabled and settings.new_rig is not None:
        pose_onto(context, rig, settings.new_rig, settings.helpers, settings.strength)
    else:
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)


def other_armature(settings, obj):
    return obj.type == 'ARMATURE' and obj != settings.id_data


class FofuxoRigSwapSettings(bpy.types.PropertyGroup):
    enabled: bpy.props.BoolProperty(
        name="Swap Rig", default=False, update=repose,
        description="Pose this rig's bones onto the bones of the same name in the new rig, so the cloth it deforms "
                    "shows in the new proportions; off, the rig goes back to rest")
    new_rig: bpy.props.PointerProperty(
        name="New Rig", type=bpy.types.Object, poll=other_armature, update=repose,
        description="Armature the cloth goes to, with the same bone names")
    strength: bpy.props.FloatProperty(
        name="Strength", default=1.0, min=0.0, max=1.0, subtype='FACTOR', update=repose,
        description="How far the bones go from rest to the bones of the same name in the new rig. "
                    "Changing it poses the rig again, over any pose made by hand")
    helpers: bpy.props.BoolProperty(
        name="Move Helper Bones", default=True, update=repose,
        description="Also pose the bones without children in the new rig, as the pectoral, wrist and twist "
                    "helpers, onto their match. Off, they follow their parent")


def pose_onto(context, old_rig, new_rig, helpers, strength=1.0):
    """Pose each bone of the old rig onto the new rig's bone of the same name,
    at rest, keeping the old bone's scale, then take every bone that far from
    rest. Bones without a match, and helpers unless asked, follow their
    parent. Parents first, a level at a time: a bone's pose matrix is read
    against its parent's, which only updates with the view layer."""
    inverse = old_rig.matrix_world.inverted()
    levels = {}
    for bone in old_rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
        levels.setdefault(len(bone.parent_recursive), []).append(bone)
    context.view_layer.update()
    for depth in sorted(levels):
        for bone in levels[depth]:
            target = new_rig.data.bones.get(bone.name)
            if target is None or (not helpers and not target.children and bone.parent is not None):
                continue
            location, rotation, _scale = (new_rig.matrix_world @ target.matrix_local).decompose()
            _location, old_rotation, scale = (old_rig.matrix_world @ bone.bone.matrix_local).decompose()
            turn = old_rotation.rotation_difference(rotation).angle
            if min(turn, 2.0 * math.pi - turn) > MAX_TURN:
                rotation = old_rotation
            bone.matrix = inverse @ Matrix.LocRotScale(location, rotation, scale)
        context.view_layer.update()
    if strength < 1.0:
        for bone in old_rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4).lerp(bone.matrix_basis, strength)
        context.view_layer.update()


def deformed_meshes(rig):
    """Each mesh with an Armature modifier of the rig, with that modifier."""
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for modifier in obj.modifiers:
                if modifier.type == 'ARMATURE' and modifier.object == rig:
                    yield obj, modifier
                    break


def deformed_world(context, obj, modifier):
    """World coordinates of the object's shape keys, or of its mesh without
    any, as the modifier alone deforms them."""
    saved = [(other, other.show_viewport) for other in obj.modifiers]
    for other, _shown in saved:
        other.show_viewport = other == modifier
    keys = obj.data.shape_keys.key_blocks if obj.data.shape_keys else []
    try:
        result = []
        for key in keys or [None]:
            if key is None:
                context.view_layer.update()
                result.append(evaluated_world(context, obj))
            else:
                with pinned(obj, key):
                    context.view_layer.update()
                    result.append(evaluated_world(context, obj))
        return result
    finally:
        for other, shown in saved:
            other.show_viewport = shown
        context.view_layer.update()


def evaluated_world(context, obj):
    evaluated = obj.evaluated_get(context.evaluated_depsgraph_get())
    coords = mesh_coords(evaluated.to_mesh())
    evaluated.to_mesh_clear()
    return to_world(obj, coords)


def rebuild(obj, new_rig, shapes):
    """Make the object a child of the new rig with the same transform, and
    write the deformed shapes into it in that space."""
    obj.parent = new_rig
    obj.parent_type = 'OBJECT'
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_basis = Matrix.Identity(4)
    matrix = np.array(new_rig.matrix_world.inverted())
    local = [coords @ matrix[:3, :3].T + matrix[:3, 3] for coords in shapes]
    keys = obj.data.shape_keys
    if keys:
        for key, coords in zip(keys.key_blocks, local):
            key.data.foreach_set("co", coords.ravel())
        local = [key_coords(keys.reference_key)]
    obj.data.vertices.foreach_set("co", local[0].ravel())
    obj.data.update()


class FOFUXO_OT_rig_swap_apply(bpy.types.Operator):
    """Bake the pose into every mesh this rig deforms, shape keys included, and make them children of the new rig, deformed by it"""

    bl_idname = "object.fofuxo_rig_swap_apply"
    bl_label = "Apply"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        rig = context.object
        if rig is None or rig.type != 'ARMATURE' or rig.fofuxo_rig_swap.new_rig is None:
            cls.poll_message_set("Set the new rig")
            return False
        return True

    def execute(self, context):
        rig = context.object
        settings = rig.fofuxo_rig_swap
        new_rig = settings.new_rig
        meshes = list(deformed_meshes(rig))
        if not meshes:
            self.report({'ERROR'}, f"No mesh has an Armature modifier with {rig.name}")
            return {'CANCELLED'}
        # Baked as seen: turned off, the rig is at rest and the cloth as it was.
        baked = [(obj, modifier, deformed_world(context, obj, modifier)) for obj, modifier in meshes]
        unmatched = set()
        for obj, modifier, shapes in baked:
            if len(shapes[0]) != len(obj.data.vertices):
                self.report({'ERROR'}, f"{obj.name}: the Armature modifier changes the vertex count")
                continue
            rebuild(obj, new_rig, shapes)
            modifier.object = new_rig
            unmatched.update(group.name for group in obj.vertex_groups if group.name not in new_rig.data.bones)
        settings.enabled = False
        if unmatched:
            self.report({'WARNING'}, f"Vertex groups without a bone in {new_rig.name}: {', '.join(sorted(unmatched))}")
        return {'FINISHED'}


class FOFUXO_PT_rig_swap(bpy.types.Panel):
    bl_label = "Swap Rig"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "data"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == 'ARMATURE'

    def draw_header(self, context):
        self.layout.prop(context.object.fofuxo_rig_swap, "enabled", text="")

    def draw(self, context):
        layout = self.layout
        settings = context.object.fofuxo_rig_swap
        layout.prop(settings, "new_rig")
        column = layout.column()
        column.active = settings.enabled
        column.prop(settings, "strength", slider=True)
        column.prop(settings, "helpers")
        layout.operator(FOFUXO_OT_rig_swap_apply.bl_idname, icon='CHECKMARK')


classes = (FofuxoRigSwapSettings, FOFUXO_OT_rig_swap_apply, FOFUXO_PT_rig_swap)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.fofuxo_rig_swap = bpy.props.PointerProperty(type=FofuxoRigSwapSettings)
    bpy.app.translations.register(__name__, TRANSLATIONS)


def unregister():
    bpy.app.translations.unregister(__name__)
    del bpy.types.Object.fofuxo_rig_swap
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
