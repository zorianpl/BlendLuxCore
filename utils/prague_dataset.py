"""
Prague Sky Model dataset (ground level, 11 channels): downloaded automatically.

At the first start of the add-on the file is downloaded in the background from the
official sources of the Prague Sky Model authors (the Google Drive link in
github.com/PetrVevoda/pragueskymodel; Zenodo record 19140728 as a second source,
same file, Apache-2.0) into the user folder of the add-on, which stays when the
add-on is updated. A path set in the add-on preferences has priority.
Blender must allow online access (Preferences > System > Network).
"""
import hashlib
import os
import threading
import urllib.request

import bpy

FILENAME = "PragueSkyModelDatasetGround.dat"
SIZE = 107632816
MD5 = "953864f62c9434269b7f909cdff6c7cd"
URLS = (
    # Google Drive of the authors (link in the README of github.com/PetrVevoda/pragueskymodel)
    "https://drive.usercontent.google.com/download?id=1IflyFZTJxC_N298yXq_2GK4ycIsVJZk6"
    "&export=download&confirm=t",
    # Zenodo record of the authors (same file, Apache-2.0)
    "https://zenodo.org/records/19140728/files/PragueSkyModelDatasetGround.dat?download=1",
)

# Download state, read by the preferences UI
state = {"status": "", "progress": 0.0, "running": False}
_lock = threading.Lock()


def _package():
    return __package__.rsplit(".", 1)[0]


def default_path():
    """Where the add-on keeps the downloaded dataset ("" if the folder is not available)."""
    try:
        folder = bpy.utils.extension_path_user(_package(), path="prague", create=True)
    except (ValueError, AttributeError):
        return ""
    return os.path.join(folder, FILENAME)


def downloaded_path():
    path = default_path()
    if path and os.path.isfile(path) and os.path.getsize(path) == SIZE:
        return path
    return ""


def _md5(path):
    digest = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download():
    target = default_path()
    part = target + ".part"
    errors = []
    for url in URLS:
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "BlendLuxCore"})
            with urllib.request.urlopen(request, timeout=60) as response, open(part, "wb") as out:
                done = 0
                while True:
                    chunk = response.read(1 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    state["progress"] = min(done / SIZE, 1.0)
                    state["status"] = "Downloading Prague Sky dataset: %d%%" % (100 * state["progress"])
            if os.path.getsize(part) != SIZE or _md5(part) != MD5:
                raise OSError("file is not the expected dataset (size/checksum)")
            os.replace(part, target)
            state["status"] = "Prague Sky dataset downloaded"
            print("[BLC] Prague Sky dataset downloaded to", target)
            return
        except Exception as error:
            errors.append("%s: %s" % (url.split("/")[2], error))
            print("[BLC] Prague Sky dataset download failed from", url, "-", error)
            try:
                os.remove(part)
            except OSError:
                pass
    state["status"] = "Download failed (" + "; ".join(errors) + ")"


def _run():
    try:
        _download()
    finally:
        with _lock:
            state["running"] = False


def start_download(force=False):
    """Start the download in a background thread. Returns a message for the user."""
    if not force and downloaded_path():
        return "Prague Sky dataset is already downloaded"
    if not bpy.app.online_access:
        state["status"] = "Online access is disabled (Preferences > System > Network)"
        return state["status"]
    if not default_path():
        state["status"] = "No user folder for the add-on"
        return state["status"]
    with _lock:
        if state["running"]:
            return "Download is already running"
        state.update(running=True, progress=0.0, status="Downloading Prague Sky dataset")
    threading.Thread(target=_run, name="BLC Prague dataset", daemon=True).start()
    return state["status"]


def ensure_on_startup():
    """Called when the add-on is enabled: download once if no dataset is available."""
    if bpy.app.background:
        return
    try:
        prefs = bpy.context.preferences.addons[_package()].preferences
        own = bpy.path.abspath(prefs.prague_dataset) if prefs.prague_dataset else ""
    except (KeyError, AttributeError):
        own = ""
    if own and os.path.isfile(own):
        return
    if downloaded_path():
        return
    start_download()
