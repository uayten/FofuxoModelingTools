# SPDX-License-Identifier: GPL-3.0-or-later

"""2D Layers: a collection tree used as a stack of flat layers, front to back.

A collection with 2D Layers on is the root of the stack, its child collections
are folders. The stack is what the Outliner shows with its Custom sorting
(Blender 5.3): top to bottom is front to back, folders and objects mixed in any
order. The order lives in Blender's own data: the `sort_index` of every object
and child collection of a collection, and the `parented_sort_index` of an
object shown under its parent. Equal indices go by name, as in the Outliner.
A list whose order this module changes is renumbered 0, 1, 2...; the rest are
left to the Outliner, which renumbers what it shows when it redraws.

An object whose parent is in the same collection is shown under it, and the
parent with its children makes one block of the stack: the children go in
front of the parent, in their own order, except the ones with Behind Parent
on, which go right behind it. Every child keeps its own layer, and moving or
rotating the parent moves the whole block.

Every drawn object gets its layer in Delta Location Z, Step apart from its
neighbour, leaving Location free to draw with. A child's Delta Z is worked out
so that it lands on its layer under its parent's transform. Turning 2D Layers
on takes the starting order from the current Z and moves Location Z to 0.

The root keeps the stack as it was last laid out (`object_order`: each object
with its collection and parent). Against it, every sync tells three kinds of
objects apart:
- An object new to the stack (added, copied, or moved in from outside) is
  placed by New Objects: in front of or behind the rest of its collection or
  parent; a copy (Separate, Duplicate) goes right in front of or behind the
  object it came from. Every object carries its own session_uid in
  `fofuxo_layer_uid`, a copy carries the uid of its source, which tells it
  apart and names the source.
- An object that changed collection or parent without getting a place in the
  Outliner (Ctrl+P, Alt+P and Move to Collection leave its index at -1) keeps
  its place in the stack: it goes where its old place falls among its new
  neighbours. A new child that was behind its parent gets Behind Parent.
- The rest follow the Outliner, whose drag sets the order. A child dragged
  above a sibling in front of the parent goes in front of it, one dragged
  below a sibling behind the parent goes behind it (Behind Parent follows).
"""

import re

import bpy
from bpy.app.handlers import persistent
from mathutils import Matrix, Vector

# Custom property of the first version, shown in the N panel: removed.
OLD_SOURCE_KEY = "_fofuxo_layer_uid"
# Object types that are drawn; empties, cameras and lights keep their Z.
DRAWN_TYPES = {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META', 'GREASEPENCIL'}
# Data layout of a root: 0 is the one from before the Outliner's own sorting,
# where every collection kept its order in object_order, folders included, and
# a hidden node group showed the stack as a tree.
LAYOUT = 1
OLD_VIEW_PREFIX = ".2D Layers "
# Index of an item the Outliner has no place for: it shows it at the end.
UNSET = -1
UNSET_LAST = 2 ** 31 - 1
# The Outliner's drag may not run the depsgraph handlers.
POLL_INTERVAL = 0.25
# Blender 5.3 added the Outliner's sorting data.
SUPPORTED = "sort_index" in bpy.types.CollectionObject.bl_rna.properties

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("2D Layers", "Camadas 2D"),
        ("New Objects", "Objetos Novos"),
        ("In Front", "Na Frente"),
        ("Behind Parent", "Atrás do Parent"),
        ("Distance in Z between neighbouring layers", "Distância em Z entre camadas vizinhas"),
    )},
}

# Set while this module changes the scene, so its own changes do not run the
# update handler again.
updating = False


def roots():
    """Collections with 2D Layers on that are not inside another one."""
    enabled = [c for c in bpy.data.collections if c.fofuxo_layers_2d.enabled]
    inner = {child for c in enabled for child in c.children_recursive}
    return [c for c in enabled if c not in inner]


def folders(root):
    """The root and every collection under it, each once."""
    seen = []
    for collection in (root, *root.children_recursive):
        if collection not in seen:
            seen.append(collection)
    return seen


