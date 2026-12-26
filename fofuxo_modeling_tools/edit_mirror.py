# SPDX-License-Identifier: GPL-3.0-or-later

"""X/Y/Z mirror toggles for lattice points and Bezier curve points, like the
ones of a mesh in Edit Mode, and Snap to Symmetry for them, like the mesh one.

Blender has no mirror option for lattices or curves, and no event for a point
being moved. So each depsgraph update compares the points with the copy taken
at the last one, and what changed is copied to the opposite points.

Lattice points are paired by their place in the grid, not by their position,
so the pairs stay right on a lattice that is already deformed. Curve points
have no grid: they are paired by position, as a mesh's mirror does, measured
before the running edit; a handle pairs with the opposite point's handle that
sits where its reflection does. What is copied is the displacement, not the
position: turning a toggle on makes nothing jump, and points that are not
symmetric stay as they are. Points on the mirror plane keep their position
across it.
"""

import math

import bpy
from bpy.app.handlers import persistent
from mathutils import Vector
from mathutils.kdtree import KDTree

# Ends of this module's name, whichever repository the add-on is installed in
# (lattice_mirror is the name it had before it took curves too).
MODULE_SUFFIXES = ("fofuxo_modeling_tools.edit_mirror", "fofuxo_modeling_tools.lattice_mirror")

TRANSFORM_PREFIX = "TRANSFORM_OT_"
TRANSFORM_POLL_INTERVAL = 0.05

# Curve points closer than this to the reflection of another one, in local
# units, are its mirror.
CURVE_TOLERANCE = 1e-4

LATTICE_DESCRIPTION = "Move the opposite lattice points along with the ones being edited"
CURVE_DESCRIPTION = "Move the opposite Bezier points and handles along with the ones being edited"
SNAP_DESCRIPTION = "Snap each pair of selected points to the reflection of each other"

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        (LATTICE_DESCRIPTION,
         "Move os pontos opostos do lattice junto com os que estão sendo editados"),
        (CURVE_DESCRIPTION,
         "Move os pontos e alças Bézier opostos junto com os que estão sendo editados"),
        (SNAP_DESCRIPTION,
         "Junta cada par de pontos selecionados com o reflexo um do outro"),
    )},
}


class LatticeKind:
    """Lattice points, one element each."""

    mode = 'EDIT_LATTICE'
    object_type = 'LATTICE'

    @staticmethod
    def signature(lattice):
        return lattice.points_u, lattice.points_v, lattice.points_w

    @staticmethod
    def read_coordinates(lattice):
        coordinates = [0.0] * (len(lattice.points) * 3)
        lattice.points.foreach_get("co_deform", coordinates)
        return coordinates

    @staticmethod
    def read_selection(lattice):
        selection = [False] * len(lattice.points)
        lattice.points.foreach_get("select", selection)
        return selection

    # The grid pairs the points, wherever they are: Snap to Symmetry checks
    # the threshold itself.
    pairs_by_position = False

    @staticmethod
    def mirror_maps(lattice, coordinates, axes, tolerance=None, handle_tolerance=None):
        sizes = LatticeKind.signature(lattice)
        maps = []
        for axis in range(3):
            if not axes[axis]:
                maps.append(None)
                continue
            mapping = []
            for index in range(len(lattice.points)):
                place = list(grid_position(index, sizes))
                place[axis] = sizes[axis] - 1 - place[axis]
                mapping.append(grid_index(place, sizes))
            maps.append(mapping)
        return maps

    @staticmethod
    def read_types(lattice):
        return []

    @staticmethod
    def write_types(lattice, old, new):
        pass

    @staticmethod
    def write(lattice, old, new):
        for index in range(len(lattice.points)):
            target = new[index * 3:index * 3 + 3]
            if target != old[index * 3:index * 3 + 3]:
                lattice.points[index].co_deform = target


def grid_position(index, sizes):
    # Lattice points are stored with U running fastest.
    w, rest = divmod(index, sizes[0] * sizes[1])
    v, u = divmod(rest, sizes[0])
    return u, v, w


def grid_index(place, sizes):
    return place[0] + place[1] * sizes[0] + place[2] * sizes[0] * sizes[1]


