"""Environment helpers shared by every script: find tools that are ALREADY installed, never install anything.

No network, no pip, no npm. Everything here only looks at what the sandbox already has.
"""
import importlib
import os
import shutil
import subprocess

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL, "assets")


def has_module(name):
    try:
        importlib.import_module(name)
        return True
    except Exception:
        return False


_FFMPEG = None


def find_ffmpeg():
    """ffmpeg binary: $MM_FFMPEG, PATH, or the one bundled inside the imageio-ffmpeg package. None if absent."""
    global _FFMPEG
    if _FFMPEG is not None:
        return _FFMPEG or None
    cands = []
    if os.environ.get("MM_NO_FFMPEG"):          # testing switch: behave as if ffmpeg did not exist
        _FFMPEG = ""
        return None
    if os.environ.get("MM_FFMPEG"):
        cands.append(os.environ["MM_FFMPEG"])
    w = shutil.which("ffmpeg")
    if w:
        cands.append(w)
    try:
        import imageio_ffmpeg  # bundled static binary, common in Python-only sandboxes
        cands.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    for c in cands:
        try:
            r = subprocess.run([c, "-hide_banner", "-version"], capture_output=True, timeout=20)
            if r.returncode == 0:
                _FFMPEG = c
                return c
        except Exception:
            continue
    _FFMPEG = ""
    return None


def ffmpeg_has_encoder(ff, name):
    try:
        r = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20)
        return any(line.split()[1:2] == [name] for line in r.stdout.splitlines() if len(line.split()) > 1)
    except Exception:
        return False


def pick_encoder():
    """Best available video writer, in order of preference.

    ffmpeg : raw RGB frames piped to ffmpeg -> H.264 yuv420p + AAC, +faststart (best, phone-ready)
    pyav   : PyAV (bundles the ffmpeg libraries) -> H.264 yuv420p + AAC
    cv2    : OpenCV VideoWriter (mp4v), video only; the mixed audio is written next to it as a WAV
    avi    : pure Python Motion-JPEG AVI with PCM audio (always works; larger file, plays in VLC / most
             Android players, not in iOS Photos)
    """
    forced = os.environ.get("MM_ENCODER")         # testing / override: ffmpeg | pyav | cv2 | avi
    if forced:
        return forced
    ff = find_ffmpeg()
    if ff:
        return "ffmpeg"
    if has_module("av"):
        return "pyav"
    if has_module("cv2"):
        return "cv2"
    return "avi"


def font(name):
    return os.path.join(ASSETS, "fonts", name)
