# SPDX-License-Identifier: GPL-3.0-or-later

"""Weight Fit: a Data Transfer of vertex weights read at a shape key.

Data Transfer maps each cloth vertex to the nearest point of the body. Next to
the armpit or the crotch, a thick garment is often nearer the wrong limb. So
the cloth gets a shape key where it is fitted onto the body, by hand in Sculpt
Mode or by Shrink to Source, and the weights are read at that shape. The
cloth keeps its own shape, and the shape key stays for the next transfer.

The modifier is a plain Data Transfer, after the Armature. The panel in the
Modifiers tab picks the base and the fit shape keys, and Apply and Disable
bakes the weights while keeping the modifier, turned off, to be used again.

Everything works on the meshes as the armature poses them, so the fine
fitting can be done with the arms open and the armpit in sight. The apply
runs on copies of the cloth, at the fit shape, and of the source, both posed
and without their other modifiers, and the weights are copied back by vertex
index. Shrink to Source pulls the posed cloth and takes each move back to
rest through the crazyspace, where the shape key lives.
"""

from contextlib import contextmanager

import bpy
import numpy as np
from bpy.app.translations import pgettext_iface as iface_
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MODIFIER_NAME = "Weight Fit"
BASE_KEY = "Basis"
FIT_KEY = "Weight Fit"
# Fraction of the way to the skin moved in each step of Shrink to Source.
SHRINK_STEP = 0.3
# Distance Shrink to Source keeps from the skin: this fraction of the cloth's
# size, so a small spike does not float, up to what suits a garment.
OFFSET_FRACTION = 0.002
MAX_OFFSET = 0.002
# Times the pulls are evened out among neighbours in each step.
RELAX_PASSES = 5
# Smoothed weights below this are dropped, so a bone does not spread a trace
# over the whole garment.
SMOOTH_CUTOFF = 0.001

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Weight Fit", "Encaixe de Pesos"),
        ("Base Shape", "Forma Base"),
        ("Fit Shape", "Forma Encaixada"),
        ("Shrink to Source", "Encolher até a Fonte"),
        ("Apply and Disable", "Aplicar e Desativar"),
        ("Iterations", "Iterações"),
        ("Relax", "Relaxar"),
        ("Offset", "Afastamento"),
        ("Strength", "Intensidade"),
        ("Armature is off in the viewport: %s", "Armature desligado na tela: %s"),
        ("The fit follows the pose, not what is shown", "O encaixe segue a pose, não o que aparece"),
    )},
}


class FofuxoWeightFitSettings(bpy.types.PropertyGroup):
    modifier: bpy.props.StringProperty(name="Modifier", description="Data Transfer modifier of the Weight Fit")
    base_key: bpy.props.StringProperty(name="Base Shape", description="Shape key with the cloth's own shape")
    fit_key: bpy.props.StringProperty(
        name="Fit Shape", description="Shape key with the cloth fitted onto the body, where the weights are read")
    smooth: bpy.props.IntProperty(
        name="Smooth", default=0, min=0, soft_max=50,
        description="Times the applied weights are averaged with the neighbouring vertices. The fit squeezes the "
                    "cloth onto less skin, so where the skin's weights change fast, as in the armpit, the cloth "
                    "in its own shape gets a crease")


def weight_fit_modifier(obj):
    if obj is None or obj.type != 'MESH':
        return None
    name = obj.fofuxo_weight_fit.modifier
    modifier = obj.modifiers.get(name) if name else None
    return modifier if modifier is not None and modifier.type == 'DATA_TRANSFER' else None


def key_block(obj, name):
    keys = obj.data.shape_keys
    return keys.key_blocks.get(name) if keys and name else None


def ensure_base_key(obj):
    settings = obj.fofuxo_weight_fit
    base = key_block(obj, settings.base_key)
    if base is None:
        if obj.data.shape_keys is None:
            obj.shape_key_add(name=BASE_KEY, from_mix=False)
        base = obj.data.shape_keys.reference_key
        settings.base_key = base.name
    return base


def ensure_fit_key(obj):
    settings = obj.fofuxo_weight_fit
    base = ensure_base_key(obj)
    fit = key_block(obj, settings.fit_key)
    if fit is None or fit == base:
        fit = obj.shape_key_add(name=FIT_KEY, from_mix=False)
        settings.fit_key = fit.name
    fit.relative_key = base
    return fit


