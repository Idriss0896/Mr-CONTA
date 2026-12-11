"""Assistant conversationnel MR CONTA.

Le moteur est volontairement local et déterministe : il s'appuie sur le plan
comptable SYSCOHADA chargé en base, sur les principes OHADA et sur un suivi de
conversation pour répondre aux questions de suivi (« explique encore », « et le
401 ? », « donne un exemple »…). Il ne dépend d'aucune API externe.
"""

from __future__ import annotations

import re
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Dossier, EcritureValidee, Exercice, PlanCompte
from ..schemas import AssistantOut
from .bilan import generer_bilan
from .export import expliquer_exercice
from .nlp import normaliser
from .plan_comptable import obtenir, rechercher
from .regles import PRINCIPES_SYSCOHADA

CLASSES_DESCRIPTION = {
    1: "ressources durables (capitaux propres et dettes financières)",
    2: "actif immobilisé (biens durables)",
    3: "stocks",
    4: "tiers (clients, fournisseurs, État, personnel)",
    5: "trésorerie (banque, caisse, mobile money)",
    6: "charges d'exploitation et financières",
    7: "produits d'exploitation et financiers",
    8: "charges et produits hors activités ordinaires (HAO)",
    9: "comptabilité analytique et engagements",
}

ROLE_CLASSE = {
    1: "Le compte augmente au crédit : il finance l'activité.",
    2: "Le compte augmente au débit : c'est un emploi durable.",
    3: "Le compte augmente au débit : c'est un stock détenu.",
    4: "Le sens dépend du tiers : créance au débit, dette au crédit.",
    5: "Le compte augmente au débit : c'est de la trésorerie disponible.",
    6: "Le compte augmente au débit : c'est une charge qui réduit le résultat.",
    7: "Le compte augmente au crédit : c'est un produit qui augmente le résultat.",
    8: "Le compte enregistre les opérations hors activités ordinaires.",
    9: "Le compte sert au suivi analytique et aux engagements.",
}

