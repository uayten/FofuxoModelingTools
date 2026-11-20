# SPDX-License-Identifier: GPL-3.0-or-later

"""Circle: turn the selected edge loops into circles while one vertex of each
loop stays where it is.

Each closed loop of selected edges becomes a circle in the plane that fits it.
The fixed vertex is the active vertex for its loop. A loop linked to an
already fixed one by an edge keeps still the vertex at the other end of that
edge, so the columns of a cylinder stay where they were and the loops fit
together. Loops not reached through edges keep still the vertex that points
the same way from the loop centre as the first fixed vertex.

Without an active vertex (edge select mode leaves an edge active) the first
fixed vertex is the one nearest the object's local X = 0, the middle of a
mirrored model, taken from the loop of the active edge when there is one.

The circle's centre is the loop's area centroid moved into the plane through
the fixed vertex, and its radius is the distance to that vertex, so each loop
keeps its own size. With Regular on, the vertices are spaced evenly from the
fixed one in loop order; with it off, each keeps its angle around the centre.

A loop is either a component of the selection where every vertex has two
selected edges, or, in a selected grid such as a band of cylinder loops in
vertex select mode, a closed path that goes straight across each vertex: the
next edge is the one that shares no quad with the current edge.

An open chain of selected edges also works when both its ends lie on planes
of the object's Mirror or Angle Mirror modifiers (within the merge distance):
the modifiers close it into a loop. With two different planes at the ends,
the circle's axis is the line where they meet, as in a wedge repeated around
by Angle Mirrors. With the same plane at both ends, the chain and its
reflection are fitted like a closed loop, with the axis kept in the plane.
Each end slides along its plane to where the circle crosses it. With Regular
on, the vertices are spaced evenly between the fixed vertex and each end, so
a fixed vertex in the middle keeps its angle too.

Center Circle moves each selected loop, without changing its shape, so the
centre of the circle that best fits it lands on the 3D cursor or the object's
origin, only along the chosen axes (global or local): with X and Y, a column
of loops on a standing cylinder lines up under the cursor and keeps its
heights. The best-fit centre is used rather than the vertex median, which is
off the centre when the vertices are unevenly spaced.
"""

from math import atan2, cos, pi, sin

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from . import angle_mirror

EPSILON = 1e-9
# Smallest distance at which a chain end counts as lying on a mirror plane.
PLANE_TOLERANCE = 1e-4
# Below this, the normals of two planes count as parallel.
PARALLEL_LIMIT = 1e-6


def straight_edge(edge, vert, link):
    """Selected edge that continues `edge` straight across `vert`, or None."""
    candidates = [e for e in link[vert] if e is not edge]
    if len(candidates) == 1:
        return candidates[0]
    quads = {f for f in edge.link_faces if len(f.verts) == 4}
    free = [e for e in candidates if not quads.intersection(e.link_faces)]
    return free[0] if len(free) == 1 else None


def walk_closed(start, link):
    """Ordered vertices of the closed straight path through `start`, or None."""
    verts = [start.verts[0]]
    seen = {start.verts[0]}
    edge = start
    vert = start.verts[1]
    while vert is not verts[0]:
        if vert in seen:
            return None
        verts.append(vert)
        seen.add(vert)
        edge = straight_edge(edge, vert, link)
        if edge is None:
            return None
        vert = edge.other_vert(vert)
    return verts


def find_loops(bm):
    """Closed loops of selected edges, each as a list of vertices in order."""
    selected = {e for e in bm.edges if e.select}
    link = {}
    for edge in selected:
        for vert in edge.verts:
            link.setdefault(vert, []).append(edge)

    loops = []
    visited = set()
    for first in selected:
        if first in visited:
            continue
        # Connected component of the selected edges.
        component = {first}
        stack = [first]
        while stack:
            edge = stack.pop()
            for vert in edge.verts:
                for other in link[vert]:
                    if other not in component:
                        component.add(other)
                        stack.append(other)
        visited |= component

        tried = set()
        for edge in component:
            if edge in tried:
                continue
            verts = walk_closed(edge, link)
            if verts is None or len(verts) < 3:
                tried.add(edge)
                continue
            for a, b in zip(verts, verts[1:] + verts[:1]):
                tried.update(set(a.link_edges) & set(b.link_edges))
            loops.append(verts)

    # A vertex belongs to one loop only (a selected torus has loops both ways).
    used = set()
    result = []
    for verts in loops:
        if used.isdisjoint(verts):
            used.update(verts)
            result.append(verts)
    return result