def show_key(obj, key):
    """Make the key the one edited in Sculpt Mode, with the fit shown whole
    for the fit key and not at all for the base; the Strength slider shows
    anything between. At 0 the fit changes nothing, in the viewport or in an
    export."""
    obj.active_shape_key_index = obj.data.shape_keys.key_blocks.find(key.name)
    obj.show_only_shape_key = False
    fit = key_block(obj, obj.fofuxo_weight_fit.fit_key)
    if fit is not None:
        fit.value = 1.0 if key == fit else 0.0


@contextmanager
def pinned(obj, key):
    """Within it, the object shows the key alone and whole, whatever the
    Strength slider says: the shape Shrink to Source and the apply read."""
    saved = obj.active_shape_key_index, obj.show_only_shape_key
    obj.active_shape_key_index = obj.data.shape_keys.key_blocks.find(key.name)
    obj.show_only_shape_key = True
    try:
        yield
    finally:
        obj.active_shape_key_index, obj.show_only_shape_key = saved


def key_coords(key):
    coords = np.empty(len(key.data) * 3)
    key.data.foreach_get("co", coords)
    return coords.reshape(-1, 3)


def to_world(obj, coords):
    matrix = np.array(obj.matrix_world)
    return coords @ matrix[:3, :3].T + matrix[:3, 3]


def to_local(obj, coords):
    matrix = np.array(obj.matrix_world.inverted())
    return coords @ matrix[:3, :3].T + matrix[:3, 3]


@contextmanager
def posed(context, obj):
    """Within it, only the object's Armature modifiers are on, even one turned
    off to look at the cloth unposed: the object is as its armature poses it,
    without a Mask leaving holes or the Weight Fit itself, and the cloth and
    the body match. With the armature at rest, that is the object's own
    shape."""
    saved = [(modifier, modifier.show_viewport) for modifier in obj.modifiers]
    for modifier, _shown in saved:
        modifier.show_viewport = modifier.type == 'ARMATURE'
    context.view_layer.update()
    try:
        yield context.evaluated_depsgraph_get()
    finally:
        for modifier, shown in saved:
            modifier.show_viewport = shown
        context.view_layer.update()


def posed_mesh(context, obj):
    """A new mesh of the object as posed, with its vertex weights."""
    with posed(context, obj) as depsgraph:
        return bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), preserve_all_data_layers=True,
                                               depsgraph=depsgraph)


def unposed(obj):
    """Whether an Armature in a pose is turned off in the viewport, so the
    object shows away from where posed() has it."""
    return any(modifier.type == 'ARMATURE' and not modifier.show_viewport and modifier.object is not None
               and modifier.object.data.pose_position == 'POSE' for modifier in obj.modifiers)


def mesh_coords(mesh):
    coords = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", coords)
    return coords.reshape(-1, 3)


def source_bvh(context, source):
    mesh = posed_mesh(context, source)
    coords = [Vector(co) for co in to_world(source, mesh_coords(mesh))]
    bvh = BVHTree.FromPolygons(coords, [tuple(polygon.vertices) for polygon in mesh.polygons])
    bpy.data.meshes.remove(mesh)
    return bvh


def neighbour_mean(mesh):
    edges = np.empty(len(mesh.edges) * 2, dtype=np.int64)
    mesh.edges.foreach_get("vertices", edges)
    a, b = edges[0::2], edges[1::2]
    size = len(mesh.vertices)
    counts = np.bincount(np.concatenate((a, b)), minlength=size).astype(np.float64)
    lonely = counts == 0
    counts[lonely] = 1.0

    def mean(coords):
        sums = np.empty_like(coords)
        for axis in range(coords.shape[1]):
            column = coords[:, axis]
            sums[:, axis] = (np.bincount(a, weights=column[b], minlength=size)
                             + np.bincount(b, weights=column[a], minlength=size))
        result = sums / counts[:, None]
        result[lonely] = coords[lonely]
        return result
    return mean


def nearest_skin(bvh, coords, offset):
    targets = coords.copy()
    for index, co in enumerate(coords):
        location, normal, _index, _distance = bvh.find_nearest(Vector(co))
        if location is not None:
            targets[index] = location + normal * offset
    return targets


def shrink(coords, mesh, bvh, iterations, relax, offset):
    """World coordinates pulled onto the skin. Each step moves part of the
    way to the nearest skin, with the pulls evened out among neighbours: a
    vertex of a sleeve that is nearer the torso goes along with the rest of
    the sleeve. Evening out the pulls, not the positions, leaves cloth that
    already touches the skin where it is, so running it again keeps what was
    sculpted."""
    mean = neighbour_mean(mesh)
    for _ in range(iterations):
        pull = nearest_skin(bvh, coords, offset) - coords
        for _ in range(RELAX_PASSES):
            pull = pull + relax * (mean(pull) - pull)
        coords = coords + SHRINK_STEP * pull
    # Close enough now for the nearest skin to be the right one.
    return nearest_skin(bvh, coords, offset)