def find_root(collection):
    for root in roots():
        if collection == root or collection in root.children_recursive:
            return root
    return None


def is_object(thing):
    return isinstance(thing, bpy.types.Object)


def natural_key(name):
    """Case-insensitive, with numbers compared as numbers."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part.casefold())
            for part in re.split(r"(\d+)", name) if part]


def sort_key(index, name, internal):
    """How the Outliner sorts: by index, the unset ones last; equal indices
    by name."""
    return (index if index >= 0 else UNSET_LAST, natural_key(name), internal)


def set_index(item, name, value):
    if getattr(item, name) != value:
        setattr(item, name, value)


class Layout:
    """The stack of a root as the Outliner shows it: per collection its top
    entries (objects and folders), per collection and object its children."""

    def __init__(self, root):
        self.root = root
        self.folders = folders(root)
        self.top = {}
        self.kids = {}
        self.members = {}
        # Every list as the Outliner shows it, keyed (collection, parent or
        # None): the indices are only rewritten where the order changed.
        self.shown = {}
        for collection in self.folders:
            self.read(collection)
        # Where every object is shown first: (collection, parent or None).
        self.place_of = {}

    def read(self, collection):
        objects = list(collection.objects)
        members = set(objects)
        self.members[collection] = members
        top, kids = [], {}
        for internal, (obj, item) in enumerate(zip(objects, collection.collection_objects)):
            if obj.parent in members:
                kids.setdefault(obj.parent, []).append((sort_key(item.parented_sort_index, obj.name, internal), obj))
            else:
                top.append((sort_key(item.sort_index, obj.name, internal), obj))
        for internal, (child, item) in enumerate(zip(collection.children, collection.collection_children)):
            top.append((sort_key(item.sort_index, child.name, len(objects) + internal), child))
        self.top[collection] = [thing for _key, thing in sorted(top, key=lambda entry: entry[0])]
        self.shown[collection, None] = list(self.top[collection])
        for parent, items in kids.items():
            self.kids[collection, parent] = [obj for _key, obj in sorted(items, key=lambda entry: entry[0])]
            self.shown[collection, parent] = list(self.kids[collection, parent])

    def container(self, collection, obj):
        """The parent obj is shown under in collection, or None."""
        return obj.parent if obj.parent in self.members[collection] else None

    def seq(self, collection, parent):
        if parent is None:
            return self.top[collection]
        return self.kids.setdefault((collection, parent), [])

    def outer(self, collection):
        return next((c for c in self.folders if collection in self.top[c]), None)

    def partition_kids(self):
        """Children in front of the parent first, then the ones behind it."""
        for kids in self.kids.values():
            kids[:] = ([k for k in kids if not k.fofuxo_behind_parent]
                       + [k for k in kids if k.fofuxo_behind_parent])

    def flatten(self):
        """Objects of the tree from front to back, each once (where it is
        shown first)."""
        stack, seen, visited = [], set(), set()
        self.place_of = {}

        def block(collection, parent, obj):
            if obj in seen:
                return
            seen.add(obj)
            self.place_of[obj] = (collection, parent)
            kids = self.kids.get((collection, obj), [])
            for kid in kids:
                if not kid.fofuxo_behind_parent:
                    block(collection, obj, kid)
            stack.append(obj)
            for kid in kids:
                if kid.fofuxo_behind_parent:
                    block(collection, obj, kid)

        def walk(collection):
            if collection in visited or collection not in self.top:
                return
            visited.add(collection)
            for thing in self.top[collection]:
                if is_object(thing):
                    block(collection, None, thing)
                else:
                    walk(thing)
        walk(self.root)
        return stack

    def write(self):
        """Give the Outliner this order. Indices of a list it already shows in
        this order are left alone: the Outliner renumbers them itself when it
        redraws, and in some files it writes other numbers than these, so
        rewriting them would make the two take turns forever. The index the
        Outliner does not use (the parented one of an object shown at the top,
        the other one of a child) is always unset, which tells a later Ctrl+P
        or Alt+P from an Outliner drag."""
        for collection in self.folders:
            items = dict(zip(collection.objects, collection.collection_objects))
            children = dict(zip(collection.children, collection.collection_children))
            renumber = self.top[collection] != self.shown.get((collection, None))
            for index, thing in enumerate(self.top[collection]):
                if is_object(thing):
                    if thing in items:
                        if renumber:
                            set_index(items[thing], "sort_index", index)
                        set_index(items[thing], "parented_sort_index", UNSET)
                elif thing in children and renumber:
                    set_index(children[thing], "sort_index", index)
            for (owner, parent), kids in self.kids.items():
                if owner != collection:
                    continue
                renumber = kids != self.shown.get((owner, parent))
                for index, obj in enumerate(kids):
                    if obj in items:
                        if renumber:
                            set_index(items[obj], "parented_sort_index", index)
                        set_index(items[obj], "sort_index", UNSET)

    def block_objects(self, collection, thing):
        """The objects a top entry or child stands for: a folder's, or an
        object with its children."""
        if is_object(thing):
            result = [thing]
            for kid in self.kids.get((collection, thing), []):
                result += self.block_objects(collection, kid)
            return result
        result = []
        for inner in self.top.get(thing, []):
            result += self.block_objects(thing, inner)
        return result

    def insert_by_place(self, collection, seq, obj, before):
        """Put obj where its old place in the stack falls among seq. An object
        counts by its own place, not its children's: a child that leaves its
        parent goes in front of the parent's block if it was in front of the
        parent."""
        place = before[obj][0]
        for index, thing in enumerate(seq):
            inside = [thing] if is_object(thing) else self.block_objects(collection, thing)
            places = [before[o][0] for o in inside if o in before]
            if places and min(places) > place:
                seq.insert(index, obj)
                return
        seq.append(obj)


def previous(root):
    """The stack as last laid out: object -> (place, collection, parent)."""
    result = {}
    for index, item in enumerate(root.fofuxo_layers_2d.object_order):
        if item.object is not None and item.object not in result:
            result[item.object] = (index, item.folder, item.parent)
    return result


def layer_z(obj):
    """The part of obj's own Z that place() sets: Delta Location Z, plus
    Location Z for a child, whose Delta makes up for its Location."""
    z = obj.delta_location.z
    return z + obj.location.z if obj.parent is not None else z


def record(root, layout, stack):
    wanted = [(obj, *layout.place_of[obj], layer_z(obj)) for obj in stack]
    order = root.fofuxo_layers_2d.object_order
    if [(item.object, item.folder, item.parent, item.layer_z) for item in order] == wanted:
        return
    order.clear()
    for obj, collection, parent, z in wanted:
        item = order.add()
        item.object, item.folder, item.parent, item.layer_z = obj, collection, parent, z


def shift_data(obj, offset):
    """Move obj's data by offset, given in the object's own space."""
    data = obj.data
    if obj.type == 'GREASEPENCIL':
        for layer in data.layers:
            local = layer.matrix_local.inverted_safe().to_3x3() @ offset
            for frame in layer.frames:
                drawing = frame.drawing
                position = drawing.attributes.get("position") if drawing else None
                if position is None or not len(position.data):
                    continue
                co = [0.0] * (3 * len(position.data))
                position.data.foreach_get("vector", co)
                for axis in range(3):
                    co[axis::3] = [value + local[axis] for value in co[axis::3]]
                position.data.foreach_set("vector", co)
                drawing.tag_positions_changed()
    else:
        data.transform(Matrix.Translation(offset))
    data.update_tag()


def data_z(obj):
    """The Z of every point of obj's own data (modifiers left out), in the
    object's space; None for a type whose points are not read."""
    data = obj.data
    if obj.type == 'MESH':
        return [v.co.z for v in data.vertices]
    if obj.type in {'CURVE', 'SURFACE'}:
        return [p.co.z for spline in data.splines for p in (*spline.bezier_points, *spline.points)]
    if obj.type == 'META':
        return [element.co.z for element in data.elements]
    if obj.type == 'GREASEPENCIL':
        result = []
        for layer in data.layers:
            to_object = layer.matrix_local
            for frame in layer.frames:
                position = frame.drawing.attributes.get("position") if frame.drawing else None
                if position is not None:
                    result += [(to_object @ p.vector).z for p in position.data]
        return result
    return None


