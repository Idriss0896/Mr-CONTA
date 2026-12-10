from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

MOIS = {
    "janvier": 1,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
}

STOP_TIERS = {
    "regle", "reglement", "paie", "paye", "paye", "verse", "est", "doit", "pour",
    "en", "par", "au", "aux", "a", "du", "de", "des", "la", "le", "les", "sa",
    "son", "ses", "facture", "partiel", "partielle", "montant", "fcfa", "xof",
    "cfa", "f", "ce", "cette", "un", "une", "dans", "sur", "avec", "et", "ou",
    "nous", "leur", "leurs", "chez", "comptant", "credit", "banque", "caisse",
}

IMMOBILISATION_MOTS = (
    "ordinateur", "informatique", "vehicule", "voiture", "camion", "mobilier",
    "machine", "terrain", "batiment", "immobilisation", "materiel", "equipement",
    "outillage", "logiciel", "brevet", "fonds de commerce",
)


def normaliser(texte: str | None) -> str:
    if not texte:
        return ""
    texte = unicodedata.normalize("NFKD", texte)
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    texte = texte.lower()
    texte = texte.replace("’", "'").replace("œ", "oe")
    texte = re.sub(r"\s+", " ", texte)
    return texte.strip()


@dataclass
class Analyse:
    type_operation: str | None = None
    tiers: str | None = None
    montant: Decimal | None = None
    moyen_paiement: str | None = None  # caisse | banque | mobile | credit | None
    date_operation: date | None = None
    mode_tva: str | None = None  # ttc | ht | None
    score: float = 0.5
    question: str | None = None
    notes: list[str] = field(default_factory=list)


def _montant(texte: str) -> Decimal | None:
    nettoye = re.sub(r"\b\d{1,2}\s*[/-]\s*\d{1,2}\s*[/-]\s*\d{2,4}\b", " ", texte)
    nettoye = re.sub(
        r"\b\d{1,2}\s+(?:" + "|".join(MOIS) + r")\s+\d{2,4}\b", " ", nettoye, flags=re.IGNORECASE
    )
    nettoye = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", nettoye)
    candidats = re.findall(r"\d{1,3}(?:[ \u00a0.]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?", nettoye)
    valeurs: list[Decimal] = []
    for brut in candidats:
        valeur = brut.replace(" ", "").replace("\u00a0", "").replace(".", "").replace(",", ".")
        try:
            d = Decimal(valeur)
        except InvalidOperation:
            continue
        if d < 100:
            continue
        if Decimal(1900) <= d <= Decimal(2100) and "." not in brut and "," not in brut:
            continue
        if d > Decimal(10**14):
            continue
        valeurs.append(d)
    if not valeurs:
        return None
    return max(valeurs)


def _date(texte: str) -> date | None:
    m = re.search(r"\b(\d{1,2})\s*[/-]\s*(\d{1,2})\s*[/-]\s*(\d{2,4})\b", texte)
    if m:
        jour, mois, annee = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if annee < 100:
            annee += 2000
        try:
            return date(annee, mois, jour)
        except ValueError:
            return None
    m = re.search(
        r"\b(\d{1,2})\s+(?P<mois>" + "|".join(MOIS) + r")\s+(?P<annee>\d{4})\b",
        texte,
        flags=re.IGNORECASE,
    )
    if m:
        try:
            return date(int(m.group("annee")), MOIS[normaliser(m.group("mois"))], int(m.group(1)))
        except (ValueError, KeyError):
            return None
    return None


def _tiers(texte: str) -> str | None:
    motif = re.compile(
        r"\b(?:fournisseur|client)\s+(?:de\s+l['’]|du\s+|de\s+|d['’])?"
        r"([A-Za-zÀ-ÿ][\wÀ-ÿ'’\-]*(?:\s+[A-Za-zÀ-ÿ][\wÀ-ÿ'’\-]*){0,4})",
        flags=re.IGNORECASE,
    )
    m = motif.search(texte)
    if not m:
        return None
    mots: list[str] = []
    for mot in m.group(1).split():
        if normaliser(mot) in STOP_TIERS:
            break
        mots.append(mot)
    nom = " ".join(mots).strip(" ,.;:()'-")
    if not nom:
        return None
    if nom.islower():
        nom = nom.title()
    return nom


