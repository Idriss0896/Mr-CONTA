# Déployer MR CONTA sur Vercel (un seul projet)

> ✅ **Déjà en ligne :** <https://mr-conta.vercel.app>
> Projet Vercel : `mr-conta` · Dépôt : `Idriss0896/Mr-CONTA` · Base : Neon.
> Chaque `git push` sur `main` redéploie automatiquement le site.

Le dépôt est maintenant **un seul projet** : le backend FastAPI sert à la fois
l'API (`/api/...`) et l'interface React (`frontend/dist`). Il n'y a donc **plus
de séparation** entre un projet « frontend » et un projet « backend ».

```
GitHub : Idriss0896/Mr-CONTA
└── Un seul projet Vercel (Root Directory = racine du dépôt)
    ├── API  : FastAPI  → /api/...
    └── Site : React    → / et toutes les pages
```

---

## 1. Supprimer l'ancien projet Vercel (facultatif)

Si un projet « backend » ou « frontend » séparé existe encore sur Vercel,
supprimez-le : il n'est plus nécessaire. Gardez-en un seul, ou créez-en un neuf.

## 2. Créer le projet unique

1. Sur Vercel : **Add New → Project**.
2. Importez le dépôt **`Idriss0896/Mr-CONTA`**.
3. Dans **Root Directory**, laissez la racine du dépôt (ne choisissez **pas**
   `frontend`). Le champ doit être vide ou `.`.
4. Vercel détecte le fichier `requirements.txt` et le fichier `main.py` :
   le framework **FastAPI** est reconnu automatiquement.
5. Ne changez pas le **Build Command** : il est déjà défini dans `vercel.json`
   (`cd frontend && npm install && npm run build`).

## 3. Variables d'environnement (obligatoire)

Dans **Settings → Environment Variables**, ajoutez :

| Nom | Valeur |
| --- | --- |
| `DATABASE_URL` | l'URL PostgreSQL de votre base Neon (celle de `backend/.env`) |

- Utilisez de préférence l'URL **poolée** Neon (elle contient `-pooler`).
- Ne mettez **pas** de guillemets autour de la valeur.
- `DATABASE_URL_UNPOOLED` est inutile pour Vercel.

> Le fichier `backend/.env` n'est pas publié sur GitHub (secret protégé).
> Copiez simplement la valeur de `DATABASE_URL` depuis ce fichier.

## 4. Déployer

Cliquez sur **Deploy**. Vercel :

1. installe les dépendances Python (`requirements.txt`),
2. construit le frontend React (`frontend/dist`),
3. déploie une seule fonction FastAPI qui sert l'API et le site.

## 5. Vérifier

- `https://VOTRE-PROJET.vercel.app/api/health` doit renvoyer
  `{"statut":"ok","referentiel":"SYSCOHADA révisé 2018"}`.
- Ouvrez `https://VOTRE-PROJET.vercel.app` : le chat, le bilan, le journal et
  l'historique doivent fonctionner.

---

## À savoir

- **OCR des photos** : le serveur Vercel n'inclut pas le programme Tesseract.
  L'import de **PDF texte, Word, Excel, TXT et CSV** fonctionne normalement.
  Pour une photo ou un PDF scanné, collez le texte dans le chat.
- **Base de données** : les données restent dans Neon, pas dans Vercel. Elles
  sont donc conservées d'un déploiement à l'autre.
- **Taille** : la limite Vercel est de 500 Mo pour la fonction ; ce projet reste
  largement en dessous.

## En local (développement)

```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Frontend (autre terminal)
cd frontend
npm run dev
```

En local, Vite redirige `/api` vers `http://127.0.0.1:8000` (voir
`frontend/vite.config.ts`). En production, tout est sur le même domaine : aucune
URL d'API n'est nécessaire.