def find_chains(bm, used):
    """Open chains of selected edges (components that are a simple path),
    each as a list of vertices in order, leaving out vertices in `used`."""
    link = {}
    for edge in bm.edges:
        if edge.select and used.isdisjoint(edge.verts):
            for vert in edge.verts:
                link.setdefault(vert, []).append(edge)

    chains = []
    visited = set()
    for start, edges in link.items():
        if start in visited or len(edges) != 1:
            continue
        verts = [start]
        edge = edges[0]
        vert = edge.other_vert(start)
        while True:
            verts.append(vert)
            following = [e for e in link[vert] if e is not edge]
            if len(following) != 1:
                break
            edge = following[0]
            vert = edge.other_vert(vert)
            if vert in verts:
                break
        visited.update(verts)
        # A branch anywhere makes the component something other than a path.
        if len(link[vert]) == 1 and all(len(link[v]) == 2 for v in verts[1:-1]):
            chains.append(verts)
    return chains


def mirror_planes(obj):
    """(normal, point, tolerance) of each plane the object's Mirror and Angle
    Mirror modifiers reflect across, in mesh coordinates."""
    planes = []
    for modifier in obj.modifiers:
        if not modifier.show_viewport:
            continue
        if modifier.type == 'MIRROR':
            matrix = Matrix.Identity(4)
            if modifier.mirror_object is not None:
                matrix = obj.matrix_world.inverted_safe() @ modifier.mirror_object.matrix_world
            tolerance = max(modifier.merge_threshold, PLANE_TOLERANCE)
            for column, used in enumerate(modifier.use_axis):
                if used:
                    normal = matrix.to_3x3().col[column].normalized()
                    planes.append((normal, matrix.translation.copy(), tolerance))
        elif modifier.type == 'NODES' and modifier.node_group and modifier.node_group.get(angle_mirror.GROUP_KEY):
            values = angle_mirror.modifier_values(modifier, modifier.node_group)
            rotation = values.get("Rotation", angle_mirror.DEFAULT_ROTATION)
            if not hasattr(rotation, "to_matrix"):
                rotation = Euler(rotation)
            matrix = rotation.to_matrix()
            tolerance = max(values.get("Merge Distance", 0.0), PLANE_TOLERANCE)
            for column, axis in enumerate(angle_mirror.AXES):
                if values.get(axis):
                    planes.append((matrix.col[column].normalized(), Vector(), tolerance))
    return planes


def plane_under(co, planes):
    """Nearest plane that `co` lies on, or None."""
    best = None
    for plane in planes:
        normal, point, tolerance = plane
        distance = abs((co - point).dot(normal))
        if distance <= tolerance and (best is None or distance < best[0]):
            best = (distance, plane)
    return best[1] if best else None


def reflect(co, plane):
    normal, point, _tolerance = plane
    return co - normal * (2.0 * (co - point).dot(normal))


