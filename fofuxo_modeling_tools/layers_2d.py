# SPDX-License-Identifier: GPL-3.0-or-later

"""2D Layers: a collection tree used as a stack of flat layers, front to back.

A collection with 2D Layers on is the root of the stack, its child collections
are folders. Inside each collection, objects and folders mix in any order. Each
collection keeps that order itself, in `object_order`, and relinks its objects
and its folders in that order, which the Outliner shows when it does not sort
alphabetically (the Outliner cannot reorder objects, and lists folders before
objects, so only the 2D Layers tree shows how the two mix). A folder dragged in
the Outliner takes the place of the folder it passed.

The 2D Layers panel shows the stack as a tree with drag and drop, the same
kind as Bone Collections: Python cannot make one, so the tree is the interface
of a hidden node group (the view). Every item is a panel, for objects too,
because a socket cannot come after a panel; each item's description says what
it stands for. Dropping an item on an object's row moves it next to that
object, as in the Outliner. A
timer compares the view with what this module last wrote: a difference is the
user's (a drag, a rename) and is applied to the scene; then the view is
rewritten from the scene. The arrows beside it move the folder clicked in the
tree one place, or else the active object, crossing folder edges.

Dropping an object on another one in the Outliner, which parents it, moves it
to the other object's place instead: right in front of it when it came from
behind, right behind it when it came from the front, into the other object's
folder if needed. Parenting inside the stack is therefore not possible (Ctrl+P
cannot be told apart from a drop).

Every object of the stack gets its layer in Delta Location Z, Step apart from
its neighbour, leaving Location free to draw with. Turning 2D Layers on takes
the starting order from the current Z and moves Location Z to 0.

An object that shows up in a collection of the stack gets Location Z 0 and is
placed by New Objects:
in front of or behind everything else in that collection. A copy (Separate,
Duplicate) goes right in front of or behind the object it came from: every
object carries its own session_uid in `fofuxo_layer_uid`, a copy carries the
uid of its source, which tells it apart and names the source.
"""

import bpy
from bpy.app.handlers import persistent

