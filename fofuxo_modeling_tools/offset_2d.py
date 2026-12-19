# SPDX-License-Identifier: GPL-3.0-or-later

"""Offset 2D: Geometry Nodes modifier that outlines a flat shape.

The outline is the shape grown by Offset in the object's local XY plane, the
way a vector program offsets a path. It is the shape's own faces plus, along
the border, a strip as wide as Offset whose corners end at the miter between
their two edges, limited to 4 x Offset. The outline is one mesh, so a
Subdivision Surface after the modifier rounds it as a whole.

Each border edge's outward direction comes from the winding of its face, so
it works for faces of any shape and for flipped normals. Text and curve
objects work too: text reaches the modifier already filled, curves are filled
here.

Width Group names a vertex group whose weight scales Offset at each border
vertex: weight 1 is the full Offset, weight 0 (or outside the group) no outline
at that vertex. Empty or a name that does not exist: the full Offset everywhere.
A text input has no vertex group search in the modifier, so the input is
hidden there and drawn by a subpanel of the add-on, with the search, below
Manage (which the modifier draws inside its own panel).

The outline sits Behind Distance below the shape (local -Z), so it reads as a
border when seen from above. Offset and Behind Distance are in world units:
they are divided by the object's scale.

A shadow made by a Shadow 2D before this modifier gets no outline and stays
where it is: the outline goes Behind Distance behind the shadow instead, so
from the front it reads shape, shadow, outline.

A crease on the shape's border does nothing to the shape, whose border a
Subdivision Surface rounds anyway, but inside the outline those edges are
welded to the strip: there they lose the crease, or the outline would keep
the unsubdivided border as sharp corners.
"""

import bpy
from bpy.app.handlers import persistent

from .arabesque import Builder, restore_modifier_inputs, save_modifier_inputs

GROUP_NAME = "Offset 2D"
# Custom property that marks the node group as created by this tool. Its
# value is the version of the node setup (see arabesque.py).
GROUP_KEY = "fofuxo_offset_2d"
# Version 10: Width Group is hidden in the modifier, which draws it from Python
# with a vertex group search. (Version 9: the shape's border edges and vertices
# lose their crease inside the outline, where they are no longer a border.
# Version 8: the shadow of a Shadow 2D before this modifier gets no outline,
# and the outline goes behind it. Version 7, never released, moved the shadow
# behind the outline.)
GROUP_VERSION = 10
# Attributes that only live inside the node group.
OUTWARD_ATTRIBUTE = "fofuxo_outward"
MEAN_ATTRIBUTE = "fofuxo_outward_mean"
OFFSET_ATTRIBUTE = "fofuxo_offset"
FACING_ATTRIBUTE = "fofuxo_facing"
WEIGHT_ATTRIBUTE = "fofuxo_width_weight"
STRIP_ATTRIBUTE = "fofuxo_strip"
# Face attribute that stays on the result, for Clip 2D to tell what is not the
# object's shape: the outline of this tool and the shadow of Shadow 2D.
PART_ATTRIBUTE = "fofuxo_part"
PART_OUTLINE = 1
PART_SHADOW = 2
# Corners stop at this many times Offset from the border vertex.
MITER_LIMIT = 4.0

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Width Group", "Grupo de Largura"),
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
        ("Offset", 'NodeSocketFloat', 0.007, 0.0, 100.0, 'DISTANCE',
         "How far the outline grows past the shape's border, in world units"),
        ("Width Group", 'NodeSocketString', "", None, None, None,
         "Vertex group whose weight scales Offset: weight 1 is the full Offset, weight 0 or outside the group "
         "has no outline. Empty: the full Offset everywhere"),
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
    # Drawn by FOFUXO_PT_offset_2d_width_group instead, with a search.
    interface.items_tree["Width Group"].hide_in_modifier = True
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