def unbake(root):
    """Apply Location moves Location and Delta Location into the data and
    clears both: the layer would then count twice. Take the layer's Z back
    out of the data."""
    for item in root.fofuxo_layers_2d.object_order:
        obj, z = item.object, item.layer_z
        if (obj is None or obj.type not in DRAWN_TYPES or z == 0.0
                or obj.delta_location.z != 0.0 or obj.location.length != 0.0):
            continue
        # Location and Delta Location are now 0: what is left of the object's
        # transform is its rotation and scale.
        turn = obj.matrix_basis.to_3x3()
        if abs(turn.determinant()) < 1e-12:
            continue
        shift_data(obj, turn.inverted() @ Vector((0.0, 0.0, -z)))
        obj.delta_location.z = z


def source_of(obj, by_uid):
    """The object obj was copied from, or None for one that is not a copy."""
    uid = obj.fofuxo_layer_uid
    if uid == -1 or uid == obj.session_uid:
        return None
    return by_uid.get(uid)


def settle(layout, before, settings, by_uid):
    """Place the objects that are new to the stack or changed collection or
    parent without a place in the Outliner."""
    in_front = settings.new_objects == 'FRONT'
    moved, arrivals = [], []
    for collection in layout.folders:
        items = dict(zip(collection.objects, collection.collection_objects))
        for obj in collection.objects:
            parent = layout.container(collection, obj)
            if obj not in before:
                arrivals.append((collection, parent, obj))
                continue
            item = items[obj]
            index = item.sort_index if parent is None else item.parented_sort_index
            if before[obj][1:] != (collection, parent) and index == UNSET:
                moved.append((collection, parent, obj))
    for collection, parent, obj in moved + arrivals:
        layout.seq(collection, parent).remove(obj)

    for collection, parent, obj in moved:
        if parent is not None and parent in before:
            behind = before[obj][0] > before[parent][0]
            if obj.fofuxo_behind_parent != behind:
                obj.fofuxo_behind_parent = behind
        layout.insert_by_place(collection, layout.seq(collection, parent), obj, before)

    # Copies go next to their source; the rest, in the order of their sources,
    # to the front or the back.
    loose = {}
    for collection, parent, obj in arrivals:
        seq = layout.seq(collection, parent)
        source = source_of(obj, by_uid)
        if source in seq:
            index = seq.index(source)
            seq.insert(index if in_front else index + 1, obj)
        else:
            loose.setdefault((collection, parent), []).append(obj)
        # The layer is in Delta Location Z: an object added at the 3D
        # cursor's height would sit out of its layer.
        if obj.type in DRAWN_TYPES and obj.parent is None and obj.location.z != 0.0:
            obj.location.z = 0.0
    for (collection, parent), objects in loose.items():
        def source_place(obj):
            source = source_of(obj, by_uid)
            return before[source][0] if source in before else len(before)
        objects.sort(key=source_place)
        seq = layout.seq(collection, parent)
        if in_front:
            seq[0:0] = objects
        else:
            seq.extend(objects)


