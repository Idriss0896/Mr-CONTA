"""Tests de bout en bout de l'agent SYSCOHADA.

Ces tests s'exécutent contre la base configurée dans backend/.env (base Neon « dev »).
Ils réinitialisent la démonstration du dossier SAHEL avant de commencer.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)
ENTETES_SUPPRESSION = {"X-Confirmation": "supprimer"}

OPERATIONS_ATTENDUES = [
    ("02/01/2026 : Achat de marchandises au comptant pour 150 000 FCFA, réglé par caisse.", "601", "571"),
    ("03/01/2026 : Achat de marchandises à crédit auprès du fournisseur SOTRAM pour 250 000 FCFA.", "601", "401"),
    ("05/01/2026 : Vente de marchandises au comptant pour 180 000 FCFA, encaissée en espèces.", "571", "701"),
    ("06/01/2026 : Vente de marchandises à crédit au client DIARRA pour 300 000 FCFA.", "411", "701"),
    ("08/01/2026 : Règlement par banque de 150 000 FCFA au fournisseur SOTRAM.", "401", "521"),
    ("09/01/2026 : Le client DIARRA règle 200 000 FCFA par banque en paiement partiel de sa facture.", "521", "411"),
    ("11/01/2026 : Achat de fournitures de bureau pour 50 000 FCFA, réglé par caisse.", "605", "571"),
    ("13/01/2026 : Achat d'un ordinateur pour les besoins de l'entreprise à crédit, pour 400 000 FCFA.", "244", "404"),
    ("15/01/2026 : Règlement par banque de 200 000 FCFA au fournisseur de l'ordinateur.", "404", "521"),
    ("17/01/2026 : Vente de marchandises à crédit au client TRAORÉ pour 400 000 FCFA.", "411", "701"),
    ("20/01/2026 : Le client TRAORÉ règle 250 000 FCFA par caisse en paiement partiel de sa facture.", "571", "411"),
    ("22/01/2026 : Retrait de 100 000 FCFA du compte bancaire pour alimenter la caisse de l'entreprise.", "571", "521"),
]


def _dossier_et_exercice() -> tuple[int, int]:
    dossiers = client.get("/api/dossiers").json()
    assert dossiers, "Aucun dossier : exécuter python -m app.seed"
    dossier_id = dossiers[0]["id"]
    exercices = client.get("/api/exercices", params={"dossier_id": dossier_id}).json()
    assert exercices, "Aucun exercice pour le dossier"
    # L'API trie par date de début : on cible l'exercice de démonstration le plus récent
    # afin que les tests restent stables même si l'historique contient d'autres exercices.
    return dossier_id, exercices[-1]["id"]


@pytest.fixture(scope="module", autouse=True)
def demo_propre():
    dossier_id, _ = _dossier_et_exercice()
    settings.mode_demo = True
    client.post(
        "/api/demo/reinitialiser",
        params={"dossier_id": dossier_id},
        headers=ENTETES_SUPPRESSION,
    )
    yield
    client.post(
        "/api/demo/reinitialiser",
        params={"dossier_id": dossier_id},
        headers=ENTETES_SUPPRESSION,
    )
    settings.mode_demo = False


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["referentiel"].startswith("SYSCOHADA")


def test_plan_comptable_officiel():
    r = client.get("/api/plan-comptable", params={"q": "achats de marchandises", "limit": 5})
    assert r.status_code == 200
    numeros = [c["numero"] for c in r.json()]
    assert "601" in numeros


def test_compte_inexistant_refuse():
    r = client.get("/api/plan-comptable/999999")
    assert r.status_code == 404


def test_suggestions_des_douze_operations():
    dossier_id, exercice_id = _dossier_et_exercice()
    for texte, debit, credit in OPERATIONS_ATTENDUES:
        r = client.post(
            "/api/suggestions",
            json={"dossier_id": dossier_id, "exercice_id": exercice_id, "texte": texte},
        )
        assert r.status_code == 201, r.text
        s = r.json()
        assert s["statut"] == "proposee", texte
        assert s["equilibre"] is True, texte
        comptes_debit = [l["compte_numero"] for l in s["lignes"] if float(l["debit"]) > 0]
        comptes_credit = [l["compte_numero"] for l in s["lignes"] if float(l["credit"]) > 0]
        assert debit in comptes_debit, (texte, comptes_debit)
        assert credit in comptes_credit, (texte, comptes_credit)


def test_validation_exige_confirmation():
    dossier_id, exercice_id = _dossier_et_exercice()
    s = client.post(
        "/api/suggestions",
        json={
            "dossier_id": dossier_id,
            "exercice_id": exercice_id,
            "texte": "Achat de fournitures de bureau pour 25 000 FCFA, réglé par caisse.",
        },
    ).json()
    refuse = client.post(f"/api/suggestions/{s['id']}/valider", json={"confirme": False})
    assert refuse.status_code == 422
    accepte = client.post(f"/api/suggestions/{s['id']}/valider", json={"confirme": True})
    assert accepte.status_code == 200
    ecriture = accepte.json()
    assert ecriture["suggestion_id"] == s["id"]
    assert ecriture["total_debit"] == ecriture["total_credit"]


def test_bilan_equilibre_apres_validation():
    dossier_id, exercice_id = _dossier_et_exercice()
    propositions = client.get(
        "/api/suggestions", params={"dossier_id": dossier_id, "statut": "proposee"}
    ).json()
    for s in propositions:
        if s["equilibre"]:
            client.post(f"/api/suggestions/{s['id']}/valider", json={"confirme": True})
    bilan = client.get(
        "/api/bilan", params={"dossier_id": dossier_id, "exercice_id": exercice_id}
    ).json()
    assert bilan["equilibre"] is True
    assert bilan["total_actif_net"] == bilan["total_passif"]


def test_principes_pedagogiques():
    r = client.get("/api/principes")
    assert r.status_code == 200
    corps = r.json()
    assert corps["referentiel"] == "SYSCOHADA révisé 2018"
    assert len(corps["principes"]) >= 5


def test_explication_pedagogique_sur_les_suggestions():
    dossier_id, exercice_id = _dossier_et_exercice()
    s = client.post(
        "/api/suggestions",
        json={
            "dossier_id": dossier_id,
            "exercice_id": exercice_id,
            "texte": "Achat de marchandises à crédit au fournisseur SOTRAM pour 250 000 FCFA.",
        },
    ).json()
    exp = s["explication"]
    assert exp is not None
    assert exp["principe"]
    assert exp["etapes"]
    assert exp["regle_debit_credit"]
    roles = {d["numero"]: d["role"] for d in exp["definitions"]}
    assert roles["601"] == "Compte débité"
    assert roles["401"] == "Compte crédité"


def test_import_texte_decoupe_plusieurs_operations():
    dossier_id, exercice_id = _dossier_et_exercice()
    texte = (
        "Exercice janvier 2026\n"
        "1. 02/01/2026 : Achat de marchandises au comptant pour 150 000 FCFA, réglé par caisse.\n"
        "2. 03/01/2026 : Achat de marchandises à crédit auprès du fournisseur SOTRAM pour 250 000 FCFA.\n"
        "3. 05/01/2026 : Vente de marchandises au comptant pour 180 000 FCFA, encaissée en espèces.\n"
        "Travail à faire : passer les écritures.\n"
    )
    r = client.post(
        "/api/importer/texte",
        json={"dossier_id": dossier_id, "exercice_id": exercice_id, "texte": texte},
    )
    assert r.status_code == 201, r.text
    corps = r.json()
    assert corps["operations_detectees"] == 3
    assert len(corps["suggestions"]) == 3
    comptes = [
        [ligne["compte_numero"] for ligne in s["lignes"] if float(ligne["debit"]) > 0]
        for s in corps["suggestions"]
    ]
    assert ["601"] in comptes
    assert ["571"] in comptes


def test_import_fichier_texte():
    dossier_id, exercice_id = _dossier_et_exercice()
    contenu = (
        "02/01/2026 : Achat de fournitures de bureau pour 50 000 FCFA, réglé par caisse.\n"
        "22/01/2026 : Retrait de 100 000 FCFA du compte bancaire pour alimenter la caisse.\n"
    ).encode("utf-8")
    r = client.post(
        "/api/importer",
        files={"fichier": ("enonce.txt", contenu, "text/plain")},
        data={"dossier_id": dossier_id, "exercice_id": exercice_id},
    )
    assert r.status_code == 201, r.text
    corps = r.json()
    assert corps["methode"] == "texte"
    assert corps["operations_detectees"] == 2


def test_import_image_ocr():
    pytest.importorskip("pytesseract")
    from pathlib import Path

    image = Path(__file__).resolve().parent / "fixtures" / "enonce.png"
    if not image.exists():
        pytest.skip("Image de test OCR absente")
    from app.services.extraction import ocr_disponible

    if not ocr_disponible():
        pytest.skip("Tesseract OCR non installé")
    dossier_id, exercice_id = _dossier_et_exercice()
    with image.open("rb") as f:
        r = client.post(
            "/api/importer",
            files={"fichier": ("enonce.png", f.read(), "image/png")},
            data={"dossier_id": dossier_id, "exercice_id": exercice_id},
        )
    assert r.status_code == 201, r.text
    corps = r.json()
    assert corps["methode"] == "ocr-image"
    assert corps["operations_detectees"] >= 1


def test_validation_en_lot():
    dossier_id, exercice_id = _dossier_et_exercice()
    client.post(
        "/api/suggestions",
        json={
            "dossier_id": dossier_id,
            "exercice_id": exercice_id,
            "texte": "Vente de marchandises au comptant pour 90 000 FCFA, encaissée en espèces.",
        },
    )
    refuse = client.post(
        "/api/suggestions/valider-tout",
        params={"dossier_id": dossier_id, "exercice_id": exercice_id},
        json={"confirme": False},
    )
    assert refuse.status_code == 422
    r = client.post(
        "/api/suggestions/valider-tout",
        params={"dossier_id": dossier_id, "exercice_id": exercice_id},
        json={"confirme": True},
    )
    assert r.status_code == 200
    assert r.json()["validees"] >= 1


def test_rapprochement_bancaire():
    dossier_id, exercice_id = _dossier_et_exercice()

    banques = client.get("/api/rapprochement/banques")
    assert banques.status_code == 200
    assert any(c["numero"].startswith("52") for c in banques.json())

    operations = [
        ("Règlement par banque de 77 000 FCFA au fournisseur SOTRAM.", "2026-01-08"),
        ("Le client DIARRA règle 88 000 FCFA par banque.", "2026-01-09"),
    ]
    for texte, jour in operations:
        s = client.post(
            "/api/suggestions",
            json={
                "dossier_id": dossier_id,
                "exercice_id": exercice_id,
                "texte": texte,
                "date_operation": jour,
            },
        ).json()
        assert s["equilibre"] is True
        client.post(f"/api/suggestions/{s['id']}/valider", json={"confirme": True})

    releve = (
        "08/01/2026 Virement fournisseur SOTRAM 77 000\n"
        "09/01/2026 Versement client DIARRA 88 000\n"
        "31/01/2026 Frais bancaires 5 000\n"
        "31/01/2026 Solde 100 000\n"
    )
    r = client.post(
        "/api/rapprochement",
        json={
            "dossier_id": dossier_id,
            "exercice_id": exercice_id,
            "compte_banque": "521",
            "texte": releve,
            "solde_releve": "100000",
        },
    )
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["compte_banque"] == "521"
    assert len(corps["lignes_releve"]) == 3
    assert len(corps["rapprochees"]) == 2
    assert len(corps["releve_non_rapproche"]) == 1
    assert corps["releve_non_rapproche"][0]["libelle"].lower().startswith("frais")
    assert any(p["compte_debit"] == "631" for p in corps["pistes"])
    assert corps["ecart"] is not None


def test_rapprochement_fichier_texte():
    dossier_id, exercice_id = _dossier_et_exercice()
    contenu = (
        "08/01/2026 Virement fournisseur SOTRAM 77 000\n"
        "31/01/2026 Frais bancaires 5 000\n"
    ).encode("utf-8")
    r = client.post(
        "/api/rapprochement/fichier",
        files={"fichier": ("releve.txt", contenu, "text/plain")},
        data={"dossier_id": dossier_id, "exercice_id": exercice_id, "compte_banque": "521"},
    )
    assert r.status_code == 200, r.text
    assert len(r.json()["lignes_releve"]) == 2