def fill_shape(b, location, geometry):
    """The mesh of geometry. Text arrives filled; a curve object arrives as
    curves: fill it."""
    x, y = location
    components = b.node('GeometryNodeSeparateComponents', (x, y))
    b.connect(components, {"Geometry": geometry})
    filled = b.node('GeometryNodeFillCurve', (x + 200, y - 150))
    b.connect(filled, {"Curve": components.outputs["Curve"]})
    shape = b.node('GeometryNodeJoinGeometry', (x + 400, y))
    b.link(components.outputs["Mesh"], shape.inputs["Geometry"])
    b.link(filled.outputs["Mesh"], shape.inputs["Geometry"])
    return shape.outputs["Geometry"]


def object_scales(b, location):
    """(Object Info of the object, world size of its local XY units, world
    size of its local Z unit), to turn world distances into local ones (see
    arabesque.py for why not Separate Transform)."""
    x, y = location
    self_object = b.node('GeometryNodeSelfObject', (x, y))
    object_info = b.node('GeometryNodeObjectInfo', (x + 200, y), transform_space='ORIGINAL')
    b.connect(object_info, {"Object": self_object.outputs[0], "As Instance": False})
    axis_sizes = []
    for row, axis in enumerate(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))):
        world_axis = b.node('FunctionNodeTransformDirection', (x + 400, y - 150 * row))
        b.connect(world_axis, {"Direction": axis, "Transform": object_info.outputs["Transform"]})
        axis_sizes.append(b.vector_math('LENGTH', (x + 600, y - 150 * row), world_axis.outputs["Direction"]))
    plane_scale = b.math('MULTIPLY', (x + 800, y), b.math('ADD', (x + 700, y), axis_sizes[0], axis_sizes[1]), 0.5)
    plane_scale = b.math('MAXIMUM', (x + 900, y), plane_scale, 0.000001)
    up_scale = b.math('MAXIMUM', (x + 900, y - 150), axis_sizes[2], 0.000001)
    return object_info, plane_scale, up_scale


def outward_border(b, location, shape):
    """(The border edges of shape, the field of each edge's outward
    direction in the XY plane, read on those edges)."""
    x, y = location
    # A face's corner runs along its edge to the next corner, in the face's
    # winding; crossing that direction with the face normal points away from
    # the face.
    corner = b.node('GeometryNodeCornersOfEdge', (x, y)).outputs["Corner Index"]
    next_corner = b.node('GeometryNodeOffsetCornerInFace', (x + 200, y - 100))
    b.connect(next_corner, {"Corner Index": corner, "Offset": 1})
    start_vertex = b.node('GeometryNodeVertexOfCorner', (x + 400, y + 50))
    b.connect(start_vertex, {"Corner Index": corner})
    end_vertex = b.node('GeometryNodeVertexOfCorner', (x + 400, y - 100))
    b.connect(end_vertex, {"Corner Index": next_corner.outputs["Corner Index"]})
    face = b.node('GeometryNodeFaceOfCorner', (x + 400, y - 250))
    b.connect(face, {"Corner Index": corner})
    position = b.node('GeometryNodeInputPosition', (x + 400, y + 200)).outputs["Position"]
    start = b.node('GeometryNodeFieldAtIndex', (x + 600, y + 50), domain='POINT', data_type='FLOAT_VECTOR')
    b.connect(start, {"Index": start_vertex.outputs["Vertex Index"], "Value": position})
    end = b.node('GeometryNodeFieldAtIndex', (x + 600, y - 100), domain='POINT', data_type='FLOAT_VECTOR')
    b.connect(end, {"Index": end_vertex.outputs["Vertex Index"], "Value": position})
    normal = b.node('GeometryNodeInputNormal', (x + 400, y - 400)).outputs["Normal"]
    face_normal = b.node('GeometryNodeFieldAtIndex', (x + 600, y - 250), domain='FACE', data_type='FLOAT_VECTOR')
    b.connect(face_normal, {"Index": face.outputs["Face Index"], "Value": normal})
    direction = b.vector_math('SUBTRACT', (x + 800, y), end.outputs["Value"], start.outputs["Value"])
    outward = b.vector_math('CROSS_PRODUCT', (x + 950, y), direction, face_normal.outputs["Value"])
    outward = b.vector_math('MULTIPLY', (x + 1100, y), outward, (1.0, 1.0, 0.0))
    outward = b.vector_math('NORMALIZE', (x + 1250, y), outward)
    marked = b.store((x + 1400, y + 400), shape, OUTWARD_ATTRIBUTE, outward, 'FLOAT_VECTOR', domain='EDGE')

    # Only the border edges are kept: edges with one face.
    face_count = b.node('GeometryNodeInputMeshEdgeNeighbors', (x + 1400, y + 150)).outputs["Face Count"]
    inner = b.compare('INT', 'NOT_EQUAL', (x + 1550, y + 150), face_count, 1)
    border = delete(b, (x + 1600, y + 400), 'EDGE', 'EDGE_FACE', marked, inner)
    border = delete(b, (x + 1800, y + 400), 'FACE', 'ONLY_FACE', border, True)
    # Vertices of the deleted inner edges stay behind, loose.
    vertex_edges = b.node('GeometryNodeInputMeshVertexNeighbors', (x + 1800, y + 150)).outputs["Vertex Count"]
    loose = b.compare('INT', 'EQUAL', (x + 1950, y + 150), vertex_edges, 0)
    border = delete(b, (x + 2000, y + 400), 'POINT', 'ALL', border, loose)
    return border, b.attribute((x + 2000, y), OUTWARD_ATTRIBUTE, 'FLOAT_VECTOR')