def unmoved(old, new):
    """The items of new that kept their order from old: the longest common
    subsequence of the two lists."""
    lengths = [[0] * (len(new) + 1) for _ in range(len(old) + 1)]
    for i in range(len(old) - 1, -1, -1):
        for j in range(len(new) - 1, -1, -1):
            lengths[i][j] = (lengths[i + 1][j + 1] + 1 if old[i] == new[j]
                             else max(lengths[i + 1][j], lengths[i][j + 1]))
    result, i, j = set(), 0, 0
    while i < len(old) and j < len(new):
        if old[i] == new[j]:
            result.add(new[j])
            i, j = i + 1, j + 1
        elif lengths[i + 1][j] >= lengths[i][j + 1]:
            i += 1
        else:
            j += 1
    return result


def follow_drags(layout, before):
    """A child dragged in the Outliner past the other side of its siblings
    changes side: above a child in front of the parent it goes in front,
    below one behind the parent it goes behind. Without this, sorting the
    sides again would undo the drag."""
    for (collection, parent), kids in layout.kids.items():
        stayed = [k for k in kids if k in before and before[k][1:] == (collection, parent)]
        old = sorted(stayed, key=lambda k: before[k][0])
        still = unmoved(old, stayed)
        for index, kid in enumerate(stayed):
            if kid in still:
                continue
            if any(not k.fofuxo_behind_parent for k in stayed[index + 1:] if k in still):
                behind = False
            elif any(k.fofuxo_behind_parent for k in stayed[:index] if k in still):
                behind = True
            else:
                continue
            if kid.fofuxo_behind_parent != behind:
                kid.fofuxo_behind_parent = behind