def chain_frame(coords, plane_a, plane_b):
    """Axis (normal, point on it) of the circle a chain closes into through
    the mirrors at its ends, or None. Two different planes meet on the axis;
    with one plane at both ends, the chain and its reflection form the loop."""
    na, pa, _ = plane_a
    nb, pb, _ = plane_b
    direction = na.cross(nb)
    if direction.length > PARALLEL_LIMIT:
        da, db = na.dot(pa), nb.dot(pb)
        point = (nb.cross(direction) * da + direction.cross(na) * db) / direction.length_squared
        return direction.normalized(), point
    if abs((pb - pa).dot(na)) > plane_a[2] + plane_b[2]:
        return None  # Parallel planes apart from each other: no circle.
    mirrored = coords + [reflect(co, plane_a) for co in reversed(coords[1:-1])]
    frame = loop_frame(mirrored)
    if frame is None:
        return None
    normal, centroid = frame
    normal = in_plane_direction(normal, na)
    if normal is None:
        return None
    return normal, centroid - na * (centroid - pa).dot(na)


def loop_frame(coords):
    """Normal (the loop runs counterclockwise around it) and area centroid,
    or None for a loop with no area."""
    normal = Vector()
    for a, b in zip(coords, coords[1:] + coords[:1]):
        normal += a.cross(b)
    if normal.length < EPSILON:
        return None
    normal.normalize()

    mean = sum(coords, Vector()) / len(coords)
    weighted = Vector()
    total = 0.0
    for a, b in zip(coords, coords[1:] + coords[:1]):
        area = (a - mean).cross(b - mean).dot(normal)
        weighted += (mean + a + b) / 3.0 * area
        total += area
    centroid = weighted / total if abs(total) > EPSILON else mean
    return normal, centroid


def in_plane_direction(vector, normal):
    vector = vector - normal * vector.dot(normal)
    return vector.normalized() if vector.length > EPSILON else None


def choose_anchor(bm, loops, loop_of, usable):
    """Vertex that stays still first: the active vertex, or the one nearest
    local X = 0 (front-most on a tie), in the active edge's loop if any.
    `usable` holds the indices of the loops that can become circles."""
    active = bm.select_history.active
    if isinstance(active, bmesh.types.BMVert) and loop_of.get(active) in usable:
        return active
    candidates = [v for i in usable for v in loops[i]]
    if isinstance(active, bmesh.types.BMEdge):
        indices = {loop_of.get(v) for v in active.verts}
        if len(indices) == 1 and indices <= usable:
            candidates = loops[indices.pop()]
    return min(candidates, key=lambda v: (round(abs(v.co.x), 5), v.co.y, -v.co.z))


def fixed_vertices(bm, loops, frames):
    """Vertex that stays still in each loop, by loop index."""
    loop_of = {v: i for i, verts in enumerate(loops) for v in verts}
    fixed = {}
    reference = None
    pending = [i for i in range(len(loops)) if frames[i] is not None]
    while len(fixed) < len(pending):
        if not fixed:
            anchor = choose_anchor(bm, loops, loop_of, set(pending))
            start = loop_of[anchor]
            fixed[start] = anchor
            normal, centroid = frames[start]
            reference = in_plane_direction(fixed[start].co - centroid, normal)
        else:
            # A loop no edge reaches: the vertex pointing like the first one.
            start = next(i for i in pending if i not in fixed)
            normal, centroid = frames[start]

            def alignment(vert):
                direction = in_plane_direction(vert.co - centroid, normal)
                return direction.dot(reference) if direction and reference else 0.0

            fixed[start] = max(loops[start], key=alignment)

        # Through the edges between loops, the next loop's vertex stays too.
        queue = [start]
        while queue:
            index = queue.pop(0)
            vert = fixed[index]
            for edge in vert.link_edges:
                other = edge.other_vert(vert)
                other_index = loop_of.get(other)
                if other_index is None or other_index in fixed or frames[other_index] is None:
                    continue
                fixed[other_index] = other
                queue.append(other_index)
    return fixed


def circle_positions(coords, fixed_index, normal, centroid, regular):
    """New position for each vertex, or None when the loop has no size."""
    anchor = coords[fixed_index]
    center = centroid - normal * (centroid - anchor).dot(normal)
    radial = anchor - center
    radius = radial.length
    if radius < EPSILON:
        return None
    u = radial / radius
    w = normal.cross(u)

    count = len(coords)
    positions = [None] * count
    for step in range(count):
        index = (fixed_index + step) % count
        if regular:
            angle = 2.0 * pi * step / count
        else:
            offset = coords[index] - center
            angle = atan2(offset.dot(w), offset.dot(u))
        positions[index] = center + (u * cos(angle) + w * sin(angle)) * radius
    return positions


