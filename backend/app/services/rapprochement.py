"""Rapprochement bancaire.

Compare un relevé bancaire (collé ou importé depuis une photo / un PDF) aux
écritures validées passées sur un compte de banque (classe 521 et suivants).
Le service reste volontairement déterministe : il rapproche les montants, signale
les opérations manquantes et propose des pistes d'écriture sans jamais valider
d'écriture à la place de l'utilisateur.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import EcritureValidee, PlanCompte

# Un montant monétaire : séparateurs de milliers, virgule décimale optionnelle.
MONTANT_RE = re.compile(
    r"(?<![\d/])(-|\+)?\s*("
    r"\d{1,3}(?:[ .\u00a0]\d{3})+(?:,\d{1,2})?"
    r"|\d{4,}(?:,\d{1,2})?"
    r")\s*(?:fcfa|f\s*cfa|xof|cfa|francs?)?",
    re.IGNORECASE,
)
DATE_RE = re.compile(
    r"^\s*(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{2,4})"
    r"|^\s*(\d{4})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})"
)
SOLDE_RE = re.compile(r"\bsolde\b", re.IGNORECASE)

MOTS_SORTIE = (
    "debit", "débit", "retrait", "sortie", "prelevement", "prélèvement",
    "cheque", "chèque", "emis", "émis", "paiement", "paye", "payé", "frais",
    "agios", "commission", "achat", "fournisseur", "loyer", "salaire",
    "virement emis", "virement émis",
)
MOTS_ENTREE = (
    "credit", "crédit", "versement", "encaissement", "encaisse", "encaissé",
    "recu", "reçu", "remise", "depot", "dépôt", "entree", "entrée",
    "virement recu", "virement reçu", "client",
)


class RapprochementErreur(ValueError):
    """Erreur lisible par l'utilisateur."""


@dataclass
class LigneReleve:
    date_operation: date | None
    libelle: str
    montant: Decimal
    sens: str  # "entree" | "sortie" | "inconnu"
    debit: Decimal
    credit: Decimal


@dataclass
class MouvementCompta:
    ecriture_id: int
    date_operation: date
    libelle: str
    reference_piece: str | None
    montant: Decimal
    debit: Decimal
    credit: Decimal


def _normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def _vers_decimal(brut: str) -> Decimal | None:
    valeur = brut.replace(" ", "").replace("\u00a0", "").replace(",", ".")
    try:
        return Decimal(valeur).quantize(Decimal("1"))
    except (InvalidOperation, ValueError):
        return None


def _extraire_date(ligne: str) -> date | None:
    m = DATE_RE.match(ligne)
    if not m:
        return None
    try:
        if m.group(1):
            jour, mois, annee = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            annee, mois, jour = int(m.group(4)), int(m.group(5)), int(m.group(6))
        if annee < 100:
            annee += 2000
        return date(annee, mois, jour)
    except ValueError:
        return None


def _montants(ligne: str) -> list[tuple[Decimal, str | None]]:
    resultat: list[tuple[Decimal, str | None]] = []
    sans_date = DATE_RE.sub("", ligne, count=1)
    for m in MONTANT_RE.finditer(sans_date):
        signe = m.group(1)
        valeur = _vers_decimal(m.group(2))
        if valeur is None:
            continue
        # Ignore les petits entiers qui ressemblent à des numéros de pièce.
        if valeur < 100 and not signe and "," not in m.group(2):
            continue
        resultat.append((valeur, signe))
    return resultat


def _sens(ligne: str, signe: str | None) -> str:
    minuscule = _normaliser(ligne)
    if signe == "-":
        return "sortie"
    if signe == "+":
        return "entree"
    # Colonnes explicites "D" / "C" en fin de ligne.
    if re.search(r"\b[dc]\s*$", minuscule):
        if minuscule.rstrip().endswith("d"):
            return "sortie"
        if minuscule.rstrip().endswith("c"):
            return "entree"
    sortie = any(mot in minuscule for mot in MOTS_SORTIE)
    entree = any(mot in minuscule for mot in MOTS_ENTREE)
    if sortie and not entree:
        return "sortie"
    if entree and not sortie:
        return "entree"
    return "inconnu"


