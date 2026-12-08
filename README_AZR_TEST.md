# BlendLuxCore AZR Test – World Nodes + Prague Sky

**Unofficial test build** of BlendLuxCore with its own pyluxcore. It is not made or
supported by the LuxCoreRender team. Please report problems in the forum thread
where you found it, not in the official bug tracker.

It installs **next to** the official BlendLuxCore and does not change it.

## Requirements
- Windows 64-bit
- Blender 5.1 or newer (Python 3.13)
- Online access allowed in Blender (Preferences > System > Network) for the first start:
  the add-on then downloads the Prague Sky dataset (about 108 MB) by itself

## Install
1. Edit > Preferences > Add-ons: **disable** "BlendLuxCore" (do not remove it).
2. Save the preferences and **restart Blender**.
3. Edit > Preferences > Get Extensions > menu (top right) > Install from Disk…
   and select `blendluxcore_azr_test-….zip`. Enable "BlendLuxCore AZR Test".
4. Nothing to set: the Prague Sky dataset is downloaded in the background from the
   official sources of the Prague Sky Model authors (github.com/PetrVevoda/pragueskymodel,
   Zenodo record 19140728). The add-on preferences show the status; there is also a
   Download button and a field for your own dataset file (e.g. on a computer without internet).

The render engine is called **"LuxCore (AZR test)"**. Scenes are the same as with
the official add-on: you can open your .blend files in both.

## Go back to the official add-on
Disable "BlendLuxCore AZR Test", enable "BlendLuxCore", save the preferences, restart Blender.
Only one of the two can be enabled; the test build shows a message if the official one is active.

## What is new
**World Nodes** (World panel > World Nodes > New)
- New creates the nodes from your current world: Sky (with sun lamp and its gain),
  HDRI (rotation, exposure, gamma, upper hemisphere), Flat Color, tint.
  A Cycles world (Background + Environment Texture / Sky Texture / color) is converted too.
- An empty world tree (made in the node editor) is filled the same way.
- Nodes: HDRI, Flat Color, Sky, **Prague Sky**, Adjust (saturation, exposure, tint),
  **World Split** (different world for camera background, lighting and reflections).

**Prague Sky** (Wilkie et al. 2021): sky and sun disc from a sun lamp, visibility (haze),
altitude, ground albedo, **procedural clouds** (coverage, density, height, size, seed;
the sun is dimmed by clouds, sunset colours on the cloud bottoms).

Also included from the same build: export of external PLY proxies, Persistent Data
for animations, lower VRAM use at mesh export.

## Known limitations
- Windows only for now.
- Prague Sky is computed into a map (Resolution setting); at 2048 very sharp
  reflections of clouds can look soft – use 4096.
- World Split needs this build's pyluxcore (it is included).

## Licence and source
BlendLuxCore: GPL-3.0-or-later. LuxCore / pyluxcore: Apache-2.0.
