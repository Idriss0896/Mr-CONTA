---
name: Agent SYSCOHADA
overview: Construire, en phases courtes et testables, un assistant comptable SYSCOHADA Révisé 2018 (FCFA) dont les numéros de comptes viennent uniquement de Neon, dont chaque écriture n’est enregistrée qu’après validation humaine, et dont le premier état financier est un bilan brut / amortissements / net.
todos:
  - id: phase-1-neon
    content: Créer le dépôt, brancher Neon (poolée/directe, branches dev/ci), modèles SQLAlchemy, migration Alembic et import du plan, des règles et de la maquette.
    status: in_progress
  - id: phase-2-recherche
    content: Service de lookup obligatoire, endpoints, MCP plan comptable et écran de consultation.
    status: pending
  - id: phase-3-suggestion
    content: Moteur d’imputation équilibré, score, ambiguïté, justification, écrans Saisie et File.
    status: pending
  - id: phase-4-validation
    content: Validation humaine, écritures définitives, historique fournisseur, écran Journal.
    status: pending
  - id: phase-5-bilan
    content: Bilan brut / amortissements / net, résultat dans les capitaux propres, contrôle d’égalité et export CSV.
    status: pending
isProject: false
---

# Agent comptable SYSCOHADA Révisé

Décisions figées : interface **mono-dossier** (sélecteur inactif tant qu’un seul dossier existe), **tables prêtes pour plusieurs dossiers**, frontend **React + Vite + TypeScript**, authentification reportée, saisie **texte** d’abord (PDF/image ensuite), plan des classes **1 à 7** importé depuis un fichier source contrôlé, **bilan** avec colonnes brut, amortissements/dépréciations et net. Taux de TVA **paramétrable par dossier**, défaut **18 %**. Montants en **FCFA** (`numeric(20,0)`). Langue **français**.

Nom de dépôt proposé : `agent-syscohada`, sous `C:\Users\othni\Projects` s’il existe, sinon sous le dossier utilisateur. À confirmer au moment de créer le dossier, avant tout code.

## 1. Résumé exécutif

L’agent assiste l’imputation, prépare le bilan à partir des écritures validées, et explique chaque choix de compte. Il reste un assistant : il propose, l’utilisateur valide.

Objectifs mesurables sur un jeu d’exercices figé (au moins 30 opérations des cas d’usage minimaux) :

- Temps de saisie d’une opération déjà qualifiée : viser **moins de 60 secondes** jusqu’à la validation, contre une saisie manuelle du journal.
- **100 %** des numéros proposés existent dans `plan_comptable` (contrôle automatique des tests).
- **100 %** des suggestions retournées sont équilibrées (débit = crédit) avant affichage.
- Taux d’acceptation sans correction sur le jeu d’exercices : viser **au moins 80 %** au premier jet ; les 20 % restants doivent être des cas ambigus explicites, pas des comptes inventés.
- Bilan : **total actif net = total passif** sur le jeu de référence, sinon l’écran affiche l’écart et refuse un bilan « équilibré » de façade.
- Chaque suggestion affiche justification, classe, intitulé officiel, règle utilisée et score issu du moteur (pas d’un pourcentage déclaré par le modèle).

## 2. Périmètre

**MVP (phases 1 à 5)**

- Référentiel SYSCOHADA Révisé 2018 : journaux, plan, règles, maquette de bilan.
- Un dossier actif à l’écran, `dossier_id` partout.
- Saisie texte structurée (nature, date, tiers, HT / TVA / TTC, moyen de paiement, libellé).
- Cas : achats de biens et de services, ventes, charges externes, immobilisations, banque, caisse, TVA collectée et déductible, avances et acomptes.
- Mémoire fournisseur par dossier.
- Cas ambigus : plusieurs options, pas d’écriture unique imposée.
- File de suggestions, bouton **Valider**, journal des écritures validées.
- Bilan brut / amortissements et dépréciations / net, plus le résultat de l’exercice replacé dans les capitaux propres.
- Justification pédagogique sur chaque suggestion et fiche compte (classe, sens, intitulé).

**Ensuite**

