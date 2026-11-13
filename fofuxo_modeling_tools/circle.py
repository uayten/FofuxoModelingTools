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
"""

from math import atan2, cos, pi, sin

import bmesh
import bpy
from mathutils import Vector

EPSILON = 1e-9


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


class FOFUXO_OT_circle(bpy.types.Operator):
    """Turn the selected edge loops into circles, keeping the active vertex in place and the loops lined up with each other"""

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
            if not loops:
                continue
            frames = [loop_frame([v.co.copy() for v in verts]) for verts in loops]
            fixed = fixed_vertices(bm, loops, frames)
            for index, anchor in fixed.items():
                verts = loops[index]
                normal, centroid = frames[index]
                positions = circle_positions(
                    [v.co.copy() for v in verts], verts.index(anchor), normal, centroid, self.regular)
                if positions is None:
                    continue
                for vert, position in zip(verts, positions):
                    if vert is not anchor:
                        vert.co = position
                changed = True
            bmesh.update_edit_mesh(obj.data)

        if not changed:
            self.report({'WARNING'}, "Select one or more closed edge loops")
            return {'CANCELLED'}
        return {'FINISHED'}


classes = (FOFUXO_OT_circle,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