def miter_strip(b, location, border, outward_field, offset):
    """A strip Offset wide out of the border edges, with the edges still
    joined. A vertex reads the mean of its two edges' directions,
    m = (n1 + n2) / 2; the miter point is m * Offset / |m|^2, at Offset from
    both edges, capped at MITER_LIMIT."""
    x, y = location
    joined = b.store((x, y), border, MEAN_ATTRIBUTE, outward_field, 'FLOAT_VECTOR', domain='POINT')
    mean = b.attribute((x, y - 250), MEAN_ATTRIBUTE, 'FLOAT_VECTOR')
    mean_length_sq = b.vector_math('DOT_PRODUCT', (x + 150, y - 150), mean, mean)
    mean_length_sq = b.math('MAXIMUM', (x + 250, y - 150), mean_length_sq, 1.0 / MITER_LIMIT ** 2)
    miter_scale = b.math('DIVIDE', (x + 350, y - 150), offset, mean_length_sq)
    return extrude(b, (x + 500, y), joined, scale(b, (x + 350, y - 300), mean, miter_scale))


def uncrease_seam(b, location, outline):
    """No crease where the strip meets the shape, or inside the strip: the
    shape's border creases, carried there by the weld and the extrusion,
    would pin the outline's Subdivision Surface to the old border. The
    strip's own border keeps them. The strip mark, 1 on its faces and 0 on
    the shape's, averages to between 0 and 1 on the vertices where the two
    meet, and above 0 on the edges inside the strip or along the seam."""
    x, y = location
    edge_strip = b.node('GeometryNodeInputNamedAttribute', (x, y - 150), data_type='FLOAT')
    b.connect(edge_strip, {"Name": STRIP_ATTRIBUTE})
    face_count = b.node('GeometryNodeInputMeshEdgeNeighbors', (x, y - 300)).outputs["Face Count"]
    inner_edge = b.boolean('AND', (x + 200, y - 200),
                           b.compare('FLOAT', 'GREATER_THAN', (x + 100, y - 150), edge_strip.outputs["Attribute"], 0.0),
                           b.compare('INT', 'GREATER_THAN', (x + 100, y - 300), face_count, 1))
    edges = b.node('GeometryNodeStoreNamedAttribute', (x + 300, y), data_type='FLOAT', domain='EDGE')
    b.connect(edges, {"Geometry": outline, "Name": "crease_edge", "Value": 0.0, "Selection": inner_edge})
    point_strip = edge_strip.outputs["Attribute"]
    seam_vertex = b.boolean('AND', (x + 400, y - 200),
                            b.compare('FLOAT', 'GREATER_THAN', (x + 300, y - 150), point_strip, 0.0),
                            b.compare('FLOAT', 'LESS_THAN', (x + 300, y - 300), point_strip, 1.0))
    points = b.node('GeometryNodeStoreNamedAttribute', (x + 500, y), data_type='FLOAT', domain='POINT')
    b.connect(points, {"Geometry": edges.outputs["Geometry"], "Name": "crease_vert", "Value": 0.0,
                       "Selection": seam_vertex})
    return points.outputs["Geometry"]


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

    # A Shadow 2D before this modifier: its shadow gets no outline.
    split = b.node('GeometryNodeSeparateGeometry', (-2600, 0), domain='FACE')
    b.connect(split, {"Geometry": gi["Geometry"], "Selection": b.compare(
        'INT', 'EQUAL', (-2800, -150), b.attribute((-3000, -150), PART_ATTRIBUTE, 'INT'), PART_SHADOW)})
    shadow = split.outputs["Selection"]
    shape = fill_shape(b, (-2200, 0), split.outputs["Inverted"])
    # Offset and Behind Distance are in world units.
    _object_info, plane_scale, up_scale = object_scales(b, (-2200, -900))
    offset = b.math('DIVIDE', (-1200, -900), gi["Offset"], plane_scale, label="Offset in local units")
    behind = b.math('DIVIDE', (-1200, -1050), gi["Behind Distance"], up_scale, label="Behind in local units")

    # Which way the shape faces at each vertex, for the strip to match.
    normal = b.node('GeometryNodeInputNormal', (-1000, 300)).outputs["Normal"]
    facing = b.node('ShaderNodeSeparateXYZ', (-800, 300))
    b.connect(facing, {"Vector": normal})
    marked = b.store((-600, 150), shape, FACING_ATTRIBUTE, facing.outputs["Z"], 'FLOAT')

    # Width Group's weight, stored while the vertex group can still be read.
    group_weight = b.node('GeometryNodeInputNamedAttribute', (-1000, 600), data_type='FLOAT')
    b.connect(group_weight, {"Name": gi["Width Group"]})
    weight = b.switch('FLOAT', (-800, 600), group_weight.outputs["Exists"], 1.0, group_weight.outputs["Attribute"])
    marked = b.store((-600, 450), marked, WEIGHT_ATTRIBUTE, weight, 'FLOAT')
    border, outward_field = outward_border(b, (-2000, -400), marked)
    border_weight = b.attribute((-100, -100), WEIGHT_ATTRIBUTE, 'FLOAT')
    width = b.math('MULTIPLY', (50, -100), offset, border_weight, label="Offset at the vertex")

    # One strip with the edges still joined, ending at the miters.
    miter = miter_strip(b, (200, -150), border, outward_field, width)
    # Welded to the shape, the strip makes the outline one mesh, which a
    # Subdivision Surface after the modifier smooths as a whole.
    # Extruded edges face whichever way their vertex order says: flip the
    # strip faces that disagree with the shape, or Subdivision breaks there.
    strip_facing = b.node('ShaderNodeSeparateXYZ', (750, -350))
    b.connect(strip_facing, {"Vector": normal})
    agreement = b.math('MULTIPLY', (850, -350), strip_facing.outputs["Z"],
                       b.attribute((750, -500), FACING_ATTRIBUTE, 'FLOAT'))
    flipped = b.node('GeometryNodeFlipFaces', (850, -150))
    b.connect(flipped, {"Mesh": miter, "Selection": b.compare('FLOAT', 'LESS_THAN', (950, -350), agreement, 0.0)})
    strip = b.store((950, -150), flipped.outputs["Mesh"], STRIP_ATTRIBUTE, 1.0, 'FLOAT', domain='FACE')
    sharp_outline = b.node('GeometryNodeJoinGeometry', (1000, -150))
    b.link(shape, sharp_outline.inputs["Geometry"])
    b.link(strip, sharp_outline.inputs["Geometry"])
    welded = b.node('GeometryNodeMergeByDistance', (1100, -150))
    b.connect(welded, {"Geometry": sharp_outline.outputs["Geometry"], "Distance": 0.00001})
    smooth = uncrease_seam(b, (1100, 150), welded.outputs["Geometry"])

    # The outline is the shape plus the strip, moved behind it.
    material = b.node('GeometryNodeSetMaterial', (1300, 0))
    b.connect(material, {"Geometry": smooth, "Material": gi["Material"]})
    # Behind a Shadow 2D's shadow too, when there is one before this modifier.
    shadow_faces = b.node('GeometryNodeAttributeDomainSize', (900, -550), component='MESH')
    b.connect(shadow_faces, {"Geometry": shadow})
    has_shadow = b.compare('INT', 'GREATER_THAN', (1050, -550), shadow_faces.outputs["Face Count"], 0)
    lows = []
    for row, geometry in enumerate((shadow, shape)):
        bounds = b.node('GeometryNodeBoundBox', (700, -700 - 150 * row))
        b.connect(bounds, {"Geometry": geometry})
        low = b.node('ShaderNodeSeparateXYZ', (850, -700 - 150 * row))
        b.connect(low, {"Vector": bounds.outputs["Min"]})
        lows.append(low.outputs["Z"])
    shadow_gap = b.math('MINIMUM', (1100, -750), b.math('SUBTRACT', (1000, -750), *lows), 0.0)
    gap = b.switch('FLOAT', (1200, -650), has_shadow, 0.0, shadow_gap)
    below = b.vector((1350, -250), z=b.math('SUBTRACT', (1250, -300), gap, behind))
    moved = b.node('GeometryNodeTransform', (1500, 0))
    b.connect(moved, {"Geometry": material.outputs["Geometry"], "Translation": below})
    # Without the original, the outline is all the shape there is.
    outline = b.store((1600, -150), moved.outputs["Geometry"], PART_ATTRIBUTE,
                      b.switch('INT', (1500, -300), gi["Keep Original"], 0, PART_OUTLINE), 'INT', domain='FACE')

    keep = b.node('GeometryNodeSwitch', (1500, 250), input_type='GEOMETRY')
    b.connect(keep, {"Switch": gi["Keep Original"], "True": shape})
    result = b.node('GeometryNodeJoinGeometry', (1650, 0))
    b.link(outline, result.inputs["Geometry"])
    b.link(keep.outputs["Output"], result.inputs["Geometry"])
    b.link(shadow, result.inputs["Geometry"])
    cleaned = result.outputs["Geometry"]
    for row, name in enumerate((OUTWARD_ATTRIBUTE, MEAN_ATTRIBUTE, OFFSET_ATTRIBUTE, FACING_ATTRIBUTE, WEIGHT_ATTRIBUTE,
                                STRIP_ATTRIBUTE)):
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


