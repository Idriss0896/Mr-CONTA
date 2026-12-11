from __future__ import annotations

REGLES_DEFAUT: list[dict] = [
    {
        "code_type": "achat_marchandises",
        "journal_code": "ACH",
        "compte_debit": "601",
        "compte_credit": "PAIEMENT_OU_FOURNISSEUR",
        "compte_tva_debit": "445",
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Un achat de marchandises est une charge d'exploitation : on débite le compte 601 "
            "Achats de marchandises. La contrepartie est la caisse, la banque, ou le compte 401 "
            "Fournisseurs lorsque l'achat est à crédit."
        ),
        "priorite": 10,
    },
    {
        "code_type": "achat_matieres",
        "journal_code": "ACH",
        "compte_debit": "602",
        "compte_credit": "PAIEMENT_OU_FOURNISSEUR",
        "compte_tva_debit": "445",
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Les matières premières et fournitures liées sont des charges : compte 602. "
            "La contrepartie dépend du mode de règlement."
        ),
        "priorite": 20,
    },
    {
        "code_type": "achat_fournitures",
        "journal_code": "ACH",
        "compte_debit": "605",
        "compte_credit": "PAIEMENT_OU_FOURNISSEUR",
        "compte_tva_debit": "445",
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Les fournitures de bureau et autres achats non stockés sont enregistrés au compte "
            "605 Autres achats. C'est une charge de l'exercice, pas une immobilisation."
        ),
        "priorite": 30,
    },
    {
        "code_type": "achat_services",
        "journal_code": "ACH",
        "compte_debit": "638",
        "compte_credit": "PAIEMENT_OU_FOURNISSEUR",
        "compte_tva_debit": "445",
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Une prestation de services reçue est une charge externe : compte 638 Autres charges "
            "externes lorsqu'aucun compte plus spécifique n'est identifié."
        ),
        "priorite": 40,
    },
    {
        "code_type": "achat_immobilisation",
        "journal_code": "ACH",
        "compte_debit": "244",
        "compte_credit": "PAIEMENT_OU_FOURNISSEUR_IMMO",
        "compte_tva_debit": "445",
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Un ordinateur ou du matériel durable est une immobilisation corporelle : compte 244 "
            "Matériel et mobilier (sous-compte 2442 Matériel informatique si l'entité le souhaite). "
            "À crédit, la contrepartie est le compte 404 Fournisseurs d'acquisitions d'immobilisations."
        ),
        "priorite": 50,
    },
    {
        "code_type": "vente_marchandises",
        "journal_code": "VTE",
        "compte_debit": "PAIEMENT_OU_CLIENT",
        "compte_credit": "701",
        "compte_tva_debit": None,
        "compte_tva_credit": "443",
        "libelle_pedagogique": (
            "Une vente de marchandises est un produit : on crédite le compte 701 Ventes de "
            "marchandises. On débite la caisse, la banque, ou le compte 411 Clients à crédit."
        ),
        "priorite": 10,
    },
    {
        "code_type": "vente_services",
        "journal_code": "VTE",
        "compte_debit": "PAIEMENT_OU_CLIENT",
        "compte_credit": "706",
        "compte_tva_debit": None,
        "compte_tva_credit": "443",
        "libelle_pedagogique": (
            "Une prestation de services facturée est un produit : compte 706 Services vendus. "
            "La contrepartie est la trésorerie ou le compte 411 Clients."
        ),
        "priorite": 20,
    },
    {
        "code_type": "vente_immobilisation",
        "journal_code": "VTE",
        "compte_debit": "PAIEMENT_OU_CLIENT",
        "compte_credit": "754",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "La cession courante d'une immobilisation produit un produit au compte 754. "
            "La sortie du bien et la valeur comptable nette se traitent dans un second temps."
        ),
        "priorite": 30,
    },
    {
        "code_type": "reglement_fournisseur",
        "journal_code": "BQ",
        "compte_debit": "401",
        "compte_credit": "PAIEMENT",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Le règlement d'un fournisseur solde la dette : on débite le compte 401 Fournisseurs "
            "et on crédite la caisse ou la banque."
        ),
        "priorite": 10,
    },
    {
        "code_type": "reglement_immobilisation",
        "journal_code": "BQ",
        "compte_debit": "404",
        "compte_credit": "PAIEMENT",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Le règlement d'un fournisseur d'immobilisation solde le compte 404 "
            "Fournisseurs, acquisitions courantes d'immobilisations."
        ),
        "priorite": 20,
    },
    {
        "code_type": "encaissement_client",
        "journal_code": "BQ",
        "compte_debit": "PAIEMENT",
        "compte_credit": "411",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "L'encaissement d'un client réduit la créance : on débite la caisse ou la banque "
            "et on crédite le compte 411 Clients."
        ),
        "priorite": 10,
    },
    {
        "code_type": "virement_banque_caisse",
        "journal_code": "BQ",
        "compte_debit": "571",
        "compte_credit": "521",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Un retrait bancaire pour alimenter la caisse est un virement interne : "
            "on débite le compte 571 Caisse et on crédite le compte 521 Banques locales."
        ),
        "priorite": 10,
    },
    {
        "code_type": "paiement_loyer",
        "journal_code": "BQ",
        "compte_debit": "622",
        "compte_credit": "PAIEMENT",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Le loyer est une charge locative : compte 622 Locations et charges locatives. "
            "La contrepartie est la trésorerie."
        ),
        "priorite": 10,
    },
    {
        "code_type": "paiement_salaire",
        "journal_code": "BQ",
        "compte_debit": "661",
        "compte_credit": "PAIEMENT",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Le paiement des salaires est enregistré au compte 661 Rémunérations directes "
            "versées au personnel national, par le crédit de la trésorerie."
        ),
        "priorite": 10,
    },
    {
        "code_type": "charge_diverse",
        "journal_code": "ACH",
        "compte_debit": "638",
        "compte_credit": "PAIEMENT_OU_FOURNISSEUR",
        "compte_tva_debit": "445",
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Une charge d'exploitation augmente au débit. Le compte précis dépend de la nature "
            "de la dépense : 622 loyers, 624 entretien, 625 assurance, 627 publicité, "
            "631 frais bancaires, 661 salaires, 681 amortissements, etc."
        ),
        "priorite": 15,
    },
    {
        "code_type": "produit_divers",
        "journal_code": "VTE",
        "compte_debit": "PAIEMENT_OU_CLIENT",
        "compte_credit": "758",
        "compte_tva_debit": None,
        "compte_tva_credit": "443",
        "libelle_pedagogique": (
            "Un produit augmente au crédit. Le compte précis dépend de la nature : 701 ventes de "
            "marchandises, 702 produits finis, 706 services vendus, 707 produits accessoires, "
            "758 produits divers."
        ),
        "priorite": 25,
    },
    {
        "code_type": "emprunt_recu",
        "journal_code": "BQ",
        "compte_debit": "PAIEMENT",
        "compte_credit": "162",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Un emprunt reçu augmente les ressources durables : on débite la banque ou la caisse "
            "et on crédite le compte 162 Emprunts et dettes auprès des établissements de crédit."
        ),
        "priorite": 10,
    },
    {
        "code_type": "remboursement_emprunt",
        "journal_code": "BQ",
        "compte_debit": "162",
        "compte_credit": "PAIEMENT",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Le remboursement d'un emprunt diminue la dette : on débite le compte 162 et on "
            "crédite la trésorerie. Les intérêts se comptabilisent séparément au compte 671."
        ),
        "priorite": 10,
    },
    {
        "code_type": "apport_capital",
        "journal_code": "OD",
        "compte_debit": "PAIEMENT",
        "compte_credit": "101",
        "compte_tva_debit": None,
        "compte_tva_credit": None,
        "libelle_pedagogique": (
            "Un apport en capital augmente les capitaux propres : on débite la banque ou la "
            "caisse et on crédite le compte 101 Capital social."
        ),
        "priorite": 10,
    },
]

