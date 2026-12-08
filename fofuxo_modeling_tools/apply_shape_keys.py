# SPDX-License-Identifier: GPL-3.0-or-later

"""Apply Modifiers with Shape Keys: Blender refuses to apply a modifier to a
mesh with shape keys; this applies it to the basis and to every key. It runs
from Ctrl+A over a modifier panel, on the one under the mouse. The operator
with a list of modifiers to choose has no menu entry: only the operator search
and scripts reach it.

Each key is evaluated on a temporary copy of the object, whose mesh has no
shape keys and takes that key's coordinates as its own, with only the chosen
modifiers in the stack. That gives the same result as applying them one after
the other: Blender's own Apply also ignores the modifiers above the one it
applies. The object's own mesh then loses its shape keys, gets the modifiers
applied by Blender's operator, and the keys come back with the evaluated
coordinates and their settings, drivers and action.

Every key has to come out with the same vertex count as the basis: a Weld or
Decimate that merges different vertices on different keys stops the operator
before anything changes.
"""

import bpy
import numpy as np

# Settings of a key block restored by name, in an order that keeps the value
# inside its slider range.
KEY_BLOCK_SETTINGS = ("slider_min", "slider_max", "value", "vertex_group", "interpolation", "mute", "lock_shape")


class FOFUXO_PG_modifier_choice(bpy.types.PropertyGroup):
    apply: bpy.props.BoolProperty(name="Apply", default=False)


def read_coords(vertices_or_points):
    coords = np.empty(len(vertices_or_points) * 3, dtype=np.float32)
    vertices_or_points.foreach_get("co", coords)
    return coords


def evaluate_keys(context, obj, modifier_names):
    """Coordinates of every key block with the modifiers applied, in key order.

    Returns (list of flat coordinate arrays, error message or None).
    """
    key_blocks = obj.data.shape_keys.key_blocks
    mesh = obj.data.copy()
    temp = obj.copy()
    temp.data = mesh
    temp.shape_key_clear()
    for modifier in list(temp.modifiers):
        if modifier.name not in modifier_names:
            temp.modifiers.remove(modifier)
        else:
            modifier.show_viewport = True
    context.scene.collection.objects.link(temp)
    results = []
    error = None
    try:
        for key_block in key_blocks:
            mesh.vertices.foreach_set("co", read_coords(key_block.data))
            mesh.update()
            evaluated = temp.evaluated_get(context.evaluated_depsgraph_get())
            result = evaluated.to_mesh()
            coords = read_coords(result.vertices)
            evaluated.to_mesh_clear()
            if results and len(coords) != len(results[0]):
                error = (f"Shape key '{key_block.name}' comes out with {len(coords) // 3} vertices and the "
                         f"basis with {len(results[0]) // 3}: a modifier changes the topology per key")
                break
            results.append(coords)
    finally:
        bpy.data.objects.remove(temp)
        bpy.data.meshes.remove(mesh)
    return results, error


def copy_animation(source_key, target_key):
    """Bring the action and drivers of the old shape keys to the new ones.

    Driver variables that pointed at the old key point at the new one.
    """
    source = source_key.animation_data
    if source is None:
        return
    target = target_key.animation_data_create()
    if source.action is not None:
        target.action = source.action
        slot = getattr(source, "action_slot", None)
        if slot is not None:
            try:
                target.action_slot = slot
            except (AttributeError, TypeError, RuntimeError):
                pass
    for fcurve in source.drivers:
        driver = target.drivers.from_existing(src_driver=fcurve).driver
        for variable in driver.variables:
            for driver_target in variable.targets:
                if driver_target.id == source_key:
                    driver_target.id = target_key


def apply_with_shape_keys(context, obj, modifier_names):
    """Apply modifier_names (in stack order) to obj, keeping its shape keys.

    Returns an error message, or None on success.
    """
    if obj.data.shape_keys is None:
        for name in modifier_names:
            with context.temp_override(object=obj, active_object=obj):
                bpy.ops.object.modifier_apply(modifier=name)
        return None

    results, error = evaluate_keys(context, obj, modifier_names)
    if error:
        return error

    # The copy keeps the old shape keys (with their drivers) until they are
    # rebuilt, and gives the mesh back if Blender's Apply disagrees.
    mesh = obj.data
    key_name = mesh.shape_keys.name
    backup = mesh.copy()
    old_key = backup.shape_keys
    old_blocks = old_key.key_blocks
    active_index = obj.active_shape_key_index

    obj.shape_key_clear()
    for name in modifier_names:
        with context.temp_override(object=obj, active_object=obj):
            bpy.ops.object.modifier_apply(modifier=name)

    if len(mesh.vertices) * 3 != len(results[0]):
        name = mesh.name
        obj.data = backup
        bpy.data.meshes.remove(mesh)
        backup.name = name
        return "Blender's Apply gives a different vertex count than the evaluated modifiers; nothing was applied"

    for old_block, coords in zip(old_blocks, results):
        block = obj.shape_key_add(name=old_block.name, from_mix=False)
        block.data.foreach_set("co", coords)
        for setting in KEY_BLOCK_SETTINGS:
            if hasattr(old_block, setting):
                setattr(block, setting, getattr(old_block, setting))
    key = mesh.shape_keys
    for old_block in old_blocks:
        block = key.key_blocks[old_block.name]
        if old_block.relative_key is not None:
            block.relative_key = key.key_blocks[old_block.relative_key.name]
    # The basis also lives in the vertices: use its evaluated coordinates there.
    mesh.vertices.foreach_set("co", results[0])
    mesh.update()

    key.use_relative = old_key.use_relative
    key.eval_time = old_key.eval_time
    copy_animation(old_key, key)
    obj.active_shape_key_index = active_index
    bpy.data.meshes.remove(backup)
    key.name = key_name
    return None