def wrapped(angle):
    """`angle` brought into [-pi, pi)."""
    return (angle + pi) % (2.0 * pi) - pi


def arc_positions(coords, fixed_index, normal, origin, end_planes, regular):
    """New position for each vertex of an open chain whose ends slide along
    their mirror planes, or None when the chain has no size."""
    anchor = coords[fixed_index]
    center = origin + normal * (anchor - origin).dot(normal)
    radial = anchor - center
    radius = radial.length
    if radius < EPSILON:
        return None
    u = radial / radius
    w = normal.cross(u)

    def angle_of(co):
        offset = co - center
        return atan2(offset.dot(w), offset.dot(u))

    # Angles along the chain without jumps, the fixed vertex at 0.
    angles = [angle_of(coords[0])]
    for co in coords[1:]:
        angles.append(angles[-1] + wrapped(angle_of(co) - angles[-1]))
    shift = angles[fixed_index]
    angles = [angle - shift for angle in angles]

    last = len(coords) - 1
    for end, plane in ((0, end_planes[0]), (last, end_planes[1])):
        if end == fixed_index:
            continue
        # The two places where the circle crosses the plane: take the nearer.
        along = in_plane_direction(plane[0].cross(normal), normal)
        if along is None:
            return None
        crossing = atan2(along.dot(w), along.dot(u))
        angles[end] = min(
            (crossing + k * pi for k in range(-4, 5)), key=lambda a: abs(a - angles[end]))

    if regular:
        for end in (0, last):
            span = end - fixed_index
            for i in range(fixed_index, end, 1 if span > 0 else -1):
                angles[i] = angles[end] * (i - fixed_index) / span
    return [center + (u * cos(a) + w * sin(a)) * radius for a in angles]