def analyser_releve(texte: str) -> tuple[list[LigneReleve], Decimal | None, list[str]]:
    """Transforme un relevé bancaire en lignes structurées.

    Retourne les lignes, le solde final s'il est explicitement indiqué, et des
    avertissements sur les lignes ignorées.
    """
    lignes: list[LigneReleve] = []
    avertissements: list[str] = []
    solde_releve: Decimal | None = None
    solde_apres_ligne = False
    ignorees: list[str] = []

    for brute in texte.splitlines():
        ligne = re.sub(r"[ \t]+", " ", brute).strip()
        ligne = re.sub(r"^\s*(?:\d{1,2}\s*[.)\-:]\s*)", "", ligne)
        if not ligne:
            continue
        if re.match(r"^(page\s+\d+|releve|relevé|extrait|iban|bic|compte\s+n)", _normaliser(ligne)):
            continue

        montants = _montants(ligne)
        if not montants:
            ignorees.append(ligne)
            continue

        jour = _extraire_date(ligne)
        est_solde = bool(SOLDE_RE.search(ligne))

        if est_solde:
            valeur = montants[-1][0]
            signe = montants[-1][1]
            if signe == "-":
                valeur = -valeur
            solde_releve = valeur
            solde_apres_ligne = True
            continue

        # Sur une ligne de relevé, le montant est en général le dernier nombre.
        valeur, signe = montants[-1]
        sens = _sens(ligne, signe)
        montant = Decimal(0)
        if sens == "entree":
            montant = valeur
        elif sens == "sortie":
            montant = -valeur
        else:
            montant = valeur

        libelle = DATE_RE.sub("", ligne, count=1).strip(" |;:-")
        # Retire le montant du libellé pour l'affichage.
        libelle = MONTANT_RE.sub("", libelle).strip(" |;:-")
        libelle = re.sub(r"\s{2,}", " ", libelle) or ligne

        lignes.append(
            LigneReleve(
                date_operation=jour,
                libelle=libelle,
                montant=montant,
                sens=sens,
                debit=valeur if sens == "sortie" else Decimal(0),
                credit=valeur if sens == "entree" else Decimal(0),
            )
        )

    # Un solde placé en tête de relevé (avant les mouvements) est un solde initial.
    if solde_releve is not None and not solde_apres_ligne:
        avertissements.append("Le solde a été lu en tête de relevé.")
    if ignorees:
        apercu = "; ".join(ignorees[:3])
        avertissements.append(
            f"{len(ignorees)} ligne(s) du relevé sans montant ont été ignorée(s) : {apercu[:200]}"
        )
    if not lignes:
        raise RapprochementErreur(
            "Aucun mouvement bancaire n'a été détecté. Indiquez une date, un libellé et un montant "
            "par ligne (ex. : 08/01/2026 Virement fournisseur 150 000)."
        )
    return lignes, solde_releve, avertissements


def _mouvements_compta(
    db: Session, dossier_id: int, exercice_id: int, compte_banque: str
) -> list[MouvementCompta]:
    ecritures = list(
        db.scalars(
            select(EcritureValidee)
            .where(
                EcritureValidee.dossier_id == dossier_id,
                EcritureValidee.exercice_id == exercice_id,
            )
            .order_by(EcritureValidee.date_operation, EcritureValidee.id)
        )
    )
    mouvements: list[MouvementCompta] = []
    for e in ecritures:
        debit = sum((l.debit for l in e.lignes if l.compte_numero == compte_banque), Decimal(0))
        credit = sum((l.credit for l in e.lignes if l.compte_numero == compte_banque), Decimal(0))
        if debit == 0 and credit == 0:
            continue
        mouvements.append(
            MouvementCompta(
                ecriture_id=e.id,
                date_operation=e.date_operation,
                libelle=e.libelle,
                reference_piece=e.reference_piece,
                montant=debit - credit,
                debit=debit,
                credit=credit,
            )
        )
    return mouvements


def _ecart_jours(a: date | None, b: date) -> int:
    if a is None:
        return 999
    return abs((a - b).days)


def _piste_ecriture(ligne: LigneReleve, compte_banque: str) -> dict | None:
    texte = _normaliser(ligne.libelle)
    montant = abs(ligne.montant)
    if montant == 0:
        return None

    if any(mot in texte for mot in ("frais", "commission", "agios", "tenue de compte")):
        return {
            "libelle": "Frais bancaires",
            "compte_debit": "631",
            "compte_credit": compte_banque,
            "montant": montant,
            "explication": "Les frais et commissions bancaires sont une charge (classe 6) réglée par la banque.",
        }
    if any(mot in texte for mot in ("interet", "agios debiteur")):
        return {
            "libelle": "Intérêts bancaires",
            "compte_debit": "671",
            "compte_credit": compte_banque,
            "montant": montant,
            "explication": "Les intérêts d'emprunt sont une charge financière réglée par la banque.",
        }
    if "salaire" in texte or "paie" in texte:
        return {
            "libelle": "Paiement des salaires",
            "compte_debit": "421",
            "compte_credit": compte_banque,
            "montant": montant,
            "explication": "Le règlement des salaires solde la dette envers le personnel (compte 421).",
        }
    if "loyer" in texte:
        return {
            "libelle": "Paiement du loyer",
            "compte_debit": "622",
            "compte_credit": compte_banque,
            "montant": montant,
            "explication": "Le loyer est une charge de location (compte 622) réglée par la banque.",
        }
    if "retrait" in texte:
        return {
            "libelle": "Retrait banque → caisse",
            "compte_debit": "571",
            "compte_credit": compte_banque,
            "montant": montant,
            "explication": "Un retrait transfère des fonds de la banque vers la caisse (compte 571).",
        }
    if ligne.sens == "sortie" or any(
        mot in texte for mot in ("cheque", "chèque", "prelevement", "prélèvement", "virement emis", "fournisseur")
    ):
        return {
            "libelle": ligne.libelle or "Règlement par banque",
            "compte_debit": "401",
            "compte_credit": compte_banque,
            "montant": montant,
            "explication": "Sortie de banque à imputer en priorité sur les dettes fournisseurs (401).",
        }
    if ligne.sens == "entree" or any(
        mot in texte for mot in ("versement", "encaissement", "recu", "reçu", "client")
    ):
        return {
            "libelle": ligne.libelle or "Encaissement par banque",
            "compte_debit": compte_banque,
            "compte_credit": "411",
            "montant": montant,
            "explication": "Entrée de banque à imputer en priorité sur les créances clients (411).",
        }
    return None


