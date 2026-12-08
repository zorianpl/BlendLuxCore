"""
Export of the LuxCore world node tree (nodes/world) into environment lights.

Every node returns "layers". A layer is one future LuxCore light: its definitions
(type, file, gain, ...), the roles that see it (camera, diffuse, glossy,
specular) and an optional saturation that has to be baked into a copy of the
image. Layers with the same content are merged (their roles are OR-ed), so the
common case "Background and Reflections use the same HDRI" becomes one light.
"""
import hashlib
import math
import os
import tempfile
import types

import bpy
import pyluxcore
from mathutils import Matrix

from .. import utils
from ..utils.errorlog import LuxCoreErrorLog
from ..utils.node import get_active_output

ROLE_PROPS = (
    "visibility.camera.enable",
    "visibility.diffuse.enable",
    "visibility.glossy.enable",
    "visibility.specular.enable",
)
ALL_ROLES = (True, True, True, True)
LUMINANCE = (0.2126, 0.7152, 0.0722)
MISSING_IMAGE_COLOR = [1, 0, 1]

_supports_split = None


def pyluxcore_supports_world_split():
    """True if pyluxcore knows the world split light properties (own build with the patch)."""
    global _supports_split
    if _supports_split is None:
        try:
            scene = pyluxcore.Scene()
            props = pyluxcore.Properties()
            props.Set(pyluxcore.Property("scene.lights.__blc_test.type", "constantinfinite"))
            props.Set(pyluxcore.Property("scene.lights.__blc_test.visibility.camera.enable", False))
            scene.Parse(props)
            _supports_split = scene.ToProperties().IsDefined(
                "scene.lights.__blc_test.visibility.camera.enable")
        except Exception as error:
            print("[BLC] World split check failed:", error)
            _supports_split = False
    return _supports_split


class Layer:
    def __init__(self, definitions, roles, saturation=1.0):
        self.definitions = definitions
        self.roles = tuple(roles)
        self.saturation = saturation

    def key(self):
        return repr(sorted(self.definitions.items())) + "|%.6f" % self.saturation


class Context:
    def __init__(self, exporter, scene, world):
        self.exporter = exporter
        self.scene = scene
        self.world = world

    def warn(self, node, msg):
        LuxCoreErrorLog.add_warning('World "%s", node "%s": %s' % (self.world.name, node.name, msg))

    def layer_hdri(self, node, roles):
        definitions = {"gain": [node.gain] * 3}
        if node.image is None:
            self.warn(node, "No image")
            definitions.update({"type": "constantinfinite", "color": MISSING_IMAGE_COLOR})
            return Layer(definitions, roles)

        # Same conversion as the HDRI in the world panel (light._convert_infinite)
        from . import light
        shim = types.SimpleNamespace(luxcore=node, name=node.name)
        light._convert_infinite(definitions, shim, self.scene, Matrix.Rotation(node.rotation, 4, "Z"))
        return Layer(definitions, roles)

    def layer_color(self, node, roles):
        definitions = {
            "type": "constantinfinite",
            "color": list(node.color),
            "gain": [node.gain] * 3,
        }
        return Layer(definitions, roles)

    def layer_sky(self, node, roles):
        from . import light
        definitions = {
            "type": "sky2",
            "gain": [node.gain] * 3,
            "ground.enable": node.ground_enable,
            "ground.color": list(node.ground_color),
            "groundalbedo": list(node.groundalbedo),
        }
        if node.sun and node.sun.data:
            definitions["turbidity"] = node.sun.data.luxcore.turbidity
            definitions["dir"] = light._calc_sun_dir(node.sun.matrix_world)
        else:
            definitions["turbidity"] = node.turbidity
        return Layer(definitions, roles)

    def layers_prague(self, node, roles):
        from . import light
        if not pyluxcore_supports_prague():
            self.warn(node, "Prague Sky needs a pyluxcore with the sky3/sun3 lights")
            return []
        dataset = prague_dataset_path()
        if not dataset:
            self.warn(node, "Prague Sky dataset not found, set it in the add-on preferences")
            return []

        if node.sun:
            sun_dir = light._calc_sun_dir(node.sun.matrix_world)
        else:
            e, a = node.elevation, node.azimuth
            sun_dir = [math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)]

        common = {
            "dir": sun_dir,
            "dataset": dataset,
            "visibility": node.visibility,
            "altitude": node.altitude,
            "groundalbedo": node.groundalbedo,
        }
        if node.clouds_enable:
            common.update({
                "clouds.enable": True,
                "clouds.coverage": node.clouds_coverage,
                "clouds.density": node.clouds_density,
                "clouds.height": node.clouds_height,
                "clouds.thickness": node.clouds_thickness,
                "clouds.scale": node.clouds_scale,
                "clouds.detail": node.clouds_detail,
                "clouds.seed": node.clouds_seed,
                "clouds.offset": [node.clouds_offset[0] * 1000, node.clouds_offset[1] * 1000],
                "clouds.sunshadow": node.clouds_sunshadow,
            })
        width = int(node.resolution)
        sky = dict(common, **{
            "type": "sky3",
            "gain": [node.gain] * 3,
            "ground.enable": node.ground_enable,
            "ground.color": list(node.ground_color),
            "envmap.width": width,
            "envmap.height": width // 2,
        })
        layers = [Layer(sky, roles)]
        if node.sun_enable:
            sun = dict(common, **{
                "type": "sun3",
                "gain": [node.gain * node.sun_gain] * 3,
                "relsize": node.sun_relsize,
            })
            layers.append(Layer(sun, roles))
        return layers

    def adjust(self, layer, node):
        definitions = dict(layer.definitions)
        factor = 2 ** node.exposure
        definitions["gain"] = [g * factor * t for g, t in zip(definitions["gain"], node.tint)]
        saturation = layer.saturation

        if node.saturation != 1:
            light_type = definitions["type"]
            if light_type == "constantinfinite":
                definitions["color"] = _saturate_color(definitions["color"], node.saturation)
            elif light_type == "infinite":
                saturation *= node.saturation
            else:
                self.warn(node, "Saturation is not supported on %s, ignored" % light_type)

        return Layer(definitions, layer.roles, saturation)


