# SPDX-License-Identifier: GPL-3.0-or-later

"""Clip 2D: Geometry Nodes modifier that cuts a flat shape to another object.

Like a clipping mask in a vector program: only the part of this object that
lies over Target stays, seen along this object's local Z, and it follows
Target when Target changes. This object keeps its own faces and materials; the
cut is a boolean with a prism made from Target's flattened shape. The result
sits Front Distance above Target's highest point (local +Z), in world units,
wherever this object or Target are in Z, so it stays right in front of Target.

The prism uses Target's shape as it comes out of its modifiers, without the
outline of Offset 2D (unless Include Outline is on) and without the shadow of
Shadow 2D: those tools mark their faces (see PART_ATTRIBUTE in offset_2d.py).
With no Target, or a Target with no faces, nothing is cut and Front Distance
counts from this object's own height.
"""

import bpy
from bpy.app.handlers import persistent

from .arabesque import Builder, restore_modifier_inputs, save_modifier_inputs
from .offset_2d import PART_ATTRIBUTE, PART_OUTLINE, PART_SHADOW, delete, fill_shape, object_scales

GROUP_NAME = "Clip 2D"
# Custom property that marks the node group as created by this tool. Its
# value is the version of the node setup (see arabesque.py).
GROUP_KEY = "fofuxo_clip_2d"
# Version 4 changes no node: it rebuilds groups whose Mesh Booleans were
# switched to the Manifold solver, which leaves an open flat shape empty.
GROUP_VERSION = 4

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Clip 2D", "Recorte 2D"),
        ("Include Outline", "Incluir Contorno"),
        ("Front Distance", "Distância à Frente"),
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
    interface.new_socket("Target", in_out='INPUT', socket_type='NodeSocketObject').description = (
        "Object this one is cut to. Empty: nothing is cut")
    interface.new_socket("Include Outline", in_out='INPUT', socket_type='NodeSocketBool').description = (
        "Let this object also cover the outline Offset 2D draws around Target")
    front = interface.new_socket("Front Distance", in_out='INPUT', socket_type='NodeSocketFloat')
    front.default_value = 0.001
    front.min_value = -10.0
    front.max_value = 10.0
    front.subtype = 'DISTANCE'
    front.description = "How far above Target (local +Z) the result sits, in world units. No Target: above this object"
    interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')


