"""
World node tree (LuxCore World Nodes).

LuxCore does not evaluate node trees on the world, so this tree is translated at
export time into one or more LuxCore environment lights (infinite, sky2,
constantinfinite). The "World Split" node gives each light a role (camera /
diffuse / glossy / specular), which needs a pyluxcore built with the world split
patch (visibility.camera/diffuse/glossy/specular.enable). Image adjustments that
LuxCore can not do itself (saturation) are baked into a cached copy of the HDRI.

Export entry point: export/world_nodes.py
"""
import bpy
import nodeitems_utils
from bpy.props import (
    BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty,
    PointerProperty,
)
from bpy.utils import register_class, unregister_class
from nodeitems_utils import NodeCategory, NodeItem

from ... import icons
from ...properties.image_user import LuxCoreImageUser
from ..output import LuxCoreNodeOutput, update_active
from ..base import LuxCoreNodeTree, LuxCoreNode

TREE_TYPE = "luxcore_world_nodes"

# Roles: which rays see a light. Index order used everywhere in this module.
CAMERA, DIFFUSE, GLOSSY, SPECULAR = range(4)
ALL_ROLES = (True, True, True, True)


def force_update(self, context):
    """Tag the world(s) using this tree, so viewport render and previews update."""
    tree = self.id_data
    for world in bpy.data.worlds:
        if world.luxcore.node_tree is tree:
            world.update_tag()


# ------------------------------------------------------------------------------
# Tree, socket
# ------------------------------------------------------------------------------

class LuxCoreWorldNodeTree(bpy.types.NodeTree, LuxCoreNodeTree):
    bl_idname = TREE_TYPE
    bl_label = "LuxCore World Nodes"
    bl_icon = icons.WORLD

    def update(self):
        super().update()
        # Links changed: re-export the worlds that use this tree
        for world in bpy.data.worlds:
            if world.luxcore.node_tree is self:
                world.update_tag()


class LuxCoreSocketWorld(bpy.types.NodeSocket):
    """Environment light(s)"""
    bl_label = "World"
    color = (0.35, 0.65, 0.95, 1.0)

    def draw(self, context, layout, node, text):
        layout.label(text=text)

    def draw_color(self, context, node):
        return self.color

    @classmethod
    def draw_color_simple(cls):
        return cls.color

    def layers(self, ctx, roles):
        """Layers of the node linked to this input (empty list if unlinked)."""
        if not self.is_linked:
            return []
        link = self.links[0]
        if not link.is_valid or link.is_muted:
            return []
        return link.from_node.world_layers(ctx, roles)


# ------------------------------------------------------------------------------
# Nodes
# ------------------------------------------------------------------------------

class LuxCoreWorldNode(LuxCoreNode):
    @classmethod
    def poll(cls, tree):
        return tree.bl_idname == TREE_TYPE

    def world_layers(self, ctx, roles):
        """Return a list of Layer objects (see export/world_nodes.py)."""
        raise NotImplementedError()


class LuxCoreNodeWorldHDRI(bpy.types.Node, LuxCoreWorldNode):
    """High dynamic range image around the scene"""
    bl_label = "HDRI"
    bl_width_default = 220

    def update_image(self, context):
        self.image_user.update(self.image)
        force_update(self, context)

    image: PointerProperty(name="Image", type=bpy.types.Image, update=update_image)
    image_user: PointerProperty(type=LuxCoreImageUser)
    rotation: FloatProperty(name="Z Rotation", default=0, subtype="ANGLE", unit="ROTATION",
                            update=force_update)
    gain: FloatProperty(name="Gain", default=1, min=0, precision=4, update=force_update,
                        description="Brightness multiplier")
    gamma: FloatProperty(name="Gamma", default=1, min=0, update=force_update,
                         description="Gamma of the image (1 for HDR/EXR files)")
    sampleupperhemisphereonly: BoolProperty(name="Sample Upper Hemisphere Only", default=False,
                                            update=force_update)

    def init(self, context):
        self.outputs.new("LuxCoreSocketWorld", "World")

    def draw_buttons(self, context, layout):
        layout.template_ID(self, "image", open="image.open")
        col = layout.column(align=True)
        col.prop(self, "gain")
        col.prop(self, "rotation")
        col.prop(self, "gamma")
        layout.prop(self, "sampleupperhemisphereonly")

    def world_layers(self, ctx, roles):
        return [ctx.layer_hdri(self, roles)]


class LuxCoreNodeWorldColor(bpy.types.Node, LuxCoreWorldNode):
    """Flat color around the scene"""
    bl_label = "Flat Color"
    bl_width_default = 160

    color: FloatVectorProperty(name="Color", default=(0.05, 0.05, 0.05), min=0, soft_max=1,
                               subtype="COLOR", update=force_update)
    gain: FloatProperty(name="Gain", default=1, min=0, precision=4, update=force_update)

    def init(self, context):
        self.outputs.new("LuxCoreSocketWorld", "World")

    def draw_buttons(self, context, layout):
        layout.prop(self, "color", text="")
        layout.prop(self, "gain")

    def world_layers(self, ctx, roles):
        return [ctx.layer_color(self, roles)]


