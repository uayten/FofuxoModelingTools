# SPDX-License-Identifier: GPL-3.0-or-later

"""X/Y/Z mirror toggles for lattice points, like the ones of a mesh in Edit Mode.

Blender has no mirror option for lattices, and no event for a point being
moved. So each depsgraph update compares the points with the copy taken at the
last one, and what changed is copied to the opposite points.

Points are paired by their place in the grid, not by their position, so the
pairs stay right on a lattice that is already deformed. What is copied is the
displacement, not the position: turning a toggle on makes nothing jump, and a
lattice that is not symmetric stays as it is. Points on the mirror plane keep
their position across it.
"""

from itertools import product

import bpy
from bpy.app.handlers import persistent

# End of this module's name, whichever repository the add-on is installed in.
MODULE_SUFFIX = "fofuxo_modeling_tools.lattice_mirror"

TRANSFORM_PREFIX = "TRANSFORM_OT_"
TRANSFORM_POLL_INTERVAL = 0.05

TRANSLATIONS = {
    "pt_BR": {("*", english): portuguese for english, portuguese in (
        ("Move the opposite lattice points along with the ones being edited",
         "Move os pontos opostos do lattice junto com os que estão sendo editados"),
    )},
}


class LatticeState:
    """Point coordinates of a lattice in Edit Mode, as flat XYZ lists."""

    def __init__(self, lattice):
        self.count = len(lattice.points)
        # What the last update left. A coordinate that differs from it was
        # changed by someone else since then.
        self.last = read_coordinates(lattice)
        # Where displacements are measured from: the start of the running
        # transform. Proportional Editing recomputes its points from their
        # start on every update, so only the total displacement compares.
        self.base = self.last
        self.transforming = False


# Keys are Lattice pointers.
states = {}

# An operator that is not modal pushes its undo step before the update that
# moves the opposite points, so the step holds only one side. Undo and redo can
# land on such a step: keys are its coordinates, values the ones with both sides.
repairs = {}
MAX_REPAIRS = 64


def read_coordinates(lattice):
    coordinates = [0.0] * (len(lattice.points) * 3)
    lattice.points.foreach_get("co_deform", coordinates)
    return coordinates


def read_selection(lattice):
    selection = [False] * len(lattice.points)
    lattice.points.foreach_get("select", selection)
    return selection


def edited_lattices(context):
    if context.mode != 'EDIT_LATTICE':
        return []
    objects = getattr(context, "objects_in_mode_unique_data", None) or (context.active_object,)
    return [obj.data for obj in objects if obj is not None and obj.type == 'LATTICE']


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
    """The point of a group that the others follow, or None to leave them be."""
    selected = [index for index in moved if selection[index]]
    if not transforming:
        # Make Regular and Flip set points on their own, selected or not. What
        # is left is an operator moving the one selected point of the group.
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


def sync(lattice, state, transforming):
    current = read_coordinates(lattice)
    if not state.transforming:
        state.base = state.last
    # The update right after a transform still belongs to it: Esc restores only
    # the points the transform moved, and the opposite ones must come back too.
    in_transform = transforming or state.transforming
    state.transforming = transforming
    if current == state.last:
        return
    changed = {
        index for index in range(state.count)
        if current[index * 3:index * 3 + 3] != state.last[index * 3:index * 3 + 3]
    }
    state.last = current

    sizes = (lattice.points_u, lattice.points_v, lattice.points_w)
    axes = lattice.fofuxo_mirror
    selection = read_selection(lattice)
    handled = set()
    for index in changed:
        if index in handled:
            continue
        grid = grid_position(index, sizes)
        group = [grid_index(place, sizes) for place in product(*(
            sorted({grid[axis], sizes[axis] - 1 - grid[axis]}) if axes[axis] else (grid[axis],)
            for axis in range(3)
        ))]
        handled.update(group)
        driver = pick_driver(state, group, [member for member in group if member in changed], selection, in_transform)
        if driver is not None:
            follow(lattice, state, driver, group, sizes, axes)
    state.last = read_coordinates(lattice)
    if not transforming and state.last != current:
        if len(repairs) >= MAX_REPAIRS:
            del repairs[next(iter(repairs))]
        repairs[tuple(current)] = state.last


