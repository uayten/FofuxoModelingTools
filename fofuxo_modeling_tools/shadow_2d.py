# SPDX-License-Identifier: GPL-3.0-or-later

"""Shadow 2D: Geometry Nodes modifier that adds a drop shadow to a flat shape.

The shadow is a copy of the shape moved by Offset in the world XY plane, so
the shadows of a whole composition point the same way whatever each object's
rotation, the way a vector program drops a shadow. It sits flat just behind
the object: Behind Distance below its lowest point (local -Z).

Color and Opacity are stored on the shadow for its material (made by the
add-on, see ensure_material) to read. Blur Size adds a strip that wide
around the copy whose opacity fades to nothing at its outer edge, so the
shadow grows by Blur Size.

The whole shadow lies in one plane on purpose: where transparent faces in
the same plane overlap, Eevee (Dithered render method) and Cycles draw them
once instead of stacking their opacity, so the overlapping pieces of an
Offset 2D outline cast one even shadow. Dithered transparency is grainy
below about 256 Eevee render samples; Blended would be smooth but stacks the
overlaps. In Cycles the overlap shows one of the faces, so Blur Size over
overlapping pieces comes out patchy there.

An Offset 2D outline before this modifier casts no shadow: the shadow is the
shape's alone, Behind Distance below the shape, and the outline moves back as
far, to stay behind the shadow. From the front it reads shape, shadow,
outline.

Offset, Blur Size and Behind Distance are in world units. Text and curve
objects work too: text reaches the modifier already filled, curves are
filled here.
"""

import bpy
from bpy.app.handlers import persistent

from .arabesque import Builder, restore_modifier_inputs, save_modifier_inputs
from .offset_2d import (MEAN_ATTRIBUTE, OFFSET_ATTRIBUTE, OUTWARD_ATTRIBUTE, PART_ATTRIBUTE, PART_OUTLINE,
                        PART_SHADOW, delete, fill_shape, miter_strip, object_scales, outward_border)

GROUP_NAME = "Shadow 2D"
# Custom property that marks the node group as created by this tool. Its
# value is the version of the node setup (see arabesque.py).
GROUP_KEY = "fofuxo_shadow_2d"
# Version 4: an Offset 2D outline before this modifier casts no shadow and goes
# behind the shadow. (Version 3, never released, cast it from the outline.)
GROUP_VERSION = 4
MATERIAL_NAME = "Shadow 2D"
MATERIAL_KEY = "fofuxo_shadow_2d"
MATERIAL_VERSION = 1
# Attributes the shadow material reads: the color with Opacity as alpha, and
# how far into the blur each point is (1 inside, 0 at the outer edge).
COLOR_ATTRIBUTE = "fofuxo_shadow_color"
FADE_ATTRIBUTE = "fofuxo_shadow_fade"

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Shadow 2D", "Sombra 2D"),
        ("Blur Size", "Desfoque"),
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


def ensure_material():
    """The material shadows get by default: an unlit color, as opaque as the
    shadow's Opacity and fading out smoothly across the blur."""
    for material in bpy.data.materials:
        if material.get(MATERIAL_KEY):
            return material
    material = bpy.data.materials.new(MATERIAL_NAME)
    material[MATERIAL_KEY] = MATERIAL_VERSION
    material.diffuse_color = (0.0, 0.0, 0.0, 0.5)
    material.use_nodes = True
    b = Builder(material.node_tree)
    b.nodes.clear()
    color = b.node('ShaderNodeAttribute', (-600, 100), attribute_type='GEOMETRY', attribute_name=COLOR_ATTRIBUTE)
    fade = b.node('ShaderNodeAttribute', (-600, -150), attribute_type='GEOMETRY', attribute_name=FADE_ATTRIBUTE)
    smooth = b.node('ShaderNodeMapRange', (-400, -150), interpolation_type='SMOOTHSTEP')
    b.connect(smooth, {"Value": fade.outputs["Fac"]})
    alpha = b.math('MULTIPLY', (-200, 0), color.outputs["Alpha"], smooth.outputs["Result"])
    emission = b.node('ShaderNodeEmission', (-200, 200))
    b.connect(emission, {"Color": color.outputs["Color"]})
    transparent = b.node('ShaderNodeBsdfTransparent', (-200, -200))
    mix = b.node('ShaderNodeMixShader', (0, 0))
    b.connect(mix, {0: alpha, 1: transparent.outputs[0], 2: emission.outputs[0]})
    output = b.node('ShaderNodeOutputMaterial', (200, 0))
    b.connect(output, {"Surface": mix.outputs[0]})
    return material