- Phase 6 : exercices guidés avec correction.
- Phase 7 : facture PDF ou image (extraction, puis le même moteur d’imputation).
- Phase 8 : compte de résultat SYSCOHADA, puis TFT et notes annexes.
- Plus tard : authentification, rôles élève / junior / senior, plusieurs dossiers visibles, paie, à-nouveaux, clôture.

La comptabilité analytique (classe 9) est stockée si le fichier source la contient, et **exclue** du bilan et du résultat.

## 3. Architecture

Le modèle de langage ne choisit pas un numéro « de mémoire ». Il peut seulement classer l’opération dans une **liste fermée** et remplir des champs (date, tiers, montants, libellé). Tout numéro affiché est relu dans Neon par un service Python. Si le modèle émet un numéro, ce numéro est **ignoré**.

```mermaid
flowchart LR
  ui[React_Vite]
  api[FastAPI]
  svc[Services_Python]
  neon[(Neon_Postgres)]
  llm[LLM_classification_seule]
  mcpPlan[MCP_plan_comptable]
  mcpMetier[MCP_metier]
  ui --> api
  api --> svc
  mcpPlan --> svc
  mcpMetier --> svc
  svc --> neon
  api --> llm
  llm --> api
```

Boucle d’imputation :

1. L’écran envoie une opération structurée.
2. Le LLM, si on l’utilise, renvoie uniquement un type d’opération parmi l’énumération et des champs extraits. Sans clé API, l’utilisateur choisit le type dans une liste : le moteur reste testable.
3. `suggerer_imputation` charge la règle, interroge `plan_comptable` et `historique_fournisseurs`, construit les lignes, refuse tout compte absent ou non mouvementable, vérifie débit = crédit, enregistre une **suggestion** (jamais une écriture définitive).
4. L’écran affiche justification, score et équilibre. L’utilisateur valide, corrige le compte via une recherche, ou écarte.
5. `POST /suggestions/{id}/valider` avec `confirme: true` copie la suggestion dans `ecritures_validees` dans une transaction.
6. `generer_bilan` n’agrège que les écritures validées du dossier et de l’exercice.

**MCP plan comptable** (lecture seule) : `rechercher_compte`, `obtenir_compte`, `lister_classe`.

**MCP métier** : `suggerer_imputation`, `expliquer_compte`, `generer_bilan`. Pas d’outil de validation pour l’agent. La validation est un endpoint appelé par le bouton de l’interface.

FastAPI et les deux serveurs MCP appellent les **mêmes services** (`app/services`). Le frontend parle à FastAPI, pas à la base.

## 4. Neon

- Plugin Cursor : `/add-plugin neon-postgres`, puis authentification MCP. Le serveur `plugin-neon-postgres-neon` sert à créer des branches et exécuter le SQL en langage naturel. Les migrations versionnées restent dans Alembic.
- Région : `aws-eu-central-1` (latence raisonnable pour l’UEMOA/CEMAC). Pas de Neon Functions : l’API est FastAPI, processus long.
- `neon env pull` produit `DATABASE_URL` (hôte avec `-pooler`, trafic applicatif) et `DATABASE_URL_UNPOOLED` (sans `-pooler`, Alembic, `pg_dump`, `SET`).
- Branche `main` : production, protégée. Branche `dev` : développement local, enfant de `main`. Chaque migration se répète d’abord sur une branche enfant de `dev` (ou de `main` quand des données de prod existent), comparaison de schéma, puis application. Branche `ci` remise à zéro depuis le parent avant les tests.
- Fichiers : `.env` ignoré par git. `.env.example` documente les deux URL, `DOSSIER_CODE` et le taux de TVA, sans secret.

## 5. Backend

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, driver **psycopg 3**.

- Application : URL poolée, `pool_size=5`, `max_overflow=5`, `pool_pre_ping=True`, `pool_recycle=300`. PgBouncer est en mode transaction : désactiver les prepared statements (`prepare_threshold=None`) sur cette URL. `sslmode=require`.
- Alembic : `sqlalchemy.url` = `DATABASE_URL_UNPOOLED` uniquement, dans `alembic/env.py`.
- Arborescence : `backend/app/main.py`, `db.py`, `models/`, `schemas/`, `api/`, `services/plan_comptable.py`, `services/imputation.py`, `services/bilan.py`, `mcp/`, `alembic/`, `data/`, `tests/`.
- Montants et équilibre calculés en `Decimal`, jamais en flottant.
- Une suggestion et sa validation tiennent dans une transaction. Contrainte d’unicité : une écriture validée par suggestion.