class FOFUXO_OT_circle(bpy.types.Operator):
    """Turn the selected edge loops into circles, keeping the active vertex in place and the loops lined up with each other. An open chain whose ends lie on mirror planes is closed through the Mirror and Angle Mirror modifiers"""

    bl_idname = "mesh.fofuxo_circle"
    bl_label = "Circle"
    bl_options = {'REGISTER', 'UNDO'}

    regular: bpy.props.BoolProperty(
        name="Regular",
        description="Space the vertices evenly around each circle, starting from the vertex that stays still",
        default=True,
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        changed = False
        for obj in context.objects_in_mode_unique_data:
            bm = bmesh.from_edit_mesh(obj.data)
            loops = find_loops(bm)
            frames = [loop_frame([v.co.copy() for v in verts]) for verts in loops]
            # Open chains close into a circle through the mirror modifiers.
            ends = [None] * len(loops)
            planes = mirror_planes(obj)
            if planes:
                for verts in find_chains(bm, {v for verts in loops for v in verts}):
                    end_planes = (plane_under(verts[0].co, planes), plane_under(verts[-1].co, planes))
                    if None in end_planes:
                        continue
                    loops.append(verts)
                    frames.append(chain_frame([v.co.copy() for v in verts], *end_planes))
                    ends.append(end_planes)
            if not loops:
                continue
            fixed = fixed_vertices(bm, loops, frames)
            for index, anchor in fixed.items():
                verts = loops[index]
                normal, centroid = frames[index]
                coords = [v.co.copy() for v in verts]
                if ends[index] is None:
                    positions = circle_positions(coords, verts.index(anchor), normal, centroid, self.regular)
                else:
                    positions = arc_positions(
                        coords, verts.index(anchor), normal, centroid, ends[index], self.regular)
                if positions is None:
                    continue
                for vert, position in zip(verts, positions):
                    if vert is not anchor:
                        vert.co = position
                changed = True
            bmesh.update_edit_mesh(obj.data)

        if not changed:
            self.report({'WARNING'}, "Select closed edge loops, or edge chains that end on mirror planes")
            return {'CANCELLED'}
        return {'FINISHED'}


def fitted_center(coords, normal):
    """Centre of the circle that best fits the loop in its plane (algebraic
    least squares), or None when the points are collinear."""
    mean = sum(coords, Vector()) / len(coords)
    u = in_plane_direction(coords[0] - mean, normal)
    if u is None:
        return None
    w = normal.cross(u)
    # Solve x² + y² + D x + E y + F = 0 for D, E, F.
    normal_matrix = Matrix(((0.0,) * 3,) * 3)
    rhs = Vector((0.0, 0.0, 0.0))
    for co in coords:
        offset = co - mean
        x, y = offset.dot(u), offset.dot(w)
        row = Vector((x, y, 1.0))
        normal_matrix += Matrix((row * row.x, row * row.y, row * row.z))
        rhs -= row * (x * x + y * y)
    if abs(normal_matrix.determinant()) < EPSILON:
        return None
    d, e, _f = normal_matrix.inverted() @ rhs
    return mean + u * (-d / 2.0) + w * (-e / 2.0)


class FOFUXO_OT_center_circle(bpy.types.Operator):
    """Move each selected edge loop so the centre of its circle lines up with the 3D cursor or the object's origin on the chosen axes"""

    bl_idname = "mesh.fofuxo_center_circle"
    bl_label = "Center Circle"
    bl_options = {'REGISTER', 'UNDO'}

    target: bpy.props.EnumProperty(
        name="Target",
        items=(
            ('CURSOR', "3D Cursor", "Line the circles up with the 3D cursor"),
            ('ORIGIN', "Origin", "Line the circles up with the object's origin"),
        ),
        default='CURSOR',
    )
    axes: bpy.props.EnumProperty(
        name="Axes",
        description="Axes along which the circles move; the others keep their position",
        items=(
            ('X', "X", "Line up on X"),
            ('Y', "Y", "Line up on Y"),
            ('Z', "Z", "Line up on Z"),
        ),
        options={'ENUM_FLAG'},
        # All three axes would stack every loop of a cylinder on one point.
        default={'X', 'Y'},
    )
    orientation: bpy.props.EnumProperty(
        name="Orientation",
        items=(
            ('GLOBAL', "Global", "Axes of the world"),
            ('LOCAL', "Local", "Axes of the object"),
        ),
        default='GLOBAL',
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.prop(self, "target")
        row = layout.row(heading="Axes", align=True)
        row.prop(self, "axes")
        layout.prop(self, "orientation")

    def execute(self, context):
        mask = Vector([float(axis in self.axes) for axis in "XYZ"])
        moved = False
        for obj in context.objects_in_mode_unique_data:
            matrix = obj.matrix_world
            to_local = matrix.to_3x3().inverted_safe()
            target = context.scene.cursor.location if self.target == 'CURSOR' else matrix.translation
            bm = bmesh.from_edit_mesh(obj.data)
            for verts in find_loops(bm):
                coords = [v.co.copy() for v in verts]
                frame = loop_frame(coords)
                if frame is None:
                    continue
                center = fitted_center(coords, frame[0])
                if center is None:
                    continue
                delta = target - matrix @ center
                # Masked in the chosen space, then moved into mesh coordinates.
                if self.orientation == 'GLOBAL':
                    delta = to_local @ (delta * mask)
                else:
                    delta = (to_local @ delta) * mask
                for vert in verts:
                    vert.co += delta
                moved = True
            bmesh.update_edit_mesh(obj.data)

        if not moved:
            self.report({'WARNING'}, "Select one or more closed edge loops")
            return {'CANCELLED'}
        return {'FINISHED'}


classes = (FOFUXO_OT_circle, FOFUXO_OT_center_circle)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
