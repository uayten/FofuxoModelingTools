# SPDX-License-Identifier: GPL-3.0-or-later

"""Quick Origin: move the origin of the objects in Edit Mode to the middle of
the selected vertices or control points, leaving the geometry where it is.
Works on meshes, curves (Bezier, NURBS, poly) and Curves objects.

Replaces the legacy "Quick Origin" add-on, whose operator had no undo flag:
each operator it called pushed its own undo step, half of them in Object Mode
and half in Edit Mode, and Ctrl+Z then restored the mesh without the object's
location, so the object jumped. Here the whole change is one undo step.

The work is done by Blender's own Set Origin > Origin to 3D Cursor, which
also keeps shape keys and other users of the data in place; the cursor goes
to the point for the duration of the operator and comes back. Set Origin
keeps the children of a mesh in place, but on a curve it computes their parent
inverse with the parent's old matrix and they move by the origin's shift, so
children that moved get their parent inverse corrected.
The point is the median of the selected points in world space, or the
centre of their bounding box when the pivot point is Bounding Box Center, as
Cursor to Selected does. A Bezier point counts by its control point when that
is selected, otherwise by its selected handles.
"""

import bmesh
import bpy
from mathutils import Vector


# Object type handled in each Edit Mode.
MODE_TYPES = {'EDIT_MESH': 'MESH', 'EDIT_CURVE': 'CURVE', 'EDIT_CURVES': 'CURVES'}


def curve_selection(curve):
    for spline in curve.splines:
        if spline.type == 'BEZIER':
            for point in spline.bezier_points:
                if point.select_control_point:
                    yield point.co
                else:
                    if point.select_left_handle:
                        yield point.handle_left
                    if point.select_right_handle:
                        yield point.handle_right
        else:
            yield from (point.co.xyz for point in spline.points if point.select)


def curves_selection(curves):
    """Selected points of a Curves object: no .selection attribute means all."""
    selection = curves.attributes.get(".selection")
    if selection is None:
        yield from (point.position for point in curves.points)
    elif selection.domain == 'CURVE':
        for curve, flag in zip(curves.curves, selection.data):
            if flag.value:
                yield from (point.position for point in curve.points)
    else:
        for point, flag in zip(curves.points, selection.data):
            if flag.value:
                yield point.position


def selected_points(obj):
    """Selected points of obj in object space."""
    if obj.type == 'MESH':
        return [v.co.copy() for v in bmesh.from_edit_mesh(obj.data).verts if v.select]
    if obj.type == 'CURVE':
        return [co.copy() for co in curve_selection(obj.data)]
    return [Vector(co) for co in curves_selection(obj.data)]


def matrices_close(a, b):
    return all(abs(x - y) < 1e-5 for row_a, row_b in zip(a, b) for x, y in zip(row_a, row_b))


def keep_children_in_place(parents):
    """Put back the children Set Origin moved, through their parent inverse.

    parents: (object, [(child, world matrix before)]). The child's world
    matrix is parent @ parent inverse @ basis, so the world-space fix goes
    into the parent inverse conjugated by the parent's matrix.
    """
    for obj, children in parents:
        parent = obj.matrix_world
        for child, child_before in children:
            if not matrices_close(child.matrix_world, child_before):
                fix = child_before @ child.matrix_world.inverted_safe()
                child.matrix_parent_inverse = parent.inverted_safe() @ fix @ parent @ child.matrix_parent_inverse


def selection_point(context, selections):
    """World-space point of the selections, a list of (object, local points), or None."""
    points = [obj.matrix_world @ co for obj, local in selections for co in local]
    if not points:
        return None
    if context.scene.tool_settings.transform_pivot_point == 'BOUNDING_BOX_CENTER':
        low = Vector(min(p[i] for p in points) for i in range(3))
        high = Vector(max(p[i] for p in points) for i in range(3))
        return (low + high) / 2.0
    return sum(points, Vector()) / len(points)


class FOFUXO_OT_quick_origin(bpy.types.Operator):
    """Move the object's origin to the middle of the selected points, keeping the geometry in place"""

    bl_idname = "object.fofuxo_quick_origin"
    bl_label = "Quick Origin"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode in MODE_TYPES

    def execute(self, context):
        object_type = MODE_TYPES[context.mode]
        selections = [(obj, selected_points(obj)) for obj in context.objects_in_mode if obj.type == object_type]
        targets = [obj for obj, local in selections if local]
        # Set Origin moves the other selected users of the data along with it,
        # and leaves the unselected ones with the geometry shifted under them.
        data = {obj.data for obj in targets}
        targets += [obj for obj in context.view_layer.objects
                    if obj.data in data and obj not in targets and obj.library is None]
        point = selection_point(context, selections)
        if point is None:
            self.report({'WARNING'}, "Select one or more points")
            return {'CANCELLED'}

        parents = [
            (obj, [(child, child.matrix_world.copy()) for child in obj.children if child.parent_type == 'OBJECT'])
            for obj in targets
        ]
        cursor = context.scene.cursor
        cursor_location = cursor.location.copy()
        bpy.ops.object.mode_set(mode='OBJECT')
        try:
            cursor.location = point
            # Only the objects with a selection: other selected objects keep their origin.
            with context.temp_override(selected_editable_objects=targets):
                bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
            context.view_layer.update()
            keep_children_in_place(parents)
        finally:
            cursor.location = cursor_location
            bpy.ops.object.mode_set(mode='EDIT')
        return {'FINISHED'}


classes = (FOFUXO_OT_quick_origin,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
