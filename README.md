# MR CONTA

**MR CONTA** est un assistant comptable pour le référentiel **SYSCOHADA révisé 2018**.
Un élève, un assistant comptable ou un expert lui donne un énoncé, une photo, un PDF
ou un fichier comptable : MR CONTA lit le document, découpe les opérations, propose
les comptes officiels et les écritures équilibrées, **enregistre directement le
journal** selon les règles SYSCOHADA, prépare le **rapprochement bancaire**,
produit le **bilan** et explique chaque imputation de façon pédagogique.
Aucune validation manuelle n'est nécessaire : MR CONTA agit comme un comptable
senior et tient les écritures pour vous.

- Montants en **FCFA** (`numeric(20,0)`, aucune décimale).
- Tous les comptes proposés existent dans le plan comptable officiel importé en base.
- Import par OCR (Tesseract, français) pour les photos et PDF scannés.
- Interface et messages en français.

## Stack

| Couche | Technologies |
| --- | --- |
| API | FastAPI, SQLAlchemy 2, Alembic, psycopg 3 |
| Base | PostgreSQL (Neon), extension `pg_trgm` |
| Import | pypdf, PyMuPDF, python-docx, openpyxl, Pillow, pytesseract (Tesseract) |
| Frontend | React 18, Vite, TypeScript, React Router |
| Tests | pytest + TestClient |

## Arborescence

```
agent-syscohada/
├── backend/
│   ├── app/
│   │   ├── api/router.py        # routes REST
│   │   ├── services/
│   │   │   ├── nlp.py           # analyse du texte français
│   │   │   ├── imputation.py    # construction des écritures proposées
│   │   │   ├── regles.py        # règles + contenu pédagogique SYSCOHADA
│   │   │   ├── extraction.py    # lecture photo/PDF/Word/Excel + découpage
│   │   │   ├── rapprochement.py # relevé bancaire + rapprochement
│   │   │   ├── plan_comptable.py# recherche + comptes obligatoires
│   │   │   ├── validation.py    # validation humaine → écriture définitive
│   │   │   ├── bilan.py         # agrégation du bilan
│   │   │   └── maquette.py      # maquette simplifiée du bilan
│   │   ├── models.py            # tables SQLAlchemy
│   │   ├── schemas.py           # schémas Pydantic
│   │   ├── seed.py              # import du plan + données de démonstration
│   │   └── main.py              # application FastAPI
│   ├── alembic/                 # migrations
│   ├── data/plan_comptable.csv  # 1 343 comptes SYSCOHADA
│   ├── tests/test_api.py
│   └── requirements.txt
└── frontend/                    # React + Vite + TypeScript
```

## Installation

### 1. Base de données

Créer une base PostgreSQL (Neon recommandé). Renseigner `backend/.env` :

```dotenv
DATABASE_URL=postgresql://user:password@host/db?sslmode=require
DATABASE_URL_UNPOOLED=postgresql://user:password@host/db?sslmode=require
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

`DATABASE_URL_UNPOOLED` sert aux migrations Alembic ; `DATABASE_URL` (poolée) sert
à l'application.

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

L'API est alors disponible sur `http://127.0.0.1:8000` (documentation interactive
sur `/docs`).

#### OCR des photos et PDF scannés

L'import d'images nécessite **Tesseract OCR** :

```powershell
winget install --id UB-Mannheim.TesseractOCR --accept-package-agreements --accept-source-agreements
```

Le modèle français est déjà fourni dans `backend/data/tessdata` (`fra.traineddata`).
Si Tesseract est installé ailleurs, renseignez `TESSERACT_CMD` dans `backend/.env` :

```dotenv
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
TESSDATA_DIR=C:\chemin\vers\tessdata
OCR_LANGUES=fra+eng
TAILLE_MAX_FICHIER_MO=20
```

Sans Tesseract, les formats texte, PDF avec couche texte, Word et Excel restent
disponibles ; l'import d'images affiche un message explicite invitant à coller le texte.

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Le serveur Vite (`http://localhost:5173`) redirige `/api` vers le backend.
Pour un déploiement mono-serveur, `npm run build` génère `frontend/dist`, que
FastAPI sert automatiquement.

## Utilisation

Depuis l'écran d'accueil, décrivez une opération, par exemple

> 13/01/2026 : Achat d'un ordinateur pour les besoins de l'entreprise à crédit, pour 400 000 FCFA.

MR CONTA propose :

| Compte | Libellé | Débit | Crédit |
| --- | --- | --- | --- |
| 244 | Matériel et mobilier | 400 000 | |
| 404 | Fournisseurs d'acquisitions d'immobilisations | | 400 000 |

MR CONTA impute puis **enregistre immédiatement** l'écriture au journal. Les
propositions déséquilibrées ou incomplètes restent visibles avec leur question,
mais aucune validation manuelle n'est demandée.

Écrans : **Assistant** (accueil, import + questions), **Rapprochement bancaire**,
**Bilan**, **Journal**, **Plan comptable**, **Paramètres** — accessibles depuis les
propositions de l'agent ou par URL directe.

### Importer un énoncé par photo ou fichier

Depuis l'écran d'accueil, deux possibilités :

