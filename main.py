"""Point d'entrée unique déployé sur Vercel.

Vercel détecte cette application FastAPI et lui envoie toutes les requêtes :
l'API (``/api/...``) et le frontend React construit dans ``frontend/dist``.
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / "backend"))

from app.main import app  # noqa: E402,F401
