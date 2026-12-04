# SPDX-License-Identifier: GPL-3.0-or-later

"""Angle Mirror: Geometry Nodes modifier that mirrors across rotated planes.

It works like the stock Mirror modifier, X then Y then Z, but the three
mirror planes are first turned by Rotation (45 degrees around Z by default),
in the object's local space. No empty is needed: the planes always go through
the object's origin and follow it.

Bisect removes what is behind each plane before mirroring (Flip keeps the
other side). Faces fully behind are deleted; a vertex behind that is still
used by a kept face slides to where its edges cross the plane, so a face that
crosses the plane is cut there. Merge welds the vertices that lie within
Merge Distance / 2 of the plane with their mirrored copies.

Clipping works like the stock Mirror's, in Edit Mode: a vertex that was on a
mirror plane (within Merge Distance / 2) stays on it, and a vertex that would
cross a plane stops on it. The stock clipping lives in Blender's transform
code and only looks at Mirror modifiers, so here a depsgraph handler does it
after each update; inside the node group the Clipping input only feeds a
switch with the same geometry on both sides, so it is not greyed out. Unlike
the stock Mirror, the UVs are not mirrored.
"""

import math

import bmesh
import bpy
import mathutils
from bpy.app.handlers import persistent

from .arabesque import Builder, restore_modifier_inputs, save_modifier_inputs

GROUP_NAME = "Angle Mirror"
# Custom property that marks the node group as created by this tool. Its
# value is the version of the node setup (see arabesque.py).
GROUP_KEY = "fofuxo_angle_mirror"
GROUP_VERSION = 3
AXES = ("X", "Y", "Z")
DEFAULT_ROTATION = (0.0, 0.0, math.radians(45.0))
# Face attribute that marks the Bisect box inside the node group.
BOX_ATTRIBUTE = "fofuxo_bisect_box"
# Point attribute that marks the vertices of the faces cut by Bisect, and
# how close the two copies of each one are when they are welded back.
SEAM_ATTRIBUTE = "fofuxo_bisect_seam"
SEAM_DISTANCE = 1e-5


def find_group():
    for group in bpy.data.node_groups:
        if group.get(GROUP_KEY):
            return group
    return None


def ensure_group():
    group = find_group()
    if group is None:
        group = bpy.data.node_groups.new(GROUP_NAME, 'GeometryNodeTree')
        build_group(group)
    else:
        upgrade_group(group)
    return group


def upgrade_group(group):
    """Rebuild a group from an older version in place, keeping what the
    modifiers using it were set to."""
    if group[GROUP_KEY] == GROUP_VERSION:
        return
    settings = save_modifier_inputs(group)
    build_group(group)
    restore_modifier_inputs(group, settings)


@persistent
def upgrade_on_load(_filepath=None):
    group = find_group()
    if group is not None:
        upgrade_group(group)


def build_interface(interface):
    interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    specs = [
        (axis, 'NodeSocketBool', axis == "X", None, None, None, f"Mirror across the rotated {axis} plane")
        for axis in AXES
    ]
    specs += [
        ("Rotation", 'NodeSocketRotation', DEFAULT_ROTATION, None, None, None,
         "Rotation of the mirror planes in the object's local space"),
        ("Bisect", 'NodeSocketBool', False, None, None, None,
         "Remove what is behind each mirror plane before mirroring"),
        ("Flip", 'NodeSocketBool', False, None, None, None,
         "With Bisect, keep the other side of each mirror plane"),
        ("Merge", 'NodeSocketBool', True, None, None, None,
         "Weld the vertices on the mirror plane with their mirrored copies"),
        ("Merge Distance", 'NodeSocketFloat', 0.001, 0.0, 10.0, 'DISTANCE',
         "Vertices closer than this to their mirrored copy are welded, in local units"),
        ("Clipping", 'NodeSocketBool', False, None, None, None,
         "In Edit Mode, keep vertices on the mirror planes and stop them from crossing a plane"),
    ]
    for name, socket_type, default, minimum, maximum, subtype, description in specs:
        socket = interface.new_socket(name, in_out='INPUT', socket_type=socket_type)
        socket.default_value = default
        if minimum is not None:
            socket.min_value = minimum
            socket.max_value = maximum
        if subtype:
            socket.subtype = subtype
        socket.description = description
    interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')