_supports_prague = None


def pyluxcore_supports_prague():
    """True if pyluxcore knows the sky3/sun3 lights (Prague Sky Model)."""
    global _supports_prague
    if _supports_prague is None:
        _supports_prague = "SKY3" in _light_type_names()
    return _supports_prague


def _light_type_names():
    # The light type list is not exposed: an unknown type raises "Unknown light type"
    # while a known one complains about its own parameters (here the missing dataset)
    try:
        scene = pyluxcore.Scene()
        props = pyluxcore.Properties()
        props.Set(pyluxcore.Property("scene.lights.__blc_test.type", "sky3"))
        props.Set(pyluxcore.Property("scene.lights.__blc_test.dataset", "__blc_missing__.dat"))
        scene.Parse(props)
        return {"SKY3"}
    except Exception as error:
        return set() if "Unknown light type" in str(error) else {"SKY3"}


def prague_dataset_path():
    """Absolute path of the Prague dataset from the add-on preferences, or "" if the file is missing."""
    prefs = utils.get_addon_preferences(bpy.context)
    dataset = bpy.path.abspath(prefs.prague_dataset) if prefs.prague_dataset else ""
    if dataset and os.path.isfile(dataset):
        return dataset
    # Automatically downloaded copy (utils/prague_dataset.py)
    from ..utils import prague_dataset
    return prague_dataset.downloaded_path()


def prague_sun_objects(world):
    """Sun lamps that a Prague Sky node with Sun Disc uses: they are not exported as lights.

    When Prague cannot be exported (old pyluxcore, no dataset) the lamp stays a normal sun,
    so the scene is not left without light.
    """
    if not world:
        return set()
    if not pyluxcore_supports_prague() or not prague_dataset_path():
        return set()
    world = world.original
    tree = world.luxcore.node_tree
    if not tree or world.luxcore.use_cycles_settings:
        return set()
    return {node.sun.original for node in tree.nodes
            if node.bl_idname == "LuxCoreNodeWorldPragueSky" and node.sun
            and node.sun_enable and not node.mute}


def _saturate_color(color, saturation):
    lum = sum(c * w for c, w in zip(color, LUMINANCE))
    return [max(0.0, lum + saturation * (c - lum)) for c in color]


