"""
Build a LuxCore world node tree from the settings the world already has.

Used when a world node tree is created (button "New" in the World panel),
when an empty tree is assigned to a world, and when an empty tree is made
in the node editor. Source of the settings:
- the LuxCore World panel (Sky, HDRI, Flat Color), or
- the Cycles world nodes (Background with Color / Environment Texture / Sky Texture),
  when "Use Cycles Settings" is enabled.
The result renders like the world did before (same light types and brightness).
"""
import math

import bpy

from ..utils.errorlog import LuxCoreErrorLog

TREE_TYPE = "luxcore_world_nodes"
# Custom property on the tree: set once the tree was filled, so a tree that the
# user empties on purpose is not filled again
FILLED_FLAG = "blc_world_filled"

# Cycles Sky Texture brightness to LuxCore sky gain (same factor as the Cycles world export)
CYCLES_SKY_GAIN = 0.000014


def tree_is_empty(node_tree):
    return node_tree is not None and len(node_tree.nodes) == 0


def fill_tree(node_tree, world, warn=None):
    """Fill node_tree with nodes that reproduce the world. Returns a list of notes."""
    notes = []

    def note(msg):
        notes.append(msg)
        if warn:
            warn(msg)

    nodes = node_tree.nodes
    output = nodes.new("LuxCoreNodeWorldOutput")
    output.location = (400, 0)

    source = None
    if world is not None:
        if world.luxcore.use_cycles_settings:
            source = _from_cycles(node_tree, world, note)
        else:
            source = _from_luxcore(node_tree, world, note)

    if source is not None:
        node_tree.links.new(source.outputs["World"], output.inputs["World"])

    node_tree[FILLED_FLAG] = True
    return notes


def _exposure_gain(gain, exposure):
    return gain * 2 ** exposure


def _add_adjust(node_tree, source, tint):
    """Adjust node for the tint of the panel (only when it is not white)."""
    if tuple(round(c, 6) for c in tint) == (1, 1, 1):
        return source
    adjust = node_tree.nodes.new("LuxCoreNodeWorldAdjust")
    adjust.location = (source.location.x + 220, source.location.y)
    adjust.tint = tint
    node_tree.links.new(source.outputs["World"], adjust.inputs["World"])
    return adjust


def _copy_image_user(src, dst):
    for prop in ("first_frame", "last_frame", "frame_offset", "pick_random", "seed",
                 "reverse", "wrap_mode"):
        if hasattr(src, prop) and hasattr(dst, prop):
            setattr(dst, prop, getattr(src, prop))


def _from_luxcore(node_tree, world, note):
    lux = world.luxcore
    nodes = node_tree.nodes
    light = lux.light

    if light == "none":
        return None

    if lux.color_mode == "temperature":
        note("Color temperature of the world is not converted, white is used")
        tint = (1, 1, 1)
    else:
        tint = tuple(lux.rgb_gain)

    if light == "sky2":
        source = nodes.new("LuxCoreNodeWorldSky")
        source.turbidity = lux.turbidity
        source.groundalbedo = lux.groundalbedo
        source.ground_enable = lux.ground_enable
        source.ground_color = lux.ground_color
        sun = lux.sun
        gain = _exposure_gain(lux.sun_sky_gain, lux.exposure)
        if sun and sun.data:
            source.sun = sun
            if lux.use_sun_gain_for_sky:
                # The panel takes the brightness of the sky from the sun lamp
                gain = _exposure_gain(sun.data.luxcore.sun_sky_gain, sun.data.luxcore.exposure)
        source.gain = gain
    elif light == "infinite" and lux.image:
        source = nodes.new("LuxCoreNodeWorldHDRI")
        source.image = lux.image
        _copy_image_user(lux.image_user, source.image_user)
        source.rotation = lux.rotation
        source.gain = _exposure_gain(lux.gain, lux.exposure)
        source.gamma = lux.gamma
        source.sampleupperhemisphereonly = lux.sampleupperhemisphereonly
    else:
        # Flat Color, or HDRI without an image (the panel then uses the tint as a flat color)
        source = nodes.new("LuxCoreNodeWorldColor")
        source.color = tint
        source.gain = _exposure_gain(lux.gain, lux.exposure)
        tint = (1, 1, 1)
        if light == "infinite":
            note("HDRI without an image: a Flat Color node is used")

    source.location = (0, 0)
    return _add_adjust(node_tree, source, tint)


def _linked_node(socket):
    if socket.is_linked and socket.links:
        return socket.links[0].from_node
    return None