def child_delta(obj, height, planned):
    """The Delta Location Z that puts a child at height in the world, or None
    when its parent's transform does not allow it."""
    if obj.parent_type != 'OBJECT':
        return None
    parent_world = obj.parent.matrix_world.copy()
    # The parent's own height may be changing in this same pass.
    if obj.parent in planned:
        parent_world[2][3] = planned[obj.parent]
    m = parent_world @ obj.matrix_parent_inverse
    if abs(m[2][2]) < 1e-9:
        return None
    t = obj.location + obj.delta_location
    local_z = (height - m[2][0] * t.x - m[2][1] * t.y - m[2][3]) / m[2][2]
    return local_z - obj.location.z


def place(root, stack):
    """Set every drawn object's Delta Location Z from its place in the stack."""
    step = root.fofuxo_layers_2d.step
    drawn = [obj for obj in stack if obj.type in DRAWN_TYPES]
    heights = {obj: (len(drawn) - 1 - index) * step for index, obj in enumerate(drawn)}
    # Height in the world each one ends at.
    planned = {obj: height + (obj.location.z if obj.parent is None else 0.0) for obj, height in heights.items()}
    for obj, height in heights.items():
        delta = height if obj.parent is None else child_delta(obj, height, planned)
        if delta is not None and abs(obj.delta_location.z - delta) > 1e-7:
            obj.delta_location.z = delta


def mark(objects):
    for obj in objects:
        if obj.fofuxo_layer_uid != obj.session_uid:
            obj.fofuxo_layer_uid = obj.session_uid
        if OLD_SOURCE_KEY in obj:
            del obj[OLD_SOURCE_KEY]


def old_entries(collection):
    """A collection's order as layout 0 stored it: a folder slot took the
    next child, folders not stored went behind everything."""
    children = list(collection.children)
    members = set(collection.objects)
    result = []
    for item in collection.fofuxo_layers_2d.object_order:
        if item.object is not None:
            if item.object in members and item.object not in result:
                result.append(item.object)
        elif item.folder is not None and children:
            result.append(children.pop(0))
    return result + children


def migrate(root):
    """Give the Outliner the order layout 0 kept, and drop the old data."""
    layout = Layout(root)
    for collection in layout.folders:
        stored = old_entries(collection)
        rank = {thing: index for index, thing in enumerate(stored)}
        last = len(stored)
        layout.top[collection].sort(key=lambda thing: rank.get(thing, last))
        for (owner, _parent), kids in layout.kids.items():
            if owner == collection:
                kids.sort(key=lambda obj: rank.get(obj, last))
    layout.partition_kids()
    layout.write()
    for collection in layout.folders:
        collection.fofuxo_layers_2d.object_order.clear()
    for group in [g for g in bpy.data.node_groups if g.name.startswith(OLD_VIEW_PREFIX)]:
        bpy.data.node_groups.remove(group)
    root.fofuxo_layers_2d.layout = LAYOUT
    record(root, layout, layout.flatten())