# Petits dictionnaires de définitions : ils permettent de répondre aux
# questions de vocabulaire (« que veut dire tiers ? », « c'est quoi le débit ? »)
# sans interroger la base et sans renvoyer une réponse générique.
LEXIQUE: dict[str, tuple[str, str]] = {
    "tiers": (
        "Tiers",
        "Un tiers est une personne physique ou morale extérieure à l'entreprise mais "
        "en relation avec elle : clients, fournisseurs, État, personnel, banques, "
        "associés.\n"
        "• 401 Fournisseurs : dettes envers les fournisseurs.\n"
        "• 411 Clients : créances sur les clients.\n"
        "• 42 Personnel : salaires et avances.\n"
        "• 43 Organismes sociaux, 44 État : cotisations, impôts et TVA.\n\n"
        "Quand je dis « le sens dépend du tiers », cela veut dire qu'un compte de "
        "tiers peut être à l'actif ou au passif selon la situation : une créance sur "
        "un client se débite (le client nous doit), une dette envers un fournisseur "
        "se crédite (nous lui devons). Le compte 401 est donc normalement créditeur, "
        "tandis que le 411 est normalement débiteur.",
    ),
    "creance": (
        "Créance",
        "Une créance est une somme qu'un tiers doit à l'entreprise, le plus souvent "
        "un client qui n'a pas encore payé. Elle figure à l'actif et se comptabilise "
        "au débit du compte 411 Clients. Quand le client règle, on crédite le 411 et "
        "on débite la banque (521) ou la caisse (571). Une créance impayée peut "
        "devenir douteuse et être dépréciée (débit 6817, crédit 491).",
    ),
    "dette": (
        "Dette",
        "Une dette est une somme que l'entreprise doit à un tiers : fournisseur, "
        "banque, État, personnel. Elle figure au passif et se comptabilise au crédit "
        "du compte concerné (401 Fournisseurs, 162 Emprunts, 442 État…). Au règlement, "
        "on débite la dette et on crédite la banque ou la caisse.",
    ),
    "solde": (
        "Solde",
        "Le solde d'un compte est la différence entre le total des débits et le total "
        "des crédits. S'il est positif, le compte est débiteur ; s'il est négatif, il "
        "est créditeur. Le solde permet de savoir ce que l'entreprise possède, doit ou "
        "a consommé sur un compte donné.",
    ),
    "piece comptable": (
        "Pièce comptable",
        "Une pièce comptable est le justificatif d'une écriture : facture, reçu, "
        "relevé bancaire, bulletin de paie, contrat. Elle doit être datée, identifiée "
        "et conservée pour justifier chaque enregistrement.",
    ),
    "compte": (
        "Compte",
        "Un compte est un cadre de classement qui regroupe les mouvements de même "
        "nature (clients, banque, ventes, salaires…). Il porte un numéro SYSCOHADA "
        "(par exemple 401, 521, 701), un intitulé, et se présente en deux colonnes : "
        "débit à gauche, crédit à droite.",
    ),
    "debit": (
        "Débit",
        "Le débit est la colonne de gauche d'un compte. On y enregistre :\n"
        "• l'augmentation d'un actif (banque, caisse, stock, immobilisation) ;\n"
        "• l'augmentation d'une charge (achat, loyer, salaire) ;\n"
        "• la diminution d'une dette ou d'un produit.\n"
        "Exemple : un achat de marchandises de 100 000 FCFA débite le compte 601.",
    ),
    "credit": (
        "Crédit",
        "Le crédit est la colonne de droite d'un compte. On y enregistre :\n"
        "• l'augmentation d'un passif (dette fournisseur, emprunt, capital) ;\n"
        "• l'augmentation d'un produit (vente, subvention) ;\n"
        "• la diminution d'un actif (sortie de banque, de caisse).\n"
        "Exemple : une vente de 100 000 FCFA crédite le compte 701.",
    ),
    "sens normal": (
        "Sens normal",
        "Le sens normal est le côté où le compte augmente habituellement : débit "
        "pour un actif ou une charge, crédit pour un passif ou un produit. Ce n'est "
        "pas une obligation : un compte peut avoir un solde contraire (un client "
        "créditeur, une banque créditrice) selon les opérations.",
    ),
    "mouvementable": (
        "Compte mouvementable",
        "Un compte mouvementable peut être utilisé directement dans une écriture. "
        "Un compte de regroupement (par exemple 40, 41, 44 ou 6) sert seulement à "
        "classer : on utilise ses sous-comptes (401, 411, 445, 601…).",
    ),
    "compte de bilan": (
        "Compte de bilan",
        "Un compte de bilan figure à l'actif ou au passif : classes 1 à 5. Il décrit "
        "le patrimoine (immobilisations, stocks, clients, banque, capital, dettes). "
        "Son solde est reporté à l'exercice suivant.",
    ),
    "compte de gestion": (
        "Compte de gestion",
        "Un compte de gestion enregistre les charges (classe 6) et les produits "
        "(classe 7) de l'exercice. Il sert à calculer le résultat et repart à zéro "
        "à la clôture.",
    ),
    "actif": (
        "Actif",
        "L'actif regroupe ce que l'entreprise possède ou ce qui lui est dû : "
        "immobilisations, stocks, créances clients, banque, caisse. Il se présente "
        "en haut du bilan, du plus durable au plus liquide.",
    ),
    "passif": (
        "Passif",
        "Le passif regroupe les ressources qui financent l'actif : capitaux propres "
        "(capital, réserves, résultat) et dettes (fournisseurs, emprunts, État, "
        "personnel).",
    ),
    "resultat": (
        "Résultat",
        "Le résultat est la différence entre les produits (classe 7) et les charges "
        "(classe 6). Un résultat positif est un bénéfice, un résultat négatif une "
        "perte. Il augmente les capitaux propres au passif du bilan.",
    ),
    "bilan": (
        "Bilan",
        "Le bilan est une photographie du patrimoine à la clôture : à l'actif ce que "
        "l'entreprise possède, au passif ce qu'elle doit et les capitaux propres. "
        "Total actif = total passif.",
    ),
    "journal": (
        "Journal",
        "Le journal est le registre chronologique de toutes les écritures. Chaque "
        "ligne indique la date, le compte, le libellé, le débit et le crédit. Le "
        "total des débits doit toujours égaler le total des crédits.",
    ),
    "grand livre": (
        "Grand livre",
        "Le grand livre reprend les écritures compte par compte. Il permet de "
        "connaître le détail et le solde de chaque compte, puis de préparer la "
        "balance.",
    ),
    "balance": (
        "Balance",
        "La balance liste tous les comptes avec leur total débit, leur total crédit "
        "et leur solde. Elle vérifie l'équilibre général de la comptabilité avant "
        "les états financiers.",
    ),
    "lettrage": (
        "Lettrage",
        "Le lettrage consiste à rapprocher une facture et son règlement pour marquer "
        "qu'ils se compensent. Il permet de repérer les factures impayées et de "
        "justifier le solde des comptes clients ou fournisseurs.",
    ),
    "rapprochement bancaire": (
        "Rapprochement bancaire",
        "Le rapprochement bancaire compare le solde du compte 521 en comptabilité "
        "avec le relevé de la banque. On identifie les opérations non encore "
        "enregistrées (frais bancaires, virements en attente, chèques non encaissés) "
        "et on explique l'écart.",
    ),
    "tva collectee": (
        "TVA collectée",
        "La TVA collectée est celle facturée aux clients sur les ventes. Elle est "
        "enregistrée au crédit du compte 443 et reversée à l'État après déduction de "
        "la TVA récupérable.",
    ),
    "tva deductible": (
        "TVA déductible",
        "La TVA déductible est celle payée sur les achats et charges. Elle est "
        "enregistrée au débit du compte 445 et vient en déduction de la TVA collectée "
        "pour calculer la TVA due.",
    ),
    "amortissement": (
        "Amortissement",
        "L'amortissement constate la perte de valeur d'une immobilisation sur sa "
        "durée d'utilisation : débit 681, crédit 28. Ce n'est pas une sortie de "
        "trésorerie, mais une charge qui réduit le résultat.",
    ),
    "provision": (
        "Provision",
        "Une provision couvre un risque ou une dépréciation probable : débit 691, "
        "crédit 39/49/59. Elle est réévaluée à chaque clôture et reprise si le risque "
        "disparaît.",
    ),
    "depreciation": (
        "Dépréciation",
        "Une dépréciation constate la perte de valeur d'un actif (stock obsolète, "
        "client douteux). Elle se traduit par une charge au débit et une réduction "
        "de la valeur de l'actif au crédit.",
    ),
    "charge": (
        "Charge",
        "Une charge est un coût supporté par l'entreprise pour son activité : achats, "
        "loyer, salaires, impôts, amortissements. Elle se débite et réduit le "
        "résultat.",
    ),
    "produit": (
        "Produit",
        "Un produit est une ressource générée par l'activité : ventes, prestations, "
        "subventions, intérêts reçus. Il se crédite et augmente le résultat.",
    ),
    "immobilisation": (
        "Immobilisation",
        "Une immobilisation est un bien durable utilisé par l'entreprise (matériel, "
        "véhicule, bâtiment, logiciel). Elle figure à l'actif et s'amortit sur sa "
        "durée d'utilité.",
    ),
    "stock": (
        "Stock",
        "Les stocks sont des biens ou fournitures destinés à être vendus ou consommés "
        "(classe 3). À la clôture, leur variation et leur éventuelle dépréciation "
        "sont enregistrées.",
    ),
    "tresorerie": (
        "Trésorerie",
        "La trésorerie regroupe la banque (521), la caisse (571) et le mobile money "
        "(552). Elle figure à l'actif du bilan.",
    ),
    "capital": (
        "Capital",
        "Le capital social représente les apports des associés. Il est enregistré au "
        "crédit du compte 101 et figure dans les capitaux propres au passif.",
    ),
    "apport": (
        "Apport",
        "Un apport est une ressource mise à la disposition de l'entreprise par les "
        "associés ou un tiers. L'apport en numéraire crédite le capital (101) et "
        "débite la banque (521).",
    ),
    "emprunt": (
        "Emprunt",
        "Un emprunt est une dette financière : réception des fonds au débit de la "
        "banque et au crédit du 162, intérêts au débit du 671, puis remboursement du "
        "capital au débit du 162.",
    ),
    "escompte": (
        "Escompte",
        "L'escompte est une réduction accordée ou obtenue pour un règlement anticipé. "
        "Accordé, c'est une charge financière (675) ; obtenu, c'est un produit "
        "financier (773).",
    ),
    "remise": (
        "Remise",
        "Une remise réduit le prix convenu. Sur un achat, elle diminue la charge "
        "(comptes 6019 et suivants) ; sur une vente, elle diminue le produit "
        "(comptes 7019 et suivants).",
    ),
    "ecriture": (
        "Écriture",
        "Une écriture comptable enregistre une opération en partie double : au moins "
        "un compte débité et un compte crédité, pour le même montant total. Elle est "
        "datée, libellée et justifiée par une pièce.",
    ),
    "partie double": (
        "Partie double",
        "La partie double impose que chaque opération soit enregistrée dans au moins "
        "deux comptes, avec un total débit égal au total crédit. C'est le fondement "
        "de l'équilibre comptable.",
    ),
    "exercice": (
        "Exercice",
        "Un exercice est une période comptable, généralement de 12 mois. On y "
        "rattache les charges et les produits de l'année, puis on établit le bilan et "
        "le compte de résultat.",
    ),
    "ht": (
        "HT et TTC",
        "HT signifie hors taxes : le montant sans TVA. TTC signifie toutes taxes "
        "comprises : le montant avec la TVA. Pour passer du HT au TTC, on ajoute la "
        "TVA ; pour passer du TTC au HT, on la retire.",
    ),
    "ttc": (
        "HT et TTC",
        "HT signifie hors taxes : le montant sans TVA. TTC signifie toutes taxes "
        "comprises : le montant avec la TVA. Pour passer du HT au TTC, on ajoute la "
        "TVA ; pour passer du TTC au HT, on la retire.",
    ),
    "debit et credit": (
        "Débit et crédit",
        "Le débit est la colonne de gauche, le crédit la colonne de droite. Chaque "
        "écriture doit avoir un total débit égal au total crédit.\n"
        "• Débit : augmentation d'un actif ou d'une charge, diminution d'un passif "
        "ou d'un produit.\n"
        "• Crédit : augmentation d'un passif ou d'un produit, diminution d'un actif.\n"
        "Exemple : vente à crédit de 100 000 FCFA → débit 411 Clients 100 000, "
        "crédit 701 Ventes 100 000.",
    ),
    "charge et produit": (
        "Charge et produit",
        "La charge est un coût supporté par l'entreprise (classe 6) : elle se débite "
        "et réduit le résultat. Le produit est une ressource générée par l'activité "
        "(classe 7) : il se crédite et augmente le résultat. Résultat = produits − "
        "charges.",
    ),
    "actif et passif": (
        "Actif et passif",
        "L'actif montre ce que l'entreprise possède ou ce qui lui est dû "
        "(immobilisations, stocks, clients, banque). Le passif montre comment cet "
        "actif est financé (capitaux propres, emprunts, fournisseurs). Le total des "
        "deux colonnes est toujours égal.",
    ),
    "amortissement et provision": (
        "Amortissement et provision",
        "L'amortissement constate une perte de valeur prévisible et systématique "
        "d'une immobilisation (débit 681, crédit 28). La provision couvre un risque "
        "ou une dépréciation incertaine (débit 691, crédit 39/49/59). "
        "L'amortissement suit un plan ; la provision est réévaluée à chaque clôture.",
    ),
}