def _baked_file(src, saturation, gamma):
    """Return a cached linear copy of src with the given saturation (written once)."""
    stat = os.stat(src)
    key = "%s|%d|%d|%.6f|%.4f" % (os.path.abspath(src), stat.st_mtime_ns, stat.st_size, saturation, gamma)
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
    folder = os.path.join(tempfile.gettempdir(), "blendluxcore_world")
    os.makedirs(folder, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = os.path.join(folder, "%s_sat%03d_%s.exr" % (stem, round(saturation * 100), digest))
    if os.path.exists(dst):
        return dst

    import numpy as np
    import OpenImageIO as oiio

    inp = oiio.ImageInput.open(src)
    if inp is None:
        raise OSError("Can not read image: " + src)
    spec = inp.spec()
    pixels = inp.read_image(0, 0, 0, min(spec.nchannels, 3), "float")
    inp.close()
    if pixels is None:
        raise OSError("Can not read image: " + src)
    pixels = np.asarray(pixels, dtype=np.float32).reshape(spec.height, spec.width, -1)
    if pixels.shape[2] == 1:
        pixels = np.repeat(pixels, 3, axis=2)
    if gamma != 1:
        # Same as LuxCore does with the gamma property: make the values linear
        pixels = np.power(np.maximum(pixels[..., :3], 0), gamma)

    lum = (pixels[..., :3] @ np.array(LUMINANCE, dtype=np.float32))[..., None]
    result = np.maximum(lum + saturation * (pixels[..., :3] - lum), 0).astype(np.float32)

    tmp = dst + ".tmp.exr"
    out = oiio.ImageOutput.create(tmp)
    out_spec = oiio.ImageSpec(spec.width, spec.height, 3, "half")
    out_spec.attribute("compression", "zip")
    out.open(tmp, out_spec)
    out.write_image(np.ascontiguousarray(result))
    out.close()
    os.replace(tmp, dst)
    print("[BLC] World: wrote %s (saturation %.3f)" % (dst, saturation))
    return dst


def _merge(layers):
    merged = {}
    for layer in layers:
        key = layer.key()
        if key in merged:
            old = merged[key]
            old.roles = tuple(a or b for a, b in zip(old.roles, layer.roles))
        else:
            merged[key] = Layer(dict(layer.definitions), layer.roles, layer.saturation)
    return list(merged.values())


def convert(exporter, scene, world, is_viewport_render, base_name):
    """Return (props, list of light names) for world.luxcore.node_tree."""
    from . import light

    props = pyluxcore.Properties()
    node_tree = world.luxcore.node_tree
    output = get_active_output(node_tree)
    if output is None:
        LuxCoreErrorLog.add_warning('World node tree "%s": no active output node' % node_tree.name)
        return props, []

    ctx = Context(exporter, scene, world)
    layers = _merge(output.world_layers(ctx))
    layers = [l for l in layers if any(l.roles) and any(g > 0 for g in l.definitions.get("gain", [1]))]

    if any(l.roles != ALL_ROLES for l in layers) and not pyluxcore_supports_world_split():
        LuxCoreErrorLog.add_warning(
            'World "%s": World Split needs a pyluxcore with the world split patch. '
            'Only the Lighting input is used' % world.name)
        lighting = [l for l in layers if l.roles[1]]
        for l in lighting:
            l.roles = ALL_ROLES
        layers = _merge(lighting)

    _, importance, lightgroup_id = light._convert_common_props(exporter, scene, world)
    names = []
    for index, layer in enumerate(layers):
        definitions = dict(layer.definitions)

        if layer.saturation != 1 and definitions["type"] == "infinite":
            try:
                definitions["file"] = _baked_file(definitions["file"], layer.saturation,
                                                  definitions.get("gamma", 1))
                # The copy is linear (written from float pixels)
                definitions["gamma"] = 1
            except Exception as error:
                LuxCoreErrorLog.add_warning('World "%s": saturation failed: %s' % (world.name, error))

        definitions["importance"] = importance
        definitions["id"] = lightgroup_id
        # Ray Visibility panel of the world (indirect diffuse/glossy/specular) applies to the nodes too
        light._indirect_light_visibility(definitions, world)
        if layer.roles != ALL_ROLES:
            for prop, visible in zip(ROLE_PROPS, layer.roles):
                definitions[prop] = visible

        if not is_viewport_render and definitions["type"] in light.TYPES_SUPPORTING_ENVLIGHTCACHE:
            light._envlightcache(definitions, world, scene, is_viewport_render)

        name = base_name if index == 0 else "%s%d" % (base_name, index)
        props.Set(utils.luxutils.create_props("scene.lights." + name + ".", definitions))
        names.append(name)
        print("[BLC] World layer %s: %s, roles camera/diffuse/glossy/specular = %s"
              % (name, definitions["type"], layer.roles))

    return props, names