def bisect(b, location, geometry, normal, rotation, sign):
    """geometry cut by the plane, without what is behind it (the side normal
    times sign points away from).

    Faces fully behind are deleted. The faces that cross the plane are
    separated and a box as big as them, one face on the plane and the rest
    behind it, is subtracted with the Exact boolean, which cuts them where
    they cross (the Float solver is ten times faster but misses cuts). The box's own faces are deleted from the result, so the cut
    stays open, as in the stock Bisect. Only the crossing faces go through
    the boolean, which is the slow part; they are welded back to the rest
    along the vertices they shared.
    """
    x, y = location
    position = b.node('GeometryNodeInputPosition', (x, y - 300)).outputs["Position"]
    distance = b.math('MULTIPLY', (x + 300, y - 300),
                      b.vector_math('DOT_PRODUCT', (x + 150, y - 300), position, normal), sign)
    behind = b.compare('FLOAT', 'LESS_THAN', (x + 450, y - 250), distance, 0.0)
    front = b.compare('FLOAT', 'GREATER_THAN', (x + 450, y - 400), distance, 0.0)
    # Read on the points, then averaged over each face: Position read on the
    # face domain would be the face's center.
    any_behind = b.node('GeometryNodeFieldOnDomain', (x + 600, y - 250), domain='FACE', data_type='FLOAT')
    b.connect(any_behind, {"Value": on_points(b, (x + 550, y - 150), b.switch('FLOAT', (x + 500, y - 150), behind, 0.0, 1.0))})
    any_front = b.node('GeometryNodeFieldOnDomain', (x + 600, y - 450), domain='FACE', data_type='FLOAT')
    b.connect(any_front, {"Value": on_points(b, (x + 550, y - 550), b.switch('FLOAT', (x + 500, y - 550), front, 0.0, 1.0))})
    has_behind = b.compare('FLOAT', 'GREATER_THAN', (x + 800, y - 250), any_behind.outputs["Value"], 0.0)
    has_front = b.compare('FLOAT', 'GREATER_THAN', (x + 800, y - 450), any_front.outputs["Value"], 0.0)
    crossing = b.boolean('AND', (x + 1000, y - 350), has_behind, has_front)
    fully_behind = b.boolean('AND', (x + 1000, y - 200), has_behind, b.boolean('NOT', (x + 900, y - 550), has_front))

    gone = b.node('GeometryNodeDeleteGeometry', (x + 1200, y), domain='FACE', mode='ALL')
    b.connect(gone, {"Geometry": geometry, "Selection": fully_behind})
    # Loose vertices and edges behind the plane.
    neighbors = b.node('GeometryNodeInputMeshVertexNeighbors', (x + 1200, y - 300))
    loose = b.compare('INT', 'EQUAL', (x + 1400, y - 300), neighbors.outputs["Face Count"], 0)
    loose_gone = b.node('GeometryNodeDeleteGeometry', (x + 1600, y), domain='POINT', mode='ALL')
    b.connect(loose_gone, {"Geometry": gone.outputs["Geometry"],
                           "Selection": b.boolean('AND', (x + 1500, y - 250), behind, loose)})
    # The points of the crossing faces, to weld the two parts back.
    seam = b.node('GeometryNodeFieldOnDomain', (x + 1400, y - 500), domain='POINT', data_type='FLOAT')
    b.connect(seam, {"Value": b.switch('FLOAT', (x + 1200, y - 500), crossing, 0.0, 1.0)})
    marked = b.store((x + 1800, y), loose_gone.outputs["Geometry"], SEAM_ATTRIBUTE, seam.outputs["Value"], 'FLOAT')
    split = b.node('GeometryNodeSeparateGeometry', (x + 2000, y), domain='FACE')
    b.connect(split, {"Geometry": marked, "Selection": crossing})
    crossing_part = split.outputs["Selection"]

    bx, by = x + 2000, y - 700
    bounds = b.node('GeometryNodeBoundBox', (bx, by))
    b.connect(bounds, {"Geometry": crossing_part})
    reach = b.math('ADD', (bx + 200, by), b.vector_math('LENGTH', (bx + 200, by + 100), bounds.outputs["Min"]),
                   b.vector_math('LENGTH', (bx + 200, by - 100), bounds.outputs["Max"]))
    half_size = b.math('ADD', (bx + 400, by), reach, 1.0)
    size = b.math('MULTIPLY', (bx + 550, by), half_size, 2.0)
    box = b.node('GeometryNodeMeshCube', (bx + 700, by))
    b.connect(box, {"Size": b.vector((bx + 600, by - 150), size, size, size)})
    # The box's faces are along the rotated axes, so one of them faces normal.
    offset = scale(b, (bx + 700, by - 300), normal, b.math('MULTIPLY', (bx + 600, by - 300), half_size, b.math(
        'MULTIPLY', (bx + 500, by - 350), sign, -1.0)))
    placed = b.node('GeometryNodeTransform', (bx + 900, by))
    b.connect(placed, {"Geometry": box.outputs["Mesh"], "Translation": offset, "Rotation": rotation})
    box_marked = b.store((bx + 1100, by), placed.outputs["Geometry"], BOX_ATTRIBUTE, True, 'BOOLEAN', domain='FACE')

    boolean = b.node('GeometryNodeMeshBoolean', (x + 2300, y - 300), operation='DIFFERENCE', solver='EXACT')
    b.connect(boolean, {"Mesh 1": crossing_part, "Mesh 2": box_marked, "Hole Tolerant": True})
    box_gone = b.node('GeometryNodeDeleteGeometry', (x + 2500, y - 300), domain='FACE', mode='ALL')
    b.connect(box_gone, {"Geometry": boolean.outputs["Mesh"],
                         "Selection": b.attribute((x + 2300, y - 550), BOX_ATTRIBUTE, 'BOOLEAN')})

    joined = b.node('GeometryNodeJoinGeometry', (x + 2700, y))
    b.link(split.outputs["Inverted"], joined.inputs["Geometry"])
    b.link(box_gone.outputs["Geometry"], joined.inputs["Geometry"])
    on_seam = b.compare('FLOAT', 'GREATER_THAN', (x + 2700, y - 200),
                        b.attribute((x + 2500, y - 200), SEAM_ATTRIBUTE, 'FLOAT'), 0.0)
    welded = b.node('GeometryNodeMergeByDistance', (x + 2900, y))
    b.connect(welded, {"Geometry": joined.outputs["Geometry"], "Selection": on_seam, "Distance": SEAM_DISTANCE})
    result = welded.outputs["Geometry"]
    for row, name in enumerate((BOX_ATTRIBUTE, SEAM_ATTRIBUTE)):
        remove = b.node('GeometryNodeRemoveAttribute', (x + 3100, y - 150 * row))
        result = b.connect(remove, {"Geometry": result, "Name": name}).outputs["Geometry"]
    return result