def _fmt(valeur: Decimal | int | float | str) -> str:
    try:
        n = float(valeur)
    except (TypeError, ValueError):
        return str(valeur)
    return f"{n:,.0f}".replace(",", " ") + " FCFA"


def _profil(*questions: str) -> list[str]:
    return [q for q in questions if q]


def _terme_lexique(bas: str) -> str | None:
    """Retourne le terme connu le plus précis présent dans le message."""
    for terme in sorted(LEXIQUE, key=len, reverse=True):
        if re.search(r"\b" + re.escape(terme) + r"\b", bas):
            return terme
    return None


def _est_question_definition(bas: str) -> bool:
    return bool(
        re.search(
            r"(que veut dire|ca veut dire|qu'est[- ]?ce (que|c'est)|c'est quoi|"
            r"signifie|definition|definis|sens (du|de la|des|de l)|"
            r"explique[- ]moi (le mot|le terme|ce mot|ce terme)|que signifie)",
            bas,
        )
    )


def _question_courte_sur_terme(bas: str) -> bool:
    mots = re.findall(r"[a-z]+", bas)
    return ("?" in bas and len(mots) <= 5) or len(mots) <= 2


def _definition(terme: str) -> AssistantOut:
    titre, texte = LEXIQUE[terme]
    return AssistantOut(
        reponse=f"{titre}\n{texte}",
        intention="definition",
        suggestions=_profil(
            "Donne-moi un exemple d'écriture",
            "Quelle est la différence entre débit et crédit ?",
            "Explique le compte 401",
            "Comment fonctionne la TVA ?",
        ),
    )


MOTS_SUIVI = {
    "explique", "expliquer", "expliques", "detaille", "detailler", "encore", "plus",
    "simple", "exemple", "exemples", "pourquoi", "comment", "celui", "celle", "cela",
    "pareil", "aussi", "donne", "donner", "montre", "voir", "avec", "dans", "pour",
    "alors", "donc", "quoi", "peux", "peut", "veux", "veut", "stp", "merci", "svp",
}


def _a_nouveau_sujet(message: str) -> bool:
    """Vrai si le message introduit un thème autre qu'une simple relance."""
    mots = re.findall(r"[a-z]+", normaliser(message))
    return any(len(mot) >= 4 and mot not in MOTS_SUIVI for mot in mots)


MOTS_VIDES = {
    "quel", "quelle", "quels", "quelles", "compte", "comptes", "comptabiliser",
    "enregistrer", "imputer", "pour", "le", "la", "les", "un", "une", "des", "de",
    "du", "dans", "en", "est", "ce", "cette", "je", "dois", "il", "faut", "comment",
    "ou", "sur", "avec", "et", "a", "au", "aux", "mon", "ma", "mes", "son", "sa",
    "ses", "leur", "leurs", "l", "d", "qu", "s", "n", "c", "t", "m",
}


def _mots_cles(texte: str) -> str:
    """Retire les mots vides et la ponctuation pour chercher un compte."""
    mots = normaliser(texte).replace("'", " ")
    mots = re.sub(r"[^a-z0-9 ]+", " ", mots)
    gardes = [mot for mot in mots.split() if mot not in MOTS_VIDES]
    return " ".join(gardes).strip()


def _compte_suivi(
    db: Session, message: str, historique: list[dict], sujet: str | None = None
) -> PlanCompte | None:
    """Retrouve le dernier compte évoqué dans le message ou la conversation."""
    textes = [message]
    # On n'hérite du compte de l'historique que si l'utilisateur relance sans
    # introduire un nouveau thème (ex. « explique encore », « et celui-là ? »).
    if sujet is None and not _a_nouveau_sujet(message):
        for tour in reversed(historique):
            texte = str(tour.get("texte") or "")
            if texte:
                textes.append(texte)

    for texte in textes:
        # On retire dates et montants pour éviter de confondre 150 000 avec un compte.
        nettoye = re.sub(r"\b\d{1,2}\s*[/-]\s*\d{1,2}\s*[/-]\s*\d{2,4}\b", " ", texte)
        nettoye = re.sub(r"\d{1,3}(?:[ \u00a0.]\d{3})+", " ", nettoye)
        for numero in re.findall(r"\b(\d{2,8})\b", nettoye):
            compte = obtenir(db, numero)
            if compte is not None:
                return compte
    return None


def _sujet_suivi(historique: list[dict], message: str) -> str | None:
    sujets = [
        ("tva", ("tva", "taxe sur la valeur")),
        ("amortissement", ("amortissement", "amortir", "dotation")),
        ("provision", ("provision", "depreciation", "dépréciation")),
        ("immobilisation", ("immobilisation", "immobilis", "ordinateur", "vehicule", "matériel")),
        ("salaire", ("salaire", "paie", "personnel", "cnss")),
        ("loyer", ("loyer", "bail", "location")),
        ("emprunt", ("emprunt", "interet", "intérêt")),
        ("stock", ("stock", "stocks", "inventaire")),
        ("escompte", ("escompte", "remise", "ristourne", "rabais")),
        ("bilan", ("bilan", "actif", "passif", "resultat")),
        ("journal", ("journal", "ecriture", "écriture")),
        ("rapprochement", ("rapprochement", "releve", "relevé")),
        ("plan", ("plan comptable", "classe", "compte")),
        ("loi", ("loi", "ohada", "acte uniforme", "syscohada", "referentiel", "référentiel")),
    ]

    def chercher(texte: str, generique: bool = True) -> str | None:
        t = normaliser(texte)
        for sujet, mots in sujets:
            if not generique and sujet in ("plan", "bilan", "journal"):
                continue
            if any(mot in t for mot in mots):
                return sujet
        return None

    trouve = chercher(message)
    if trouve is not None:
        return trouve
    # On ne reprend un thème ancien que pour une vraie relance, et seulement
    # sur les derniers tours de conversation.
    if _a_nouveau_sujet(message):
        return None
    recent = " ".join(
        str(h.get("texte") or "") for h in historique[-6:] if h.get("role") == "user"
    )
    return chercher(recent, generique=False)