def default_offset(obj, base):
    """From the base shape, so running it again keeps the same distance."""
    size = np.linalg.norm(np.ptp(to_world(obj, key_coords(base)), axis=0))
    return min(OFFSET_FRACTION * float(size), MAX_OFFSET)


class FOFUXO_OT_weight_fit_add(bpy.types.Operator):
    """Add a Data Transfer of vertex weights read at a shape key; with two objects selected, from the other one"""

    bl_idname = "object.fofuxo_weight_fit_add"
    bl_label = "Weight Fit"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        if obj is None or obj.type != 'MESH':
            cls.poll_message_set("Active object must be a mesh")
            return False
        return True

    def execute(self, context):
        obj = context.object
        # Last, after the Armature: it reads the cloth as posed, like the body.
        modifier = obj.modifiers.new(MODIFIER_NAME, 'DATA_TRANSFER')
        modifier.use_object_transform = True
        modifier.use_vert_data = True
        modifier.data_types_verts = {'VGROUP_WEIGHTS'}
        modifier.vert_mapping = 'POLYINTERP_NEAREST'
        modifier.layers_vgroup_select_src = 'ALL'
        modifier.layers_vgroup_select_dst = 'NAME'
        modifier.mix_mode = 'REPLACE'
        obj.fofuxo_weight_fit.modifier = modifier.name
        others = [other for other in context.selected_objects if other != obj and other.type == 'MESH']
        if len(others) == 1:
            modifier.object = others[0]
            bpy.ops.object.datalayout_transfer(modifier=modifier.name)
        return {'FINISHED'}


class FOFUXO_OT_weight_fit_key(bpy.types.Operator):
    """Select the shape key, creating it if it does not exist, and show only it"""

    bl_idname = "object.fofuxo_weight_fit_key"
    bl_label = "Select Shape Key"
    bl_options = {'REGISTER', 'UNDO'}

    role: bpy.props.EnumProperty(items=(('BASE', "Base", ""), ('FIT', "Fit", "")))

    @classmethod
    def poll(cls, context):
        return weight_fit_modifier(context.object) is not None

    def execute(self, context):
        obj = context.object
        move_after_armature(obj, weight_fit_modifier(obj))
        show_key(obj, ensure_base_key(obj) if self.role == 'BASE' else ensure_fit_key(obj))
        return {'FINISHED'}


def move_after_armature(obj, modifier):
    """A Weight Fit before the Armature, as the first version added it, shows
    the weights of the unposed cloth against the posed body; the apply does
    not depend on it, but that preview looks as if the pose were ignored."""
    index = obj.modifiers.find(modifier.name)
    if any(other.type == 'ARMATURE' for other in obj.modifiers[index + 1:]):
        obj.modifiers.move(index, len(obj.modifiers) - 1)


class FOFUXO_OT_weight_fit_shrink(bpy.types.Operator):
    """Pull the fit shape key onto the modifier's source, starting from the fit shape as it is"""

    bl_idname = "object.fofuxo_weight_fit_shrink"
    bl_label = "Shrink to Source"
    bl_options = {'REGISTER', 'UNDO'}

    iterations: bpy.props.IntProperty(
        name="Iterations", default=20, min=1, soft_max=100,
        description="Steps toward the skin; each one moves part of the way and then relaxes")
    relax: bpy.props.FloatProperty(
        name="Relax", default=0.5, min=0.0, max=1.0, subtype='FACTOR',
        description="How much the pull toward the skin is evened out among neighbours, so the cloth does not cling to the wrong limb")
    offset: bpy.props.FloatProperty(
        name="Offset", subtype='DISTANCE', default=MAX_OFFSET, min=0.0, precision=5, options={'SKIP_SAVE'},
        description="Distance kept from the skin; starts from the size of the object")

    @classmethod
    def poll(cls, context):
        modifier = weight_fit_modifier(context.object)
        if modifier is None or modifier.object is None or modifier.object.type != 'MESH':
            cls.poll_message_set("The Weight Fit modifier needs a mesh as Source")
            return False
        return context.mode in {'OBJECT', 'SCULPT'}

    def execute(self, context):
        obj = context.object
        # Sculpt Mode keeps its own copy of the shape key, which would cover
        # what is written here.
        mode = obj.mode
        if mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        move_after_armature(obj, weight_fit_modifier(obj))
        bvh = source_bvh(context, weight_fit_modifier(obj).object)
        # From the fit shape, so what was sculpted in it is kept; a new one
        # starts as a copy of the base.
        fit = ensure_fit_key(obj)
        if not self.properties.is_property_set("offset"):
            self.offset = default_offset(obj, ensure_base_key(obj))
        start = posed_key_coords(context, obj, fit)
        pulled = shrink(to_world(obj, start), obj.data, bvh, self.iterations, self.relax, self.offset)
        pose_key_to(context, obj, fit, to_local(obj, pulled))
        show_key(obj, fit)
        if mode != 'OBJECT':
            bpy.ops.object.mode_set(mode=mode)
        return {'FINISHED'}


