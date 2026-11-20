# SPDX-License-Identifier: GPL-3.0-or-later

"""Geometry Nodes modifier that merges a whole collection into the object.

The node group reads the collection with Collection Info in Original space,
realizes the instances into real geometry and joins them with the object's
own mesh. The collection comes in as it sits around the world origin, with
no rotation, and is then carried by the object: moving or rotating the
object moves the merged mesh. It follows every change made to the sources.

Up to EXCLUDE_SLOTS collections can be left out (the Exclude panel): their
objects, in their sub-collections too, are not merged, even when they are also
linked to a collection that stays. With anything excluded the group walks the
collection's objects one by one (Collection Children, a repeat zone and Object
Info) instead of using Collection Info, and the collection's Instance Offset
is not subtracted on that path.
"""

import bpy
from bpy.app.handlers import persistent

from .arabesque import Builder, restore_modifier_inputs, save_modifier_inputs

GROUP_NAME = "Merge Collection"
# Custom property that marks a node group as created by this tool, so a user
# group that happens to share the name is never reused. Its value is the
# version of the node setup (version 1 stored True).
GROUP_KEY = "fofuxo_merge_collection"
GROUP_VERSION = 3

EXCLUDE_SLOTS = 4

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Exclude", "Excluir"),
        *((f"Exclude {slot}", f"Excluir {slot}") for slot in range(1, EXCLUDE_SLOTS + 1)),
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
    """Rebuild a group from an older version in place, keeping the modifiers'
    collection choices."""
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
    interface.new_socket("Collection", in_out='INPUT', socket_type='NodeSocketCollection').description = (
        "Collection merged into this object, with its sub-collections")
    panel = interface.new_panel("Exclude", default_closed=False)
    for slot in range(1, EXCLUDE_SLOTS + 1):
        interface.new_socket(f"Exclude {slot}", in_out='INPUT', socket_type='NodeSocketCollection',
                             parent=panel).description = (
            "Collection left out of the merge, with its objects and sub-collections")
    interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')


def list_length(b, location, objects):
    node = b.node('GeometryNodeListLength', location, data_type='OBJECT')
    return b.connect(node, {"List": objects}).outputs["Length"]


def list_item(b, location, objects, index):
    node = b.node('GeometryNodeListGetItem', location, socket_type='OBJECT')
    return b.connect(node, {"List": objects, "Index": index}).outputs["Value"]


def collection_objects(b, location, collection):
    """Every object of collection, in its sub-collections too, as a list."""
    node = b.node('GeometryNodeCollectionChildren', location)
    return b.connect(node, {"Collection": collection, "Recursive": True}).outputs["Objects"]


def repeat_zone(b, location, iterations, item_type, item_name):
    """Repeat input and output with one item besides the default Geometry
    (which stays unused when item_type is not geometry)."""
    zone_input = b.node('GeometryNodeRepeatInput', location)
    zone_output = b.node('GeometryNodeRepeatOutput', (location[0] + 600, location[1]))
    zone_input.pair_with_output(zone_output)
    if item_type != 'GEOMETRY':
        zone_output.repeat_items.new(item_type, item_name)
    b.connect(zone_input, {"Iterations": iterations})
    return zone_input, zone_output


def contains(b, location, objects, obj):
    """True when obj is in the objects list."""
    zone_input, zone_output = repeat_zone(b, location, list_length(b, (location[0] - 200, location[1]), objects),
                                          'BOOLEAN', "Found")
    x, y = location
    item = list_item(b, (x + 150, y - 100), objects, zone_input.outputs["Iteration"])
    same = b.compare('OBJECT', 'EQUAL', (x + 300, y - 100), item, obj)
    b.link(b.boolean('OR', (x + 450, y), zone_input.outputs["Found"], same), zone_output.inputs["Found"])
    return zone_output.outputs["Found"]


