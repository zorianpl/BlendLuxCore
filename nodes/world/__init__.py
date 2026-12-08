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
    BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty,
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