## 6. Modèle de données

Toutes les tables métier portent `dossier_id` (clé étrangère vers `dossiers`). Le plan comptable et la maquette de bilan sont **globaux** (référentiel OHADA), pas copiés par dossier. Les journaux personnalisés et l’historique tiers sont par dossier.

- `dossiers` : id, code, raison_sociale, devise (`XOF` par défaut), taux_tva_defaut (18), exercice_courant.
- `exercices` : dossier_id, date_debut, date_fin, statut (`ouvert`).
- `plan_comptable` : numero (unique), intitule, classe (1–9), numero_parent, sens_normal (`debit` ou `credit`), mouvementable (booléen), nature (`bilan`, `gestion`, `analytique`), prefixe_maquette. Index btree sur `numero` et `classe`. Extension `pg_trgm`, index GIN sur `intitule`.
- `journaux` : dossier_id, code (`ACH`, `VTE`, `BQ`, `CAI`, `OD`), libelle.
- `regles_imputation` : code_type (énumération fermée), journal_code, prefixe_debit, prefixe_credit, prefixe_tva nullable, libelle_pedagogique, priorite. Les préfixes pointent vers des comptes réels après import ; une règle dont le compte est absent est inactive.
- `historique_fournisseurs` : dossier_id, tiers_normalise, compte_numero, occurrences, derniere_utilisation. Unicité `(dossier_id, tiers_normalise)`.
- `suggestions` : dossier_id, exercice_id, statut (`proposee`, `ambigue`, `validee`, `rejetee`), type_operation, date_operation, libelle, reference_piece, journal_code, tiers, score (numeric 0–1), justification, regle_id, totaux debit/credit.
- `suggestion_lignes` : suggestion_id, compte_numero (FK `plan_comptable.numero`), libelle, debit, credit, sens. Check : un seul côté non nul, montants ≥ 0.
- `ecritures_validees` : mêmes champs figer, `suggestion_id` unique, `validee_le`, `validee_par` (texte libre tant qu’il n’y a pas d’auth).
- `ecriture_lignes` : copie figée des lignes au moment de la validation.
- `maquette_bilan` : code_ligne, libelle, cote (`actif` ou `passif`), rang, prefixe_compte, colonne (`brut` ou `amortissement`), niveau (détail ou total). Version de référentiel (`syscohada-2018`).

Le compte de résultat et les notes annexes n’ont pas de tables tant que la phase 8 n’est pas ouverte. `factures` non plus : elle arrive avec le PDF (phase 7), liée ensuite à une suggestion.

Contrôles SQL : comptes des lignes existants et `mouvementable = true` ; totaux de la suggestion égaux ; statut `validee` impossible si une ligne a un compte inconnu.

## 7. Écrans

- **Saisie** : formulaire texte (type d’opération, date, tiers, montants, paiement, libellé). Envoi vers une suggestion.
- **File** : suggestions `proposee` et `ambigue`. L’ambiguïté montre les options de comptes avec intitulé et score.
- **Validation** : écriture complète, équilibre, justification (classe, intitulé, règle, sens du débit/crédit), score. Actions : Valider, Choisir un autre compte (via `rechercher_compte`), Rejeter.
- **Journal** : écritures validées du dossier, filtre par journal et par période.
- **Plan comptable** : recherche par numéro, intitulé ou classe. Lecture seule.
- **Bilan** : tableau actif/passif, colonnes brut, amortissements/dépréciations, net, sous-totaux, résultat de l’exercice dans les capitaux propres, phrase d’écart si le contrôle échoue. Export CSV du même tableau.
- **Dossier** : raison sociale, exercice, taux de TVA. Un seul dossier affiché.
- **Exercices** (phase 6) : énoncé, tentative, correction côte à côte avec le compte officiel.

## 8. Fiabilité

