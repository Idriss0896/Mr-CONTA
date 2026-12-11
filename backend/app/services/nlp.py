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
    "regle", "reglement", "paie", "paye", "verse", "est", "doit", "pour",
    "en", "par", "au", "aux", "a", "du", "de", "des", "la", "le", "les", "sa",
    "son", "ses", "facture", "partiel", "partielle", "montant", "fcfa", "xof",
    "cfa", "f", "ce", "cette", "un", "une", "dans", "sur", "avec", "et", "ou",
    "nous", "leur", "leurs", "chez", "comptant", "credit", "banque", "caisse",
    "bancaire", "especes", "cheque", "virement", "mobile", "money",
}

IMMOBILISATION_MOTS = (
    "ordinateur", "informatique", "vehicule", "voiture", "camion", "mobilier",
    "machine", "terrain", "batiment", "immobilisation", "materiel", "equipement",
    "outillage", "logiciel", "brevet", "fonds de commerce", "moto", "mobylette",
    "climatiseur", "groupe electrogene", "photocopieur", "imprimante",
)

# Comptes de charge SYSCOHADA les plus courants, associés aux mots d'un énoncé.
# L'ordre compte : les expressions les plus précises sont testées en premier.
COMPTES_CHARGES: list[tuple[tuple[str, ...], str]] = [
    (("frais bancaire", "frais bancaires", "commission bancaire", "agios", "tenue de compte"), "631"),
    (("fourniture de bureau", "fournitures de bureau", "petit materiel", "petites fournitures"), "605"),
    (("charge sociale", "charges sociales", "cnss", "cotisation sociale", "cotisations sociales", "ipres"), "664"),
    (("impot", "impots", "patente", "taxe", "taxes", "tva a payer"), "641"),
    (("amende", "amendes", "penalite", "penalites"), "647"),
    (("droit d enregistrement", "droits d enregistrement", "enregistrement"), "646"),
    (("interet", "interets", "agios emprunt"), "671"),
    (("escompte", "escomptes"), "675"),
    (("amortissement", "amortissements", "dotation"), "681"),
    (("provision", "provisions", "depreciation", "depreciations"), "691"),
    (("salaire", "salaires", "paie", "remuneration", "remunerations", "personnel"), "661"),
    (("loyer", "loyers", "bail", "location", "locations", "charges locatives"), "622"),
    (("entretien", "reparation", "reparations", "maintenance", "depannage"), "624"),
    (("assurance", "assurances", "prime d assurance", "primes d assurance"), "625"),
    (("etude", "etudes", "recherche", "recherches", "documentation"), "626"),
    (("publicite", "publicites", "marketing", "communication", "annonce", "affiche"), "627"),
    (("telephone", "telephones", "internet", "telecom", "telecommunications", "forfait"), "628"),
    (("honoraire", "honoraires", "conseil", "conseils", "avocat", "expert comptable", "consultant"), "632"),
    (("formation", "formations", "seminaire", "atelier"), "633"),
    (("logiciel", "logiciels", "licence", "licences", "abonnement", "abonnements", "brevet", "brevets"), "634"),
    (("cotisation", "cotisations", "adhesion"), "635"),
    (("sous traitance", "sous traitant", "sous traitants", "prestataire externe"), "621"),
    (("transport", "transports", "frais de transport", "deplacement", "deplacements", "voyage", "voyages"), "618"),
    (("carburant", "carburants", "gasoil", "essence", "matiere combustible"), "604"),
    (("eau", "facture d eau"), "605"),
    (("electricite", "facture d electricite", "energie", "energies"), "605"),
    (("emballage", "emballages"), "608"),
    (("frais de telecom", "frais postaux", "courrier", "affranchissement"), "628"),
]

# Comptes de produit SYSCOHADA.
COMPTES_PRODUITS: list[tuple[tuple[str, ...], str]] = [
    (("produit fini", "produits finis"), "702"),
    (("produit intermediaire", "produits intermediaires"), "703"),
    (("produit residuel", "produits residuels", "dechet", "dechets"), "704"),
    (("travaux", "travaux factures"), "705"),
    (("service", "services", "prestation", "prestations", "honoraires factures"), "706"),
    (("location", "locations", "loyer recu", "loyers recus"), "707"),
    (("interet recu", "interets recus", "revenu financier"), "771"),
    (("escompte obtenu", "escomptes obtenus"), "773"),
    (("marchandise", "marchandises", "vente", "ventes"), "701"),
]

ACHEAT_MOTS = (
    "achat", "achete", "achetes", "acheté", "achetés", "acquisition", "acquiert",
    "acquis", "acquerir", "approvisionnement", "approvisionne", "approvisionné",
    "se procure", "se proccure", "commande", "commandé", "facture fournisseur",
)