def run_apply(operator, context, obj, names):
    """Apply names to obj and report the outcome through operator."""
    if obj.data.users > 1 + int(obj.data.use_fake_user):
        operator.report({'ERROR'}, f"{obj.data.name} is used by other objects: make it single user first")
        return {'CANCELLED'}
    error = apply_with_shape_keys(context, obj, names)
    if error:
        operator.report({'ERROR'}, error)
        return {'CANCELLED'}
    keys = obj.data.shape_keys
    count = len(keys.key_blocks) if keys else 0
    operator.report({'INFO'}, f"Applied {', '.join(names)} to {count} shape keys" if count else
                    f"Applied {', '.join(names)}")
    return {'FINISHED'}


class FOFUXO_OT_apply_modifiers_shape_keys(bpy.types.Operator):
    """Apply modifiers to a mesh that has shape keys: each key gets the modifiers too,
    and keeps its settings, drivers and animation"""
    bl_idname = "object.fofuxo_apply_modifiers_shape_keys"
    bl_label = "Modifiers with Shape Keys"
    bl_options = {'REGISTER', 'UNDO'}

    modifiers: bpy.props.CollectionProperty(type=FOFUXO_PG_modifier_choice, options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if obj is None or obj.type != 'MESH' or not obj.modifiers or context.mode != 'OBJECT':
            return False
        return True

    def invoke(self, context, event):
        obj = context.active_object
        self.modifiers.clear()
        active = obj.modifiers.active
        for modifier in obj.modifiers:
            item = self.modifiers.add()
            item.name = modifier.name
            item.apply = modifier == active
        return context.window_manager.invoke_props_dialog(self, width=320)

    def draw(self, context):
        obj = context.active_object
        layout = self.layout
        layout.label(text="Modifiers to apply:")
        column = layout.column(align=True)
        type_items = bpy.types.Modifier.bl_rna.properties["type"].enum_items
        for item in self.modifiers:
            modifier = obj.modifiers.get(item.name)
            icon = type_items[modifier.type].icon if modifier else 'MODIFIER'
            column.prop(item, "apply", text=item.name, icon=icon)

    def execute(self, context):
        obj = context.active_object
        chosen = {item.name for item in self.modifiers if item.apply}
        if not self.modifiers and obj.modifiers.active:
            chosen = {obj.modifiers.active.name}
        names = [modifier.name for modifier in obj.modifiers if modifier.name in chosen]
        if not names:
            self.report({'WARNING'}, "No modifier chosen")
            return {'CANCELLED'}
        return run_apply(self, context, obj, names)


class FOFUXO_OT_modifier_apply_hovered(bpy.types.Operator):
    """Ctrl+A over a modifier panel: on a mesh with shape keys, apply the modifier
    under the mouse to every key; anything else goes on to Blender's own Apply"""
    bl_idname = "object.fofuxo_modifier_apply_hovered"
    bl_label = "Apply Modifier with Shape Keys"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    def invoke(self, context, event):
        obj = context.active_object
        if (obj is None or obj.type != 'MESH' or obj.data.shape_keys is None or context.mode != 'OBJECT'
                or getattr(context.space_data, "context", None) != 'MODIFIER'):
            return {'PASS_THROUGH'}
        # Blender's own operator finds the panel under the mouse; outside one it cancels.
        if 'FINISHED' not in bpy.ops.object.modifier_set_active('INVOKE_DEFAULT'):
            return {'PASS_THROUGH'}
        modifier = obj.modifiers.active
        if modifier is None:
            return {'PASS_THROUGH'}
        return run_apply(self, context, obj, [modifier.name])


classes = (FOFUXO_PG_modifier_choice, FOFUXO_OT_apply_modifiers_shape_keys, FOFUXO_OT_modifier_apply_hovered)

# Ctrl+A in the Properties editor, ahead of Blender's own modifier Apply.
addon_keymaps = []


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    keyconfig = bpy.context.window_manager.keyconfigs.addon
    if keyconfig is not None:
        keymap = keyconfig.keymaps.new(name="Property Editor", space_type='PROPERTIES')
        item = keymap.keymap_items.new(FOFUXO_OT_modifier_apply_hovered.bl_idname, 'A', 'PRESS', ctrl=True)
        addon_keymaps.append((keymap, item))


def unregister():
    for keymap, item in addon_keymaps:
        keymap.keymap_items.remove(item)
    addon_keymaps.clear()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