def posed_key_coords(context, obj, key):
    """Object space coordinates of the key, whole, as the armature poses it."""
    with pinned(obj, key), posed(context, obj) as depsgraph:
        evaluated = obj.evaluated_get(depsgraph)
        coords = mesh_coords(evaluated.to_mesh())
        evaluated.to_mesh_clear()
    return coords


def pose_key_to(context, obj, key, targets):
    """Move the key at rest so that, posed by the armature with the object's
    current weights, it lands on the targets. Each move is taken back to rest
    through the crazyspace, where the shape key lives."""
    with pinned(obj, key), posed(context, obj) as depsgraph:
        evaluated = obj.evaluated_get(depsgraph)
        current = mesh_coords(evaluated.to_mesh())
        evaluated.to_mesh_clear()
        obj.crazyspace_eval(depsgraph, context.scene)
        moves = np.array([obj.crazyspace_displacement_to_original(vertex_index=index, displacement=Vector(move))
                          for index, move in enumerate(targets - current)])
        obj.crazyspace_eval_clear()
    key.data.foreach_set("co", (key_coords(key) + moves).ravel())
    obj.data.update()


class FOFUXO_OT_weight_fit_apply(bpy.types.Operator):
    """Bake the weights read at the fit shape and turn the modifier off, keeping it and the shape keys for next time"""

    bl_idname = "object.fofuxo_weight_fit_apply"
    bl_label = "Apply and Disable"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        modifier = weight_fit_modifier(context.object)
        if modifier is None or modifier.object is None:
            cls.poll_message_set("The Weight Fit modifier needs a Source")
            return False
        if context.mode != 'OBJECT':
            cls.poll_message_set("Switch to Object Mode")
            return False
        return True

    def execute(self, context):
        obj = context.object
        modifier = weight_fit_modifier(obj)
        move_after_armature(obj, modifier)
        fit = key_block(obj, obj.fofuxo_weight_fit.fit_key)
        source = posed_proxy(context, modifier.object)
        if fit is None:
            self.report({'WARNING'}, "No fit shape key: weights read at the cloth's own shape")
            proxy = posed_proxy(context, obj)
        else:
            with pinned(obj, fit):
                proxy = posed_proxy(context, obj)
        try:
            if len(proxy.data.vertices) != len(obj.data.vertices):
                self.report({'ERROR'}, "An Armature modifier changes the vertex count")
                return {'CANCELLED'}
            transfer = proxy.modifiers.new(modifier.name, 'DATA_TRANSFER')
            for prop in modifier.bl_rna.properties:
                if not prop.is_readonly and prop.identifier not in {"name", "show_viewport", "show_render"}:
                    setattr(transfer, prop.identifier, getattr(modifier, prop.identifier))
            transfer.object = source
            with context.temp_override(active_object=proxy, object=proxy, selected_editable_objects=[proxy]):
                bpy.ops.object.datalayout_transfer(modifier=transfer.name)
                bpy.ops.object.modifier_apply(modifier=transfer.name)
            # Where the fit shows in the pose, read before the weights change.
            fitted = mesh_coords(proxy.data)
            copy_weights(proxy, obj)
            if obj.fofuxo_weight_fit.smooth:
                smooth_weights(obj, obj.fofuxo_weight_fit.smooth)
            # The new weights pose the same shape key elsewhere; keep it where
            # it was seen, so the fitting goes on from there and applying
            # again reads the same shape.
            if fit is not None:
                pose_key_to(context, obj, fit, fitted)
        finally:
            remove_proxy(proxy)
            remove_proxy(source)
        modifier.show_viewport = False
        modifier.show_render = False
        base = key_block(obj, obj.fofuxo_weight_fit.base_key)
        if base is not None:
            show_key(obj, base)
        return {'FINISHED'}