class FOFUXO_PT_offset_2d_width_group(bpy.types.Panel):
    """Width Group of an Offset 2D modifier, with a vertex group search: a
    text input in the modifier itself only takes typing. A subpanel of every
    Geometry Nodes modifier, without a header; it draws nothing in the ones
    that are not Offset 2D (the poll does not get the modifier)."""

    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_label = "Width Group"
    bl_parent_id = 'MOD_PT_GeometryNodes'
    bl_options = {'HIDE_HEADER'}

    def draw(self, context):
        modifier = getattr(self, "custom_data", None)
        if not isinstance(modifier, bpy.types.NodesModifier):
            return
        group = modifier.node_group
        if group is None or not group.get(GROUP_KEY):
            return
        item = group.interface.items_tree.get("Width Group")
        socket = getattr(modifier.properties.inputs, item.identifier, None) if item else None
        if socket is None:
            return
        layout = self.layout
        layout.use_property_split = True
        row = layout.row()
        obj = modifier.id_data
        if obj.type == 'MESH':
            row.prop_search(socket, "value", obj, "vertex_groups", text="Width Group")
        else:
            row.prop(socket, "value", text="Width Group")
        # The column of the keyframe dots, which a text input leaves out, to
        # line up with the inputs above.
        row.label(text="", icon='BLANK1')


classes = (FOFUXO_OT_offset_2d_add, FOFUXO_PT_offset_2d_width_group)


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
