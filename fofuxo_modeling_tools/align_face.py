# SPDX-License-Identifier: GPL-3.0-or-later

"""Align Face to World: straighten a mesh whose rotation was applied.

The selected faces give a direction (their area-weighted normal, in world
space). The whole mesh turns around the object origin by the smallest rotation
that points that direction along a world axis, so a tilted object comes back
straight while its rotation stays applied. A second run on a face at 90
degrees from the first fixes the turn around that axis, since the smallest
rotation then happens around the axis already aligned.
"""

import bmesh
import bpy
from mathutils import Matrix, Vector

AXES = {
    'POS_X': Vector((1.0, 0.0, 0.0)),
    'NEG_X': Vector((-1.0, 0.0, 0.0)),
    'POS_Y': Vector((0.0, 1.0, 0.0)),
    'NEG_Y': Vector((0.0, -1.0, 0.0)),
    'POS_Z': Vector((0.0, 0.0, 1.0)),
    'NEG_Z': Vector((0.0, 0.0, -1.0)),
}


def selection_normal(obj):
    """World-space normal of the selected faces, or None without a selection."""
    bm = bmesh.from_edit_mesh(obj.data)
    normal_matrix = obj.matrix_world.to_3x3().inverted_safe().transposed()
    total = Vector()
    for face in bm.faces:
        if face.select:
            total += (normal_matrix @ face.normal).normalized() * face.calc_area()
    if total.length < 1e-12:
        return None
    return total.normalized()


def nearest_axis(direction):
    index = max(range(3), key=lambda i: abs(direction[i]))
    axis = Vector()
    axis[index] = 1.0 if direction[index] > 0.0 else -1.0
    return axis


class FOFUXO_OT_align_face_to_world(bpy.types.Operator):
    """Rotate the mesh around its origin so the selected faces point along a world axis"""

    bl_idname = "mesh.fofuxo_align_face_to_world"
    bl_label = "Align Face to World"
    bl_options = {'REGISTER', 'UNDO'}

    axis: bpy.props.EnumProperty(
        name="Axis",
        description="World axis the selected faces will point along",
        items=(
            ('NEAREST', "Nearest", "World axis closest to the faces' current direction"),
            ('POS_X', "+X", ""),
            ('NEG_X', "-X", ""),
            ('POS_Y', "+Y", ""),
            ('NEG_Y', "-Y", ""),
            ('POS_Z', "+Z", ""),
            ('NEG_Z', "-Z", ""),
        ),
        default='NEAREST',
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        # World matrix per mesh, computed while the edit-mode selection is
        # readable.
        transforms = {}
        for obj in context.objects_in_mode_unique_data:
            normal = selection_normal(obj)
            if normal is None:
                continue
            target = nearest_axis(normal) if self.axis == 'NEAREST' else AXES[self.axis]
            pivot = Matrix.Translation(obj.matrix_world.translation)
            rotation = normal.rotation_difference(target).to_matrix().to_4x4()
            world = pivot @ rotation @ pivot.inverted()
            transforms[obj] = obj.matrix_world.inverted_safe() @ world @ obj.matrix_world

        if not transforms:
            self.report({'WARNING'}, "Select at least one face")
            return {'CANCELLED'}

        # Mesh.transform turns shape keys and custom normals too, which an
        # edit-mode BMesh transform would not do for the other shape keys.
        bpy.ops.object.mode_set(mode='OBJECT')
        for obj, matrix in transforms.items():
            obj.data.transform(matrix, shape_keys=True)
            obj.data.update()
        bpy.ops.object.mode_set(mode='EDIT')
        return {'FINISHED'}


classes = (FOFUXO_OT_align_face_to_world,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