- Lookup obligatoire : le service d’imputation n’accepte un numéro que si `obtenir_compte` le renvoie et qu’il est mouvementable. Les tests injectent un numéro absent et attendent un rejet.
- Le score est déterministe : correspondance de règle, bonus d’historique tiers, similarité `pg_trgm` sur l’intitulé. Ambigu si l’écart entre les deux meilleurs candidats est inférieur à 0,08, ou si le meilleur score est inférieur à 0,45. Dans ce cas, statut `ambigue` et question à l’utilisateur.
- Équilibre : somme des débits et des crédits comparée en `Decimal` dans le service et revérifiée à la validation. Suggestion non enregistrée si l’écart est non nul.
- Validation humaine : aucun chemin agent ni tâche de fond n’écrit dans `ecritures_validees`. Seul le bouton envoie `confirme: true`.
- Explicabilité : la justification est un texte assemblé à partir des colonnes du compte et de la règle (numéro, intitulé, classe, sens, journal). Le modèle peut reformuler la phrase après coup, sans ajouter de numéro qui ne soit pas déjà dans la suggestion.
- Bilan : agrégation SQL des lignes validées ; les préfixes de `maquette_bilan` répartissent brut et amortissements ; le résultat (classes 7, 6 et 8) alimente la ligne de résultat ; classe 9 ignorée ; échec visible si actif net ≠ passif.
- Mémoire fournisseur : mise à jour seulement après validation, jamais sur une simple suggestion.

Source du plan : import CSV fourni par le porteur du projet, revu contre l’Acte uniforme SYSCOHADA Révisé (annexes). Le dépôt ne contient pas un plan « reconstitué de mémoire ». Tant que le CSV n’est pas là, un fixture minimal versionné couvre uniquement les tests des cas d’usage, marqué `referentiel_incomplet`, et le bilan complet reste bloqué. La maquette de bilan suit la même règle : fichier CSV revu, codes de lignes officiels inclus, pas une liste inventée dans le code.

## 9. Phases

- **Phase 1 — Socle Neon.** Dossier git, FastAPI vide, Alembic, modèles, migration initiale, import du plan, des journaux, des règles et de la maquette, dossier et exercice de démonstration.
- **Phase 2 — Recherche de comptes.** Service + endpoints + MCP `rechercher_compte`, `obtenir_compte`, `lister_classe`. Écran Plan comptable branché sur l’API.
- **Phase 3 — Suggestion.** Moteur d’imputation, score, ambiguïté, équilibre, justification. Écrans Saisie et File. LLM optionnel limité à la classification.
- **Phase 4 — Validation.** Bouton Valider, copie en écritures, rejet, historique fournisseur, écran Journal.
- **Phase 5 — Bilan.** Agrégation, contrôle d’égalité, écran et export CSV, texte d’explication des masses (immobilisations, stocks, créances, trésorerie, capitaux, dettes, résultat).
- **Phase 6 — Pédagogie.** Exercices guidés, correction, réponses du type « quel compte » et « que signifie la classe 6 » strictement adossées au référentiel.
- **Phase 7 — Factures.** Table `factures`, extraction PDF/image vers le formulaire structuré, puis le moteur de la phase 3.
- **Phase 8 — Autres états.** Compte de résultat, puis TFT et notes.

Chaque phase se termine par des tests pytest sur la branche Neon `ci` et, pour les phases 2 à 6, un parcours manuel de l’écran concerné.

## 10. Critères d’acceptation

- Phase 1 : `alembic upgrade head` passe sur l’URL **directe**. `SELECT count(*)` du plan correspond au fichier source. Une règle dont le compte est absent est inactive. Le dossier de démo existe.
- Phase 2 : une recherche par intitulé et par numéro ne renvoie que des lignes de `plan_comptable`. Un numéro inconnu renvoie vide, sans suggestion de remplacement inventée. L’écran affiche classe et intitulé.
- Phase 3 : pour chaque cas d’usage du jeu, la suggestion est équilibrée et tous les comptes existent. Un libellé volontairement vague produit le statut `ambigue` avec au moins deux comptes. Le score affiché égale le score calculé par le service.
- Phase 4 : sans `confirme: true`, la table `ecritures_validees` ne change pas. Après validation, les lignes sont copiées, la suggestion passe à `validee`, et l’historique du tiers est incrémenté. Rejeter n’écrit rien au journal.
- Phase 5 : sur un jeu d’écritures validées connu, brut, amortissements et net correspondent au calcul attendu, le résultat des classes 6, 7 et 8 est dans les capitaux propres, la classe 9 n’apparaît pas, et actif net = passif. Un jeu déséquilibré affiche l’écart.
- Phase 6 : une question « compte pour… » cite un numéro présent en base. Une mauvaise imputation de l’élève est corrigée vers un compte du plan, avec le sens débit/crédit.
- Phase 7 : une facture de test pré-remplit le formulaire ; aucune écriture n’est validée automatiquement.
- Phase 8 : le compte de résultat s’équilibre avec le résultat déjà placé au bilan.