def build_interface(interface):
    interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    specs = (
        ("Offset", 'NodeSocketVector', (0.02, -0.02, 0.0), -100.0, 100.0, 'TRANSLATION',
         "How far the shadow moves in the world XY plane, in world units"),
        ("Color", 'NodeSocketColor', (0.0, 0.0, 0.0, 1.0), None, None, None, "Color of the shadow"),
        ("Opacity", 'NodeSocketFloat', 0.75, 0.0, 1.0, 'FACTOR', "How opaque the shadow is"),
        ("Blur Size", 'NodeSocketFloat', 0.0, 0.0, 100.0, 'DISTANCE',
         "How far past the shape the shadow fades out, in world units"),
        ("Material", 'NodeSocketMaterial', None, None, None, None,
         "Material of the shadow. The Shadow 2D material reads Color, Opacity and Blur Size; "
         "another material may read them from the fofuxo_shadow_color and fofuxo_shadow_fade attributes"),
        ("Behind Distance", 'NodeSocketFloat', 0.001, 0.0, 10.0, 'DISTANCE',
         "How far below the lowest point of the object (local -Z) the shadow sits, in world units"),
    )
    for name, socket_type, default, minimum, maximum, subtype, description in specs:
        socket = interface.new_socket(name, in_out='INPUT', socket_type=socket_type)
        if socket_type == 'NodeSocketVector' and hasattr(socket, "dimensions"):  # Blender 4.5+
            socket.dimensions = 2
        if default is not None:
            socket.default_value = default
        if minimum is not None:
            socket.min_value = minimum
            socket.max_value = maximum
        if subtype:
            socket.subtype = subtype
        socket.description = description
    interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')


