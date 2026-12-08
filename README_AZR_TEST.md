# BlendLuxCore AZR Test 2.11.2-azr.1 – World Nodes + Prague Sky

**Unofficial test build** of the BlendLuxCore add-on with its own build of pyluxcore
(LuxCore render engine). It is **not** made, reviewed or supported by the
LuxCoreRender team. Please do not report problems with this build in the official
LuxCore bug trackers; use the issue tracker of this fork (see "Feedback" below).

The build installs **next to** the official BlendLuxCore and does not change it.
Your .blend files work in both.

## Requirements
- Windows 64-bit or Linux 64-bit (glibc 2.28 or newer, e.g. Ubuntu 20.04+); no macOS yet
- Blender 5.1 or newer (Python 3.13)
- For the Prague Sky node: online access allowed in Blender
  (Preferences > System > Network) at the first start, see "Network use"

## Install
1. Edit > Preferences > Add-ons: **disable** "BlendLuxCore" (do not remove it).
2. Save the preferences and **restart Blender**.
3. Edit > Preferences > Get Extensions > menu (top right) > **Install from Disk…**
   and select the zip for your system (`…-windows-x64.zip` or `…-linux-x64.zip`).
4. Enable "BlendLuxCore AZR Test". The render engine is called **"LuxCore (AZR test)"**.

Nothing else to set: the render engine is inside the add-on.

## Go back to the official add-on
Disable "BlendLuxCore AZR Test", enable "BlendLuxCore", save the preferences, restart Blender.
Only one of the two can be enabled at a time (they share the scene settings); the test
build shows a message if the official one is active.

To remove the test build: Get Extensions > BlendLuxCore AZR Test > Uninstall.

## What is new
**World Nodes** (World properties > World Nodes > New)
- *New* builds the nodes from your current world, so the render does not change:
  Sky (with sun lamp and its gain), HDRI (rotation, exposure, gamma, upper hemisphere),
  Flat Color, tint. A Cycles world (Background + Environment Texture with Mapping Z
  rotation, Sky Texture, plain color) is converted as well.
- An empty world tree made in the node editor is filled the same way.
- Nodes: HDRI, Flat Color, Sky, **Prague Sky**, Adjust (saturation, exposure, tint),
  **World Split** – different world for the camera background, the lighting and the
  reflections (like the Light Path trick in Cycles).

**Prague Sky** (Wilkie et al. 2021): sky dome and sun disc driven by a sun lamp;
visibility (haze), altitude, ground albedo, and **procedural clouds** (coverage, density,
height, thickness, size, detail, seed). Clouds dim the sun and get sunset colours on
their bottoms. The sun disc has the correct colour near the horizon.

Also in this build: external PLY proxies, Persistent Data for animations,
lower VRAM use at mesh export.

## Network use
At the first start the add-on downloads the Prague Sky Model dataset
`PragueSkyModelDatasetGround.dat` (108 MB) in the background from the official sources
of the model's authors: the Google Drive link in
[PetrVevoda/pragueskymodel](https://github.com/PetrVevoda/pragueskymodel), or the
[Zenodo record 19140728](https://zenodo.org/records/19140728) as a fallback.
The file is checked (size and MD5) and stored in the add-on's user folder.
Nothing else is sent or downloaded. The add-on preferences show the status, have a
Download button and a field for your own dataset file (e.g. on a computer without internet).
The LuxCore Online Library (asset downloads) works as in the official add-on.

## Known limitations
- No macOS build yet.
- Linux: tested on Ubuntu 24.04 (CPU). GPU rendering on Linux is not tested yet.
- Prague Sky is computed into a map (Resolution setting). At 2048 very sharp
  reflections of clouds can look soft – use 4096.
- World Split and Prague Sky need the pyluxcore of this build (included).

## Source code
- Add-on: [zorianpl/BlendLuxCore, branch `azr-test`](https://github.com/zorianpl/BlendLuxCore/tree/azr-test)
- Render engine (pyluxcore): [zorianpl/LuxCore, branch `azr-test`](https://github.com/zorianpl/LuxCore/tree/azr-test)

## Licences
- BlendLuxCore and this add-on: GPL-3.0-or-later (`LICENSE`)
- LuxCore / pyluxcore: Apache-2.0 (licence files of pyluxcore and its libraries in
  `pyluxcore_lib/pyluxcore-2.11.2.dist-info/licenses`)
- NVIDIA CUDA NVRTC (runtime compiler for GPU kernels, included as in the official
  pyluxcore package): NVIDIA licence in `pyluxcore_lib/nvidia_cuda_nvrtc_cu12-12.8.93.dist-info`
- Prague Sky Model dataset (downloaded, not included): Apache-2.0, by its authors

## Credits
LuxCoreRender and BlendLuxCore authors and contributors; Prague Sky Model by
A. Wilkie, P. Vévoda, L. Hošek, T. Bashford-Rogers, T. Iser, M. Kolářová, T. Rittig,
J. Křivánek; the sky3/sun3 lights are ported from LuxCore main (PR #780).
This test build: zorianpl.

## Feedback
[Issues of zorianpl/BlendLuxCore](https://github.com/zorianpl/BlendLuxCore/issues) or the
forum thread of this build. Please add your Blender version, GPU, and the console
output (Window > Toggle System Console) when something fails.
