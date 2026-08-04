"""
api/index.py — Vercel serverless entry point.

Vercel's Python runtime expects a WSGI/ASGI app in api/.
This module imports the FastAPI app from main.py and
re-exports it as `app` for Vercel to discover.
"""

import sys
import os

# Add the project root to sys.path so imports work
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Set environment flag so other modules know we're on Vercel
os.environ["VERCEL"] = "1"

from main import app  # noqa: E402