def _from_cycles(node_tree, world, note):
    nodes = node_tree.nodes
    tree = world.node_tree
    output = tree.get_output_node("CYCLES") if tree else None
    surface = _linked_node(output.inputs["Surface"]) if output else None

    if surface is None:
        source = nodes.new("LuxCoreNodeWorldColor")
        source.color = tuple(world.color)
        source.gain = 1
        source.location = (0, 0)
        return source

    if surface.bl_idname != "ShaderNodeBackground":
        note("Cycles node %s is not converted, a grey world is used" % surface.bl_idname)
        source = nodes.new("LuxCoreNodeWorldColor")
        source.location = (0, 0)
        return source

    strength = surface.inputs["Strength"].default_value
    color_socket = surface.inputs["Color"]
    color_node = _linked_node(color_socket)

    if color_node is None:
        source = nodes.new("LuxCoreNodeWorldColor")
        source.color = tuple(color_socket.default_value)[:3]
        source.gain = strength
    elif color_node.bl_idname == "ShaderNodeRGB":
        source = nodes.new("LuxCoreNodeWorldColor")
        source.color = tuple(color_node.outputs[0].default_value)[:3]
        source.gain = strength
    elif color_node.bl_idname == "ShaderNodeTexEnvironment":
        source = nodes.new("LuxCoreNodeWorldHDRI")
        image = color_node.image
        source.gain = strength
        if image:
            source.image = image
            source.gamma = 2.2 if image.colorspace_settings.name == "sRGB" else 1
        else:
            note("Environment Texture without an image")
        source.rotation = _cycles_mapping_z(color_node, note)
    elif color_node.bl_idname == "ShaderNodeTexSky":
        source = _cycles_sky(nodes, color_node, strength, note)
    else:
        note("Cycles node %s is not converted, its color is not used" % color_node.bl_idname)
        source = nodes.new("LuxCoreNodeWorldColor")
        source.gain = strength

    source.location = (0, 0)
    return source


def _cycles_mapping_z(env_node, note):
    """Z rotation for the HDRI node from a Mapping node in front of the Environment Texture."""
    mapping = _linked_node(env_node.inputs["Vector"])
    if mapping is None:
        return 0.0
    if mapping.bl_idname != "ShaderNodeMapping":
        note("Node %s in front of the Environment Texture is not converted" % mapping.bl_idname)
        return 0.0
    rot = mapping.inputs["Rotation"].default_value
    if abs(rot[0]) > 1e-4 or abs(rot[1]) > 1e-4:
        note("Mapping: only the Z rotation is converted")
    # The HDRI node mirrors the image like Cycles; a POINT mapping turns the lookup
    # direction, so the image turns the other way
    z = rot[2]
    return z if mapping.vector_type == "TEXTURE" else -z


def _cycles_sky(nodes, sky, strength, note):
    sky_type = sky.sky_type
    if sky_type in {"PREETHAM", "HOSEK_WILKIE"}:
        source = nodes.new("LuxCoreNodeWorldSky")
        source.turbidity = sky.turbidity
        source.groundalbedo = (sky.ground_albedo,) * 3
        source.gain = strength * CYCLES_SKY_GAIN
        note("Cycles Sky direction is not converted: pick a Sun lamp in the Sky node")
        return source

    # Nishita / single / multiple scattering: physical sky with a sun disc -> Prague Sky
    source = nodes.new("LuxCoreNodeWorldPragueSky")
    source.elevation = sky.sun_elevation
    # Cycles: sun direction = (-cos e sin r, cos e cos r, sin e); Prague node: (cos e sin a, ...)
    source.azimuth = -sky.sun_rotation
    source.altitude = min(15000.0, max(0.0, getattr(sky, "altitude", 0.0)))
    source.sun_enable = getattr(sky, "sun_disc", True)
    source.gain = source.gain * strength
    note("Cycles physical sky converted to Prague Sky (check brightness)")
    return source


def fill_empty_world_trees(scene):
    """Fill world node trees that were just made empty in the node editor."""
    world = scene.world if scene else None
    for node_tree in bpy.data.node_groups:
        if (node_tree.bl_idname == TREE_TYPE and not node_tree.library
                and len(node_tree.nodes) == 0 and not node_tree.get(FILLED_FLAG)):
            try:
                fill_tree(node_tree, world)
            except Exception as error:
                node_tree[FILLED_FLAG] = True
                LuxCoreErrorLog.add_warning('World node tree "%s": %s' % (node_tree.name, error))
