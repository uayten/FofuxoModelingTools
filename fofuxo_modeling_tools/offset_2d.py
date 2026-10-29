# SPDX-License-Identifier: GPL-3.0-or-later

"""Offset 2D: Geometry Nodes modifier that outlines a flat shape.

The outline is the shape grown by Offset in the object's local XY plane, the
way a vector program offsets a path. It is not one clean polygon: it is the
shape's own faces plus, along every border edge, a strip as wide as Offset,
and at every border vertex either a disc (Round corners) or the miter between
the two strips (Sharp corners, limited to 4 x Offset). Seen flat, these
overlapping pieces are exactly the grown shape, and concave corners need no
special care.

Each border edge's outward direction comes from the winding of its face, so
it works for faces of any shape and for flipped normals. Text and curve
objects work too: text reaches the modifier already filled, curves are filled
here.

The outline sits Behind Distance below the shape (local -Z), so it reads as a
border when seen from above. Offset and Behind Distance are in world units:
they are divided by the object's scale.
"""

import bpy
from bpy.app.handlers import persistent

from .arabesque import Builder, restore_modifier_inputs, save_modifier_inputs

GROUP_NAME = "Offset 2D"
# Custom property that marks the node group as created by this tool. Its
# value is the version of the node setup (see arabesque.py).
GROUP_KEY = "fofuxo_offset_2d"
GROUP_VERSION = 2
# Attributes that only live inside the node group.
OUTWARD_ATTRIBUTE = "fofuxo_outward"
MEAN_ATTRIBUTE = "fofuxo_outward_mean"
OFFSET_ATTRIBUTE = "fofuxo_offset"
FACING_ATTRIBUTE = "fofuxo_facing"
# Sharp corners stop at this many times Offset from the border vertex.
MITER_LIMIT = 4.0

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Corners", "Cantos"),
        ("Keep Original", "Manter Original"),
        ("Behind Distance", "Distância Atrás"),
    )},
}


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
    specs = (
        ("Offset", 'NodeSocketFloat', 0.02, 0.0, 100.0, 'DISTANCE',
         "How far the outline grows past the shape's border, in world units"),
        ("Corners", 'NodeSocketMenu', None, None, None, None,
         "Round: corners follow a circle (put a Subdivision Surface before this modifier). "
         "Sharp: corners keep their point; the outline is one piece, so a Subdivision Surface after "
         "this modifier rounds it"),
        ("Resolution", 'NodeSocketInt', 32, 3, 512, None, "Segments of a full circle at the round corners"),
        ("Material", 'NodeSocketMaterial', None, None, None, None,
         "Material of the outline. Empty: the outline has no material"),
        ("Keep Original", 'NodeSocketBool', True, None, None, None, "Output the shape itself in front of the outline"),
        ("Behind Distance", 'NodeSocketFloat', 0.001, 0.0, 10.0, 'DISTANCE',
         "How far below the shape (local -Z) the outline sits, in world units"),
    )
    for name, socket_type, default, minimum, maximum, subtype, description in specs:
        socket = interface.new_socket(name, in_out='INPUT', socket_type=socket_type)
        if default is not None:
            socket.default_value = default
        if minimum is not None:
            socket.min_value = minimum
            socket.max_value = maximum
        if subtype:
            socket.subtype = subtype
        socket.description = description
    interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')


def delete(b, location, domain, mode, geometry, selection):
    node = b.node('GeometryNodeDeleteGeometry', location, domain=domain, mode=mode)
    return b.connect(node, {"Geometry": geometry, "Selection": selection}).outputs["Geometry"]


def scale(b, location, vector, factor):
    node = b.node('ShaderNodeVectorMath', location, operation='SCALE')
    b.link(vector, node.inputs[0])
    return b.connect(node, {"Scale": factor}).outputs["Vector"]