def _detail_compte(compte: PlanCompte, approfondi: bool = False) -> AssistantOut:
    classe = compte.classe
    description = CLASSES_DESCRIPTION.get(classe, "compte du référentiel SYSCOHADA")
    role = ROLE_CLASSE.get(classe, "Le sens dépend de la nature de l'opération.")
    nature = "compte de bilan" if compte.nature == "bilan" else "compte de gestion"
    mouvement = (
        "Il est mouvementable : on peut l'utiliser dans une écriture."
        if compte.mouvementable
        else "C'est un compte de regroupement : il sert à classer, on ne l'utilise pas directement dans une écriture."
    )
    sens = "débit" if compte.sens_normal == "debit" else "crédit"

    exemples = {
        1: "Exemple : un apport de 5 000 000 FCFA crédite le 101 Capital social et débite la banque 521.",
        2: "Exemple : un ordinateur acheté 400 000 FCFA à crédit débite le 2442 Matériel informatique et crédite le 404.",
        3: "Exemple : une entrée de marchandises en stock débite le 311 Marchandises.",
        4: "Exemple : une vente à crédit de 300 000 FCFA débite le 411 Clients et crédite le 701.",
        5: "Exemple : un règlement par banque de 150 000 FCFA crédite le 521 Banques locales.",
        6: "Exemple : un loyer de 100 000 FCFA débite le 622 et crédite la banque ou la caisse.",
        7: "Exemple : une vente de 180 000 FCFA crédite le 701 et débite la caisse ou le client.",
        8: "Exemple : une cession d'immobilisation se comptabilise via les comptes 81/82/84.",
    }
    texte = (
        f"Le compte {compte.numero} — {compte.intitule}\n"
        f"• Classe {classe} : {description}.\n"
        f"• Nature : {nature}.\n"
        f"• Sens normal : {sens}.\n"
        f"• {mouvement}\n"
        f"• {role}"
    )
    if approfondi:
        texte += "\n" + exemples.get(classe, "Je peux détailler une écriture précise si vous me donnez l'opération.")
    texte += (
        "\n\nJe peux aussi vous montrer les comptes voisins, expliquer la TVA ou enregistrer "
        "une opération avec ce compte."
    )
    return AssistantOut(
        reponse=texte,
        intention="compte",
        compte=compte,
        suggestions=_profil(
            f"Explique encore le compte {compte.numero} avec un exemple",
            f"Quels comptes sont proches du {compte.numero} ?",
            "Comment fonctionne la TVA ?",
            "Fais le bilan de mon exercice",
        ),
    )


def _liste_comptes(db: Session, q: str, classe: int | None = None) -> AssistantOut:
    comptes = rechercher(db, q, classe, 6)
    if not comptes:
        return AssistantOut(
            reponse=(
                f"Je ne trouve pas de compte SYSCOHADA pour « {q} ». Reformulez avec un mot "
                "simple (loyer, assurance, publicité, salaire, banque, client…) ou donnez un numéro."
            ),
            intention="plan",
            suggestions=_profil(
                "Montre-moi les comptes de la classe 6",
                "Quel compte pour un loyer ?",
                "Quel compte pour la TVA ?",
            ),
        )
    lignes = "\n".join(
        f"• {c.numero} — {c.intitule} (classe {c.classe}, sens normal {c.sens_normal})"
        for c in comptes
    )
    return AssistantOut(
        reponse=f"Voici les comptes SYSCOHADA les plus proches de « {q} » :\n{lignes}",
        intention="plan",
        suggestions=_profil(
            f"Explique le compte {comptes[0].numero}",
            "Comment enregistrer cette dépense ?",
            "Quels comptes sont voisins ?",
        ),
    )


def _principes_ohada() -> AssistantOut:
    principes = "\n".join(f"• {p}" for p in PRINCIPES_SYSCOHADA)
    return AssistantOut(
        reponse=(
            "Je m'appuie sur le SYSCOHADA révisé 2018 (Acte uniforme OHADA relatif au droit "
            "comptable et à l'information financière, AUDCIF). Les grands principes sont :\n"
            f"{principes}\n\n"
            "Textes et obligations applicables :\n"
            "• AUDCIF : tenue d'une comptabilité, journal, grand-livre et balance ; "
            "états financiers annuels (bilan, compte de résultat, tableau des flux de "
            "trésorerie et notes annexes).\n"
            "• AUSCGIE : les sociétés commerciales doivent établir des comptes annuels et "
            "les faire approuver par l'assemblée des associés.\n"
            "• Code général des impôts de l'État concerné : TVA, impôt sur les bénéfices, "
            "retenues à la source et déclarations périodiques.\n"
            "• Le plan comptable officiel révisé comporte 1 343 comptes ; MR CONTA les charge "
            "tous et contrôle l'équilibre de chaque écriture.\n\n"
            "Concrètement, chaque opération est justifiée par une pièce, enregistrée au bon "
            "journal, puis reprise dans le grand-livre et la balance avant la clôture."
        ),
        intention="loi",
        suggestions=_profil(
            "Explique-moi le principe de prudence",
            "Quelles sont les obligations comptables d'une PME ?",
            "Comment fonctionne la TVA ?",
            "Montre-moi le bilan de mon exercice",
        ),
    )


def _tva(dossier: Dossier) -> AssistantOut:
    taux = _fmt(dossier.taux_tva_defaut)
    return AssistantOut(
        reponse=(
            "La TVA en SYSCOHADA :\n"
            "• 443 État, TVA facturée : la TVA collectée sur les ventes (au crédit).\n"
            "• 445 État, TVA récupérable : la TVA payée sur les achats (au débit).\n"
            "• 444 État, TVA due ou crédit de TVA : la TVA à payer ou à reporter.\n"
            "• 447 État, impôts retenus à la source.\n\n"
            "Exemple sur une vente de 100 000 FCFA HT à 18 % :\n"
            "• Débit 411 ou 521 : 118 000 FCFA\n"
            "• Crédit 701 : 100 000 FCFA\n"
            "• Crédit 443 : 18 000 FCFA\n\n"
            "Sur un achat de 100 000 FCFA HT : débit 601 pour 100 000, débit 445 pour 18 000, "
            "crédit 401 ou 521 pour 118 000. Si l'énoncé donne un montant TTC, je décompose ; "
            "s'il donne un montant HT, j'ajoute la TVA. Le taux configuré pour ce dossier est "
            f"{taux}. Si l'énoncé ne parle pas de TVA, je n'en applique pas automatiquement."
        ),
        intention="message",
        suggestions=_profil(
            "Enregistre une vente avec TVA",
            "Comment déclarer la TVA due ?",
            "Explique le compte 445",
            "Fais le bilan de mon exercice",
        ),
    )


def _amortissement() -> AssistantOut:
    return AssistantOut(
        reponse=(
            "L'amortissement constate la perte de valeur d'une immobilisation :\n"
            "• Débit 681 Dotations aux amortissements d'exploitation.\n"
            "• Crédit 28 Amortissements des immobilisations.\n\n"
            "Exemple : un ordinateur de 600 000 FCFA amorti sur 3 ans en linéaire donne "
            "200 000 FCFA par an : débit 681 pour 200 000, crédit 2842 pour 200 000. "
            "L'amortissement n'est pas une sortie de trésorerie ; il réduit le résultat et la "
            "valeur nette de l'actif. Le plan d'amortissement dépend de la durée d'utilité et du "
            "mode choisi (linéaire ou dégressif)."
        ),
        intention="message",
        suggestions=_profil(
            "Comment enregistrer un achat d'immobilisation ?",
            "Explique le compte 681",
            "Quelle est la différence entre amortissement et provision ?",
            "Fais le bilan de mon exercice",
        ),
    )