1. **Écrire une consigne** (« voici mon exercice, occupe-toi de tout ») ou coller
   l'énoncé complet, puis cliquer sur *Confier à MR CONTA* : les opérations sont
   découpées, imputées et enregistrées.
2. **Glisser-déposer ou choisir un fichier** : photo JPG/PNG, PDF, Word `.docx`,
   Excel `.xlsx`, TXT, CSV. MR CONTA extrait le texte (OCR si nécessaire), détecte
   les opérations, choisit les comptes et tient le journal.

Le panneau *Ce que MR CONTA a lu* indique la méthode de lecture, le nombre
d'opérations détectées et le nombre d'écritures passées. Chaque écriture affiche
les comptes, le journal, le score de confiance et un bloc **Comprendre l'écriture**
(principe, étapes, règle débit/crédit, définition des comptes).

Une fois le journal tenu, MR CONTA propose la suite du travail : **rapprochement
bancaire**, **bilan SYSCOHADA**, **journal comptable**.

### Rapprochement bancaire

L'écran **Rapprochement bancaire** accepte un relevé collé ou importé (photo, PDF,
Excel, texte). Choisissez le compte de banque (classe 52), éventuellement le solde
du relevé, puis lancez le rapprochement. MR CONTA :

- lit chaque ligne du relevé (date, libellé, montant, sens entrée/sortie) ;
- la compare aux écritures validées qui mouvementent le compte de banque ;
- présente les **mouvements rapprochés**, les **lignes du relevé absentes en
  comptabilité** et les **écritures absentes du relevé** ;
- calcule le **solde comptable**, le **solde du relevé** et l'**écart** ;
- propose des **pistes d'écriture** (frais bancaires 631, intérêts 671, salaires
  421, loyer 622, retrait 571, fournisseur 401, client 411) sans jamais valider
  à votre place.

Une ligne `Solde ...` dans le relevé ou le champ *Solde du relevé* permet de
calculer l'écart final.

## API principale

| Méthode | Route | Rôle |
| --- | --- | --- |
| `GET` | `/api/health` | état du service |
| `GET` | `/api/dossiers`, `/api/exercices` | dossiers et exercices |
| `GET` | `/api/plan-comptable?q=` | recherche dans le plan officiel |
| `POST` | `/api/suggestions` | analyser une opération |
| `POST` | `/api/suggestions/batch` | analyser plusieurs opérations |
| `POST` | `/api/importer` | importer une photo / un fichier (multipart) |
| `POST` | `/api/importer/texte` | découper et analyser un énoncé collé |
| `GET` | `/api/rapprochement/banques` | comptes de banque disponibles |
| `POST` | `/api/rapprochement` | rapprocher un relevé collé |
| `POST` | `/api/rapprochement/fichier` | rapprocher un relevé importé (multipart) |
| `GET` | `/api/principes` | rappel de cours SYSCOHADA |
| `POST` | `/api/assistant` | répondre à une question et orienter l'agent |
| `GET` | `/api/suggestions?statut=` | file de validation |
| `POST` | `/api/suggestions/{id}/valider` | valider (exige `confirme: true`) |
| `POST` | `/api/suggestions/{id}/rejeter` | rejeter |
| `POST` | `/api/suggestions/valider-tout` | valider en lot (exige `confirme: true`) |
| `GET` | `/api/journal` | écritures validées |
| `GET` | `/api/bilan` | bilan de l'exercice |
| `GET` | `/api/bilan/export.csv` | export CSV |
| `GET` | `/api/stats` | indicateurs du dossier |

## Types d'opérations reconnus

Achats (marchandises, matières, fournitures, services, immobilisations), ventes
(marchandises, services, immobilisations), règlements fournisseurs et
d'immobilisations, encaissements clients, virement banque → caisse, loyer,
salaires.

## Garanties et limites

- **Aucune invention de compte** : `exiger_compte` refuse tout numéro absent du
  plan ou non mouvementable (moins de 3 chiffres).
- **Journal tenu automatiquement** : l'import enregistre les écritures équilibrées
  au nom de MR CONTA ; les opérations incomplètes restent signalées.
- **Équilibre contrôlé** au débit et au crédit, en `Decimal`.
- **TVA pédagogique** : désactivée par défaut ; appliquée si le texte la mentionne
  (TTC/HT/TVA) ou si le dossier l'active.
- Le **bilan** est une maquette simplifiée par classes de comptes, pas le modèle
  officiel complet du SYSCOHADA.
- L'analyse du langage naturel est déterministe (règles + lexique), sans modèle
  génératif : elle privilégie la traçabilité et la reproductibilité.

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -q
```

Les tests couvrent le plan comptable, les 12 opérations de référence, l'exigence
de confirmation pour l'API bas niveau, l'équilibre du bilan, l'import de fichiers
(texte et OCR), le découpage d'un énoncé multi-opérations, les explications
pédagogiques, la validation en lot et le rapprochement bancaire (texte et fichier).

## D?ploiement

Le projet est d?ploy? **en un seul projet Vercel** : FastAPI sert ? la fois
l'API `/api` et le frontend React.

- **Site :** <https://mr-conta.vercel.app>
- **D?p?t :** <https://github.com/Idriss0896/Mr-CONTA>

Chaque `git push` sur `main` red?ploie automatiquement le site. Voir
[DEPLOIEMENT.md](DEPLOIEMENT.md).
