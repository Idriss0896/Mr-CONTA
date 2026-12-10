# Déployer MR CONTA

Le projet contient **deux parties** :

| Partie | Dossier | Rôle | Hébergeur conseillé |
| --- | --- | --- | --- |
| Frontend | `frontend/` | Pages React (interface visible) | **Vercel** |
| Backend | `backend/` | API Python/FastAPI + base PostgreSQL | **Render** |

C'est normal que Vercel affiche deux projets : Vercel héberge très bien le
frontend (fichiers statiques), mais il n'est pas adapté à ce backend Python
(OCR Tesseract, PyMuPDF, connexion permanente à PostgreSQL). Le plus simple est
donc :

- **Frontend → Vercel**
- **Backend → Render** (gratuit)

---

## 1. Déployer le backend sur Render

1. Créez un compte sur https://render.com et connectez votre GitHub.
2. Cliquez sur **New → Blueprint**.
3. Choisissez le dépôt **`Idriss0896/Mr-CONTA`**.
4. Render lit automatiquement le fichier `render.yaml` à la racine.
5. Renseignez les variables demandées :
   - `DATABASE_URL` : la même valeur que dans `backend/.env` (URL Neon).
   - `DATABASE_URL_UNPOOLED` : la même valeur que dans `backend/.env`.
   - `CORS_ORIGINS` : l'URL de votre futur site Vercel, par exemple
     `https://mr-conta.vercel.app` (vous pourrez la corriger après).
6. Lancez le déploiement. Render construit l'image Docker
   (`backend/Dockerfile`) et installe Tesseract automatiquement.
7. Une fois terminé, notez l'URL du backend, par exemple :
   `https://mr-conta-api.onrender.com`.

Testez-la dans le navigateur :
`https://mr-conta-api.onrender.com/api/health` doit afficher `{"statut":"ok"}`.

---

## 2. Déployer le frontend sur Vercel

1. Sur Vercel, cliquez sur **Add New → Project**.
2. Importez le dépôt **`Idriss0896/Mr-CONTA`**.
3. Important, dans **Root Directory**, choisissez **`frontend`**.
4. Vercel détecte Vite :
   - Build Command : `npm run build`
   - Output Directory : `dist`
5. Dans **Environment Variables**, ajoutez :
   - `VITE_API_URL` = l'URL Render notée à l'étape 1,
     par exemple `https://mr-conta-api.onrender.com`
   - (sans slash final)
6. Cliquez sur **Deploy**.
7. Notez l'URL Vercel, par exemple `https://mr-conta.vercel.app`.

---

## 3. Autoriser le frontend dans le backend

Retournez sur Render → service `mr-conta-api` → **Environment** :

- `CORS_ORIGINS` = votre URL Vercel exacte,
  par exemple `https://mr-conta.vercel.app`
- `CORS_ORIGIN_REGEX` est déjà réglé sur `https://.*\.vercel\.app`
  pour accepter aussi les aperçus Vercel.

Enregistrez : Render redéploie automatiquement.

---

## 4. Vérifications

- `https://VOTRE-BACKEND.onrender.com/api/health` → `ok`
- Ouvrez `https://VOTRE-FRONT.vercel.app`
- Les suggestions répondent, l'import fonctionne, le bilan s'affiche.

Si l'import échoue uniquement sur les images, vérifiez que Render a bien
construit l'image Docker (Tesseract est inclus dans `backend/Dockerfile`).

---

## Résumé

```
GitHub : Idriss0896/Mr-CONTA
        ├── frontend/  → Vercel (Root Directory = frontend)
        └── backend/   → Render (Blueprint = render.yaml)
```
