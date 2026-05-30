"""
AI CNC Intelligence Platform — FastAPI App
==========================================
Entry point: uvicorn app.main:app --reload
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.database.postgres import create_tables
from app.api.routes import upload, rfq

# ── Create the app ─────────────────────────────────────────────────────────
app = FastAPI(
    title="AI CNC Intelligence Platform",
    description=(
        "Automated feasibility analysis, process planning, and quotation "
        "for CNC machine shops. Upload a STEP file and get a manufacturing report."
    ),
    version="0.1.0-phase1",
    docs_url="/docs",    # Swagger UI
    redoc_url="/redoc",  # ReDoc UI
)

# ── CORS (allow the React frontend to talk to the API) ─────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # Vite / CRA
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Startup: create DB tables ──────────────────────────────────────────────
@app.on_event("startup")
def on_startup():
    create_tables()
    print("✅  Database tables ready.")

# ── Global error handler ───────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "type": type(exc).__name__},
    )

# ── Register routes ────────────────────────────────────────────────────────
app.include_router(upload.router, prefix="/api", tags=["Upload"])
app.include_router(rfq.router,    prefix="/api", tags=["RFQ"])

# ── Health check ───────────────────────────────────────────────────────────
@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "version": "0.1.0-phase1", "env": settings.app_env}

@app.get("/", tags=["System"])
def root():
    return {
        "message": "AI CNC Intelligence Platform API",
        "docs": "/docs",
        "health": "/health",
    }