VENTE_MOTS = (
    "vente", "ventes", "vend", "vends", "vendu", "vendus", "vendue", "vendues",
    "cede", "cède", "cédé", "cession", "ecoule", "écoule", "écoulé",
    "facture client", "facturation", "livraison", "livre", "livré", "honoraires factures",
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


def _contient(t: str, mots: tuple[str, ...]) -> bool:
    return any(mot in t for mot in mots)


@dataclass
class Analyse:
    type_operation: str | None = None
    tiers: str | None = None
    montant: Decimal | None = None
    remise: Decimal | None = None
    moyen_paiement: str | None = None  # caisse | banque | mobile | credit | None
    date_operation: date | None = None
    mode_tva: str | None = None  # ttc | ht | None
    compte_debit: str | None = None
    compte_credit: str | None = None
    score: float = 0.5
    question: str | None = None
    notes: list[str] = field(default_factory=list)


def _nombres(texte: str) -> list[Decimal]:
    # Dates au format numérique ou « 12 janvier 2026 ».
    nettoye = re.sub(r"\b\d{1,2}\s*[/-]\s*\d{1,2}\s*[/-]\s*\d{2,4}\b", " ", texte)
    nettoye = re.sub(
        r"\b\d{1,2}\s+(?:" + "|".join(MOIS) + r")\s+\d{2,4}\b", " ", nettoye, flags=re.IGNORECASE
    )
    nettoye = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", nettoye)

    valeurs: list[Decimal] = []

    # Montants exprimés en millions / milliers.
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(million|millions|mille)\b", nettoye, re.IGNORECASE):
        brut = m.group(1).replace(",", ".")
        try:
            base = Decimal(brut)
        except InvalidOperation:
            continue
        multiplicateur = Decimal(1000) if m.group(2).lower() in ("mille",) else Decimal(1_000_000)
        valeurs.append((base * multiplicateur).quantize(Decimal("1")))

    candidats = re.findall(r"\d{1,3}(?:[ \u00a0.]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?", nettoye)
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
    return valeurs


def _montant(texte: str) -> Decimal | None:
    valeurs = _nombres(texte)
    if not valeurs:
        return None
    return max(valeurs)


def _montant_remise(texte: str) -> Decimal | None:
    t = normaliser(texte)
    m = re.search(
        r"(remise|remises|rabais|ristourne|ristournes|escompte|escomptes)\s+(?:de\s+|d'un\s+|d'une\s+)?"
        r"(\d[\d\s.,]*)",
        t,
    )
    if not m:
        return None
    brut = m.group(2).replace(" ", "").replace(".", "").replace(",", ".")
    try:
        valeur = Decimal(brut)
    except InvalidOperation:
        return None
    return valeur if valeur > 0 else None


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
        motif2 = re.compile(
            r"\b(?:chez|auprès de|aupres de|de la part de|pour le compte de)\s+"
            r"([A-Za-zÀ-ÿ][\wÀ-ÿ'’\-]*(?:\s+[A-Za-zÀ-ÿ][\wÀ-ÿ'’\-]*){0,4})",
            flags=re.IGNORECASE,
        )
        m = motif2.search(texte)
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
    if any(x in t for x in ("mobile money", "orange money", "mtn", "moov", "wave", "monnaie electronique", "mobile")):
        return "mobile"
    if any(x in t for x in ("banque", "bancaire", "cheque", "chèque", "virement", "prelevement", "prélèvement", "domiciliation", "carte bancaire")):
        return "banque"
    if any(x in t for x in ("caisse", "espece", "especes", "cash", "liquide", "comptant", "especes")):
        return "caisse"
    return None


def _compte_charge(t: str) -> str | None:
    for mots, compte in COMPTES_CHARGES:
        if any(mot in t for mot in mots):
            return compte
    return None


def _compte_produit(t: str) -> str | None:
    for mots, compte in COMPTES_PRODUITS:
        if any(mot in t for mot in mots):
            return compte
    return None


def analyser(texte: str) -> Analyse:
    a = Analyse()
    t = normaliser(texte)
    a.date_operation = _date(texte)
    a.montant = _montant(texte)
    a.remise = _montant_remise(texte)
    a.tiers = _tiers(texte)
    a.moyen_paiement = _moyen(t)

    achat = _contient(t, ACHEAT_MOTS)
    vente = _contient(t, VENTE_MOTS)
    reglement = bool(
        re.search(r"\b(reglement|regle|regler|paiement|paye|payes|verse|versement|decaissement|solde|soldé|honore|rembourse|remboursement)\b", t)
    )
    encaissement = bool(
        re.search(r"\b(encaissement|encaisse|encaisses|recouvre|recouvrement|recu|receptionne|percoit|perception)\b", t)
    )
    client = "client" in t or "clients" in t or "cliente" in t
    fournisseur = "fournisseur" in t or "fournisseurs" in t

    # 1. Transfert interne banque → caisse.
    if "retrait" in t and ("banque" in t or "bancaire" in t) and "caisse" in t:
        a.type_operation = "virement_banque_caisse"

    # 1 bis. Emprunt reçu (les fonds entrent) : à distinguer d'un remboursement.
    elif "emprunt" in t and re.search(
        r"\b(recu|recois|obtenu|obtient|souscrit|contracte|accorde|debloque|emprunte)\b", t
    ) and not re.search(r"(rembours|echeance|interet)", t):
        a.type_operation = "emprunt_recu"

    # 2. Nature explicite : vente / achat.
    elif vente:
        if "immobilisation" in t or any(x in t for x in ("vehicule", "voiture", "camion", "ordinateur", "materiel")):
            a.type_operation = "vente_immobilisation"
        else:
            a.type_operation = "vente_services" if any(
                x in t for x in ("service", "services", "prestation", "prestations", "honoraire", "honoraires")
            ) else "vente_marchandises"
            if a.type_operation == "vente_marchandises":
                compte = _compte_produit(t)
                if compte and compte not in ("701",):
                    a.compte_credit = compte
                    a.notes.append(f"Compte de produit retenu : {compte}.")
    elif achat:
        if any(mot in t for mot in IMMOBILISATION_MOTS):
            a.type_operation = "achat_immobilisation"
        elif "matiere" in t or "matieres" in t or "matières" in t:
            a.type_operation = "achat_matieres"
        elif "marchandise" in t or "marchandises" in t:
            a.type_operation = "achat_marchandises"
        elif "fourniture" in t or "fournitures" in t:
            a.type_operation = "achat_fournitures"
        elif any(x in t for x in ("service", "services", "prestation", "prestations", "honoraire", "honoraires")):
            a.type_operation = "achat_services"
        else:
            compte = _compte_charge(t)
            if compte:
                a.type_operation = "charge_diverse"
                a.compte_debit = compte
                a.notes.append(f"Compte de charge retenu : {compte}.")
            else:
                a.type_operation = "achat_marchandises"

    # 3. Règlements et encaissements.
    elif reglement or encaissement:
        if client and not fournisseur:
            a.type_operation = "encaissement_client"
        elif fournisseur:
            if any(mot in t for mot in IMMOBILISATION_MOTS):
                a.type_operation = "reglement_immobilisation"
            else:
                a.type_operation = "reglement_fournisseur"
        elif "loyer" in t:
            a.type_operation = "paiement_loyer"
        elif any(x in t for x in ("salaire", "salaires", "paie", "personnel")):
            a.type_operation = "paiement_salaire"
        elif "emprunt" in t and re.search(r"(rembours|echeance)", t):
            a.type_operation = "remboursement_emprunt"
        elif "impot" in t or "taxe" in t:
            a.type_operation = "charge_diverse"
            a.compte_debit = "641"

    # 4. Dépenses et charges reconnues sans le mot « achat ».
    elif any(x in t for x in ("loyer", "loyers", "bail", "location", "locations")):
        a.type_operation = "paiement_loyer"
    elif any(x in t for x in ("salaire", "salaires", "paie", "personnel")):
        a.type_operation = "paiement_salaire"
    elif any(x in t for x in ("amortissement", "amortissements", "dotation")):
        a.type_operation = "charge_diverse"
        a.compte_debit = "681"
        a.compte_credit = "284"
    elif any(x in t for x in ("provision", "provisions", "depreciation", "depreciations")):
        a.type_operation = "charge_diverse"
        a.compte_debit = "691"
        a.compte_credit = "391"
    elif "emprunt" in t and not reglement:
        a.type_operation = "emprunt_recu"
    elif any(x in t for x in ("apport", "capital", "associe", "associes")):
        a.type_operation = "apport_capital"
    else:
        compte = _compte_charge(t)
        if compte:
            a.type_operation = "charge_diverse"
            a.compte_debit = compte

    # 5. Un client ou un fournisseur cité sans verbe : on en déduit la nature.
    if a.type_operation is None:
        if client and not fournisseur:
            a.type_operation = "vente_marchandises"
            a.notes.append("Client cité : opération interprétée comme une vente.")
        elif fournisseur and not client:
            a.type_operation = "achat_marchandises"
            a.notes.append("Fournisseur cité : opération interprétée comme un achat.")

    # Le crédit explicite prime sur un moyen implicite.
    if re.search(r"\b(a credit|à credit|a terme|à terme|echeance|échéance|30 jours|60 jours|90 jours)\b", t):
        a.moyen_paiement = "credit"
    if "credit" in t and a.moyen_paiement is None and not re.search(r"\bcredit de tva\b", t):
        a.moyen_paiement = "credit"

    # TVA.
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
    if a.remise:
        a.notes.append(f"Remise détectée : {a.remise} FCFA.")

    if a.type_operation is None:
        a.question = (
            "Je n'ai pas encore identifié la nature de cette opération. Précisez s'il s'agit "
            "d'un achat, d'une vente, d'un règlement, d'un encaissement ou d'une charge."
        )
        a.score = 0.2
        return a

    # Un achat/vente au comptant sans moyen explicite doit être précisé.
    # Les écritures non décaissées (amortissement, provision, dotation) en sont exemptées.
    sans_paiement = a.type_operation == "charge_diverse" and (a.compte_debit or "").startswith(
        ("68", "69", "85", "86", "87")
    )
    if (
        a.moyen_paiement is None
        and not sans_paiement
        and a.type_operation
        in (
            "achat_marchandises",
            "achat_fournitures",
            "achat_immobilisation",
            "achat_matieres",
            "charge_diverse",
            "vente_marchandises",
            "vente_services",
        )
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