def on_points(b, location, value):
    node = b.node('GeometryNodeFieldOnDomain', location, domain='POINT', data_type='FLOAT')
    return b.connect(node, {"Value": value}).outputs["Value"]


def scale(b, location, vector, factor):
    node = b.node('ShaderNodeVectorMath', location, operation='SCALE')
    b.link(vector, node.inputs[0])
    return b.connect(node, {"Scale": factor}).outputs["Vector"]


def mirror(b, location, geometry, normal, merge, merge_distance):
    """geometry joined with its reflection across the plane, welded on the
    plane when merge is on."""
    x, y = location
    position = b.node('GeometryNodeInputPosition', (x, y - 200)).outputs["Position"]
    distance = b.vector_math('DOT_PRODUCT', (x + 150, y - 200), position, normal)
    reflected = b.vector_math('SUBTRACT', (x + 450, y - 200), position,
                              scale(b, (x + 300, y - 250), normal, b.math('MULTIPLY', (x + 250, y - 350), distance, 2.0)))
    moved = b.node('GeometryNodeSetPosition', (x + 600, y - 100))
    b.connect(moved, {"Geometry": geometry, "Position": reflected})
    # A reflection turns the winding around: flip it back.
    flipped = b.node('GeometryNodeFlipFaces', (x + 800, y - 100))
    b.connect(flipped, {"Mesh": moved.outputs["Geometry"]})
    joined = b.node('GeometryNodeJoinGeometry', (x + 1000, y))
    b.link(geometry, joined.inputs["Geometry"])
    b.link(flipped.outputs["Mesh"], joined.inputs["Geometry"])

    # Only the vertices near the plane are welded, as in the stock Mirror.
    half = b.math('MULTIPLY', (x + 1000, y - 400), merge_distance, 0.5)
    near = b.compare('FLOAT', 'LESS_EQUAL', (x + 1150, y - 300),
                     b.math('ABSOLUTE', (x + 1000, y - 250), distance), half)
    # Mode is left at its default, All.
    welded = b.node('GeometryNodeMergeByDistance', (x + 1300, y - 100))
    b.connect(welded, {"Geometry": joined.outputs["Geometry"], "Selection": near, "Distance": merge_distance})
    return b.switch('GEOMETRY', (x + 1500, y), merge, joined.outputs["Geometry"], welded.outputs["Geometry"])


