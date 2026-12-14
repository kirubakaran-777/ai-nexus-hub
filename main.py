"""
main.py — AI Token Tracker FastAPI Application Entry Point.

This is the main server file. Run with:
    uvicorn main:app --reload --port 8000

Then open:
    http://localhost:8000        → Dashboard UI
    http://localhost:8000/docs   → Swagger API Docs (auto-generated)
"""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from database import init_db, check_db_health
from routes.agents import router as agents_router
from routes.keys import router as keys_router
from routes.monitor import router as monitor_router

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifecycle manager.
    - Startup: Initialize the SQLite database
    - Shutdown: Cleanup (if needed)
    """
    print("=" * 60)
    print("  [*] AI Token Tracker -- Starting Up")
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
    
    print("\n[Server] Shutting down AI Token Tracker...")


# ─── Create FastAPI App ───────────────────────────────────────────────────────

app = FastAPI(
    title="AI Token Tracker",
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
app.include_router(agents_router)

# ─── Observability (Health & Prometheus Metrics) ─────────────────────────────

Instrumentator().instrument(app).expose(app, include_in_schema=True)


@app.get("/health", tags=["Health"])
async def health_check():
    """Liveness and database connectivity check for Docker and Kubernetes probes."""
    db_ok = await check_db_health()
    if not db_ok:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "database": "unreachable"},
        )
    return {"status": "ok", "database": "connected"}


@app.get("/ready", tags=["Health"])
async def readiness_check():
    """Readiness probe verifying database connectivity."""
    return await health_check()


# ─── Serve Static Frontend ───────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.get("/")
async def serve_dashboard():
    """Serve the dashboard HTML page."""
    return FileResponse(str(BASE_DIR / "static" / "index.html"))