def posed_proxy(context, obj):
    """A copy of the object as posed, in the shape it shows, with its weights
    and without modifiers or shape keys."""
    proxy = obj.copy()
    proxy.data = posed_mesh(context, obj)
    proxy.animation_data_clear()
    proxy.shape_key_clear()
    proxy.modifiers.clear()
    proxy.parent = None
    proxy.matrix_world = obj.matrix_world
    context.scene.collection.objects.link(proxy)
    return proxy


def remove_proxy(proxy):
    mesh = proxy.data
    bpy.data.objects.remove(proxy)
    bpy.data.meshes.remove(mesh)


def smooth_weights(obj, repeat):
    """Average every group's weights with the neighbours' and normalize them
    again; Blender's own Smooth needs Edit Mode or Weight Paint."""
    used = sorted({element.group for vertex in obj.data.vertices for element in vertex.groups})
    column = {group: index for index, group in enumerate(used)}
    weights = np.zeros((len(obj.data.vertices), len(used)))
    for vertex in obj.data.vertices:
        for element in vertex.groups:
            weights[vertex.index, column[element.group]] = element.weight
    mean = neighbour_mean(obj.data)
    for _ in range(repeat):
        weights += 0.5 * (mean(weights) - weights)
    weights[weights < SMOOTH_CUTOFF] = 0.0
    totals = weights.sum(axis=1, keepdims=True)
    np.divide(weights, totals, out=weights, where=totals > 0.0)
    everyone = list(range(len(obj.data.vertices)))
    for group, index in column.items():
        target = obj.vertex_groups[group]
        target.remove(everyone)
        for vertex in np.flatnonzero(weights[:, index]).tolist():
            target.add([vertex], float(weights[vertex, index]), 'REPLACE')


def copy_weights(proxy, obj):
    """By vertex index, every group of the proxy, so the object ends as if the
    modifier had been applied to it."""
    obj.vertex_groups.clear()
    groups = [obj.vertex_groups.new(name=group.name) for group in proxy.vertex_groups]
    for vertex in proxy.data.vertices:
        for element in vertex.groups:
            if element.weight > 0.0:
                groups[element.group].add([vertex.index], element.weight, 'REPLACE')


class FOFUXO_PT_weight_fit(bpy.types.Panel):
    bl_label = "Weight Fit"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "modifier"

    @classmethod
    def poll(cls, context):
        return weight_fit_modifier(context.object) is not None

    def draw(self, context):
        layout = self.layout
        obj = context.object
        settings = obj.fofuxo_weight_fit
        keys = obj.data.shape_keys
        source = weight_fit_modifier(obj).object
        layout.prop(weight_fit_modifier(obj), "object")
        if source is not None and unposed(obj) != unposed(source):
            column = layout.box().column(align=True)
            column.alert = True
            hidden = obj if unposed(obj) else source
            column.label(text=iface_("Armature is off in the viewport: %s") % hidden.name, icon='ERROR', translate=False)
            column.label(text="The fit follows the pose, not what is shown", icon='BLANK1')
        for role, prop in (('BASE', "base_key"), ('FIT', "fit_key")):
            row = layout.row(align=True)
            if keys:
                row.prop_search(settings, prop, keys, "key_blocks")
            else:
                row.prop(settings, prop)
            exists = key_block(obj, getattr(settings, prop)) is not None
            row.operator(FOFUXO_OT_weight_fit_key.bl_idname, text="",
                         icon='RESTRICT_SELECT_OFF' if exists else 'ADD').role = role
        fit = key_block(obj, settings.fit_key)
        if fit is not None:
            row = layout.row(align=True)
            row.prop(fit, "value", text="Strength", slider=True)
            # Pinned, the active key shows whole and the slider does nothing.
            row.prop(obj, "show_only_shape_key", text="")
        layout.operator(FOFUXO_OT_weight_fit_shrink.bl_idname, icon='MOD_SHRINKWRAP')
        row = layout.row(align=True)
        row.operator(FOFUXO_OT_weight_fit_apply.bl_idname, icon='CHECKMARK')
        row.prop(settings, "smooth")


classes = (
    FofuxoWeightFitSettings, FOFUXO_OT_weight_fit_add, FOFUXO_OT_weight_fit_key, FOFUXO_OT_weight_fit_shrink,
    FOFUXO_OT_weight_fit_apply, FOFUXO_PT_weight_fit,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.fofuxo_weight_fit = bpy.props.PointerProperty(type=FofuxoWeightFitSettings)
    bpy.app.translations.register(__name__, TRANSLATIONS)


def unregister():
    bpy.app.translations.unregister(__name__)
    del bpy.types.Object.fofuxo_weight_fit
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
