# BlendLuxCore OpenPBR Test 2.11.2-openpbr.1

**Unofficial test build** of the BlendLuxCore add-on with its own build of pyluxcore
(LuxCore render engine) that adds an **OpenPBR Surface** material. It is **not** made,
reviewed or supported by the LuxCoreRender team. Please do not report problems with
this build in the official LuxCore bug trackers; use the issue tracker of this fork
(see "Feedback" below).

This build contains only the OpenPBR material on top of the official BlendLuxCore and
LuxCore 2.11.2. No other changes.

The build installs **next to** the official BlendLuxCore and does not change it.
Your .blend files work in both (the official add-on does not know the OpenPBR node;
materials using it will not render there).

## Requirements
- Windows 64-bit or Linux 64-bit (glibc 2.28 or newer, e.g. Ubuntu 20.04+); no macOS yet
- Blender 5.1 or newer (Python 3.13)

## Install
1. Edit > Preferences > Add-ons: **disable** "BlendLuxCore" (do not remove it).
2. Save the preferences and **restart Blender**.
3. Edit > Preferences > Get Extensions > menu (top right) > **Install from Disk…**
   and select the zip for your system (`…-windows-x64.zip` or `…-linux-x64.zip`).
4. Enable "BlendLuxCore OpenPBR Test". The render engine is called **"LuxCore (OpenPBR test)"**.

Nothing else to set: the render engine is inside the add-on.

## Go back to the official add-on
Disable "BlendLuxCore OpenPBR Test", enable "BlendLuxCore", save the preferences,
restart Blender. Only one of the two can be enabled at a time (they share the scene
settings); the test build shows a message if the official one is active.

To remove the test build: Get Extensions > BlendLuxCore OpenPBR Test > Uninstall.

## What is new
**OpenPBR Surface** material node (LuxCore material node editor: Shift+A > Material,
and in the material presets). Based on the
[OpenPBR Surface specification](https://academysoftwarefoundation.github.io/OpenPBR/).
- Base: weight, color, metalness, diffuse roughness
- Specular: weight, color, roughness, anisotropy, IOR
- Coat (switch): weight, color, roughness, IOR, darkening
- Fuzz (switch): weight, color, roughness
- Subsurface (switch): weight, color
- Thin Walled option

Works on CPU and GPU. GPU tested with CUDA/OptiX on an RTX 3090 (Windows); OpenCL is in
the code but not tested yet.

## Known limitations
- No macOS build yet.
- Subsurface is a simple scattering approximation; no volume (random walk) yet.
  Transmission, thin film and emission are not in this version.
- A car paint with coat on metal can be 10–30% brighter on GPU than on CPU.
  We are checking this.
- Linux: GPU rendering on Linux is not tested yet.

## Source code
- Add-on: [zorianpl/BlendLuxCore, branch `openpbr`](https://github.com/zorianpl/BlendLuxCore/tree/openpbr)
- Render engine (pyluxcore): [zorianpl/LuxCore-OpenPBR, branch `main`](https://github.com/zorianpl/LuxCore-OpenPBR)

## Licences
- BlendLuxCore and this add-on: GPL-3.0-or-later (`LICENSE`)
- LuxCore / pyluxcore: Apache-2.0 (licence files of pyluxcore and its libraries in
  `pyluxcore_lib/pyluxcore-2.11.2.dist-info/licenses`)
- NVIDIA CUDA NVRTC (runtime compiler for GPU kernels, included as in the official
  pyluxcore package): NVIDIA licence in `pyluxcore_lib/nvidia_cuda_nvrtc_cu12-*.dist-info`

## Credits
LuxCoreRender and BlendLuxCore authors and contributors; OpenPBR Surface by the
Academy Software Foundation (Adobe and Autodesk). This test build: zorianpl.

## Feedback
[Issues of zorianpl/BlendLuxCore](https://github.com/zorianpl/BlendLuxCore/issues) or the
forum thread of this build. Please add your Blender version, GPU, and the console
output (Window > Toggle System Console) when something fails.