def sync(root):
    settings = root.fofuxo_layers_2d
    if settings.layout < LAYOUT:
        migrate(root)
    unbake(root)
    layout = Layout(root)
    before = previous(root)
    by_uid = {obj.session_uid: obj for collection in layout.folders for obj in collection.objects}
    settle(layout, before, settings, by_uid)
    follow_drags(layout, before)
    layout.partition_kids()
    layout.write()
    stack = layout.flatten()
    place(root, stack)
    record(root, layout, stack)
    mark(by_uid.values())


def sync_all():
    global updating
    if updating or not SUPPORTED:
        return
    updating = True
    try:
        for root in roots():
            sync(root)
    finally:
        updating = False


def start(root):
    """Turn 2D Layers on: the order comes from the current height, and the
    height moves from Location Z to Delta Location Z."""
    global updating
    if not SUPPORTED:
        return
    updating = True
    try:
        for collection in folders(root):
            if collection != root:
                collection.fofuxo_layers_2d.enabled = False
        layout = Layout(root)

        def height(obj):
            return obj.matrix_world.translation.z
        for collection in layout.folders:
            top = layout.top[collection]
            top[:] = (sorted([t for t in top if is_object(t)], key=height, reverse=True)
                      + [t for t in top if not is_object(t)])
        for (_collection, parent), kids in layout.kids.items():
            kids.sort(key=height, reverse=True)
            for kid in kids:
                kid.fofuxo_behind_parent = height(kid) < height(parent)
        layout.partition_kids()
        layout.write()
        stack = layout.flatten()
        for obj in stack:
            if obj.type in DRAWN_TYPES and obj.parent is None:
                obj.location.z = 0.0
        root.fofuxo_layers_2d.layout = LAYOUT
        record(root, layout, stack)
        mark(stack)
    finally:
        updating = False
    sync_all()


def on_enabled(settings, context):
    root = settings.id_data
    if settings.enabled and root in roots():
        start(root)


def on_change(_owner, _context):
    sync_all()


@persistent
def on_depsgraph_update(_scene, _depsgraph):
    sync_all()


def poll():
    sync_all()
    return POLL_INTERVAL


@persistent
def refresh_marks(*_args):
    """session_uid changes when a file is read: renew every mark without
    taking the objects for copies. Undo can bring back older marks too."""
    global updating
    updating = True
    try:
        for root in roots():
            mark(obj for collection in folders(root) for obj in collection.objects)
    finally:
        updating = False


class FOFUXO_PG_layer_object(bpy.types.PropertyGroup):
    """One object of the stack as last laid out, with where it was shown."""
    object: bpy.props.PointerProperty(type=bpy.types.Object)
    folder: bpy.props.PointerProperty(type=bpy.types.Collection)
    parent: bpy.props.PointerProperty(type=bpy.types.Object)
    # Its layer_z(), to take back out of the data after Apply Location.
    layer_z: bpy.props.FloatProperty()


class FOFUXO_PG_layers_2d(bpy.types.PropertyGroup):
    enabled: bpy.props.BoolProperty(
        name="2D Layers", update=on_enabled,
        description="Stack this collection's tree in Z: higher in the Outliner is in front")
    step: bpy.props.FloatProperty(
        name="Step", default=0.002, min=0.00001, soft_max=0.1, precision=4,
        subtype='DISTANCE', unit='LENGTH', update=on_change,
        description="Distance in Z between neighbouring layers")
    new_objects: bpy.props.EnumProperty(
        name="New Objects", default='FRONT',
        items=(('FRONT', "In Front", "New objects go in front; a copy goes right in front of its source"),
               ('BACK', "Behind", "New objects go behind; a copy goes right behind its source")))
    # The stack as last laid out, front to back (root only).
    object_order: bpy.props.CollectionProperty(type=FOFUXO_PG_layer_object)
    layout: bpy.props.IntProperty(default=0, options={'HIDDEN'})