def _intitule_compte(db: Session, numero: str) -> str:
    compte = db.scalar(select(PlanCompte).where(PlanCompte.numero == numero))
    return compte.intitule if compte else numero


def rapprocher(
    db: Session,
    dossier_id: int,
    exercice_id: int,
    compte_banque: str,
    texte: str,
    solde_releve_fourni: Decimal | None = None,
    tolerance_jours: int = 5,
) -> dict:
    compte = db.scalar(select(PlanCompte).where(PlanCompte.numero == compte_banque))
    if compte is None:
        raise RapprochementErreur(
            f"Le compte bancaire {compte_banque} n'existe pas dans le plan SYSCOHADA."
        )
    if not compte_banque.startswith("52"):
        raise RapprochementErreur(
            "Choisissez un compte de banque de la classe 52 (ex. 521 — Banques locales)."
        )

    lignes, solde_lu, avertissements = analyser_releve(texte)
    mouvements = _mouvements_compta(db, dossier_id, exercice_id, compte_banque)

    utilises: set[int] = set()
    rapprochees: list[dict] = []
    releve_non_rapproche: list[LigneReleve] = []

    for ligne in lignes:
        if ligne.montant == 0:
            releve_non_rapproche.append(ligne)
            continue
        candidats = [
            (index, m)
            for index, m in enumerate(mouvements)
            if index not in utilises and abs(m.montant) == abs(ligne.montant)
        ]
        # Priorise le bon sens, puis la date la plus proche.
        candidats.sort(
            key=lambda item: (
                0 if (ligne.sens == "inconnu" or (item[1].montant >= 0) == (ligne.montant >= 0)) else 1,
                _ecart_jours(ligne.date_operation, item[1].date_operation),
            )
        )
        choisi = next(
            (
                (index, m)
                for index, m in candidats
                if _ecart_jours(ligne.date_operation, m.date_operation) <= tolerance_jours
            ),
            None,
        )
        if choisi is None:
            releve_non_rapproche.append(ligne)
            continue
        index, mouvement = choisi
        utilises.add(index)
        rapprochees.append(
            {
                "releve": ligne,
                "compta": mouvement,
                "ecart_jours": _ecart_jours(ligne.date_operation, mouvement.date_operation),
            }
        )

    compta_non_rapproche = [m for index, m in enumerate(mouvements) if index not in utilises]

    solde_comptable = sum((m.montant for m in mouvements), Decimal(0))
    solde_releve = solde_releve_fourni if solde_releve_fourni is not None else solde_lu
    ecart = (solde_releve - solde_comptable) if solde_releve is not None else None

    pistes: list[dict] = []
    for ligne in releve_non_rapproche:
        piste = _piste_ecriture(ligne, compte_banque)
        if piste and piste not in pistes:
            pistes.append(piste)

    if ecart is not None and ecart == 0:
        conclusion = "Le relevé et la comptabilité concordent : aucun écart de solde."
    elif ecart is not None:
        conclusion = (
            f"Il reste un écart de {ecart:,.0f} FCFA entre le relevé et la comptabilité. "
            "Vérifiez les opérations non rapprochées et les écritures oubliées."
        ).replace(",", " ")
    else:
        conclusion = (
            "Solde du relevé non fourni : le rapprochement porte sur les mouvements. "
            "Ajoutez une ligne « Solde ... » ou saisissez le solde pour calculer l'écart."
        )
    if not mouvements:
        avertissements.append(
            "Aucune écriture validée ne mouvemente ce compte de banque pour l'exercice. "
            "Validez d'abord les écritures, puis relancez le rapprochement."
        )

    return {
        "compte_banque": compte_banque,
        "intitule_compte": compte.intitule,
        "solde_comptable": solde_comptable,
        "solde_releve": solde_releve,
        "ecart": ecart,
        "lignes_releve": lignes,
        "rapprochees": rapprochees,
        "releve_non_rapproche": releve_non_rapproche,
        "compta_non_rapproche": compta_non_rapproche,
        "pistes": pistes,
        "resume": conclusion,
        "avertissements": avertissements,
    }