def extrude(b, location, mesh, offset):
    """Extrude the edges of mesh, moving each new vertex by the offset its
    source vertex had. Extrude Mesh's own Offset is not read per vertex in
    Edges mode (neighbouring vertices get mixed), so the offset is stored on
    the points, carried to the new vertices, and applied by Set Position."""
    x, y = location
    mesh = b.store((x, y), mesh, OFFSET_ATTRIBUTE, offset, 'FLOAT_VECTOR', domain='POINT')
    size = b.node('GeometryNodeAttributeDomainSize', (x, y - 200), component='MESH')
    b.connect(size, {"Geometry": mesh})
    extruded = b.node('GeometryNodeExtrudeMesh', (x + 200, y), mode='EDGES')
    b.connect(extruded, {"Mesh": mesh, "Offset Scale": 0.0})
    index = b.node('GeometryNodeInputIndex', (x + 200, y - 200)).outputs["Index"]
    new_vertex = b.compare('INT', 'GREATER_EQUAL', (x + 350, y - 200), index, size.outputs["Point Count"])
    moved = b.node('GeometryNodeSetPosition', (x + 500, y))
    return b.connect(moved, {"Geometry": extruded.outputs["Mesh"], "Selection": new_vertex,
                             "Offset": b.attribute((x + 350, y - 350), OFFSET_ATTRIBUTE, 'FLOAT_VECTOR')}
                     ).outputs["Geometry"]


