from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api.router import router
from .config import settings

app = FastAPI(
    title="MR CONTA",
    description="Assistant comptable SYSCOHADA révisé 2018 : écritures, imputation, rapprochement bancaire, bilan et pédagogie (FCFA).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def en_tetes_securite(request, call_next):
    """En-têtes de sécurité et confidentialité sur toutes les réponses."""
    reponse = await call_next(request)
    reponse.headers.setdefault("X-Content-Type-Options", "nosniff")
    reponse.headers.setdefault("X-Frame-Options", "DENY")
    reponse.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    reponse.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    reponse.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    reponse.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        "img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; "
        "script-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'",
    )
    if request.url.path.startswith("/api/"):
        reponse.headers.setdefault("Cache-Control", "no-store")
    return reponse

app.include_router(router)

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    # FastAPI récent sait servir directement un frontend construit et le
    # promouvoir sur le CDN Vercel. Les routes /api restent prioritaires.
    if hasattr(app, "frontend"):
        app.frontend(
            "/",
            directory=FRONTEND_DIST,
            fallback="index.html",
            check_dir=False,
        )
    else:  # compatibilité avec les anciennes versions de FastAPI
        assets = FRONTEND_DIST / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{chemin:path}", include_in_schema=False)
        def spa(chemin: str):
            fichier = FRONTEND_DIST / chemin
            if chemin and fichier.is_file():
                return FileResponse(fichier)
            return FileResponse(FRONTEND_DIST / "index.html")