class LuxCoreNodeWorldSky(bpy.types.Node, LuxCoreWorldNode):
    """Hosek and Wilkie sky (optionally driven by a sun lamp)"""
    bl_label = "Sky"
    bl_width_default = 200

    def poll_sun(self, obj):
        return obj.type == "LIGHT" and obj.data and obj.data.type == "SUN"

    sun: PointerProperty(name="Sun", type=bpy.types.Object, poll=poll_sun, update=force_update,
                         description="Use the direction and turbidity of this sun")
    gain: FloatProperty(name="Gain", default=0.00002, min=0, precision=6, step=0.00001,
                        update=force_update)
    turbidity: FloatProperty(name="Turbidity", default=2.2, min=0, max=30, update=force_update)
    groundalbedo: FloatVectorProperty(name="Ground Albedo", default=(0.5, 0.5, 0.5), min=0, max=1,
                                      subtype="COLOR", update=force_update)
    ground_enable: BoolProperty(name="Use Ground Color", default=False, update=force_update)
    ground_color: FloatVectorProperty(name="Ground Color", default=(0.5, 0.5, 0.5), min=0, max=1,
                                      subtype="COLOR", update=force_update)

    def init(self, context):
        self.outputs.new("LuxCoreSocketWorld", "World")

    def draw_buttons(self, context, layout):
        layout.prop(self, "sun")
        col = layout.column(align=True)
        col.prop(self, "gain")
        if not self.sun:
            col.prop(self, "turbidity")
        layout.prop(self, "groundalbedo")
        layout.prop(self, "ground_enable")
        if self.ground_enable:
            layout.prop(self, "ground_color")

    def world_layers(self, ctx, roles):
        return [ctx.layer_sky(self, roles)]


