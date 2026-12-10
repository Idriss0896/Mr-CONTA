# Modèles OCR Tesseract

Ce dossier contient les modèles de reconnaissance de caractères utilisés pour
l'import de photos et de PDF scannés.

- `fra.traineddata` : français
- `eng.traineddata` : anglais (utile pour les chiffres et les libellés mixtes)

Ils proviennent du dépôt officiel **tesseract-ocr/tessdata_fast** :

- https://github.com/tesseract-ocr/tessdata_fast

Licence : Apache 2.0 (voir le dépôt Tesseract).

Le moteur Tesseract lui-même doit être installé sur la machine
(`winget install UB-Mannheim.TesseractOCR`). Le chemin peut être forcé avec
`TESSERACT_CMD` dans `backend/.env`.