def build_group(group):
    group.nodes.clear()
    group.interface.clear()
    group[GROUP_KEY] = GROUP_VERSION
    group.is_modifier = True
    build_interface(group.interface)

    b = Builder(group)
    group_input = b.node('NodeGroupInput', (-600, 0))
    gi = group_input.outputs
    sign = b.switch('FLOAT', (-400, -300), gi["Flip"], 1.0, -1.0)

    geometry = gi["Geometry"]
    for row, axis in enumerate(AXES):
        x, y = 5600 * row, -1500 * row
        direction = [0.0, 0.0, 0.0]
        direction[row] = 1.0
        rotate = b.node('FunctionNodeRotateVector', (x - 200, y - 400))
        normal = b.connect(rotate, {"Vector": direction, "Rotation": gi["Rotation"]}).outputs["Vector"]

        cut = bisect(b, (x, y - 800), geometry, normal, gi["Rotation"], sign)
        cut = b.switch('GEOMETRY', (x + 3300, y), gi["Bisect"], geometry, cut)
        mirrored = mirror(b, (x + 3500, y), cut, normal, gi["Merge"], gi["Merge Distance"])
        geometry = b.switch('GEOMETRY', (x + 5100, y), gi[axis], geometry, mirrored)

    # Clipping is done by the depsgraph handler, but Blender greys out a
    # modifier input the group never reads, so a switch that returns the same
    # geometry either way reads it.
    geometry = b.switch('GEOMETRY', (16700, -3000), gi["Clipping"], geometry, geometry)

    group_output = b.node('NodeGroupOutput', (16900, -3000))
    b.link(geometry, group_output.inputs["Geometry"])


# Clipping: per edit-mode object, the vertices' distance to each enabled
# plane when the current transform started, as
# {object pointer: (mesh pointer, vertex count, planes, distances)}.
clip_snapshots = {}
clip_running = False


def modifier_values(modifier, group):
    """{input name: value} of an Angle Mirror modifier."""
    values = {}
    for item in group.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT' and item.socket_type != 'NodeSocketGeometry':
            socket = getattr(modifier.properties.inputs, item.identifier, None)
            if socket is not None and hasattr(socket, "value") and getattr(socket, "type", 'VALUE') == 'VALUE':
                values[item.name] = socket.value
    return values