class LuxCoreNodeWorldPragueSky(bpy.types.Node, LuxCoreWorldNode):
    """Prague Sky Model (Wilkie 2021): sky dome and sun disc, driven by a sun lamp.
    Needs a pyluxcore with the sky3/sun3 lights and the SkyModelDataset.dat file
    (path in the add-on preferences)"""
    bl_label = "Prague Sky"
    bl_width_default = 220

    def poll_sun(self, obj):
        return obj.type == "LIGHT" and obj.data and obj.data.type == "SUN"

    sun: PointerProperty(name="Sun", type=bpy.types.Object, poll=poll_sun, update=force_update,
                         description="Direction of the sun (rotate this lamp in the viewport). "
                                     "The lamp itself is not rendered when Sun Disc is enabled")
    elevation: FloatProperty(name="Elevation", default=0.6981, min=-0.1745, max=1.5708,
                             subtype="ANGLE", update=force_update,
                             description="Sun height above the horizon (used without a sun lamp)")
    azimuth: FloatProperty(name="Azimuth", default=0, subtype="ANGLE", update=force_update,
                           description="Sun direction around the Z axis, 0 = +Y (used without a sun lamp)")
    gain: FloatProperty(name="Gain", default=0.00002, min=0, precision=6, step=0.00001,
                        update=force_update)
    visibility: FloatProperty(name="Visibility (km)", default=100, min=20, max=131.8,
                              update=force_update,
                              description="Horizontal visibility: low = hazy, high = clear air")
    altitude: FloatProperty(name="Altitude (m)", default=0, min=0, max=15000, update=force_update,
                            description="Height of the observer above sea level")
    groundalbedo: FloatProperty(name="Ground Albedo", default=0.3, min=0, max=1, update=force_update,
                                description="Brightness of the ground as seen by the atmosphere model")
    ground_enable: BoolProperty(name="Use Ground Color", default=True, update=force_update,
                                description="The Prague model is black below the horizon: "
                                            "show this color there instead")
    ground_color: FloatVectorProperty(name="Ground Color", default=(0.35, 0.33, 0.3), min=0, max=1,
                                      subtype="COLOR", update=force_update)
    sun_enable: BoolProperty(name="Sun Disc", default=True, update=force_update,
                             description="Add the sun (direct light and visible disc)")
    sun_gain: FloatProperty(name="Sun Strength", default=1, min=0, soft_max=4, update=force_update,
                            description="Multiplier of the sun on top of Gain")
    sun_relsize: FloatProperty(name="Sun Size", default=1, min=1, soft_max=50, update=force_update,
                               description="1 = real sun disc; larger = softer shadows")
    clouds_enable: BoolProperty(name="Clouds", default=False, update=force_update,
                                description="Procedural clouds, baked into the sky (background, "
                                            "reflections and lighting) and dimming the sun")
    clouds_coverage: FloatProperty(name="Coverage", default=0.4, min=0, max=1, update=force_update,
                                   description="How much of the sky is covered")
    clouds_density: FloatProperty(name="Density", default=1, min=0, soft_max=3, update=force_update,
                                  description="Lower = thinner, brighter clouds; higher = darker bottoms")
    clouds_height: FloatProperty(name="Height (m)", default=1500, min=50, soft_max=8000,
                                 update=force_update, description="Cloud base above the observer")
    clouds_thickness: FloatProperty(name="Thickness (m)", default=1800, min=100, soft_max=8000,
                                    update=force_update)
    clouds_scale: FloatProperty(name="Size", default=1, min=0.05, soft_max=5, update=force_update,
                                description="Size of the clouds (1 = typical cumulus)")
    clouds_detail: FloatProperty(name="Detail", default=0.5, min=0, max=1, update=force_update,
                                 description="Erosion of the cloud edges")
    clouds_seed: IntProperty(name="Seed", default=0, min=0, update=force_update,
                             description="Another random cloud field")
    clouds_offset: FloatVectorProperty(name="Position (km)", default=(0, 0), size=2,
                                       update=force_update, description="Move the cloud field")
    clouds_sunshadow: BoolProperty(name="Clouds Block Sun", default=True, update=force_update,
                                   description="The sun gets weaker when a cloud is in front of it")
    resolution: EnumProperty(name="Resolution", default="2048", update=force_update,
                             items=[("2048", "2048 x 1024", "About 25 MB on the GPU"),
                                    ("4096", "4096 x 2048", "Sharper sky in the background, about 100 MB")],
                             description="Size of the baked sky map")

    def init(self, context):
        self.outputs.new("LuxCoreSocketWorld", "World")

    def draw_buttons(self, context, layout):
        layout.prop(self, "sun")
        if not self.sun:
            col = layout.column(align=True)
            col.prop(self, "elevation")
            col.prop(self, "azimuth")
        layout.prop(self, "gain")
        col = layout.column(align=True)
        col.prop(self, "visibility")
        col.prop(self, "altitude")
        col.prop(self, "groundalbedo", slider=True)
        layout.prop(self, "ground_enable")
        if self.ground_enable:
            layout.prop(self, "ground_color")
        layout.prop(self, "sun_enable")
        if self.sun_enable:
            col = layout.column(align=True)
            col.prop(self, "sun_gain")
            col.prop(self, "sun_relsize")
        layout.prop(self, "clouds_enable")
        if self.clouds_enable:
            col = layout.column(align=True)
            col.prop(self, "clouds_coverage", slider=True)
            col.prop(self, "clouds_density")
            col.prop(self, "clouds_scale")
            col.prop(self, "clouds_detail", slider=True)
            col = layout.column(align=True)
            col.prop(self, "clouds_height")
            col.prop(self, "clouds_thickness")
            layout.prop(self, "clouds_offset")
            row = layout.row()
            row.prop(self, "clouds_seed")
            layout.prop(self, "clouds_sunshadow")
        layout.prop(self, "resolution", text="")

    def world_layers(self, ctx, roles):
        return ctx.layers_prague(self, roles)


class LuxCoreNodeWorldAdjust(bpy.types.Node, LuxCoreWorldNode):
    """Change saturation, exposure and tint of the connected world"""
    bl_label = "Adjust"
    bl_width_default = 180

    saturation: FloatProperty(name="Saturation", default=1, min=0, soft_max=2, update=force_update,
                              description="0 = grey, 1 = unchanged. For HDRIs a cached copy of "
                                          "the image is written (LuxCore can not do this itself)")
    exposure: FloatProperty(name="Exposure", default=0, soft_min=-10, soft_max=10, precision=2,
                            update=force_update, description="Power-of-2 step multiplier")
    tint: FloatVectorProperty(name="Tint", default=(1, 1, 1), min=0, max=1, subtype="COLOR",
                              update=force_update)

    def init(self, context):
        self.inputs.new("LuxCoreSocketWorld", "World")
        self.outputs.new("LuxCoreSocketWorld", "World")

    def draw_buttons(self, context, layout):
        col = layout.column(align=True)
        col.prop(self, "saturation", slider=True)
        col.prop(self, "exposure")
        layout.prop(self, "tint")

    def world_layers(self, ctx, roles):
        return [ctx.adjust(layer, self) for layer in self.inputs["World"].layers(ctx, roles)]


GLOSSY_ITEMS = [
    ("LIGHTING", "Lighting", "Blurry (glossy) reflections use the Lighting input"),
    ("REFLECTIONS", "Reflections", "Blurry (glossy) reflections use the Reflections input"),
]


