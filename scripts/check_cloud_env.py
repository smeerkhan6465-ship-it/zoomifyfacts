#!/usr/bin/env python3
"""Backward-compatible alias for the local GPU/tool environment check."""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
print("Using the local GPU and rendering environment check.")
runpy.run_path(os.path.join(HERE, "check_local_env.py"), run_name="__main__")