def build_group(group):
    group.nodes.clear()
    group.interface.clear()
    group[GROUP_KEY] = GROUP_VERSION
    group.is_modifier = True
    build_interface(group.interface)

    b = Builder(group)
    group_input = b.node('NodeGroupInput', (-1600, 0))
    group_output = b.node('NodeGroupOutput', (1700, 0))
    gi = group_input.outputs

    shape = fill_shape(b, (-1400, 300), gi["Geometry"])

    # Target in this object's space, without what only surrounds its shape.
    target = b.node('GeometryNodeObjectInfo', (-1400, -200), transform_space='RELATIVE')
    b.connect(target, {"Object": gi["Target"], "As Instance": False})
    realized = b.node('GeometryNodeRealizeInstances', (-1200, -200))
    b.connect(realized, {"Geometry": target.outputs["Geometry"]})
    target_shape = fill_shape(b, (-1000, -200), realized.outputs["Geometry"])
    part = b.attribute((-800, -500), PART_ATTRIBUTE, 'INT')
    shadow = b.compare('INT', 'EQUAL', (-600, -450), part, PART_SHADOW)
    outline = b.compare('INT', 'EQUAL', (-600, -600), part, PART_OUTLINE)
    hidden_outline = b.boolean('NIMPLY', (-400, -600), outline, gi["Include Outline"])
    target_shape = delete(b, (-200, -200), 'FACE', 'ALL', target_shape,
                          b.boolean('OR', (-200, -450), shadow, hidden_outline))

    # The prism goes from below to above this object, whatever its height.
    bounds = b.node('GeometryNodeBoundBox', (-200, 200))
    b.connect(bounds, {"Geometry": shape})
    lowest = b.connect(b.node('ShaderNodeSeparateXYZ', (0, 250)), {"Vector": bounds.outputs["Min"]}).outputs["Z"]
    highest = b.connect(b.node('ShaderNodeSeparateXYZ', (0, 100)), {"Vector": bounds.outputs["Max"]}).outputs["Z"]
    base = b.math('SUBTRACT', (200, 250), lowest, 1.0)
    height = b.math('ADD', (200, 100), b.math('SUBTRACT', (100, 100), highest, lowest), 2.0)
    position = b.node('GeometryNodeInputPosition', (0, -50)).outputs["Position"]
    flat = b.vector_math('MULTIPLY', (200, -50), position, (1.0, 1.0, 0.0))
    flattened = b.node('GeometryNodeSetPosition', (400, -200))
    b.connect(flattened, {"Geometry": target_shape,
                          "Position": b.vector_math('ADD', (300, -50), flat, b.vector((200, -200), z=base))})
    # A face looking down would make an inside-out prism.
    normal = b.connect(b.node('ShaderNodeSeparateXYZ', (400, -400)),
                       {"Vector": b.node('GeometryNodeInputNormal', (250, -400)).outputs["Normal"]}).outputs["Z"]
    upward = b.node('GeometryNodeFlipFaces', (600, -200))
    b.connect(upward, {"Mesh": flattened.outputs["Geometry"],
                       "Selection": b.compare('FLOAT', 'LESS_THAN', (500, -400), normal, 0.0)})
    prism = b.node('GeometryNodeExtrudeMesh', (800, -200), mode='FACES')
    b.connect(prism, {"Mesh": upward.outputs["Mesh"], "Offset": b.vector((650, -400), z=height),
                      "Offset Scale": 1.0, "Individual": False})
    # Overlapping pieces (an outline's) make overlapping prisms, which the
    # cut below counts in and out wrongly: join them into one volume first.
    solid = b.node('GeometryNodeMeshBoolean', (900, -200), operation='UNION', solver='EXACT')
    b.link(prism.outputs["Mesh"], solid.inputs["Mesh"])
    b.connect(solid, {"Self Intersection": True})

    # Exact only: Manifold returns nothing for a flat shape, which is open.
    cut = b.node('GeometryNodeMeshBoolean', (1000, 100), operation='INTERSECT', solver='EXACT')
    b.link(shape, cut.inputs["Mesh"])
    b.link(solid.outputs["Mesh"], cut.inputs["Mesh"])

    # With nothing to cut to, the object stays whole.
    faces = b.node('GeometryNodeAttributeDomainSize', (800, 300), component='MESH')
    b.connect(faces, {"Geometry": target_shape})
    has_target = b.compare('INT', 'GREATER_THAN', (1000, 300), faces.outputs["Face Count"], 0)
    result = b.switch('GEOMETRY', (1150, 0), has_target, shape, cut.outputs["Mesh"])

    # From this object's height to Target's highest point, read before the
    # prism flattens it; then Front Distance, which is in world units.
    target_bounds = b.node('GeometryNodeBoundBox', (800, 500))
    b.connect(target_bounds, {"Geometry": target_shape})
    target_top = b.connect(b.node('ShaderNodeSeparateXYZ', (1000, 500)),
                           {"Vector": target_bounds.outputs["Max"]}).outputs["Z"]
    climb = b.switch('FLOAT', (1300, 400), has_target, 0.0, b.math('SUBTRACT', (1150, 500), target_top, lowest))
    _object_info, _plane_scale, up_scale = object_scales(b, (400, 900))
    front = b.math('DIVIDE', (1300, 200), gi["Front Distance"], up_scale, label="Front in local units")
    raised = b.node('GeometryNodeTransform', (1500, 0))
    b.connect(raised, {"Geometry": result,
                       "Translation": b.vector((1400, 200), z=b.math('ADD', (1400, 300), climb, front))})
    b.link(raised.outputs["Geometry"], group_output.inputs["Geometry"])


class FOFUXO_OT_clip_2d_add(bpy.types.Operator):
    """Add a modifier that cuts a flat shape to another object; with two objects selected, to the other one"""

    bl_idname = "object.fofuxo_clip_2d_add"
    bl_label = "Clip 2D"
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
        obj = context.object
        modifier = obj.modifiers.new(name=GROUP_NAME, type='NODES')
        modifier.node_group = group
        others = [other for other in context.selected_objects if other != obj]
        if len(others) == 1:
            target = next(item for item in group.interface.items_tree if item.name == "Target")
            getattr(modifier.properties.inputs, target.identifier).value = others[0]
            # Setting the input does not tell the depsgraph that this object
            # now depends on Target; setting the group does.
            modifier.node_group = group
        return {'FINISHED'}


classes = (FOFUXO_OT_clip_2d_add,)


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