# Custom property of the first version, shown in the N panel: removed.
OLD_SOURCE_KEY = "_fofuxo_layer_uid"
# Parent of every object (by session_uid) at the last sync, to notice drops.
known_parents = {}
# Object types that are drawn; empties, cameras and lights keep their Z.
DRAWN_TYPES = {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META', 'GREASEPENCIL'}

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("2D Layers", "Camadas 2D"),
        ("New Objects", "Objetos Novos"),
        ("In Front", "Na Frente"),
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


def stored_entries(collection):
    """What the collection last stored, objects and folders, front to back."""
    items = collection.fofuxo_layers_2d.object_order
    return [thing for thing in (item.object or item.folder for item in items) if thing is not None]


def stored_order(collection):
    return [thing for thing in stored_entries(collection) if isinstance(thing, bpy.types.Object)]


def store_entries(collection, entries):
    if stored_entries(collection) == entries:
        return
    order = collection.fofuxo_layers_2d.object_order
    order.clear()
    for thing in entries:
        item = order.add()
        if isinstance(thing, bpy.types.Object):
            item.object = thing
        else:
            item.folder = thing


def entries(collection):
    """The stored order with the folders the collection has now. A folder slot
    takes the next child, so a folder dragged in the Outliner takes the place
    of the one it passed; a folder not stored yet goes behind everything, which
    is also where the folders of files from older versions were."""
    children = list(collection.children)
    result = []
    for thing in stored_entries(collection):
        if isinstance(thing, bpy.types.Object):
            result.append(thing)
        elif children:
            result.append(children.pop(0))
    return result + children


def stack(collection, seen=None):
    """Objects of the tree from front to back, each once."""
    seen = set() if seen is None else seen
    for thing in entries(collection):
        if not isinstance(thing, bpy.types.Object):
            yield from stack(thing, seen)
        elif thing not in seen:
            seen.add(thing)
            yield thing


def source_of(obj, by_uid):
    """The object obj was copied from, or None for one that is not a copy."""
    uid = obj.fofuxo_layer_uid
    if uid == -1 or uid == obj.session_uid:
        return None
    return by_uid.get(uid)


def arrange_folder(collection, settings, by_uid):
    """Keep the collection's stored order in step with its objects: drop the
    ones that left, place the ones that arrived. Returns the arrivals."""
    members = set(collection.objects)
    order = [thing for thing in entries(collection)
             if not isinstance(thing, bpy.types.Object) or thing in members]
    in_front = settings.new_objects == 'FRONT'
    arrivals = [obj for obj in collection.objects if obj not in order]
    for obj in arrivals:
        source = source_of(obj, by_uid)
        if source in order:
            index = order.index(source)
            order.insert(index if in_front else index + 1, obj)
        elif in_front:
            order.insert(0, obj)
        else:
            order.append(obj)
    store_entries(collection, order)
    return arrivals


def place(root):
    """Set every object's Delta Location Z from its place in the stack."""
    step = root.fofuxo_layers_2d.step
    drawn = [obj for obj in stack(root) if obj.type in DRAWN_TYPES]
    members = set(drawn)
    # An object parented to another one of the stack moves with its parent.
    drawn = [obj for obj in drawn if obj.parent not in members]
    for index, obj in enumerate(drawn):
        height = (len(drawn) - 1 - index) * step
        if abs(obj.delta_location.z - height) > 1e-9:
            obj.delta_location.z = height


def mark(objects):
    for obj in objects:
        if obj.fofuxo_layer_uid != obj.session_uid:
            obj.fofuxo_layer_uid = obj.session_uid
        if OLD_SOURCE_KEY in obj:
            del obj[OLD_SOURCE_KEY]
        known_parents[obj.session_uid] = obj.parent.session_uid if obj.parent else None


def take_drops(root, tree, members):
    """Turn the parenting of an Outliner drop into a move in the stack."""
    old_stack = list(stack(root))
    for obj in members:
        target = obj.parent
        if target is None or target not in members or target not in old_stack or obj not in old_stack:
            continue
        if obj.session_uid not in known_parents or known_parents[obj.session_uid] == target.session_uid:
            continue
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_parent_inverse.identity()
        obj.matrix_world = world
        obj.location.z = 0.0
        folder = next(c for c in tree if target in stored_order(c))
        if obj not in folder.objects.values():
            folder.objects.link(obj)
        for collection in tree:
            if collection != folder and obj in collection.objects.values():
                collection.objects.unlink(obj)
            store_entries(collection, [e for e in entries(collection) if e != obj])
        order = entries(folder)
        index = order.index(target)
        from_behind = old_stack.index(obj) > old_stack.index(target)
        order.insert(index if from_behind else index + 1, obj)
        store_entries(folder, order)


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


def show_order(collection):
    """Relink the collection's objects in stack order, so the Outliner (not
    sorting alphabetically) lists them front to back."""
    order = stored_order(collection)
    current = list(collection.objects)
    if current == order or set(current) != set(order):
        return
    # Unlinking an object in Edit Mode would end it: wait for Object Mode.
    if any(obj.mode != 'OBJECT' for obj in current):
        return
    first = next(i for i, (a, b) in enumerate(zip(current, order)) if a != b)
    moving = order[first:]
    saved = base_states(moving)
    for obj in moving:
        collection.objects.unlink(obj)
    for obj in moving:
        collection.objects.link(obj)
    restore_base_states(saved)


def sync(root):
    settings = root.fofuxo_layers_2d
    tree = folders(root)
    take_drops(root, tree, {obj for collection in tree for obj in collection.objects})
    by_uid = {obj.session_uid: obj for collection in tree for obj in collection.objects}
    for collection in tree:
        for obj in arrange_folder(collection, settings, by_uid):
            # The layer is in Delta Location Z: an object added at the 3D
            # cursor's height would sit out of its layer.
            if obj.type in DRAWN_TYPES and obj.parent is None and obj.location.z != 0.0:
                obj.location.z = 0.0
    place(root)
    for collection in tree:
        show_order(collection)
    mark(by_uid.values())


def sync_all():
    global updating
    if updating:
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
    updating = True
    try:
        for collection in folders(root):
            objects = sorted(collection.objects, key=lambda obj: obj.matrix_world.translation.z, reverse=True)
            store_entries(collection, objects + list(collection.children))
            if collection != root:
                collection.fofuxo_layers_2d.enabled = False
        for obj in stack(root):
            if obj.type in DRAWN_TYPES and obj.parent is None:
                obj.location.z = 0.0
        mark(obj for collection in folders(root) for obj in collection.objects)
    finally:
        updating = False
    sync_all()


def on_enabled(settings, context):
    root = settings.id_data
    if settings.enabled and root in roots():
        start(root)


def on_step(settings, context):
    sync_all()


@persistent
def on_depsgraph_update(_scene, _depsgraph):
    sync_all()


@persistent
def refresh_marks(*_args):
    """session_uid changes when a file is read: renew every mark without
    taking the objects for copies. Undo can bring back older marks too.
    The views come back with the scene they show, so they are rewritten from
    it rather than read as the user's edits."""
    global updating
    view_written.clear()
    updating = True
    try:
        for root in roots():
            mark(obj for collection in folders(root) for obj in collection.objects)
    finally:
        updating = False


class FOFUXO_PG_layer_object(bpy.types.PropertyGroup):
    """One place in a collection's order: an object or a child folder."""
    object: bpy.props.PointerProperty(type=bpy.types.Object)
    folder: bpy.props.PointerProperty(type=bpy.types.Collection)


class FOFUXO_PG_layers_2d(bpy.types.PropertyGroup):
    enabled: bpy.props.BoolProperty(
        name="2D Layers", update=on_enabled,
        description="Stack this collection's tree in Z: higher in the Outliner is in front")
    step: bpy.props.FloatProperty(
        name="Step", default=0.002, min=0.00001, soft_max=0.1, precision=4,
        subtype='DISTANCE', unit='LENGTH', update=on_step,
        description="Distance in Z between neighbouring layers")
    new_objects: bpy.props.EnumProperty(
        name="New Objects", default='FRONT',
        items=(('FRONT', "In Front", "New objects go in front; a copy goes right in front of its source"),
               ('BACK', "Behind", "New objects go behind; a copy goes right behind its source")))
    # Objects and folders of this collection from front to back; kept on every
    # collection of the stack, not only the root.
    object_order: bpy.props.CollectionProperty(type=FOFUXO_PG_layer_object)
    # Hidden node group whose interface tree shows the stack (root only).
    view: bpy.props.PointerProperty(type=bpy.types.NodeTree)


def find_root(collection):
    for root in roots():
        if collection == root or collection in root.children_recursive:
            return root
    return None


def front_to_back(collection):
    """Folders in the order their own objects appear in the stack."""
    yield collection
    for child in collection.children:
        yield from front_to_back(child)


def folder_of(root, obj):
    return next((c for c in front_to_back(root) if obj in stored_order(c)), None)


def parent_folder(root, folder):
    return next((c for c in front_to_back(root) if folder in c.children.values()), None)


def link_children(collection, wanted):
    """Relink the collection's folders in the wanted order."""
    current = list(collection.children)
    if current == wanted:
        return
    first = next((i for i, (a, b) in enumerate(zip(current, wanted)) if a != b), len(wanted))
    states = layer_collection_states()
    for child in wanted[first:]:
        if child in collection.children.values():
            collection.children.unlink(child)
    for child in wanted[first:]:
        collection.children.link(child)
    restore_layer_collection_states(states)


def store_folder_order(collection, order):
    link_children(collection, [e for e in order if not isinstance(e, bpy.types.Object)])
    store_entries(collection, order)


def move_folder_step(root, folder, up):
    """Move a folder one place among what is around it; at the edge of its
    parent it moves out, next to the parent."""
    parent = parent_folder(root, folder)
    order = entries(parent)
    index = order.index(folder)
    target = index + (-1 if up else 1)
    if 0 <= target < len(order):
        order[index], order[target] = order[target], order[index]
        store_folder_order(parent, order)
    elif parent != root:
        outer = parent_folder(root, parent)
        outer_order = entries(outer)
        outer_order.insert(outer_order.index(parent) + (0 if up else 1), folder)
        states = layer_collection_states()
        parent.children.unlink(folder)
        outer.children.link(folder)
        restore_layer_collection_states(states)
        store_folder_order(parent, [e for e in order if e != folder])
        store_folder_order(outer, outer_order)
    sync_all()


def move_step(root, obj, up):
    """Move obj one place up (to the front) or down among the drawn objects.
    Next to an object of another folder, it first moves into that folder, at
    the end next to it."""
    drawn = [o for o in stack(root) if o.type in DRAWN_TYPES]
    index = drawn.index(obj) + (-1 if up else 1)
    if not 0 <= index < len(drawn):
        return
    neighbour = drawn[index]
    folder, other = folder_of(root, obj), folder_of(root, neighbour)
    if folder == other:
        order = entries(folder)
        a, b = order.index(obj), order.index(neighbour)
        order[a], order[b] = order[b], order[a]
        store_entries(folder, order)
    else:
        saved = base_states([obj])
        store_entries(folder, [e for e in entries(folder) if e != obj])
        if obj not in other.objects.values():
            other.objects.link(obj)
        folder.objects.unlink(obj)
        order = entries(other)
        index = order.index(neighbour)
        order.insert(index + 1 if up else index, obj)
        store_entries(other, order)
        restore_base_states(saved)
    sync_all()


def stack_root(obj):
    return next((root for root in roots() if obj in stack(root)), None)


VIEW_PREFIX = ".2D Layers "
POLL_INTERVAL = 0.25
# Put before a folder's name in the view: all rows are panels, this tells them
# apart.
FOLDER_MARK = "\U0001F4C1 "
# Per root name: the view's signature as last written, its active item as last
# left by this module, and the active object behind it.
view_written = {}
view_active = {}
view_object = {}


def view_of(root):
    settings = root.fofuxo_layers_2d
    if settings.view is None:
        view = bpy.data.node_groups.new(VIEW_PREFIX + root.name, 'GeometryNodeTree')
        view.use_fake_user = True
        settings.view = view
    return settings.view


def tag(thing):
    """What a view item's description holds: an object and a folder can share
    a name."""
    return ("O/" if isinstance(thing, bpy.types.Object) else "C/") + thing.name


def shown_name(thing):
    return thing.name if isinstance(thing, bpy.types.Object) else FOLDER_MARK + thing.name


def wanted_items(root):
    """(thing, parent thing) in the order the view shows them."""
    items, seen = [], set()

    def walk(collection, parent):
        for thing in entries(collection):
            if not isinstance(thing, bpy.types.Object):
                items.append((thing, parent))
                walk(thing, thing)
            elif thing not in seen:
                seen.add(thing)
                items.append((thing, parent))
    walk(root, None)
    return items


def parent_key(item):
    return item.parent.description if item.parent else ""


def signature(view):
    return tuple((item.item_type, item.name, item.description, parent_key(item))
                 for item in view.interface.items_tree)


def write_view(root):
    """Make the view show the stack, editing it in place so open and closed
    folders stay as they are."""
    view = view_of(root)
    interface = view.interface
    wanted = wanted_items(root)
    # Views of older versions have sockets and untagged panels: they go.
    for item in list(interface.items_tree):
        if item.item_type != 'PANEL' or item.description[:2] not in {"O/", "C/"}:
            interface.remove(item)
    existing = {item.description: item for item in interface.items_tree}
    keep = set()
    for thing, _parent in wanted:
        key = tag(thing)
        item = existing.get(key)
        if item is None:
            item = interface.new_panel(shown_name(thing))
            item.description = key
            existing[key] = item
        if item.name != shown_name(thing):
            item.name = shown_name(thing)
        keep.add(key)
    for key, item in list(existing.items()):
        if key not in keep:
            interface.remove(item)
            del existing[key]
    positions = {}
    for thing, parent in wanted:
        item = existing[tag(thing)]
        position = positions.get(parent, 0)
        positions[parent] = position + 1
        if parent_key(item) != (tag(parent) if parent else "") or item.position != position:
            panel = existing[tag(parent)] if parent else None
            interface.move_to_parent(item, panel, position)
    view_written[root.name] = signature(view)


def layer_collection_states():
    """Exclude and visibility of every collection in every view layer, which
    relinking a collection resets."""
    states = []

    def walk(layer, layer_collection):
        states.append((layer, layer_collection.collection, layer_collection.exclude,
                       layer_collection.hide_viewport, layer_collection.holdout, layer_collection.indirect_only))
        for child in layer_collection.children:
            walk(layer, child)
    for scene in bpy.data.scenes:
        for layer in scene.view_layers:
            walk(layer, layer.layer_collection)
    return states


def find_layer_collection(layer_collection, collection):
    if layer_collection.collection == collection:
        return layer_collection
    for child in layer_collection.children:
        found = find_layer_collection(child, collection)
        if found:
            return found
    return None


def restore_layer_collection_states(states):
    for layer, collection, exclude, hide, holdout, indirect in states:
        layer_collection = find_layer_collection(layer.layer_collection, collection)
        if layer_collection is not None:
            layer_collection.exclude = exclude
            layer_collection.hide_viewport = hide
            layer_collection.holdout = holdout
            layer_collection.indirect_only = indirect


def apply_view(root):
    """Give the scene the folders, order and names the view shows."""
    interface = view_of(root).interface
    tree = folders(root)
    things = {tag(c): c for c in tree}
    things.update({tag(obj): obj for c in tree for obj in c.objects})
    old_stack = list(stack(root))
    order = {}
    renames = []

    def depth_in_stack(thing):
        """Where thing starts in the old stack; an empty folder counts as last."""
        first = thing if isinstance(thing, bpy.types.Object) else next(stack(thing), None)
        return old_stack.index(first) if first in old_stack else len(old_stack)

    def read(items, owner):
        """The things of these items, with what was dropped on an object's row
        put next to it: in front if it came from behind, behind if from the
        front."""
        result = []
        for item in items:
            thing = things.get(item.description)
            if thing is None or thing == root:
                continue
            renames.append((thing, item.name.removeprefix(FOLDER_MARK.strip()).lstrip()))
            inner = read(item.interface_items, owner if isinstance(thing, bpy.types.Object) else thing)
            if isinstance(thing, bpy.types.Object):
                from_behind = [e for e in inner if depth_in_stack(e) > depth_in_stack(thing)]
                result += from_behind + [thing] + [e for e in inner if e not in from_behind]
            else:
                order[thing] = inner
                result.append(thing)
        return result
    order[root] = read([item for item in interface.items_tree if not parent_key(item)], root)

    # Folders: parent and order.
    states = None
    for collection, wanted in order.items():
        for child in wanted:
            if isinstance(child, bpy.types.Object) or child in collection.children.values():
                continue
            states = states or layer_collection_states()
            for other in tree:
                if child in other.children.values():
                    other.children.unlink(child)
            collection.children.link(child)
    if states:
        restore_layer_collection_states(states)
    for collection, wanted in order.items():
        link_children(collection, [e for e in wanted if not isinstance(e, bpy.types.Object)]
                      + [c for c in collection.children if c not in wanted])

    # Objects: folder and order.
    for collection, wanted in order.items():
        for obj in wanted:
            if isinstance(obj, bpy.types.Object) and obj not in collection.objects.values():
                saved = base_states([obj])
                collection.objects.link(obj)
                for other in tree:
                    if other != collection and obj in other.objects.values():
                        other.objects.unlink(obj)
                restore_base_states(saved)
    for collection, wanted in order.items():
        members = set(collection.objects)
        store_entries(collection, wanted + [e for e in entries(collection) if e not in wanted and e in members])

    for thing, name in renames:
        if name and thing.name != name:
            thing.name = name


def select_only(obj, layer):
    for other in layer.objects:
        if other.select_get(view_layer=layer):
            other.select_set(False, view_layer=layer)
    obj.select_set(True, view_layer=layer)
    layer.objects.active = obj


def push_undo(message):
    windows = bpy.context.window_manager.windows
    if not windows:
        return
    try:
        with bpy.context.temp_override(window=windows[0]):
            bpy.ops.ed.undo_push(message=message)
    except RuntimeError:
        pass


def active_item_tag(view):
    item = view.interface.active
    return item.description if item else None


def active_folder(root):
    """The folder the user clicked in the view, if that is the active item."""
    key = active_item_tag(view_of(root)) or ""
    return next((c for c in folders(root) if c != root and tag(c) == key), None)


def take_click(root, view, layer):
    """An object's item the user made active in the view selects the object; a
    folder's item stays active, for the arrows."""
    key = active_item_tag(view)
    if root.name in view_active and key != view_active[root.name] and (key or "").startswith("O/") \
            and key[2:] in layer.objects and bpy.context.mode == 'OBJECT':
        select_only(layer.objects[key[2:]], layer)


def show_active(root, view, layer, kept_tag):
    """After the view was rewritten (which can move the active item): keep the
    clicked folder active until the active object changes, or else make the
    active object's item the active one."""
    active = layer.objects.active
    interface = view.interface
    active_name = active.name if active else None
    wanted = "O/" + active_name if active else None
    if (kept_tag or "").startswith("C/") and view_object.get(root.name, active_name) == active_name:
        wanted = kept_tag
    for index, item in enumerate(interface.items_tree):
        if item.description == wanted:
            if interface.active_index != index:
                interface.active_index = index
            break
    view_active[root.name] = active_item_tag(view)
    view_object[root.name] = active_name


def poll_views():
    global updating
    if updating:
        return POLL_INTERVAL
    layer = bpy.context.view_layer
    for root in roots():
        view = root.fofuxo_layers_2d.view
        edited = view is not None and root.name in view_written and signature(view) != view_written[root.name]
        updating = True
        try:
            if view is not None and layer is not None:
                take_click(root, view, layer)
            kept_tag = active_item_tag(view) if view is not None else None
            if edited:
                apply_view(root)
        finally:
            updating = False
        if edited:
            sync_all()
        updating = True
        try:
            write_view(root)
            if layer is not None:
                show_active(root, view_of(root), layer, kept_tag)
        finally:
            updating = False
        if edited:
            push_undo("Move Layer")
    return POLL_INTERVAL


class FOFUXO_OT_layers_2d_move(bpy.types.Operator):
    """Move the folder clicked in the tree, or else the active object, one place to the front or to the back"""

    bl_idname = "object.fofuxo_layers_2d_move"
    bl_label = "Move Layer"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    object_name: bpy.props.StringProperty()
    up: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        root = find_root(context.collection)
        folder = active_folder(root) if root and root.fofuxo_layers_2d.view else None
        if folder is not None:
            move_folder_step(root, folder, self.up)
            return {'FINISHED'}
        obj = bpy.data.objects.get(self.object_name) if self.object_name else context.object
        root = stack_root(obj) if obj else None
        if root is None:
            return {'CANCELLED'}
        move_step(root, obj, self.up)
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
        # The view is made by the timer: draw() cannot add data.
        if settings.view is None:
            return
        row = layout.row()
        row.template_node_tree_interface(settings.view.interface)
        column = row.column(align=True)
        column.operator(FOFUXO_OT_layers_2d_move.bl_idname, text="", icon='TRIA_UP').up = True
        column.operator(FOFUXO_OT_layers_2d_move.bl_idname, text="", icon='TRIA_DOWN').up = False


classes = (FOFUXO_PG_layer_object, FOFUXO_PG_layers_2d, FOFUXO_OT_layers_2d_move, FOFUXO_PT_layers_2d)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Collection.fofuxo_layers_2d = bpy.props.PointerProperty(type=FOFUXO_PG_layers_2d)
    # Registered, so the N panel does not list it; copies inherit it.
    bpy.types.Object.fofuxo_layer_uid = bpy.props.IntProperty(default=-1, options={'HIDDEN'})
    bpy.app.translations.register(__name__, TRANSLATIONS)
    bpy.app.handlers.depsgraph_update_post.append(on_depsgraph_update)
    for handlers in (bpy.app.handlers.load_post, bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        handlers.append(refresh_marks)
    # The file already open when the add-on is enabled or updated.
    bpy.app.timers.register(refresh_marks, first_interval=0.0)
    bpy.app.timers.register(poll_views, first_interval=POLL_INTERVAL, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(poll_views):
        bpy.app.timers.unregister(poll_views)
    for handlers in (bpy.app.handlers.load_post, bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        handlers.remove(refresh_marks)
    bpy.app.handlers.depsgraph_update_post.remove(on_depsgraph_update)
    bpy.app.translations.unregister(__name__)
    del bpy.types.Collection.fofuxo_layers_2d
    del bpy.types.Object.fofuxo_layer_uid
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