def _immobilisation() -> AssistantOut:
    return AssistantOut(
        reponse=(
            "Pour une immobilisation, je choisis d'abord le compte d'actif :\n"
            "• 213 Logiciels et sites internet\n"
            "• 222 Terrains\n"
            "• 231 Bâtiments\n"
            "• 241 Matériel et outillage\n"
            "• 244 Matériel et mobilier (2442 pour le matériel informatique)\n"
            "• 245 Matériel de transport (2451 automobile)\n\n"
            "Ensuite la contrepartie : 404 Fournisseurs d'acquisitions d'immobilisations si "
            "l'achat est à crédit, 521 Banque ou 571 Caisse si le paiement est immédiat. "
            "Exemple : ordinateur de 400 000 FCFA à crédit → débit 2442, crédit 404. "
            "La TVA récupérable va au débit du 445. Enfin, l'amortissement se constate par le "
            "débit 681 et le crédit 28."
        ),
        intention="message",
        suggestions=_profil(
            "Comment amortir cette immobilisation ?",
            "Quel compte pour un véhicule ?",
            "Explique le compte 404",
            "Enregistre un achat d'immobilisation",
        ),
    )


def _salaire() -> AssistantOut:
    return AssistantOut(
        reponse=(
            "Pour la paie, le raisonnement SYSCOHADA est le suivant :\n"
            "• 661 Rémunérations directes versées au personnel : charge au débit.\n"
            "• 664 Charges sociales : cotisations patronales au débit.\n"
            "• 422 Personnel, rémunérations dues : ce qui reste à payer au personnel (crédit).\n"
            "• 431 Sécurité sociale : cotisations à verser (crédit).\n"
            "• 447 État, impôts retenus à la source : retenues fiscales (crédit).\n"
            "• 521 Banque ou 571 Caisse : le paiement (crédit).\n\n"
            "Exemple simplifié : salaire brut 200 000 FCFA payé par banque → débit 661 pour "
            "200 000, crédit 521 pour 200 000. Avec cotisations et retenues, on ventile entre "
            "422, 431 et 447."
        ),
        intention="message",
        suggestions=_profil(
            "Comment enregistrer les cotisations sociales ?",
            "Explique le compte 661",
            "Comment fonctionne la TVA ?",
            "Aide-moi à traiter un exercice",
        ),
    )


def _emprunt() -> AssistantOut:
    return AssistantOut(
        reponse=(
            "Un emprunt se suit sur trois temps :\n"
            "1. Réception des fonds : débit 521 Banque, crédit 162 Emprunts et dettes auprès des "
            "établissements de crédit.\n"
            "2. Intérêts : débit 671 Intérêts des emprunts, crédit 521.\n"
            "3. Remboursement : débit 162 pour le capital, débit 671 pour les intérêts, crédit 521 "
            "pour le total décaissé.\n\n"
            "Le compte 162 figure au passif du bilan ; les intérêts sont une charge financière."
        ),
        intention="message",
        suggestions=_profil(
            "Explique le compte 162",
            "Comment enregistrer un remboursement d'emprunt ?",
            "Quel compte pour les intérêts ?",
            "Fais le bilan de mon exercice",
        ),
    )


def _escompte() -> AssistantOut:
    return AssistantOut(
        reponse=(
            "Les remises, rabais, ristournes et escomptes se traitent selon le sens :\n"
            "• Sur un achat, une remise obtenue réduit la charge : comptes 6019, 6029, 6049 ou "
            "6059 (Rabais, Remises et Ristournes obtenus).\n"
            "• Sur une vente, une remise accordée réduit le produit : comptes 7019 et suivants "
            "(Rabais, Remises et Ristournes accordés).\n"
            "• Un escompte de règlement obtenu est un produit financier (773) ; accordé, c'est une "
            "charge financière (675).\n\n"
            "Dans un énoncé, je lis le montant net après remise si la remise est explicitement "
            "chiffrée. Sinon, je retiens le montant principal et je signale la remise."
        ),
        intention="message",
        suggestions=_profil(
            "Enregistre une vente avec remise",
            "Explique le compte 7019",
            "Comment fonctionne la TVA ?",
            "Aide-moi à traiter un exercice",
        ),
    )


def _capacites() -> AssistantOut:
    return AssistantOut(
        reponse=(
            "Je suis MR CONTA, votre comptable SYSCOHADA. Voici ce que je sais faire :\n"
            "• Lire un énoncé, un PDF, un Word, un Excel, un TXT ou un CSV et repérer chaque opération.\n"
            "• Comprendre les mots de la finance et de la gestion (acquisition, cession, remise, "
            "escompte, règlement, encaissement, dotation, provision…).\n"
            "• Choisir les comptes officiels du plan SYSCOHADA et produire le tableau d'imputation "
            "(compte, libellé, débit, crédit).\n"
            "• Enregistrer les écritures au journal, calculer la TVA et contrôler l'équilibre.\n"
            "• Préparer le bilan, le journal, le rapprochement bancaire et les exports Excel, Word et PDF.\n"
            "• Expliquer chaque compte, les principes OHADA et les règles débit/crédit.\n\n"
            "Donnez-moi un exercice ou posez-moi une question : je réponds et je peux enchaîner "
            "sur le suivi (TVA, amortissement, bilan, rapprochement)."
        ),
        intention="message",
        suggestions=_profil(
            "Explique-moi le compte 401",
            "Comment fonctionne la TVA ?",
            "Comment enregistrer un achat d'immobilisation ?",
            "Fais le bilan de mon exercice",
        ),
    )


def _reponse_suivi(
    db: Session,
    dossier: Dossier,
    exercice: Exercice,
    message: str,
    historique: list[dict],
    sujet: str | None,
    compte: PlanCompte | None,
) -> AssistantOut | None:
    bas = normaliser(message)
    suivi = bool(
        re.search(
            r"\b(explique|expliquer|detaille|détailler|encore|plus|simple|exemple|pourquoi|"
            r"comment|ca|cela|celui|celui-la|ce compte|et pour|et le|et la|pareil|aussi)\b",
            bas,
        )
    )
    if not suivi:
        return None

    if compte is not None:
        return _detail_compte(compte, approfondi=True)
    if sujet == "tva":
        return _tva(dossier)
    if sujet == "amortissement":
        return _amortissement()
    if sujet == "immobilisation":
        return _immobilisation()
    if sujet == "salaire":
        return _salaire()
    if sujet == "emprunt":
        return _emprunt()
    if sujet == "escompte":
        return _escompte()
    if sujet == "bilan":
        return _bilan(db, dossier, exercice)
    if sujet == "journal":
        return _journal(db, dossier, exercice)
    if sujet == "rapprochement":
        return _rapprochement(db, dossier, exercice)
    if sujet == "loi":
        return _principes_ohada()
    if sujet == "plan":
        return _capacites()
    # Relance du type « et pour l'assurance ? » : on cherche le compte évoqué.
    mots = _mots_cles(message)
    if len(mots) >= 3:
        return _liste_comptes(db, mots)
    return None


def _bilan(db: Session, dossier: Dossier, exercice: Exercice) -> AssistantOut:
    nb = _nb_ecritures(db, dossier, exercice)
    if nb == 0:
        return AssistantOut(
            reponse=(
                "Je n'ai pas encore d'écritures pour cet exercice. Donnez-moi un énoncé ou "
                "décrivez une opération : je tiendrai le journal, puis je préparerai le bilan."
            ),
            intention="bilan",
            suggestions=_profil("Aide-moi à traiter un exercice", "Comment fonctionne la TVA ?"),
        )
    data = generer_bilan(db, dossier, exercice)
    etat = "équilibré" if data.equilibre else f"déséquilibré (écart {_fmt(data.ecart)})"
    return AssistantOut(
        reponse=(
            f"Bilan SYSCOHADA de l'exercice, à partir de {nb} écriture(s) :\n"
            f"• Total actif net : {_fmt(data.total_actif_net)}\n"
            f"• Total passif : {_fmt(data.total_passif)}\n"
            f"• Résultat de l'exercice : {_fmt(data.resultat)}\n"
            f"Le bilan est {etat}. Ouvrez-le pour le détail par poste."
        ),
        intention="bilan",
        suggestions=_profil(
            "Explique-moi le résultat de l'exercice",
            "Voir le journal de l'exercice",
            "Fais un rapprochement bancaire",
            "Comment as-tu fait cet exercice ?",
        ),
    )