def build_group(group):
    group.nodes.clear()
    group.interface.clear()
    group[GROUP_KEY] = GROUP_VERSION
    group.is_modifier = True
    build_interface(group.interface)

    b = Builder(group)
    group_input = b.node('NodeGroupInput', (-2400, 0))
    group_output = b.node('NodeGroupOutput', (1400, 0))
    gi = group_input.outputs

    # Nothing excluded: the whole collection through Collection Info.
    collection_info = b.node('GeometryNodeCollectionInfo', (-400, 300), transform_space='ORIGINAL')
    b.connect(collection_info, {"Collection": gi["Collection"]})
    whole = b.node('GeometryNodeRealizeInstances', (-200, 300))
    b.connect(whole, {"Geometry": collection_info.outputs["Instances"]})

    # Something excluded: object by object, skipping the excluded ones.
    excluded = [collection_objects(b, (-2100, -300 - 150 * slot), gi[f"Exclude {slot + 1}"])
                for slot in range(EXCLUDE_SLOTS)]
    excluded_count = list_length(b, (-1900, -300), excluded[0])
    for slot, objects in enumerate(excluded[1:], start=1):
        excluded_count = b.math('ADD', (-1700, -300 - 150 * slot), excluded_count,
                                list_length(b, (-1900, -300 - 150 * slot), objects))
    any_excluded = b.compare('FLOAT', 'GREATER_THAN', (-1500, -300), excluded_count, 0.5)

    objects = collection_objects(b, (-2100, -150), gi["Collection"])
    zone_input, zone_output = repeat_zone(b, (-1700, -100), list_length(b, (-1900, -150), objects),
                                          'GEOMETRY', "Geometry")
    obj = list_item(b, (-1500, -150), objects, zone_input.outputs["Iteration"])
    skip = None
    for slot, objects_out in enumerate(excluded):
        found = contains(b, (-1300, -400 - 250 * slot), objects_out, obj)
        skip = found if skip is None else b.boolean('OR', (-500, -400 - 250 * slot), skip, found)
    object_info = b.node('GeometryNodeObjectInfo', (-1300, 0), transform_space='ORIGINAL')
    b.connect(object_info, {"Object": obj, "As Instance": False})
    placed = b.node('GeometryNodeTransform', (-1100, 0))
    b.connect(placed, {"Geometry": object_info.outputs["Geometry"], "Mode": 'Matrix',
                       "Transform": object_info.outputs["Transform"]})
    kept = b.node('GeometryNodeSwitch', (-300, 0), input_type='GEOMETRY')
    b.connect(kept, {"Switch": skip, "False": placed.outputs["Geometry"]})
    join = b.node('GeometryNodeJoinGeometry', (-150, 0))
    b.link(zone_input.outputs["Geometry"], join.inputs["Geometry"])
    b.link(kept.outputs["Output"], join.inputs["Geometry"])
    b.link(join.outputs["Geometry"], zone_output.inputs["Geometry"])
    # The zone output sits after the inner zones in x.
    zone_output.location = (0, -100)
    filtered = b.node('GeometryNodeRealizeInstances', (200, -100))
    b.connect(filtered, {"Geometry": zone_output.outputs["Geometry"]})

    merged = b.switch('GEOMETRY', (500, 100), any_excluded, whole.outputs["Geometry"], filtered.outputs["Geometry"])
    result = b.node('GeometryNodeJoinGeometry', (900, 0))
    b.link(gi["Geometry"], result.inputs["Geometry"])
    b.link(merged, result.inputs["Geometry"])
    b.link(result.outputs["Geometry"], group_output.inputs["Geometry"])


class FOFUXO_OT_merge_collection_add(bpy.types.Operator):
    """Add a modifier that merges every object of a collection into this mesh"""

    bl_idname = "object.fofuxo_merge_collection_add"
    bl_label = "Merge Collection"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        if obj is None or obj.type != 'MESH':
            cls.poll_message_set("Active object must be a mesh (empties cannot hold modifiers)")
            return False
        return True

    def execute(self, context):
        group = ensure_group()
        modifier = context.object.modifiers.new(name=GROUP_NAME, type='NODES')
        modifier.node_group = group
        return {'FINISHED'}


classes = (FOFUXO_OT_merge_collection_add,)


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