def _moyen(t: str) -> str | None:
    if any(x in t for x in ("mobile money", "orange money", "mtn", "moov", "wave", "monnaie electronique")):
        return "mobile"
    if any(x in t for x in ("banque", "bancaire", "cheque", "virement", "prelevement", "domiciliation")):
        return "banque"
    if any(x in t for x in ("caisse", "espece", "especes", "cash", "liquide")):
        return "caisse"
    if "comptant" in t:
        return "caisse"
    return None


def analyser(texte: str) -> Analyse:
    a = Analyse()
    t = normaliser(texte)
    a.date_operation = _date(texte)
    a.montant = _montant(texte)
    a.tiers = _tiers(texte)
    a.moyen_paiement = _moyen(t)

    # Nature de l'opération
    if "retrait" in t and ("banque" in t or "bancaire" in t) and "caisse" in t:
        a.type_operation = "virement_banque_caisse"
    elif "vente" in t:
        if "immobilisation" in t:
            a.type_operation = "vente_immobilisation"
        elif "service" in t or "prestation" in t:
            a.type_operation = "vente_services"
        else:
            a.type_operation = "vente_marchandises"
    elif "achat" in t:
        if "fourniture" in t:
            a.type_operation = "achat_fournitures"
        elif any(mot in t for mot in IMMOBILISATION_MOTS):
            a.type_operation = "achat_immobilisation"
        elif "marchandise" in t:
            a.type_operation = "achat_marchandises"
        elif "matiere" in t:
            a.type_operation = "achat_matieres"
        elif "service" in t or "prestation" in t or "honoraire" in t:
            a.type_operation = "achat_services"
        else:
            a.type_operation = None
    elif re.search(r"\b(salaire|salaires|paie)\b", t):
        a.type_operation = "paiement_salaire"
    elif "loyer" in t:
        a.type_operation = "paiement_loyer"
    elif any(x in t for x in ("reglement", "regle", "paiement", "paye", "verse", "encaiss", "rembours")):
        if "client" in t:
            a.type_operation = "encaissement_client"
        elif "fournisseur" in t:
            if "ordinateur" in t or "immobilisation" in t or "materiel" in t:
                a.type_operation = "reglement_immobilisation"
            else:
                a.type_operation = "reglement_fournisseur"
        elif "loyer" in t:
            a.type_operation = "paiement_loyer"
        elif "salaire" in t:
            a.type_operation = "paiement_salaire"

    # Mode de règlement : crédit explicite
    if "credit" in t and a.moyen_paiement is None:
        a.moyen_paiement = "credit"

    # TVA
    if "ttc" in t or "toutes taxes comprises" in t:
        a.mode_tva = "ttc"
    elif "ht" in t or "hors taxe" in t or "hors taxes" in t:
        a.mode_tva = "ht"
    elif "tva" in t:
        a.mode_tva = "ht"

    if a.montant is None:
        a.notes.append("Montant non détecté.")
    if a.tiers:
        a.notes.append(f"Tiers détecté : {a.tiers}.")
    if a.moyen_paiement:
        a.notes.append(f"Règlement : {a.moyen_paiement}.")

    if a.type_operation is None:
        a.question = (
            "Je ne parviens pas à qualifier cette opération. Précisez s'il s'agit "
            "d'un achat, d'une vente, d'un règlement ou d'un encaissement."
        )
        a.score = 0.2
        return a

    # Une opération au comptant sans moyen explicite doit être précisée.
    if (
        a.moyen_paiement is None
        and a.type_operation
        in ("achat_marchandises", "achat_fournitures", "achat_immobilisation", "vente_marchandises")
    ):
        a.question = "Le règlement est-il au comptant (caisse ou banque) ou à crédit ?"
        a.score = 0.45
        return a

    score = 0.96
    if a.montant is None:
        score -= 0.35
    if a.moyen_paiement == "credit" and not a.tiers:
        score -= 0.15
    if a.moyen_paiement is None:
        score -= 0.2
    a.score = round(max(0.05, min(0.99, score)), 3)
    return a
