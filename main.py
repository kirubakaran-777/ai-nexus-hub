"""
main.py — AI Nexus Hub FastAPI Application Entry Point.

This is the main server file. Run with:
    uvicorn main:app --reload --port 8000

Then open:
    http://localhost:8000        → Dashboard UI
    http://localhost:8000/docs   → Swagger API Docs (auto-generated)
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routes.keys import router as keys_router
from routes.monitor import router as monitor_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifecycle manager.
    - Startup: Initialize the SQLite database
    - Shutdown: Cleanup (if needed)
    """
    print("=" * 60)
    print("  [*] AI Nexus Hub -- Starting Up")
    print("=" * 60)
    
    # Initialize database on startup
    await init_db()
    
    print()
    print("  [OK] Database initialized")
    print("  [OK] Provider adapters loaded")
    print("  [OK] Encryption module ready")
    print()
    print("  Dashboard:  http://localhost:8000")
    print("  API Docs:   http://localhost:8000/docs")
    print()
    print("=" * 60)
    
    yield  # App is running
    
    print("\n[Server] Shutting down AI Nexus Hub...")


# ─── Create FastAPI App ───────────────────────────────────────────────────────

app = FastAPI(
    title="AI Nexus Hub",
    description="Unified AI Token Management & Monitoring Dashboard",
    version="1.0.0",
    lifespan=lifespan
)

# CORS — allow frontend to call backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Register API Routes ─────────────────────────────────────────────────────

app.include_router(keys_router)
app.include_router(monitor_router)

# ─── Serve Static Frontend ───────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def serve_dashboard():
    """Serve the dashboard HTML page."""
    return FileResponse("static/index.html")