def move_step(root, obj, up):
    """Move obj one place to the front or the back among its neighbours: its
    siblings under the same parent or in the same folder. A child at the edge
    of its side crosses its parent; an object at the edge of a folder moves
    out of it, next to it."""
    layout = Layout(root)
    layout.flatten()
    if obj not in layout.place_of:
        return
    collection, parent = layout.place_of[obj]
    seq = layout.seq(collection, parent)
    if parent is not None:
        behind = obj.fofuxo_behind_parent
        side = [kid for kid in seq if kid.fofuxo_behind_parent == behind]
        index = side.index(obj) + (-1 if up else 1)
        if 0 <= index < len(side):
            a, b = seq.index(obj), seq.index(side[index])
            seq[a], seq[b] = seq[b], seq[a]
        elif up == behind:
            obj.fofuxo_behind_parent = not behind
        else:
            return
    else:
        index = seq.index(obj) + (-1 if up else 1)
        if 0 <= index < len(seq):
            a = seq.index(obj)
            seq[a], seq[index] = seq[index], seq[a]
        else:
            outer = layout.outer(collection)
            if outer is None:
                return
            saved = base_states([obj])
            if obj not in outer.objects.values():
                outer.objects.link(obj)
            collection.objects.unlink(obj)
            restore_base_states(saved)
            seq.remove(obj)
            outer_seq = layout.top[outer]
            outer_seq.insert(outer_seq.index(collection) + (0 if up else 1), obj)
    layout.partition_kids()
    layout.write()
    sync_all()


def base_states(objects):
    """Selection, hiding and active object of every view layer, which
    unlinking an object from a collection loses."""
    states, actives = [], []
    for scene in bpy.data.scenes:
        for layer in scene.view_layers:
            actives.append((layer, layer.objects.active))
            for obj in objects:
                try:
                    states.append((obj, layer, obj.select_get(view_layer=layer), obj.hide_get(view_layer=layer)))
                except RuntimeError:  # Not in this view layer.
                    pass
    return states, actives


def restore_base_states(saved):
    states, actives = saved
    for obj, layer, selected, hidden in states:
        try:
            obj.hide_set(hidden, view_layer=layer)
            obj.select_set(selected, view_layer=layer)
        except RuntimeError:
            pass
    for layer, active in actives:
        if active is not None and active.name in layer.objects:
            layer.objects.active = active


def active_object(context):
    """The active object. The Properties editor's Collection tab gives no
    context.object: its context path ends at the collection."""
    view_layer = getattr(context, "view_layer", None)
    return view_layer.objects.active if view_layer is not None else None


def stack_root(obj):
    return next((root for root in roots() if any(obj.name in c.objects for c in folders(root))), None)


class FOFUXO_OT_layers_2d_move(bpy.types.Operator):
    """Move the active object one place to the front or to the back among its neighbours"""

    bl_idname = "object.fofuxo_layers_2d_move"
    bl_label = "Move Layer"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    up: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and active_object(context) is not None

    def execute(self, context):
        obj = active_object(context)
        root = stack_root(obj)
        if root is None:
            return {'CANCELLED'}
        move_step(root, obj, self.up)
        return {'FINISHED'}


class FOFUXO_OT_layers_2d_fix(bpy.types.Operator):
    """Put the flat geometry of every object in the stack back on its layer, as Apply Location left it off before this was fixed: its middle goes to the object's origin. Geometry deeper than Step is left alone"""

    bl_idname = "object.fofuxo_layers_2d_fix"
    bl_label = "Fix Layers"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        collection = getattr(context, "collection", None)
        return context.mode == 'OBJECT' and collection is not None and find_root(collection) is not None

    def execute(self, context):
        root = find_root(context.collection)
        step = root.fofuxo_layers_2d.step
        fixed, deep, done = 0, [], set()
        for collection in folders(root):
            for obj in collection.objects:
                if obj.type not in DRAWN_TYPES or obj.data in done:
                    continue
                done.add(obj.data)
                zs = data_z(obj)
                if not zs:
                    continue
                low, high = min(zs), max(zs)
                if high - low >= step:
                    deep.append(obj.name)
                    continue
                middle = (low + high) / 2
                if abs(middle) > 1e-7:
                    shift_data(obj, Vector((0.0, 0.0, -middle)))
                    fixed += 1
        message = f"Fixed {fixed}"
        if deep:
            message += f"; left alone, deeper than Step: {', '.join(sorted(deep))}"
        self.report({'INFO'}, message)
        return {'FINISHED'}