class CurveKind:
    """Points of the Bezier splines, three elements each: left handle, control
    point, right handle. Poly and NURBS splines are left out."""

    mode = 'EDIT_CURVE'
    object_type = 'CURVE'
    SLOTS = ("handle_left", "co", "handle_right")
    SELECTION = ("select_left_handle", "select_control_point", "select_right_handle")
    # The control point slot reads the left type again, as read() wants three.
    TYPES = ("handle_left_type", "handle_left_type", "handle_right_type")

    @staticmethod
    def splines(curve):
        return [spline for spline in curve.splines if spline.type == 'BEZIER']

    @staticmethod
    def signature(curve):
        return tuple((spline.type, len(spline.bezier_points), len(spline.points)) for spline in curve.splines)

    @staticmethod
    def read(curve, attributes, size, default):
        values = []
        for spline in CurveKind.splines(curve):
            points = spline.bezier_points
            arrays = []
            for attribute in attributes:
                array = [default] * (len(points) * size)
                points.foreach_get(attribute, array)
                arrays.append(array)
            for start in range(0, len(points) * size, size):
                for array in arrays:
                    values += array[start:start + size]
        return values

    @staticmethod
    def read_coordinates(curve):
        return CurveKind.read(curve, CurveKind.SLOTS, 3, 0.0)

    @staticmethod
    def read_types(curve):
        """Handle type of each element, as the enum's number; -1 for the
        control points, which have none."""
        types = CurveKind.read(curve, CurveKind.TYPES, 1, 0)
        types[1::3] = [-1] * (len(types) // 3)
        return types

    @staticmethod
    def write_types(curve, old, new):
        start = 0
        for spline in CurveKind.splines(curve):
            points = spline.bezier_points
            end = start + len(points) * 3
            if new[start:end] != old[start:end]:
                for slot in (0, 2):
                    points.foreach_set(CurveKind.TYPES[slot], new[start + slot:end:3])
                # Recalculates the handles for the new types.
                points[0].co = points[0].co
            start = end

    @staticmethod
    def read_selection(curve):
        return CurveKind.read(curve, CurveKind.SELECTION, 1, False)

    # Snap to Symmetry checks the threshold itself, pair by pair.
    pairs_by_position = True

    @staticmethod
    def mirror_maps(curve, coordinates, axes, tolerance=CURVE_TOLERANCE, handle_tolerance=None):
        """Opposite element per axis, -1 for none. A handle pairs with the
        handle of the opposite point that sits where its reflection does,
        within handle_tolerance (by default the points' tolerance); the two
        handles of a point pair together, crossed or not."""
        if handle_tolerance is None:
            handle_tolerance = tolerance
        elements = [Vector(coordinates[index:index + 3]) for index in range(0, len(coordinates), 3)]
        point_count = len(elements) // 3
        tree = KDTree(point_count)
        for point in range(point_count):
            tree.insert(elements[point * 3 + 1], point)
        tree.balance()
        maps = []
        for axis in range(3):
            if not axes[axis]:
                maps.append(None)
                continue
            mapping = [-1] * len(elements)
            for point in range(point_count):
                left, knot, right = (reflect(elements[point * 3 + slot], axis) for slot in range(3))
                best = None
                for _co, other, distance in tree.find_range(knot, tolerance):
                    other_left, other_right = elements[other * 3], elements[other * 3 + 2]
                    straight = (left - other_left).length + (right - other_right).length
                    crossed = (left - other_right).length + (right - other_left).length
                    if best is None or distance + min(straight, crossed) < best[0]:
                        best = (distance + min(straight, crossed), other, crossed <= straight)
                if best is None:
                    continue
                _mismatch, other, crossed = best
                mapping[point * 3 + 1] = other * 3 + 1
                for slot, handle in ((0, left), (2, right)):
                    image = other * 3 + (2 - slot if crossed else slot)
                    if (handle - elements[image]).length <= handle_tolerance:
                        mapping[point * 3 + slot] = image
            # Two points on one spot can both take the same image: only pairs
            # that agree both ways are kept.
            maps.append([image if image >= 0 and mapping[image] == element else -1
                         for element, image in enumerate(mapping)])
        return maps

    @staticmethod
    def write(curve, old, new):
        start = 0
        for spline in CurveKind.splines(curve):
            points = spline.bezier_points
            end = start + len(points) * 9
            if new[start:end] != old[start:end]:
                # foreach_set does not recalculate the handles, which the
                # opposite side already brings: setting one handle of an
                # aligned pair through RNA would turn the other one.
                for slot, attribute in enumerate(CurveKind.SLOTS):
                    points.foreach_set(attribute, [
                        new[element + slot * 3 + axis]
                        for element in range(start, end, 9) for axis in range(3)
                    ])
                # Setting a point through RNA recalculates the spline's Auto
                # and Vector handles, as a transform does: the neighbours of
                # the opposite points depend on where those landed. The
                # aligned handles written above are already aligned.
                points[0].co = points[0].co
            start = end


def reflect(vector, axis):
    image = vector.copy()
    image[axis] = -image[axis]
    return image


KINDS = (LatticeKind, CurveKind)


class EditState:
    """Point coordinates of a lattice or curve in Edit Mode, as flat XYZ lists."""

    def __init__(self, kind, data):
        self.signature = kind.signature(data)
        # What the last update left. A coordinate that differs from it was
        # changed by someone else since then.
        self.last = kind.read_coordinates(data)
        # Curve handle types, copied to the opposite handle like the moves: a
        # transform turns Auto handles it rotates into Aligned, and the
        # opposite Auto handles would be recalculated over the copied move.
        self.types = kind.read_types(data)
        # Where displacements are measured from: the start of the running
        # transform. Proportional Editing recomputes its points from their
        # start on every update, so only the total displacement compares.
        self.base = self.last
        self.transforming = False
        # Opposite element of each element per axis, found from maps_base.
        self.maps = None
        self.maps_base = None


# Keys are Lattice and Curve pointers.
states = {}

# An operator that is not modal pushes its undo step before the update that
# moves the opposite points, so the step holds only one side. Undo and redo can
# land on such a step: keys are its coordinates and handle types, values the
# ones with both sides.
repairs = {}
MAX_REPAIRS = 64


def kind_of(context):
    for kind in KINDS:
        if context.mode == kind.mode:
            return kind
    return None


def edited_data(context):
    kind = kind_of(context)
    if kind is None:
        return None, []
    objects = getattr(context, "objects_in_mode_unique_data", None) or (context.active_object,)
    return kind, [obj.data for obj in objects if obj is not None and obj.type == kind.object_type]


def is_transforming():
    for window in bpy.context.window_manager.windows:
        # Tested on 5.2 only: getattr in case the minimum version lacks it.
        for operator in getattr(window, "modal_operators", ()):
            if operator.bl_idname.startswith(TRANSFORM_PREFIX):
                return True
    return False


def displacement(state, index):
    start = index * 3
    return sum((state.last[start + i] - state.base[start + i]) ** 2 for i in range(3))


def pick_driver(state, group, moved, selection, transforming):
    """The element of a group that the others follow, or None to leave them be."""
    selected = [index for index in moved if selection[index]]
    if not transforming:
        # Make Regular, Flip or Switch Direction set points on their own,
        # selected or not. What is left is an operator moving the one selected
        # element of the group.
        if len(moved) == 1 and selected and sum(selection[index] for index in group) == 1:
            return moved[0]
        return None
    if len(selected) > 1:
        # Both sides were moved on purpose, as when the user selected both.
        return None
    if selected:
        return selected[0]
    # Proportional Editing moved both sides: the one nearer the selection moved
    # more.
    return max(moved, key=lambda index: displacement(state, index))


def mirror_group(element, maps):
    """{element: axes it is mirrored across} for the element and its images."""
    members = {element: frozenset()}
    queue = [element]
    while queue:
        member = queue.pop()
        for axis, mapping in enumerate(maps):
            if mapping is None:
                continue
            image = mapping[member]
            if image >= 0 and image not in members:
                members[image] = members[member] ^ {axis}
                queue.append(image)
    return members


def follow(state, maps, driver, result):
    delta = [state.last[driver * 3 + axis] - state.base[driver * 3 + axis] for axis in range(3)]
    for member, flipped in mirror_group(driver, maps).items():
        for axis in range(3):
            factor = 1.0
            if maps[axis] is not None and maps[axis][driver] == driver:
                factor = 0.0
            elif axis in flipped:
                factor = -1.0
            result[member * 3 + axis] = state.base[member * 3 + axis] + factor * delta[axis]


def sync(kind, data, state, transforming):
    current = kind.read_coordinates(data)
    if not state.transforming:
        state.base = state.last
    # The update right after a transform still belongs to it: Esc restores only
    # the points the transform moved, and the opposite ones must come back too.
    in_transform = transforming or state.transforming
    state.transforming = transforming
    types = kind.read_types(data)
    if current == state.last and types == state.types:
        return
    changed_types = {index for index, value in enumerate(types) if value != state.types[index]}
    state.types = types
    changed = {
        index for index in range(len(current) // 3)
        if current[index * 3:index * 3 + 3] != state.last[index * 3:index * 3 + 3]
    }
    state.last = current

    if state.maps_base is not state.base:
        state.maps = kind.mirror_maps(data, state.base, data.fofuxo_mirror)
        state.maps_base = state.base
    maps = state.maps
    mirrored_types = list(types)
    handled = set()
    for index in changed_types:
        if index in handled:
            continue
        group = mirror_group(index, maps)
        handled.update(group)
        # Types changed on both sides, as by Set Handle Type on a selection
        # across the plane, are left as they are.
        if len(changed_types.intersection(group)) == 1:
            for member in group:
                mirrored_types[member] = types[index]
    if mirrored_types != types:
        kind.write_types(data, types, mirrored_types)
    selection = kind.read_selection(data)
    result = list(current)
    handled = set()
    for index in changed:
        if index in handled:
            continue
        group = list(mirror_group(index, maps))
        handled.update(group)
        driver = pick_driver(state, group, [member for member in group if member in changed], selection, in_transform)
        if driver is not None:
            follow(state, maps, driver, result)
    if result != current:
        kind.write(data, current, result)
    state.last = kind.read_coordinates(data)
    state.types = kind.read_types(data)
    if not transforming and (state.last != current or state.types != types):
        if len(repairs) >= MAX_REPAIRS:
            del repairs[next(iter(repairs))]
        repairs[tuple(current), tuple(types)] = state.last, state.types


def rebase_all():
    states.clear()
    kind, edited = edited_data(bpy.context)
    for data in edited:
        if any(data.fofuxo_mirror):
            states[data.as_pointer()] = EditState(kind, data)


def sync_all():
    kind, edited = edited_data(bpy.context)
    if kind is None:
        states.clear()
        return
    transforming = is_transforming()
    for data in edited:
        if not any(data.fofuxo_mirror):
            continue
        key = data.as_pointer()
        state = states.get(key)
        if state is None or state.signature != kind.signature(data):
            states[key] = EditState(kind, data)
            continue
        sync(kind, data, state, transforming)
    if transforming and not bpy.app.timers.is_registered(watch_transform_end):
        bpy.app.timers.register(watch_transform_end, first_interval=TRANSFORM_POLL_INTERVAL)


def watch_transform_end():
    """Confirming a transform may cause no update at all, and the next operator
    must not be taken for part of it."""
    if is_transforming():
        return TRANSFORM_POLL_INTERVAL
    sync_all()
    return None


@persistent
def on_depsgraph_update(scene, depsgraph):
    sync_all()


@persistent
def on_undo(*args):
    kind, edited = edited_data(bpy.context)
    for data in edited:
        current = kind.read_coordinates(data)
        types = kind.read_types(data)
        repaired = repairs.get((tuple(current), tuple(types)))
        if repaired is not None and len(repaired[0]) == len(current):
            kind.write_types(data, types, list(repaired[1]))
            kind.write(data, kind.read_coordinates(data), list(repaired[0]))
            data.update_tag()
    # Everything moved at once and on purpose: nothing to copy.
    rebase_all()


@persistent
def on_load(*args):
    repairs.clear()
    rebase_all()


def on_toggle(self, context):
    rebase_all()


def draw_header(self, context):
    kind = kind_of(context)
    obj = context.active_object
    if kind is None or obj is None or obj.type != kind.object_type:
        return
    data = obj.data
    # The first move after entering Edit Mode needs a copy from before it, and
    # the header is drawn before the user can move anything.
    if any(data.fofuxo_mirror) and data.as_pointer() not in states:
        states[data.as_pointer()] = EditState(kind, data)
    row = self.layout.row(align=True)
    row.label(icon='MOD_MIRROR')
    for axis, text in enumerate("XYZ"):
        row.prop(data, "fofuxo_mirror", index=axis, text=text, toggle=True)


def remove_stale_entries():
    """Drop an entry left by another copy of this module: reinstalling the
    add-on in a running Blender can leave one, which doubles the buttons."""
    header = bpy.types.VIEW3D_HT_tool_header
    for draw in list(getattr(header.draw, "_draw_funcs", ())):
        if draw.__name__ == draw_header.__name__ and draw.__module__.endswith(MODULE_SUFFIXES):
            header.remove(draw)


class FOFUXO_OT_snap_to_symmetry(bpy.types.Operator):
    """Snap each pair of selected points to the reflection of each other"""

    bl_idname = "object.fofuxo_snap_to_symmetry"
    bl_label = "Snap to Symmetry"
    bl_description = SNAP_DESCRIPTION
    bl_options = {'REGISTER', 'UNDO'}

    # The same options as the mesh's Snap to Symmetry.
    direction: bpy.props.EnumProperty(
        name="Direction",
        items=[(f"{side}_{axis}", f"{sign}{axis} to {other}{axis}", "")
               for axis in "XYZ" for side, sign, other in (("NEGATIVE", "-", "+"), ("POSITIVE", "+", "-"))],
        default='NEGATIVE_X',
    )
    threshold: bpy.props.FloatProperty(
        name="Threshold", description="Distance within which matching points are searched",
        default=0.05, min=0.0, soft_max=1.0, step=1, precision=4, subtype='DISTANCE',
    )
    factor: bpy.props.FloatProperty(
        name="Factor", description="Mix factor of the locations of the points",
        default=0.5, min=0.0, max=1.0, subtype='FACTOR',
    )
    use_center: bpy.props.BoolProperty(
        name="Center", description="Snap middle points to the axis center", default=True,
    )

    @classmethod
    def poll(cls, context):
        return kind_of(context) is not None

    def execute(self, context):
        kind, edited = edited_data(context)
        axis = "XYZ".index(self.direction[-1])
        from_positive = self.direction.startswith("POSITIVE")
        moved = 0
        for data in edited:
            coordinates = kind.read_coordinates(data)
            selection = kind.read_selection(data)
            # A curve point's handles follow it at any distance: snapping the
            # points and leaving their handles crooked would fix nothing.
            mapping = kind.mirror_maps(data, coordinates, [index == axis for index in range(3)],
                                       self.threshold, math.inf)[axis]
            threshold = math.inf if kind.pairs_by_position else self.threshold
            result = snap_pairs(coordinates, selection, mapping, axis, from_positive,
                                threshold, self.factor, self.use_center)
            moved += sum(result[index:index + 3] != coordinates[index:index + 3]
                         for index in range(0, len(result), 3))
            if result != coordinates:
                kind.write(data, coordinates, result)
                data.update_tag()
        # The mirror toggles must not copy this move to the other side.
        rebase_all()
        self.report({'INFO'}, f"{moved} points snapped")
        return {'FINISHED'}


def snap_pairs(coordinates, selection, mapping, axis, from_positive, threshold, factor, use_center):
    """Coordinates with each selected pair mixed with its reflection, as the
    mesh's Snap to Symmetry does: factor 0 keeps the source side."""
    result = list(coordinates)
    for element, image in enumerate(mapping):
        if image < 0 or not selection[element]:
            continue
        if image == element:
            if use_center:
                result[element * 3 + axis] = 0.0
            continue
        if image < element or not selection[image]:
            continue
        source, target = element, image
        if (coordinates[source * 3 + axis] > coordinates[target * 3 + axis]) != from_positive:
            source, target = target, source
        point = Vector(coordinates[source * 3:source * 3 + 3])
        mirrored = reflect(Vector(coordinates[target * 3:target * 3 + 3]), axis)
        if (mirrored - point).length > threshold:
            continue
        mixed = point.lerp(mirrored, factor)
        result[source * 3:source * 3 + 3] = mixed
        result[target * 3:target * 3 + 3] = reflect(mixed, axis)
    return result


def mirror_property(description):
    return bpy.props.BoolVectorProperty(
        name="Mirror",
        description=description,
        size=3,
        subtype='XYZ',
        update=on_toggle,
    )


def register():
    bpy.utils.register_class(FOFUXO_OT_snap_to_symmetry)
    bpy.types.Lattice.fofuxo_mirror = mirror_property(LATTICE_DESCRIPTION)
    bpy.types.Curve.fofuxo_mirror = mirror_property(CURVE_DESCRIPTION)
    bpy.app.translations.register(__name__, TRANSLATIONS)
    remove_stale_entries()
    bpy.types.VIEW3D_HT_tool_header.append(draw_header)
    bpy.app.handlers.depsgraph_update_post.append(on_depsgraph_update)
    bpy.app.handlers.load_post.append(on_load)
    for handlers in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        handlers.append(on_undo)


def unregister():
    if bpy.app.timers.is_registered(watch_transform_end):
        bpy.app.timers.unregister(watch_transform_end)
    for handlers in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        handlers.remove(on_undo)
    bpy.app.handlers.load_post.remove(on_load)
    bpy.app.handlers.depsgraph_update_post.remove(on_depsgraph_update)
    bpy.types.VIEW3D_HT_tool_header.remove(draw_header)
    bpy.app.translations.unregister(__name__)
    del bpy.types.Curve.fofuxo_mirror
    del bpy.types.Lattice.fofuxo_mirror
    bpy.utils.unregister_class(FOFUXO_OT_snap_to_symmetry)
    states.clear()
    repairs.clear()