def build_group(group):
    group.nodes.clear()
    group.interface.clear()
    group[GROUP_KEY] = GROUP_VERSION
    group.is_modifier = True
    build_interface(group.interface)

    b = Builder(group)
    group_input = b.node('NodeGroupInput', (-2400, 0))
    group_output = b.node('NodeGroupOutput', (1900, 0))
    gi = group_input.outputs

    # Text arrives filled; a curve object arrives as curves: fill it.
    components = b.node('GeometryNodeSeparateComponents', (-2200, 0))
    b.connect(components, {"Geometry": gi["Geometry"]})
    filled = b.node('GeometryNodeFillCurve', (-2000, -150))
    b.connect(filled, {"Curve": components.outputs["Curve"]})
    shape = b.node('GeometryNodeJoinGeometry', (-1800, 0))
    b.link(components.outputs["Mesh"], shape.inputs["Geometry"])
    b.link(filled.outputs["Mesh"], shape.inputs["Geometry"])
    shape = shape.outputs["Geometry"]

    # Offset and Behind Distance are in world units: divide them by the
    # world length of the local axes (see arabesque.py for why not Separate
    # Transform).
    self_object = b.node('GeometryNodeSelfObject', (-2200, -900))
    object_info = b.node('GeometryNodeObjectInfo', (-2000, -900), transform_space='ORIGINAL')
    b.connect(object_info, {"Object": self_object.outputs[0], "As Instance": False})
    axis_sizes = []
    for row, axis in enumerate(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))):
        world_axis = b.node('FunctionNodeTransformDirection', (-1800, -900 - 150 * row))
        b.connect(world_axis, {"Direction": axis, "Transform": object_info.outputs["Transform"]})
        axis_sizes.append(b.vector_math('LENGTH', (-1600, -900 - 150 * row), world_axis.outputs["Direction"]))
    plane_scale = b.math('MULTIPLY', (-1400, -900), b.math('ADD', (-1500, -900), axis_sizes[0], axis_sizes[1]), 0.5)
    plane_scale = b.math('MAXIMUM', (-1300, -900), plane_scale, 0.000001)
    up_scale = b.math('MAXIMUM', (-1300, -1050), axis_sizes[2], 0.000001)
    offset = b.math('DIVIDE', (-1200, -900), gi["Offset"], plane_scale, label="Offset in local units")
    behind = b.math('DIVIDE', (-1200, -1050), gi["Behind Distance"], up_scale, label="Behind in local units")

    # Outward direction of each edge, in the XY plane. A face's corner runs
    # along its edge to the next corner, in the face's winding; crossing that
    # direction with the face normal points away from the face.
    corner = b.node('GeometryNodeCornersOfEdge', (-2000, -400)).outputs["Corner Index"]
    next_corner = b.node('GeometryNodeOffsetCornerInFace', (-1800, -500))
    b.connect(next_corner, {"Corner Index": corner, "Offset": 1})
    start_vertex = b.node('GeometryNodeVertexOfCorner', (-1600, -350))
    b.connect(start_vertex, {"Corner Index": corner})
    end_vertex = b.node('GeometryNodeVertexOfCorner', (-1600, -500))
    b.connect(end_vertex, {"Corner Index": next_corner.outputs["Corner Index"]})
    face = b.node('GeometryNodeFaceOfCorner', (-1600, -650))
    b.connect(face, {"Corner Index": corner})
    position = b.node('GeometryNodeInputPosition', (-1600, -200)).outputs["Position"]
    start = b.node('GeometryNodeFieldAtIndex', (-1400, -350), domain='POINT', data_type='FLOAT_VECTOR')
    b.connect(start, {"Index": start_vertex.outputs["Vertex Index"], "Value": position})
    end = b.node('GeometryNodeFieldAtIndex', (-1400, -500), domain='POINT', data_type='FLOAT_VECTOR')
    b.connect(end, {"Index": end_vertex.outputs["Vertex Index"], "Value": position})
    normal = b.node('GeometryNodeInputNormal', (-1600, -800)).outputs["Normal"]
    face_normal = b.node('GeometryNodeFieldAtIndex', (-1400, -650), domain='FACE', data_type='FLOAT_VECTOR')
    b.connect(face_normal, {"Index": face.outputs["Face Index"], "Value": normal})
    direction = b.vector_math('SUBTRACT', (-1200, -400), end.outputs["Value"], start.outputs["Value"])
    outward = b.vector_math('CROSS_PRODUCT', (-1050, -400), direction, face_normal.outputs["Value"])
    outward = b.vector_math('MULTIPLY', (-900, -400), outward, (1.0, 1.0, 0.0))
    outward = b.vector_math('NORMALIZE', (-750, -400), outward)
    marked = b.store((-600, 0), shape, OUTWARD_ATTRIBUTE, outward, 'FLOAT_VECTOR', domain='EDGE')
    # Which way the shape faces at each vertex, for the Sharp strip to match.
    facing = b.node('ShaderNodeSeparateXYZ', (-750, 150))
    b.connect(facing, {"Vector": normal})
    marked = b.store((-560, 0), marked, FACING_ATTRIBUTE, facing.outputs["Z"], 'FLOAT')

    # Only the border edges are kept: edges with one face.
    face_count = b.node('GeometryNodeInputMeshEdgeNeighbors', (-600, -250)).outputs["Face Count"]
    inner = b.compare('INT', 'NOT_EQUAL', (-450, -250), face_count, 1)
    border = delete(b, (-400, 0), 'EDGE', 'EDGE_FACE', marked, inner)
    border = delete(b, (-200, 0), 'FACE', 'ONLY_FACE', border, True)
    # Vertices of the deleted inner edges stay behind, loose.
    vertex_edges = b.node('GeometryNodeInputMeshVertexNeighbors', (-200, -250)).outputs["Vertex Count"]
    loose = b.compare('INT', 'EQUAL', (-50, -250), vertex_edges, 0)
    border = delete(b, (0, 0), 'POINT', 'ALL', border, loose)
    outward_field = b.attribute((0, -400), OUTWARD_ATTRIBUTE, 'FLOAT_VECTOR')

    # Round: a strip per edge (edges split apart, so each vertex moves along
    # its own edge's direction) and a disc on every border vertex.
    split = b.node('GeometryNodeSplitEdges', (200, 200))
    b.connect(split, {"Mesh": border})
    strips = extrude(b, (400, 200), split.outputs["Mesh"], scale(b, (250, 0), outward_field, offset))
    disc = b.node('GeometryNodeMeshCircle', (200, 450), fill_type='NGON')
    b.connect(disc, {"Vertices": gi["Resolution"], "Radius": offset})
    instances = b.node('GeometryNodeInstanceOnPoints', (400, 450))
    b.connect(instances, {"Points": border, "Instance": disc.outputs["Mesh"]})
    discs = b.node('GeometryNodeRealizeInstances', (600, 450))
    b.connect(discs, {"Geometry": instances.outputs["Instances"]})
    round_outline = b.node('GeometryNodeJoinGeometry', (800, 300))
    b.link(shape, round_outline.inputs["Geometry"])
    b.link(strips, round_outline.inputs["Geometry"])
    b.link(discs.outputs["Geometry"], round_outline.inputs["Geometry"])

    # Sharp: one strip with the edges still joined. A vertex reads the mean
    # of its two edges' directions, m = (n1 + n2) / 2; the miter point is
    # m * Offset / |m|^2, at Offset from both edges, capped at MITER_LIMIT.
    joined = b.store((200, -150), border, MEAN_ATTRIBUTE, outward_field, 'FLOAT_VECTOR', domain='POINT')
    mean = b.attribute((200, -400), MEAN_ATTRIBUTE, 'FLOAT_VECTOR')
    mean_length_sq = b.vector_math('DOT_PRODUCT', (350, -300), mean, mean)
    mean_length_sq = b.math('MAXIMUM', (450, -300), mean_length_sq, 1.0 / MITER_LIMIT ** 2)
    miter_scale = b.math('DIVIDE', (550, -300), offset, mean_length_sq)
    miter = extrude(b, (700, -150), joined, scale(b, (550, -450), mean, miter_scale))
    # Welded to the shape, the strip makes the outline one mesh, which a
    # Subdivision Surface after the modifier smooths as a whole (the loose
    # pieces of Round each shrink on their own).
    # Extruded edges face whichever way their vertex order says: flip the
    # strip faces that disagree with the shape, or Subdivision breaks there.
    strip_facing = b.node('ShaderNodeSeparateXYZ', (750, -350))
    b.connect(strip_facing, {"Vector": normal})
    agreement = b.math('MULTIPLY', (850, -350), strip_facing.outputs["Z"],
                       b.attribute((750, -500), FACING_ATTRIBUTE, 'FLOAT'))
    flipped = b.node('GeometryNodeFlipFaces', (850, -150))
    b.connect(flipped, {"Mesh": miter, "Selection": b.compare('FLOAT', 'LESS_THAN', (950, -350), agreement, 0.0)})
    sharp_outline = b.node('GeometryNodeJoinGeometry', (1000, -150))
    b.link(shape, sharp_outline.inputs["Geometry"])
    b.link(flipped.outputs["Mesh"], sharp_outline.inputs["Geometry"])
    welded = b.node('GeometryNodeMergeByDistance', (1100, -150))
    b.connect(welded, {"Geometry": sharp_outline.outputs["Geometry"], "Distance": 0.00001})

    # The outline is the shape plus the border pieces, moved behind it.
    corners = b.node('GeometryNodeMenuSwitch', (1100, 100), data_type='GEOMETRY')
    corners.enum_items[0].name = "Round"
    corners.enum_items[1].name = "Sharp"
    b.connect(corners, {"Menu": gi["Corners"], "Round": round_outline.outputs["Geometry"],
                        "Sharp": welded.outputs["Geometry"]})
    material = b.node('GeometryNodeSetMaterial', (1300, 0))
    b.connect(material, {"Geometry": corners.outputs[0], "Material": gi["Material"]})
    below = b.vector((1350, -250), z=b.math('MULTIPLY', (1250, -300), behind, -1.0))
    moved = b.node('GeometryNodeTransform', (1500, 0))
    b.connect(moved, {"Geometry": material.outputs["Geometry"], "Translation": below})

    keep = b.node('GeometryNodeSwitch', (1500, 250), input_type='GEOMETRY')
    b.connect(keep, {"Switch": gi["Keep Original"], "True": shape})
    result = b.node('GeometryNodeJoinGeometry', (1650, 0))
    b.link(moved.outputs["Geometry"], result.inputs["Geometry"])
    b.link(keep.outputs["Output"], result.inputs["Geometry"])
    cleaned = result.outputs["Geometry"]
    for row, name in enumerate((OUTWARD_ATTRIBUTE, MEAN_ATTRIBUTE, OFFSET_ATTRIBUTE, FACING_ATTRIBUTE)):
        remove = b.node('GeometryNodeRemoveAttribute', (1700, -200 - 150 * row))
        cleaned = b.connect(remove, {"Geometry": cleaned, "Name": name}).outputs["Geometry"]
    b.link(cleaned, group_output.inputs["Geometry"])


class FOFUXO_OT_offset_2d_add(bpy.types.Operator):
    """Add a modifier that grows a flat shape into an outline behind it"""

    bl_idname = "object.fofuxo_offset_2d_add"
    bl_label = "Offset 2D"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        if obj is None or obj.type not in {'MESH', 'CURVE', 'FONT'}:
            cls.poll_message_set("Active object must be a mesh, curve or text")
            return False
        return True

    def execute(self, context):
        group = ensure_group()
        modifier = context.object.modifiers.new(name=GROUP_NAME, type='NODES')
        modifier.node_group = group
        return {'FINISHED'}


classes = (FOFUXO_OT_offset_2d_add,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.app.translations.register(__name__, TRANSLATIONS)
    bpy.app.handlers.load_post.append(upgrade_on_load)
    # The file already open when the add-on is enabled or updated.
    bpy.app.timers.register(upgrade_on_load, first_interval=0.0)


def unregister():
    bpy.app.handlers.load_post.remove(upgrade_on_load)
    bpy.app.translations.unregister(__name__)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