def _journal(db: Session, dossier: Dossier, exercice: Exercice) -> AssistantOut:
    nb = _nb_ecritures(db, dossier, exercice)
    if nb == 0:
        return AssistantOut(
            reponse="Le journal est vide pour cet exercice. Donnez-moi un énoncé à traiter.",
            intention="journal",
            suggestions=_profil("Aide-moi à traiter un exercice"),
        )
    return AssistantOut(
        reponse=(
            f"Le journal compte {nb} écriture(s) équilibrée(s), classées par date. Je peux vous "
            "l'afficher avec les comptes, les débits et les crédits, ou l'exporter en Excel, Word "
            "ou PDF."
        ),
        intention="journal",
        suggestions=_profil(
            "Exporte le journal en Excel",
            "Fais le bilan de mon exercice",
            "Comment as-tu fait cet exercice ?",
        ),
    )


def _rapprochement(db: Session, dossier: Dossier, exercice: Exercice) -> AssistantOut:
    nb = _nb_ecritures(db, dossier, exercice)
    if nb == 0:
        return AssistantOut(
            reponse=(
                "Je n'ai pas encore d'écritures pour cet exercice. Importez d'abord votre énoncé, "
                "puis je pourrai préparer le rapprochement bancaire."
            ),
            intention="rapprochement",
            suggestions=_profil("Aide-moi à traiter un exercice"),
        )
    banques = list(
        db.scalars(
            select(PlanCompte)
            .where(PlanCompte.numero.like("52%"), PlanCompte.mouvementable.is_(True))
            .order_by(PlanCompte.numero)
        )
    )
    liste = ", ".join(f"{b.numero} {b.intitule}" for b in banques[:4]) or "aucun compte 52"
    return AssistantOut(
        reponse=(
            "Rapprochement bancaire prêt à démarrer. Comptes de banque disponibles : "
            f"{liste}. Déposez votre relevé (ou collez ses lignes) : je le compare aux "
            f"{nb} écriture(s) du journal, je signale les opérations manquantes et je propose "
            "les imputations, notamment les frais bancaires au 631."
        ),
        intention="rapprochement",
        suggestions=_profil(
            "Ouvre la page rapprochement",
            "Comment comptabiliser les frais bancaires ?",
            "Fais le bilan de mon exercice",
        ),
    )


def _nb_ecritures(db: Session, dossier: Dossier, exercice: Exercice) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(EcritureValidee)
            .where(
                EcritureValidee.dossier_id == dossier.id,
                EcritureValidee.exercice_id == exercice.id,
            )
        )
        or 0
    )


# Petits faits usuels : ils évitent une réponse d'échec sur une question simple
# et permettent de rester conversationnel en dehors du champ comptable strict.
FAITS_GENERAUX: list[tuple[tuple[str, ...], str]] = [
    (("capitale", "senegal"), "La capitale du Sénégal est Dakar."),
    (("capitale", "cote d ivoire"), "La capitale officielle de la Côte d'Ivoire est Yamoussoukro (Abidjan en est la capitale économique)."),
    (("capitale", "mali"), "La capitale du Mali est Bamako."),
    (("capitale", "benin"), "La capitale du Bénin est Porto-Novo (Cotonou en est la capitale économique)."),
    (("capitale", "togo"), "La capitale du Togo est Lomé."),
    (("capitale", "burkina"), "La capitale du Burkina Faso est Ouagadougou."),
    (("capitale", "niger"), "La capitale du Niger est Niamey."),
    (("capitale", "guinee"), "La capitale de la Guinée est Conakry."),
    (("capitale", "cameroun"), "La capitale du Cameroun est Yaoundé."),
    (("capitale", "france"), "La capitale de la France est Paris."),
    (("siege", "ohada"), "Le siège permanent de l'OHADA est à Yaoundé, au Cameroun."),
    (("ohada", "creation"), "L'OHADA a été créée par le traité de Port-Louis le 17 octobre 1993."),
    (("syscohada", "2017"), "Le SYSCOHADA révisé a été adopté en 2017 et s'applique depuis le 1er janvier 2018 (états financiers personnels) et 2019 (comptes consolidés)."),
    (("monnaie", "senegal"), "Le Sénégal utilise le franc CFA (XOF)."),
    (("devise", "senegal"), "La devise du Sénégal est le franc CFA (XOF)."),
    (("taux", "tva", "senegal"), "Le taux normal de TVA au Sénégal est de 18 %."),
    (("taux", "tva", "cote d ivoire"), "Le taux normal de TVA en Côte d'Ivoire est de 18 %."),
]


def _fait_general(bas: str) -> str | None:
    for mots, reponse in FAITS_GENERAUX:
        if all(mot in bas for mot in mots):
            return reponse
    return None


