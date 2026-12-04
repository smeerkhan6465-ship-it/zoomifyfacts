#!/usr/bin/env python3
"""Report available local video and GPU tools without installing anything."""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=8).stdout.strip()
    except Exception:
        return ""

print(f"Python: {sys.version.split()[0]}")
for mod in ("PIL", "numpy", "cv2", "av", "torch", "diffusers"):
    print(f"{mod}: {'available' if importlib.util.find_spec(mod) else 'not installed'}")
node = shutil.which("node")
print(f"Node.js: {node or 'not installed'}")
if node:
    three = run([node, "--input-type=module", "-e", "import('three').then(()=>console.log('available')).catch(()=>console.log('not installed'))"])
    print(f"Three.js (from current project): {three or 'not detected'}")
ff = shutil.which("ffmpeg")
print(f"ffmpeg: {ff or 'not installed'}")
if ff:
    enc = run([ff, "-hide_banner", "-encoders"])
    print(f"NVENC H.264: {'available' if 'h264_nvenc' in enc else 'not available'}")
try:
    import torch
    ok = bool(torch.cuda.is_available())
    print(f"CUDA: {'available (' + torch.cuda.get_device_name(0) + ')' if ok else 'not available'}")
except Exception:
    print("CUDA: not available through PyTorch")
blender = shutil.which("blender")
if not blender:
    roots = [os.environ.get("ProgramFiles", "C:\\Program Files"),
             os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)"),
             str(Path.home() / "AppData/Local/Programs")]
    hits = []
    for root in roots:
        hits.extend(Path(root).glob("Blender Foundation/Blender */blender.exe"))
    if hits:
        blender = str(sorted(hits)[-1])
print(f"Blender: {blender or 'not installed'}")
nvsmi = shutil.which("nvidia-smi")
if nvsmi:
    gpu = run([nvsmi, "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"])
    print(f"NVIDIA GPU: {gpu or 'detected, details unavailable'}")
else:
    print("NVIDIA GPU: nvidia-smi not available")