def grid_position(index, sizes):
    # Lattice points are stored with U running fastest.
    w, rest = divmod(index, sizes[0] * sizes[1])
    v, u = divmod(rest, sizes[0])
    return u, v, w


def grid_index(place, sizes):
    return place[0] + place[1] * sizes[0] + place[2] * sizes[0] * sizes[1]


def follow(lattice, state, driver, group, sizes, axes):
    driver_place = grid_position(driver, sizes)
    delta = [state.last[driver * 3 + axis] - state.base[driver * 3 + axis] for axis in range(3)]
    for member in group:
        place = grid_position(member, sizes)
        target = []
        for axis in range(3):
            factor = 1.0
            if axes[axis]:
                if driver_place[axis] == sizes[axis] - 1 - driver_place[axis]:
                    factor = 0.0
                elif place[axis] != driver_place[axis]:
                    factor = -1.0
            target.append(state.base[member * 3 + axis] + factor * delta[axis])
        if target != state.last[member * 3:member * 3 + 3]:
            lattice.points[member].co_deform = target


def rebase_all():
    states.clear()
    for lattice in edited_lattices(bpy.context):
        if any(lattice.fofuxo_mirror):
            states[lattice.as_pointer()] = LatticeState(lattice)


def sync_all():
    if bpy.context.mode != 'EDIT_LATTICE':
        states.clear()
        return
    transforming = is_transforming()
    for lattice in edited_lattices(bpy.context):
        if not any(lattice.fofuxo_mirror):
            continue
        key = lattice.as_pointer()
        state = states.get(key)
        if state is None or state.count != len(lattice.points):
            states[key] = LatticeState(lattice)
            continue
        sync(lattice, state, transforming)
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
    for lattice in edited_lattices(bpy.context):
        repaired = repairs.get(tuple(read_coordinates(lattice)))
        if repaired is not None:
            lattice.points.foreach_set("co_deform", repaired)
            lattice.update_tag()
    # Everything moved at once and on purpose: nothing to copy.
    rebase_all()


@persistent
def on_load(*args):
    repairs.clear()
    rebase_all()


def on_toggle(self, context):
    rebase_all()


def draw_header(self, context):
    if context.mode != 'EDIT_LATTICE' or context.active_object is None:
        return
    lattice = context.active_object.data
    # The first move after entering Edit Mode needs a copy from before it, and
    # the header is drawn before the user can move anything.
    if any(lattice.fofuxo_mirror) and lattice.as_pointer() not in states:
        states[lattice.as_pointer()] = LatticeState(lattice)
    row = self.layout.row(align=True)
    row.label(icon='MOD_MIRROR')
    for axis, text in enumerate("XYZ"):
        row.prop(lattice, "fofuxo_mirror", index=axis, text=text, toggle=True)


def remove_stale_entries():
    """Drop an entry left by another copy of this module: reinstalling the
    add-on in a running Blender can leave one, which doubles the buttons."""
    header = bpy.types.VIEW3D_HT_tool_header
    for draw in list(getattr(header.draw, "_draw_funcs", ())):
        if draw.__name__ == draw_header.__name__ and draw.__module__.endswith(MODULE_SUFFIX):
            header.remove(draw)


def register():
    bpy.types.Lattice.fofuxo_mirror = bpy.props.BoolVectorProperty(
        name="Mirror",
        description="Move the opposite lattice points along with the ones being edited",
        size=3,
        subtype='XYZ',
        update=on_toggle,
    )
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
    del bpy.types.Lattice.fofuxo_mirror
    states.clear()
    repairs.clear()
