import bpy
from bpy.props import BoolProperty
from ..base import LuxCoreNodeMaterial
from ...utils import node as utils_node

# ASWF OpenPBR Surface (https://github.com/AcademySoftwareFoundation/OpenPBR).
# Needs a pyluxcore with the "openpbr" material: https://github.com/zorianpl/LuxCore-OpenPBR
# Layers that can be switched off hide their sockets and are not exported
# (their weight is then 0 in the engine).

SECTIONS = {
    "use_coat": ("Coat Weight", "Coat Color", "Coat Roughness", "Coat IOR", "Coat Darkening"),
    "use_fuzz": ("Fuzz Weight", "Fuzz Color", "Fuzz Roughness"),
    "use_subsurface": ("Subsurface Weight", "Subsurface Color"),
}

# socket name -> engine property name
EXPORT_NAMES = {
    "Base Weight": "baseweight",
    "Base Color": "basecolor",
    "Metalness": "basemetalness",
    "Diffuse Roughness": "basediffuseroughness",
    "Specular Weight": "specularweight",
    "Specular Color": "specularcolor",
    "Specular Roughness": "specularroughness",
    "Anisotropy": "specularanisotropy",
    "Specular IOR": "specularior",
    "Coat Weight": "coatweight",
    "Coat Color": "coatcolor",
    "Coat Roughness": "coatroughness",
    "Coat IOR": "coatior",
    "Coat Darkening": "coatdarkening",
    "Fuzz Weight": "fuzzweight",
    "Fuzz Color": "fuzzcolor",
    "Fuzz Roughness": "fuzzroughness",
    "Subsurface Weight": "subsurfaceweight",
    "Subsurface Color": "subsurfacecolor",
}

THIN_WALLED_DESC = (
    "The surface is a thin sheet without inside (leaves, paper, curtains). "
    "Subsurface then lets light through to the other side"
)


def _socket(node, name):
    # inputs[name] does not find disabled sockets in Blender 5.x
    for s in node.inputs:
        if s.name == name:
            return s
    raise KeyError(name)


def _toggle(prop):
    def update(self, context):
        for name in SECTIONS[prop]:
            _socket(self, name).enabled = getattr(self, prop)
        utils_node.force_viewport_update(self, context)
    return update


class LuxCoreNodeMatOpenPBR(LuxCoreNodeMaterial, bpy.types.Node):
    """OpenPBR Surface material (ASWF standard)"""
    bl_label = "OpenPBR Material"
    bl_width_default = 200

    use_coat: BoolProperty(name="Coat", default=False,
                           description="Clear lacquer layer on top (car paint, varnish)",
                           update=_toggle("use_coat"))
    use_fuzz: BoolProperty(name="Fuzz", default=False,
                           description="Soft dust or fibre layer (velvet, textiles)",
                           update=_toggle("use_fuzz"))
    use_subsurface: BoolProperty(name="Subsurface", default=False,
                                 description="Light scattering inside the material "
                                             "(for now as a soft diffuse lobe)",
                                 update=_toggle("use_subsurface"))
    thin_walled: BoolProperty(name="Thin Walled", default=False,
                              description=THIN_WALLED_DESC,
                              update=utils_node.force_viewport_update)

    def init(self, context):
        # Base
        self.add_input("LuxCoreSocketFloat0to1", "Base Weight", 1)
        self.add_input("LuxCoreSocketColor", "Base Color", [0.8] * 3)
        self.add_input("LuxCoreSocketFloat0to1", "Metalness", 0)
        self.add_input("LuxCoreSocketFloat0to1", "Diffuse Roughness", 0)
        # Specular
        self.add_input("LuxCoreSocketFloat0to1", "Specular Weight", 1)
        self.add_input("LuxCoreSocketColor", "Specular Color", [1] * 3)
        self.add_input("LuxCoreSocketFloat0to1", "Specular Roughness", 0.3)
        self.add_input("LuxCoreSocketFloat0to1", "Anisotropy", 0)
        self.add_input("LuxCoreSocketIOR", "Specular IOR", 1.5)
        # Coat
        self.add_input("LuxCoreSocketFloat0to1", "Coat Weight", 1, enabled=False)
        self.add_input("LuxCoreSocketColor", "Coat Color", [1] * 3, enabled=False)
        self.add_input("LuxCoreSocketFloat0to1", "Coat Roughness", 0, enabled=False)
        self.add_input("LuxCoreSocketIOR", "Coat IOR", 1.6, enabled=False)
        self.add_input("LuxCoreSocketFloat0to1", "Coat Darkening", 1, enabled=False)
        # Fuzz
        self.add_input("LuxCoreSocketFloat0to1", "Fuzz Weight", 1, enabled=False)
        self.add_input("LuxCoreSocketColor", "Fuzz Color", [1] * 3, enabled=False)
        self.add_input("LuxCoreSocketFloat0to1", "Fuzz Roughness", 0.5, enabled=False)
        # Subsurface
        self.add_input("LuxCoreSocketFloat0to1", "Subsurface Weight", 1, enabled=False)
        self.add_input("LuxCoreSocketColor", "Subsurface Color", [0.8] * 3, enabled=False)

        self.add_common_inputs()
        self.outputs.new("LuxCoreSocketMaterial", "Material")

    def draw_buttons(self, context, layout):
        row = layout.row(align=True)
        row.prop(self, "use_coat", toggle=True)
        row.prop(self, "use_fuzz", toggle=True)
        row.prop(self, "use_subsurface", toggle=True)
        layout.prop(self, "thin_walled")

    def sub_export(self, exporter, depsgraph, props, luxcore_name=None, output_socket=None):
        definitions = {"type": "openpbr"}
        skipped = set()
        for prop, names in SECTIONS.items():
            if not getattr(self, prop):
                skipped.update(names)

        for socket_name, key in EXPORT_NAMES.items():
            if socket_name not in skipped:
                definitions[key] = _socket(self, socket_name).export(exporter, depsgraph, props)

        if self.thin_walled:
            definitions["thinwalled"] = True

        self.export_common_inputs(exporter, depsgraph, props, definitions)
        return self.create_props(props, definitions, luxcore_name)