## 11. Risques et parades

- Hallucination de compte : numéros uniquement via FK et service de lookup ; le LLM n’a pas le droit d’en émettre un qui soit repris.
- Plan source incomplet ou non officiel : drapeau `referentiel_incomplet`, bilan bloqué, import idempotent avec compte de lignes.
- Maquette de bilan erronée : le bilan est de la donnée versionnée, avec un jeu chiffré de référence ; écart d’égalité bloquant.
- Cas ambigus (charge vs immobilisation, 601 vs 602, acompte vs facture) : seuil d’ambiguïté et arbitrage humain, règles explicites dans `regles_imputation`.
- TVA selon le pays : taux sur le dossier, comptes de TVA issus des règles importées, pas d’un taux codé en dur dans plusieurs fichiers.
- PgBouncer : prepared statements coupés sur l’URL poolée ; migrations sur l’URL directe. Symptôme typique évité : `prepared statement already exists`.
- Reprise à froid Neon (scale-to-zero) : `pool_pre_ping`, message d’attente côté API si la première requête dépasse le délai.
- Performance : index `numero`, GIN trigram, agrégation du bilan en SQL groupé par compte. `EXPLAIN` sur la branche `dev` avant d’élargir le plan.
- Double validation : contrainte d’unicité sur `suggestion_id`.
- Secret dans git : `.env` ignoré ; aucun mot de passe Neon dans le dépôt ni dans les journaux.

## 12. Stack

- **FastAPI** : API claire, schémas Pydantic, facile à tester sans navigateur.
- **SQLAlchemy 2 + Alembic** : schéma versionné, migrations sur la connexion directe Neon.
- **psycopg 3** : driver maintenu, compatible PgBouncer une fois les prepared statements désactivés sur le pooler.
- **React + Vite + TypeScript** : SPA simple pour un développeur seul, auth non requise. Pas de Next.js tant qu’il n’y a pas de rendu serveur à protéger.
- **pytest** : critères d’acceptation automatiques sur une branche Neon.
- **MCP Python** : les outils Cursor appellent les mêmes services que l’API.
- **pg_trgm** : recherche d’intitulés et score lexical, sans embeddings au MVP.
- LLM (fournisseur au choix, clé dans `.env`) : classification dans une énumération fermée seulement. Le produit fonctionne sans lui.

## 13. Prochaines étapes

1. Confirmer le nom `agent-syscohada` et le répertoire, créer le dossier, `git init`, puis `move_agent_to_root` **avant** le moindre fichier applicatif.
2. Dans Cursor : `/add-plugin neon-postgres`, authentifier le MCP, créer le projet Neon (région `aws-eu-central-1`), branches `dev` et `ci`.
3. `neon env pull` vers `backend/.env` ; vérifier que `DATABASE_URL` contient `-pooler` et que `DATABASE_URL_UNPOOLED` ne le contient pas.
4. Squelette FastAPI, SQLAlchemy, Alembic pointé sur l’URL directe, première migration vide qui s’applique sur une branche enfant de `dev`.
5. Déposer le CSV du plan SYSCOHADA Révisé et le CSV de maquette de bilan revus par l’utilisateur. Sans ces fichiers, la phase 1 s’arrête au fixture de test marqué incomplet.
6. Enchaîner les phases 1 à 5 dans l’ordre, chacune avec ses tests, avant PDF, exercices notés et compte de résultat.