REGLES_PAR_TYPE = {r["code_type"]: r for r in REGLES_DEFAUT}

# ---------------------------------------------------------------------------
# Contenu pédagogique associé à chaque type d'opération.
# Il explicite le raisonnement SYSCOHADA (nature, classe, sens débit/crédit).
# ---------------------------------------------------------------------------
PEDAGOGIE: dict[str, dict] = {
    "achat_marchandises": {
        "principe": (
            "Un achat de marchandises est une charge d'exploitation destinée à être revendue. "
            "En SYSCOHADA révisé, les charges de la classe 6 augmentent au débit."
        ),
        "etapes": [
            "Reconnaître la nature : les biens sont achetés pour être revendus → compte 601 Achats de marchandises.",
            "Identifier la contrepartie : caisse (571), banque (521) ou dette envers le fournisseur (401) si l'achat est à crédit.",
            "Si la TVA est récupérable, la débiter au compte 445 État, TVA récupérable.",
            "Vérifier que le total des débits égale le total des crédits.",
        ],
        "regle": "Débit 601 · Crédit 571 / 521 / 401 (et débit 445 pour la TVA).",
    },
    "achat_matieres": {
        "principe": (
            "Les matières premières et fournitures liées sont des charges incorporées à la production. "
            "Elles appartiennent à la classe 6 et augmentent au débit."
        ),
        "etapes": [
            "Identifier les matières ou fournitures liées → compte 602.",
            "Déterminer la contrepartie selon le mode de règlement (571, 521 ou 401).",
            "Contrôler l'équilibre de l'écriture.",
        ],
        "regle": "Débit 602 · Crédit 571 / 521 / 401.",
    },
    "achat_fournitures": {
        "principe": (
            "Les fournitures de bureau et autres achats non stockés sont des charges de l'exercice. "
            "Ils ne sont pas immobilisés et se rattachent à la classe 6."
        ),
        "etapes": [
            "Vérifier qu'il ne s'agit pas d'un bien durable : une fourniture consommée n'est pas une immobilisation.",
            "Débiter le compte 605 Autres achats.",
            "Créditer la trésorerie ou le fournisseur selon le règlement.",
        ],
        "regle": "Débit 605 · Crédit 571 / 521 / 401.",
    },
    "achat_services": {
        "principe": (
            "Une prestation de services reçue est une charge externe de l'exercice. "
            "À défaut de compte plus spécifique, elle est enregistrée au compte 638 Autres charges externes."
        ),
        "etapes": [
            "Qualifier la prestation (transport, entretien, honoraires…).",
            "Choisir le compte de charge le plus précis ; à défaut, 638.",
            "Créditer la contrepartie (trésorerie ou 401).",
        ],
        "regle": "Débit 638 (ou compte spécifique) · Crédit 571 / 521 / 401.",
    },
    "achat_immobilisation": {
        "principe": (
            "Un bien durable utilisé par l'entreprise est une immobilisation corporelle (classe 2), "
            "et non une charge. L'actif augmente au débit ; il sera amorti sur sa durée d'utilité."
        ),
        "etapes": [
            "Distinguer la charge de l'immobilisation : le bien est conservé et utilisé durablement.",
            "Débiter le compte 244 Matériel et mobilier (sous-compte 2442 pour le matériel informatique).",
            "À crédit, créditer le compte 404 Fournisseurs d'acquisitions d'immobilisations.",
            "Penser à l'amortissement ultérieur du bien.",
        ],
        "regle": "Débit 244 · Crédit 404 (à crédit) ou 571/521 (au comptant).",
    },
    "vente_marchandises": {
        "principe": (
            "Une vente de marchandises est un produit d'exploitation. En SYSCOHADA révisé, "
            "les produits de la classe 7 augmentent au crédit."
        ),
        "etapes": [
            "Reconnaître le produit : compte 701 Ventes de marchandises.",
            "Identifier la contrepartie : caisse (571), banque (521) ou créance client (411).",
            "Si la TVA est facturée, la créditer au compte 443 État, TVA facturée.",
            "Vérifier l'équilibre débit = crédit.",
        ],
        "regle": "Débit 571 / 521 / 411 · Crédit 701 (et crédit 443 pour la TVA).",
    },
    "vente_services": {
        "principe": (
            "Une prestation de services facturée est un produit. Les produits augmentent au crédit."
        ),
        "etapes": [
            "Identifier la prestation → compte 706 Services vendus.",
            "Déterminer la contrepartie (trésorerie ou 411 Clients).",
            "Ajouter la TVA facturée si elle s'applique.",
        ],
        "regle": "Débit 571 / 521 / 411 · Crédit 706 (et 443 pour la TVA).",
    },
    "vente_immobilisation": {
        "principe": (
            "La cession d'une immobilisation génère un produit exceptionnel ou hors activités "
            "ordinaires. La sortie du bien et la valeur comptable nette se traitent ensuite."
        ),
        "etapes": [
            "Enregistrer le produit de cession au compte 754.",
            "Constater la sortie de l'immobilisation et son amortissement.",
            "Calculer le résultat de cession (prix de vente − valeur comptable nette).",
        ],
        "regle": "Débit 571 / 521 / 411 · Crédit 754.",
    },
    "reglement_fournisseur": {
        "principe": (
            "Le règlement éteint une dette : le passif diminue au débit. "
            "La trésorerie diminue corrélativement au crédit."
        ),
        "etapes": [
            "Identifier la dette fournisseur au compte 401.",
            "Débiter le compte 401 pour solder tout ou partie de la dette.",
            "Créditer le moyen de paiement : caisse (571), banque (521) ou mobile money (552).",
        ],
        "regle": "Débit 401 · Crédit 571 / 521 / 552.",
    },
    "reglement_immobilisation": {
        "principe": (
            "Le règlement d'une acquisition d'immobilisation solde la dette spécifique 404. "
            "Le passif diminue au débit."
        ),
        "etapes": [
            "Repérer la dette liée à l'immobilisation : compte 404.",
            "Débiter le compte 404.",
            "Créditer la banque ou la caisse.",
        ],
        "regle": "Débit 404 · Crédit 571 / 521 / 552.",
    },
    "encaissement_client": {
        "principe": (
            "L'encaissement éteint une créance : l'actif diminue au crédit. "
            "La trésorerie augmente au débit."
        ),
        "etapes": [
            "Identifier la créance client au compte 411.",
            "Débiter le compte de trésorerie (571, 521 ou 552).",
            "Créditer le compte 411 pour solder tout ou partie de la créance.",
        ],
        "regle": "Débit 571 / 521 / 552 · Crédit 411.",
    },
    "virement_banque_caisse": {
        "principe": (
            "Un virement interne ne modifie ni le résultat ni le total du bilan : il transfère "
            "la trésorerie d'un compte à un autre. La caisse augmente au débit, la banque diminue au crédit."
        ),
        "etapes": [
            "Vérifier qu'il s'agit d'un transfert entre deux comptes de trésorerie.",
            "Débiter le compte 571 Caisse.",
            "Créditer le compte 521 Banques locales.",
        ],
        "regle": "Débit 571 · Crédit 521.",
    },
    "paiement_loyer": {
        "principe": (
            "Le loyer est une charge locative de la classe 6 ; il augmente au débit. "
            "La contrepartie est la trésorerie."
        ),
        "etapes": [
            "Débiter le compte 622 Locations et charges locatives.",
            "Créditer la trésorerie (571 ou 521).",
            "Vérifier que la période du loyer correspond à l'exercice.",
        ],
        "regle": "Débit 622 · Crédit 571 / 521.",
    },
    "paiement_salaire": {
        "principe": (
            "Les rémunérations du personnel sont des charges de personnel de la classe 6. "
            "Elles augmentent au débit ; la trésorerie diminue au crédit."
        ),
        "etapes": [
            "Débiter le compte 661 Rémunérations directes versées au personnel national.",
            "Créditer la trésorerie (571 ou 521).",
            "Penser aux cotisations sociales et retenues fiscales le cas échéant.",
        ],
        "regle": "Débit 661 · Crédit 571 / 521.",
    },
    "charge_diverse": {
        "principe": (
            "Toute charge d'exploitation augmente au débit. Le compte de la classe 6 se choisit "
            "selon la nature exacte de la dépense : loyer, entretien, assurance, publicité, "
            "télécommunications, frais bancaires, salaires, impôts, amortissements."
        ),
        "etapes": [
            "Lire la dépense et identifier sa nature économique (service reçu, taxe, salaire…).",
            "Choisir le compte de charge le plus précis (622, 624, 625, 627, 631, 661, 681…).",
            "Créditer la contrepartie : caisse (571), banque (521), mobile (552) ou fournisseur (401).",
            "Ajouter la TVA récupérable au débit du compte 445 si l'énoncé la mentionne.",
        ],
        "regle": "Débit 6xx (compte de charge précis) · Crédit 571 / 521 / 552 / 401.",
    },
    "produit_divers": {
        "principe": (
            "Tout produit augmente au crédit. Le compte de la classe 7 dépend de la nature : "
            "marchandises, produits finis, services, produits accessoires ou produits divers."
        ),
        "etapes": [
            "Identifier la nature du produit ou du revenu.",
            "Créditer le compte de produit le plus précis (701, 702, 706, 707, 758…).",
            "Débiter la contrepartie : caisse, banque ou client (411).",
            "Ajouter la TVA facturée au crédit du compte 443 si elle s'applique.",
        ],
        "regle": "Débit 571 / 521 / 411 · Crédit 7xx (compte de produit précis).",
    },
    "emprunt_recu": {
        "principe": (
            "Un emprunt reçu est une ressource durable : le passif augmente au crédit et la "
            "trésorerie augmente au débit."
        ),
        "etapes": [
            "Débiter le compte de trésorerie qui reçoit les fonds (521 ou 571).",
            "Créditer le compte 162 Emprunts et dettes auprès des établissements de crédit.",
            "Comptabiliser ensuite les intérêts au compte 671 et les remboursements au débit du 162.",
        ],
        "regle": "Débit 521 / 571 · Crédit 162.",
    },
    "remboursement_emprunt": {
        "principe": (
            "Le remboursement d'un emprunt diminue une dette : le passif baisse au débit et la "
            "trésorerie baisse au crédit."
        ),
        "etapes": [
            "Débiter le compte 162 pour la part de capital remboursée.",
            "Créditer la banque ou la caisse pour le décaissement.",
            "Séparer les intérêts (compte 671) du capital remboursé.",
        ],
        "regle": "Débit 162 · Crédit 521 / 571.",
    },
    "apport_capital": {
        "principe": (
            "Un apport en capital augmente les capitaux propres : le passif augmente au crédit. "
            "La trésorerie ou le bien apporté augmente au débit."
        ),
        "etapes": [
            "Débiter le compte d'actif reçu (521, 571, 2xx…).",
            "Créditer le compte 101 Capital social.",
            "Vérifier les statuts et le procès-verbal d'augmentation de capital.",
        ],
        "regle": "Débit 521 / 571 / 2xx · Crédit 101.",
    },
}