def _calcul(message: str) -> tuple[str, str] | None:
    """Résout une opération arithmétique simple, sans eval."""
    if re.search(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", message):
        return None
    expression = message.strip().replace(",", ".").replace("x", "*").replace("×", "*")
    expression = re.sub(r"[^0-9+\-*/().\s]", " ", expression)
    expression = re.sub(r"\s+", " ", expression).strip()
    if not re.fullmatch(r"[0-9+\-*/(). ]+", expression):
        return None
    if not re.search(r"\d", expression) or not re.search(r"[+\-*/]", expression):
        return None
    try:
        valeur = eval(expression, {"__builtins__": {}}, {})  # noqa: S307 - expression filtrée
    except Exception:
        return None
    if not isinstance(valeur, (int, float)) or valeur != valeur or abs(valeur) > 1e15:
        return None
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    elif isinstance(valeur, float):
        valeur = round(valeur, 4)
    texte = f"{valeur:,}".replace(",", " ")
    return expression, texte


def repondre(
    db: Session,
    dossier: Dossier,
    exercice: Exercice,
    message: str,
    historique: list[dict] | None = None,
) -> AssistantOut:
    historique = historique or []
    bas = normaliser(message)
    sujet = _sujet_suivi(historique, message)
    compte = _compte_suivi(db, message, historique, sujet)

    # Calcul demandé explicitement : on répond avant toute détection de compte,
    # sinon un nombre comme « 18 » serait pris pour le compte 18.
    if re.search(r"\b(combien|calcul|calcule|calculez|resultat|résultat)\b", bas):
        calcul = _calcul(message)
        if calcul is not None:
            return AssistantOut(
                reponse=f"{calcul[0]} = {calcul[1]}",
                intention="calcul",
                suggestions=_profil(
                    "Comment fonctionne la TVA ?",
                    "Explique le compte 401",
                    "Aide-moi à traiter un exercice",
                ),
            )

    # Message réduit à une date : on l'identifie sans le confondre avec un compte.
    if re.fullmatch(r"\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\s*", message):
        return AssistantOut(
            reponse=(
                f"J'ai bien noté la date du {message.strip()}. Ajoutez l'opération "
                "(nature, montant, tiers, mode de règlement) et je prépare l'écriture "
                "avec son tableau d'imputation."
            ),
            intention="date",
            suggestions=_profil(
                "Aide-moi à traiter un exercice",
                "Comment enregistrer un achat ?",
                "Comment enregistrer une vente ?",
            ),
        )

    # Petite conversation : on répond chaleureusement, puis on revient au métier.
    if re.search(r"(ca va|ça va|comment vas[- ]?tu|comment allez[- ]?vous|comment tu vas)", bas):
        return AssistantOut(
            reponse=(
                "Très bien, merci ! Je suis prêt à travailler avec vous. Je peux expliquer "
                "un compte ou un terme, traiter un énoncé, calculer la TVA, préparer le "
                "bilan ou le rapprochement bancaire. Par quoi commençons-nous ?"
            ),
            intention="salutation",
            suggestions=_profil(
                "Explique-moi le compte 401",
                "Que veut dire tiers ?",
                "Comment fonctionne la TVA ?",
                "Aide-moi à traiter un exercice",
            ),
        )

    # Salutations et politesse.
    if re.search(r"\b(bonjour|salut|bonsoir|hello|coucou|hey)\b", bas):
        return AssistantOut(
            reponse=(
                "Bonjour ! Je suis MR CONTA, votre comptable SYSCOHADA. Posez-moi une question "
                "sur un compte, la TVA, une écriture, le bilan ou le rapprochement, ou donnez-moi "
                "un exercice à traiter. Je peux enchaîner la conversation avec vous."
            ),
            intention="salutation",
            suggestions=_profil(
                "Explique-moi le compte 401",
                "Comment fonctionne la TVA ?",
                "Aide-moi à traiter un exercice",
                "Fais le bilan de mon exercice",
            ),
        )

    if re.search(r"\b(merci|thanks|parfait|super|tres bien|très bien|d'accord|ok|compris)\b", bas):
        return AssistantOut(
            reponse=(
                "Avec plaisir. Si vous voulez, je peux détailler un compte, préparer le bilan, "
                "lancer le rapprochement bancaire ou traiter un nouvel exercice."
            ),
            intention="message",
            suggestions=_profil(
                "Explique mieux",
                "Fais le bilan de mon exercice",
                "Fais un rapprochement bancaire",
                "Aide-moi à traiter un exercice",
            ),
        )

    # Présentation / capacités.
    if re.search(
        r"(qui es[- ]?tu|que sais[- ]?tu|tu sais faire quoi|comment tu (peux|fonctionnes)|"
        r"presente[- ]?toi|présente[- ]?toi|tes capacites|tes capacités|aide[- ]?moi|"
        r"comment ca marche|comment ça marche)",
        bas,
    ):
        return _capacites()

    if re.search(r"\b(au revoir|a bientot|à bientôt|bye|bonne journee|bonne journée)\b", bas):
        return AssistantOut(
            reponse=(
                "À bientôt ! Vos écritures et vos exercices restent enregistrés. "
                "Revenez quand vous voulez pour le journal, le bilan, la TVA ou le "
                "rapprochement bancaire."
            ),
            intention="message",
            suggestions=_profil("Fais le bilan de mon exercice", "Aide-moi à traiter un exercice"),
        )

    # Comparaisons fréquentes : on répond avant les traitements spécialisés.
    if re.search(r"\b(difference|différence|entre|comparer|comparaison)\b", bas):
        if "debit" in bas and "credit" in bas:
            return _definition("debit et credit")
        if "charge" in bas and "produit" in bas:
            return _definition("charge et produit")
        if "actif" in bas and "passif" in bas:
            return _definition("actif et passif")
        if "amortissement" in bas and "provision" in bas:
            return _definition("amortissement et provision")

    # Définitions et vocabulaire comptable : « que veut dire tiers ? »,
    # « c'est quoi le débit ? », « tiers ? »… On répond directement, sans
    # renvoyer l'utilisateur vers une réponse générique.
    if _est_question_definition(bas) or _question_courte_sur_terme(bas):
        terme = _terme_lexique(bas)
        if terme is not None:
            return _definition(terme)

    # Lois et référentiel.
    if re.search(
        r"\b(loi|lois|ohada|acte uniforme|audcif|referentiel|référentiel|normes?)\b"
        r"|\b(obligations? comptables?|etats financiers|tenue de comptabilite)\b",
        bas,
    ):
        return _principes_ohada()

    # Sujets techniques.
    if re.search(r"\b(tva|taxe sur la valeur ajoutee|taxe sur la valeur ajoutée)\b", bas):
        return _tva(dossier)
    if re.search(r"\b(amortissement|amortir|dotation|depreciation|dépréciation)\b", bas):
        if re.search(r"\b(difference|différence|provision)\b", bas):
            return AssistantOut(
                reponse=(
                    "La différence : l'amortissement constate une perte de valeur prévisible et "
                    "systématique d'une immobilisation (débit 681, crédit 28). La provision couvre "
                    "un risque ou une dépréciation incertaine (débit 691, crédit 39/49/59). "
                    "L'amortissement est calculé selon un plan ; la provision est réévaluée à "
                    "chaque clôture."
                ),
                intention="message",
                suggestions=_profil("Explique l'amortissement", "Explique les provisions", "Fais le bilan"),
            )
        return _amortissement()
    if re.search(r"\b(provision|provisions)\b", bas):
        return AssistantOut(
            reponse=(
                "Une provision constate un risque ou une charge probable : débit 691 Dotations aux "
                "provisions d'exploitation, crédit 39/49/59 selon la nature. Une dépréciation "
                "d'actif (client douteux, stock obsolète) se comptabilise de la même logique : "
                "charge au débit, réduction de la valeur de l'actif au crédit. Les provisions sont "
                "réévaluées à chaque clôture et reprises si le risque disparaît (compte 791)."
            ),
            intention="message",
            suggestions=_profil(
                "Quelle est la différence avec l'amortissement ?",
                "Explique le compte 691",
                "Fais le bilan de mon exercice",
            ),
        )
    if re.search(r"\b(immobilisation|immobilis|ordinateur|vehicule|véhicule|materiel|matériel|terrain|batiment|bâtiment)\b", bas):
        return _immobilisation()
    if re.search(r"\b(salaire|salaires|paie|personnel|cnss|cotisation sociale)\b", bas):
        return _salaire()
    if re.search(r"\b(loyer|loyers|bail|location)\b", bas):
        return AssistantOut(
            reponse=(
                "Le loyer est une charge locative : débit 622 Locations et charges locatives, "
                "crédit 521 Banque ou 571 Caisse. Si un dépôt de garantie est versé, il ne s'agit "
                "pas d'une charge : il se comptabilise dans un compte de tiers (par exemple 449) "
                "et sera restitué à la fin du bail."
            ),
            intention="message",
            suggestions=_profil("Explique le compte 622", "Enregistre un loyer", "Comment fonctionne la TVA ?"),
        )
    if re.search(r"\b(emprunt|interet|intérêt|banque)\b", bas) and re.search(r"\b(emprunt|interet|intérêt)\b", bas):
        return _emprunt()
    if re.search(r"\b(stock|stocks|inventaire)\b", bas):
        return AssistantOut(
            reponse=(
                "Les stocks se suivent en classe 3 : 31 Marchandises, 32 Matières premières, "
                "33 Autres approvisionnements, 34 Produits en cours, 35 Produits finis. "
                "À la clôture, la variation de stock passe par les comptes 603 (marchandises), "
                "6032 (matières) ou 6033 (autres approvisionnements). Un stock obsolète donne "
                "lieu à une dépréciation (débit 691, crédit 39)."
            ),
            intention="message",
            suggestions=_profil(
                "Explique le compte 603",
                "Comment déprécier un stock ?",
                "Fais le bilan de mon exercice",
            ),
        )
    if re.search(r"\b(escompte|remise|ristourne|rabais)\b", bas):
        return _escompte()

    # Bilan / journal / rapprochement / explication.
    if "bilan" in bas:
        return _bilan(db, dossier, exercice)
    if re.search(r"\bjournal\b", bas):
        return _journal(db, dossier, exercice)
    if re.search(r"\b(rapprochement|releve|relevé)\b", bas):
        return _rapprochement(db, dossier, exercice)
    if re.search(
        r"(comment (tu as|as-tu|avez-vous|avez vous) (fait|traite|traité)|demarche|démarche|"
        r"methode|méthode|pedagogi|pédagogi|explique.{0,25}(exercice|travail|traitement))",
        bas,
    ):
        nb = _nb_ecritures(db, dossier, exercice)
        if nb == 0:
            return AssistantOut(
                reponse="Je n'ai pas encore traité d'exercice. Donnez-moi un énoncé et je vous explique ma démarche.",
                intention="explication",
                suggestions=_profil("Aide-moi à traiter un exercice"),
            )
        detail = expliquer_exercice(db, dossier, exercice)
        etapes = "\n".join(f"{i}. {etape}" for i, etape in enumerate(detail["etapes"], start=1))
        return AssistantOut(
            reponse=(
                f"Voici comment j'ai traité cet exercice ({detail['nb_ecritures']} écriture(s)) :\n"
                f"{etapes}\n"
                f"Résultat : actif net {_fmt(detail['total_actif_net'])}, "
                f"passif {_fmt(detail['total_passif'])}, résultat {_fmt(detail['resultat'])}. "
                "Vous pouvez télécharger ce détail en Excel, Word ou PDF depuis le journal."
            ),
            intention="explication",
            suggestions=_profil(
                "Détaille l'étape 1",
                "Fais le bilan de mon exercice",
                "Fais un rapprochement bancaire",
            ),
        )

    # Compte précis.
    if compte is not None:
        return _detail_compte(compte, approfondi=bool(re.search(r"\b(explique|detaille|détaille|exemple|pourquoi)\b", bas)))

    # Plan comptable / classe.
    if re.search(r"\bplan comptable\b|\bplan de compte\b|\bcomptes? syscohada\b", bas):
        return _liste_comptes(db, "")
    m = re.search(r"\bclasse\s*([1-9])\b", bas)
    if m:
        classe = int(m.group(1))
        comptes = list(
            db.scalars(
                select(PlanCompte)
                .where(PlanCompte.classe == classe, PlanCompte.mouvementable.is_(True))
                .order_by(PlanCompte.numero)
                .limit(12)
            )
        )
        lignes = "\n".join(f"• {c.numero} — {c.intitule}" for c in comptes)
        return AssistantOut(
            reponse=(
                f"Classe {classe} : {CLASSES_DESCRIPTION.get(classe, 'comptes SYSCOHADA')}.\n"
                f"Quelques comptes :\n{lignes}"
            ),
            intention="plan",
            suggestions=_profil(
                f"Explique le compte {comptes[0].numero}" if comptes else "Quel compte pour un loyer ?",
                "Quel compte pour la publicité ?",
                "Comment fonctionne la TVA ?",
            ),
        )

    # Recherche d'un compte par mots de la vie courante.
    if re.search(r"\b(compte|comptes|comptabiliser|enregistrer|imputer)\b", bas):
        mots = _mots_cles(message)
        if mots:
            return _liste_comptes(db, mots)

    # Suivi conversationnel (explique encore, et pour celui-là…).
    suivie = _reponse_suivi(db, dossier, exercice, message, historique, sujet, compte)
    if suivie is not None:
        return suivie

    # Repli : le message ressemble peut-être à une opération.
    if re.search(r"\b\d[\d\s.,]{2,}\b", bas) and re.search(
        r"\b(achat|vente|reglement|règlement|client|fournisseur|caisse|banque|salaire|loyer|"
        r"escompte|remise|amortissement|provision|immobilisation)\b",
        bas,
    ):
        return AssistantOut(
            reponse=(
                "J'ai bien lu les éléments. Pour que je passe l'écriture, envoyez-moi l'opération "
                "complète (date, nature, montant, mode de règlement). Exemple : « 12/01/2026, "
                "vente de marchandises 250 000 FCFA à crédit au client KOFFI ». Je produirai alors "
                "le tableau d'imputation et je l'enregistrerai."
            ),
            intention="message",
            suggestions=_profil(
                "Aide-moi à traiter un exercice",
                "Comment fonctionne la TVA ?",
                "Explique-moi le compte 411",
            ),
        )

    # Petits services généraux : calcul, date/heure, faits usuels. Cela évite
    # de renvoyer un message d'échec sur une question simple hors comptabilité.
    calcul = _calcul(message)
    if calcul is not None:
        return AssistantOut(
            reponse=f"{calcul[0]} = {calcul[1]}",
            intention="calcul",
            suggestions=_profil(
                "Comment fonctionne la TVA ?",
                "Explique le compte 401",
                "Aide-moi à traiter un exercice",
            ),
        )

    if re.search(r"\b(quelle heure|quel jour|la date|aujourd'hui|aujourd hui)\b", bas):
        from datetime import datetime

        maintenant = datetime.now()
        jours = [
            "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"
        ]
        mois = [
            "janvier", "février", "mars", "avril", "mai", "juin", "juillet",
            "août", "septembre", "octobre", "novembre", "décembre",
        ]
        return AssistantOut(
            reponse=(
                f"Nous sommes le {jours[maintenant.weekday()]} "
                f"{maintenant.day} {mois[maintenant.month - 1]} {maintenant.year}, "
                f"il est {maintenant.hour:02d}:{maintenant.minute:02d}."
            ),
            intention="date",
            suggestions=_profil(
                "Quel exercice est ouvert ?",
                "Fais le bilan de mon exercice",
                "Aide-moi à traiter un exercice",
            ),
        )

    fait = _fait_general(bas)
    if fait is not None:
        return AssistantOut(
            reponse=fait,
            intention="culture",
            suggestions=_profil(
                "Comment fonctionne la TVA ?",
                "Explique le compte 401",
                "Que veut dire tiers ?",
            ),
        )

    extrait = message.strip().replace("\n", " ")
    if len(extrait) > 120:
        extrait = extrait[:117].rstrip() + "…"
    return AssistantOut(
        reponse=(
            f"Bonne question. Pour « {extrait} », je veux vous répondre avec précision "
            "plutôt que de vous donner une réponse vague. Précisez-moi le contexte :\n"
            "• s'il s'agit d'un compte, indiquez son numéro ou son nom (401, banque, stock…) ;\n"
            "• s'il s'agit d'une opération, donnez la date, la nature et le montant ;\n"
            "• s'il s'agit d'un mot comptable, je peux le définir (tiers, débit, provision…) ;\n"
            "• s'il s'agit d'un thème, dites-moi lequel (TVA, bilan, amortissement, "
            "rapprochement bancaire).\n\n"
            "Je peux aussi traiter un énoncé complet avec son tableau d'imputation."
        ),
        intention="message",
        suggestions=_profil(
            "Explique-moi le compte 401",
            "Que veut dire tiers ?",
            "Comment fonctionne la TVA ?",
            "Aide-moi à traiter un exercice",
        ),
    )
