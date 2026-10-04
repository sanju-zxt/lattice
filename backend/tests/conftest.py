"""Shared pytest fixtures and path setup."""
import os
import sys

# Tests import backend modules by their in-repo names (``from utils import
# crypto``), so the backend directory has to be on the path.
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)