def build_group(group):
    group.nodes.clear()
    group.interface.clear()
    group[GROUP_KEY] = GROUP_VERSION
    group.is_modifier = True
    build_interface(group.interface)
    for item in group.interface.items_tree:
        if item.item_type == 'SOCKET' and item.name == "Material":
            item.default_value = ensure_material()

    b = Builder(group)
    group_input = b.node('NodeGroupInput', (-2400, 0))
    group_output = b.node('NodeGroupOutput', (2650, 0))
    gi = group_input.outputs

    shape = fill_shape(b, (-2200, 0), gi["Geometry"])
    object_info, plane_scale, up_scale = object_scales(b, (-2200, -900))
    blur = b.math('DIVIDE', (-1200, -900), gi["Blur Size"], plane_scale, label="Blur in local units")
    behind = b.math('DIVIDE', (-1200, -1050), gi["Behind Distance"], up_scale, label="Behind in local units")
    # Offset is a world direction: bring it into the object's space.
    to_local = b.node('FunctionNodeInvertMatrix', (-1200, -1200))
    b.connect(to_local, {"Matrix": object_info.outputs["Transform"]})
    world_offset = b.vector_math('MULTIPLY', (-1200, -1350), gi["Offset"], (1.0, 1.0, 0.0))
    offset = b.node('FunctionNodeTransformDirection', (-1000, -1200))
    b.connect(offset, {"Direction": world_offset, "Transform": to_local.outputs["Matrix"]})

    # An Offset 2D outline before this modifier casts no shadow.
    is_outline = b.compare('INT', 'EQUAL', (-2000, 400), b.attribute((-2200, 400), PART_ATTRIBUTE, 'INT'), PART_OUTLINE)
    caster = delete(b, (-1800, 0), 'FACE', 'ALL', shape, is_outline)

    # Blur: a strip Blur wide around the copy, its outer points faded out.
    copy = b.store((-1600, 0), caster, FADE_ATTRIBUTE, 1.0, 'FLOAT')
    border, outward_field = outward_border(b, (-1400, -400), copy)
    strip = miter_strip(b, (800, -250), border, outward_field, blur)
    border_size = b.node('GeometryNodeAttributeDomainSize', (1100, -500), component='MESH')
    b.connect(border_size, {"Geometry": border})
    index = b.node('GeometryNodeInputIndex', (1100, -650)).outputs["Index"]
    outer = b.compare('INT', 'GREATER_EQUAL', (1300, -550), index, border_size.outputs["Point Count"])
    faded = b.node('GeometryNodeStoreNamedAttribute', (1500, -250), data_type='FLOAT', domain='POINT')
    b.connect(faded, {"Geometry": strip, "Selection": outer, "Name": FADE_ATTRIBUTE, "Value": 0.0})
    # Removed on the strip, the only piece that has them: removing a missing
    # attribute shows a warning on the modifier.
    cleaned = faded.outputs["Geometry"]
    for row, name in enumerate((OUTWARD_ATTRIBUTE, MEAN_ATTRIBUTE, OFFSET_ATTRIBUTE)):
        remove = b.node('GeometryNodeRemoveAttribute', (1650, -250 - 150 * row))
        cleaned = b.connect(remove, {"Geometry": cleaned, "Name": name}).outputs["Geometry"]
    blurred = b.node('GeometryNodeJoinGeometry', (1800, -100))
    b.link(copy, blurred.inputs["Geometry"])
    b.link(cleaned, blurred.inputs["Geometry"])
    has_blur = b.compare('FLOAT', 'GREATER_THAN', (1500, 150), blur, 0.0)
    shadow = b.switch('GEOMETRY', (1700, 100), has_blur, copy, blurred.outputs["Geometry"])

    # Flat, Behind Distance below the lowest point, moved by Offset.
    bounds = b.node('GeometryNodeBoundBox', (1100, 400))
    b.connect(bounds, {"Geometry": caster})
    lowest = b.node('ShaderNodeSeparateXYZ', (1300, 400))
    b.connect(lowest, {"Vector": bounds.outputs["Min"]})
    depth = b.math('SUBTRACT', (1500, 400), lowest.outputs["Z"], behind)
    position = b.node('GeometryNodeInputPosition', (1500, 600)).outputs["Position"]
    flat = b.vector_math('MULTIPLY', (1650, 600), position, (1.0, 1.0, 0.0))
    moved = b.vector_math('ADD', (1800, 600), flat, offset.outputs["Direction"])
    placed = b.vector_math('ADD', (1950, 600), moved, b.vector((1650, 400), z=depth))
    flattened = b.node('GeometryNodeSetPosition', (1850, 100))
    b.connect(flattened, {"Geometry": shadow, "Position": placed})

    separated = b.node('FunctionNodeSeparateColor', (1700, -700))
    b.connect(separated, {"Color": gi["Color"]})
    rgba = b.node('FunctionNodeCombineColor', (1850, -700))
    b.connect(rgba, {"Red": separated.outputs["Red"], "Green": separated.outputs["Green"],
                     "Blue": separated.outputs["Blue"], "Alpha": gi["Opacity"]})
    colored = b.store((2000, 100), flattened.outputs["Geometry"], COLOR_ATTRIBUTE, rgba.outputs["Color"],
                      'FLOAT_COLOR')
    material = b.node('GeometryNodeSetMaterial', (2150, 100))
    b.connect(material, {"Geometry": colored, "Material": gi["Material"]})
    marked = b.store((2200, -100), material.outputs["Geometry"], PART_ATTRIBUTE, PART_SHADOW, 'INT', domain='FACE')

    result = b.node('GeometryNodeJoinGeometry', (2300, 0))
    b.link(marked, result.inputs["Geometry"])
    # The outline moves back as far as the shadow, to stay behind it.
    pushed = b.node('GeometryNodeSetPosition', (2150, -350))
    b.connect(pushed, {"Geometry": shape, "Selection": is_outline,
                       "Offset": b.vector((2000, -450), z=b.math('MULTIPLY', (1850, -450), behind, -1.0))})
    b.link(pushed.outputs["Geometry"], result.inputs["Geometry"])
    b.link(result.outputs["Geometry"], group_output.inputs["Geometry"])


class FOFUXO_OT_shadow_2d_add(bpy.types.Operator):
    """Add a modifier that drops a shadow behind a flat shape"""

    bl_idname = "object.fofuxo_shadow_2d_add"
    bl_label = "Shadow 2D"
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


classes = (FOFUXO_OT_shadow_2d_add,)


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