class LuxCoreNodeWorldSplit(bpy.types.Node, LuxCoreWorldNode):
    """
    Use different worlds for the camera background, the lighting and the reflections
    (like the Light Path node in Cycles). An empty input uses the Lighting input.
    Needs a pyluxcore with the world split patch
    """
    bl_label = "World Split"
    bl_width_default = 200

    glossy: EnumProperty(name="Glossy", items=GLOSSY_ITEMS, default="LIGHTING", update=force_update,
                         description="Which input blurry (glossy) reflections use. Sharp reflections "
                                     "(mirror, glass) always use Reflections")

    def init(self, context):
        self.inputs.new("LuxCoreSocketWorld", "Background")
        self.inputs.new("LuxCoreSocketWorld", "Lighting")
        self.inputs.new("LuxCoreSocketWorld", "Reflections")
        self.outputs.new("LuxCoreSocketWorld", "World")

    def draw_buttons(self, context, layout):
        layout.prop(self, "glossy")
        if not ctx_supports_split():
            layout.label(text="Needs pyluxcore with world split", icon=icons.WARNING)

    def world_layers(self, ctx, roles):
        glossy_to_lighting = self.glossy == "LIGHTING"
        # Roles that each input gets
        wanted = {
            "Background": (True, False, False, False),
            "Lighting": (False, True, glossy_to_lighting, False),
            "Reflections": (False, False, not glossy_to_lighting, True),
        }
        lighting = self.inputs["Lighting"]
        layers = []
        for name, sub_roles in wanted.items():
            socket = self.inputs[name]
            if not socket.is_linked:
                socket = lighting
            combined = tuple(a and b for a, b in zip(roles, sub_roles))
            if any(combined):
                layers += socket.layers(ctx, combined)
        return layers


class LuxCoreNodeWorldOutput(bpy.types.Node, LuxCoreNodeOutput):
    """World output. This is where the export starts (if the output is active)"""
    bl_label = "World Output"
    bl_width_default = 160

    enable_update_callback: BoolProperty(default=False)
    active: BoolProperty(name="Active", default=True, update=update_active)

    @classmethod
    def poll(cls, tree):
        return tree.bl_idname == TREE_TYPE

    def init(self, context):
        self.inputs.new("LuxCoreSocketWorld", "World")
        super().init(context)

    def world_layers(self, ctx):
        return self.inputs["World"].layers(ctx, ALL_ROLES)


def ctx_supports_split():
    from ...export.world_nodes import pyluxcore_supports_world_split
    return pyluxcore_supports_world_split()


# ------------------------------------------------------------------------------
# Menu (Shift+A)
# ------------------------------------------------------------------------------

class LuxCoreNodeCategoryWorld(NodeCategory):
    @classmethod
    def poll(cls, context):
        return context.space_data.tree_type == TREE_TYPE


luxcore_node_categories_world = [
    LuxCoreNodeCategoryWorld("LUXCORE_WORLD_INPUT", "Input", items=[
        NodeItem("LuxCoreNodeWorldHDRI", label="HDRI"),
        NodeItem("LuxCoreNodeWorldSky", label="Sky"),
        NodeItem("LuxCoreNodeWorldPragueSky", label="Prague Sky"),
        NodeItem("LuxCoreNodeWorldColor", label="Flat Color"),
    ]),
    LuxCoreNodeCategoryWorld("LUXCORE_WORLD_UTILS", "Utils", items=[
        NodeItem("LuxCoreNodeWorldAdjust", label="Adjust"),
        NodeItem("LuxCoreNodeWorldSplit", label="World Split"),
    ]),
    LuxCoreNodeCategoryWorld("LUXCORE_WORLD_OUTPUT", "Output", items=[
        NodeItem("LuxCoreNodeWorldOutput", label="World Output"),
    ]),
    LuxCoreNodeCategoryWorld("LUXCORE_WORLD_LAYOUT", "Layout", items=[
        NodeItem("NodeFrame", label="Frame"),
        NodeItem("NodeReroute", label="Reroute"),
    ]),
]


classes = (
    LuxCoreWorldNodeTree,
    LuxCoreSocketWorld,
    LuxCoreNodeWorldHDRI,
    LuxCoreNodeWorldColor,
    LuxCoreNodeWorldSky,
    LuxCoreNodeWorldPragueSky,
    LuxCoreNodeWorldAdjust,
    LuxCoreNodeWorldSplit,
    LuxCoreNodeWorldOutput,
)


def register():
    nodeitems_utils.register_node_categories("LUXCORE_WORLD_TREE", luxcore_node_categories_world)
    for cls in classes:
        register_class(cls)


def unregister():
    nodeitems_utils.unregister_node_categories("LUXCORE_WORLD_TREE")
    for cls in reversed(classes):
        unregister_class(cls)