PRINCIPES_SYSCOHADA = [
    "Le débit enregistre les emplois (ce que l'entreprise possède ou consomme) ; "
    "le crédit enregistre les ressources (ce qui finance ces emplois).",
    "Les classes 1 à 5 forment le bilan : 1 ressources durables, 2 actif immobilisé, "
    "3 stocks, 4 tiers, 5 trésorerie.",
    "Les classes 6 et 7 forment le compte de résultat : 6 charges (débit), "
    "7 produits (crédit). La classe 8 regroupe les charges et produits hors activités ordinaires.",
    "Toute écriture respecte l'équilibre : total des débits = total des crédits.",
    "Les comptes de tiers (401 fournisseurs, 411 clients) servent aux opérations à crédit ; "
    "les comptes 571 caisse, 521 banque et 552 mobile money servent aux règlements immédiats.",
    "La TVA récupérable (445) est un actif ; la TVA facturée (443) est un passif envers l'État.",
]


TYPES_LIBELLES = {
    "achat_marchandises": "Achat de marchandises",
    "achat_matieres": "Achat de matières premières",
    "achat_fournitures": "Achat de fournitures",
    "achat_services": "Achat de services",
    "achat_immobilisation": "Achat d'immobilisation",
    "vente_marchandises": "Vente de marchandises",
    "vente_services": "Vente de services",
    "vente_immobilisation": "Vente d'immobilisation",
    "reglement_fournisseur": "Règlement fournisseur",
    "reglement_immobilisation": "Règlement fournisseur d'immobilisation",
    "encaissement_client": "Encaissement client",
    "virement_banque_caisse": "Virement banque → caisse",
    "paiement_loyer": "Paiement de loyer",
    "paiement_salaire": "Paiement des salaires",
    "charge_diverse": "Charge d'exploitation",
    "produit_divers": "Produit divers",
    "emprunt_recu": "Emprunt reçu",
    "remboursement_emprunt": "Remboursement d'emprunt",
    "apport_capital": "Apport en capital",
}