def clip_planes(obj, group):
    """(normal, tolerance) of every plane a clipping Angle Mirror of obj
    mirrors across, in local space; empty when none clips."""
    planes = []
    for modifier in obj.modifiers:
        if modifier.type != 'NODES' or modifier.node_group != group or not modifier.show_viewport:
            continue
        values = modifier_values(modifier, group)
        if not values.get("Clipping"):
            continue
        rotation = values.get("Rotation", DEFAULT_ROTATION)
        if not hasattr(rotation, "to_matrix"):
            rotation = mathutils.Euler(rotation)
        matrix = rotation.to_matrix()
        tolerance = values.get("Merge Distance", 0.001) * 0.5
        for column, axis in enumerate(AXES):
            if values.get(axis):
                planes.append((matrix.col[column].copy(), tolerance))
    return planes


def transforming():
    """Whether a transform (move, rotate, slide, extrude...) is running."""
    for window in bpy.context.window_manager.windows:
        for operator in window.modal_operators:
            name = operator.bl_idname
            if name.startswith("TRANSFORM_OT_") or "_move" in name or "slide" in name:
                return True
    return False


def clip_object(obj, planes, frozen):
    key = obj.as_pointer()
    mesh = obj.data
    bm = bmesh.from_edit_mesh(mesh)
    verts = bm.verts
    snapshot = clip_snapshots.get(key)
    plane_key = tuple((tuple(normal), tolerance) for normal, tolerance in planes)
    changed = False
    if (snapshot is not None and snapshot[0] == mesh.as_pointer() and snapshot[1] == len(verts)
            and snapshot[2] == plane_key):
        for (normal, tolerance), starts in zip(planes, snapshot[3]):
            for vert, start in zip(verts, starts):
                distance = vert.co.dot(normal)
                if distance == 0.0:
                    continue
                # On the plane at the start, or crossed it since: onto it.
                if abs(start) <= tolerance or start * distance < 0.0:
                    vert.co -= normal * distance
                    changed = True
    if changed:
        bmesh.update_edit_mesh(mesh, loop_triangles=False, destructive=False)
    # Between transforms, remember where every vertex is. A changed vertex
    # count (an extrude starting) also starts over from here.
    if not frozen or snapshot is None or snapshot[1] != len(verts) or snapshot[2] != plane_key:
        clip_snapshots[key] = (mesh.as_pointer(), len(verts), plane_key,
                               [[vert.co.dot(normal) for vert in verts] for normal, _tolerance in planes])


@persistent
def clip_on_update(_scene=None, _depsgraph=None):
    global clip_running
    if clip_running:
        return
    group = find_group()
    if group is None:
        clip_snapshots.clear()
        return
    clip_running = True
    try:
        frozen = None
        seen = set()
        for obj in bpy.data.objects:
            if obj.type != 'MESH' or obj.mode != 'EDIT':
                continue
            planes = clip_planes(obj, group)
            if not planes:
                continue
            if frozen is None:
                frozen = transforming()
            seen.add(obj.as_pointer())
            clip_object(obj, planes, frozen)
        for key in list(clip_snapshots):
            if key not in seen:
                del clip_snapshots[key]
    finally:
        clip_running = False


class FOFUXO_OT_angle_mirror_add(bpy.types.Operator):
    """Add a Mirror modifier whose planes are rotated, 45 degrees around Z by default, without an empty"""

    bl_idname = "object.fofuxo_angle_mirror_add"
    bl_label = "Angle Mirror"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        if obj is None or obj.type != 'MESH':
            cls.poll_message_set("Active object must be a mesh")
            return False
        return True

    def execute(self, context):
        group = ensure_group()
        modifier = context.object.modifiers.new(name=GROUP_NAME, type='NODES')
        modifier.node_group = group
        return {'FINISHED'}


classes = (FOFUXO_OT_angle_mirror_add,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.app.handlers.load_post.append(upgrade_on_load)
    bpy.app.handlers.depsgraph_update_post.append(clip_on_update)
    # The file already open when the add-on is enabled or updated.
    bpy.app.timers.register(upgrade_on_load, first_interval=0.0)


def unregister():
    bpy.app.handlers.load_post.remove(upgrade_on_load)
    bpy.app.handlers.depsgraph_update_post.remove(clip_on_update)
    clip_snapshots.clear()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