class FOFUXO_PT_layers_2d(bpy.types.Panel):
    bl_label = "2D Layers"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "collection"

    @classmethod
    def poll(cls, context):
        return context.collection is not None and context.collection != context.scene.collection

    def draw_header(self, context):
        root = find_root(context.collection)
        if root in (None, context.collection):
            self.layout.prop(context.collection.fofuxo_layers_2d, "enabled", text="")

    def draw(self, context):
        layout = self.layout
        if not SUPPORTED:
            layout.label(text="Needs Blender 5.3 or later", icon='ERROR')
            return
        collection = context.collection
        root = find_root(collection)
        if root is None:
            layout.label(text="Off: turn it on to stack this collection's tree in Z")
            return
        if root != collection:
            layout.label(text=f"Folder of {root.name}", icon='FILE_FOLDER')
        settings = root.fofuxo_layers_2d
        layout.use_property_split = True
        layout.prop(settings, "step")
        layout.prop(settings, "new_objects")
        layout.use_property_split = False
        layout.operator(FOFUXO_OT_layers_2d_fix.bl_idname, icon='SNAP_ON')
        obj = active_object(context)
        if obj is None or stack_root(obj) != root:
            return
        row = layout.row(align=True)
        row.label(text=obj.name, icon='OBJECT_DATA')
        row.operator(FOFUXO_OT_layers_2d_move.bl_idname, text="", icon='TRIA_UP').up = True
        row.operator(FOFUXO_OT_layers_2d_move.bl_idname, text="", icon='TRIA_DOWN').up = False
        if any(obj.parent is not None and obj.parent.name in c.objects and obj.name in c.objects
               for c in folders(root)):
            layout.prop(obj, "fofuxo_behind_parent")


classes = (FOFUXO_PG_layer_object, FOFUXO_PG_layers_2d, FOFUXO_OT_layers_2d_move,
           FOFUXO_OT_layers_2d_fix, FOFUXO_PT_layers_2d)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Collection.fofuxo_layers_2d = bpy.props.PointerProperty(type=FOFUXO_PG_layers_2d)
    # Registered, so the N panel does not list it; copies inherit it.
    bpy.types.Object.fofuxo_layer_uid = bpy.props.IntProperty(default=-1, options={'HIDDEN'})
    bpy.types.Object.fofuxo_behind_parent = bpy.props.BoolProperty(
        name="Behind Parent", update=on_change,
        description="In the 2D Layers stack, go right behind the parent instead of in front of it")
    bpy.app.translations.register(__name__, TRANSLATIONS)
    bpy.app.handlers.depsgraph_update_post.append(on_depsgraph_update)
    for handlers in (bpy.app.handlers.load_post, bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        handlers.append(refresh_marks)
    # The file already open when the add-on is enabled or updated.
    bpy.app.timers.register(refresh_marks, first_interval=0.0)
    bpy.app.timers.register(poll, first_interval=POLL_INTERVAL, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(poll):
        bpy.app.timers.unregister(poll)
    for handlers in (bpy.app.handlers.load_post, bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        handlers.remove(refresh_marks)
    bpy.app.handlers.depsgraph_update_post.remove(on_depsgraph_update)
    bpy.app.translations.unregister(__name__)
    del bpy.types.Collection.fofuxo_layers_2d
    del bpy.types.Object.fofuxo_layer_uid
    del bpy.types.Object.fofuxo_behind_parent
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
