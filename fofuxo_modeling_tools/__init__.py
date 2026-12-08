# SPDX-License-Identifier: GPL-3.0-or-later

from . import (
    align_world, angle_mirror, apply_shape_keys, arabesque, circle, clip_2d, lattice_mirror, layers_2d, menu, merge_collection, offset_2d,
    quick_origin, rig_swap, shadow_2d, spherical_bend, weight_fit,
)

# Registration order: operators before the menu that references them.
modules = (
    angle_mirror, merge_collection, spherical_bend, arabesque, offset_2d, shadow_2d, clip_2d, layers_2d,
    lattice_mirror, weight_fit, rig_swap, align_world, circle, apply_shape_keys, quick_origin, menu,
)


def register():
    for module in modules:
        module.register()


def unregister():
    for module in reversed(modules):
        module.unregister()
