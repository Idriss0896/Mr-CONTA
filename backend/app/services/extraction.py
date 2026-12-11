"""Extraction de texte depuis des fichiers (photo, PDF, Word, Excel, texte)
et découpage d'un énoncé en opérations comptables.

L'OCR s'appuie sur Tesseract avec le modèle français. Si Tesseract n'est pas
disponible, une erreur explicite invite à coller le texte ou à installer l'OCR.
"""
from __future__ import annotations

import csv
import io
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import nlp

EXTENSIONS_TEXTE = {".txt", ".md", ".markdown", ".csv", ".tsv"}
EXTENSIONS_IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
EXTENSIONS_PDF = {".pdf"}
EXTENSIONS_WORD = {".docx"}
EXTENSIONS_EXCEL = {".xlsx", ".xlsm"}

MOIS = (
    "janvier|fevrier|février|mars|avril|mai|juin|juillet|aout|août|"
    "septembre|octobre|novembre|decembre|décembre"
)
DATE_SIMPLE = r"\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{2,4}\s*[:.\-]"
DATE_RE = re.compile(
    rf"^\s*(?:\d{{1,2}}\s*[/.\-]\s*\d{{1,2}}\s*[/.\-]\s*\d{{2,4}}|\d{{1,2}}\s+(?:{MOIS})\s+\d{{4}})\b",
    re.IGNORECASE,
)
NUMERO_RE = re.compile(r"^\s*(?:\d{1,2}\s*[.)\-:]|[-•*–])\s+")
CONSIGNE_RE = re.compile(
    r"^\s*(?:travail\s+(?:à|a)\s+faire|consignes?|questions?|exercice\s+\d+|nb\s*:|"
    r"remarques?|indications?|corrig[ée]s?|bar[eè]me|annexe)\b",
    re.IGNORECASE,
)
MONTANT_RE = re.compile(
    r"\b\d{1,3}(?:[ .\u00a0]\d{3})+(?:[.,]\d{1,2})?\s*(?:fcfa|f\s*cfa|xof|cfa|francs?)?\b"
    r"|\b\d{4,}\s*(?:fcfa|f\s*cfa|xof|cfa|francs?)\b",
    re.IGNORECASE,
)
MOTS_OPERATION = (
    "achat", "achète", "achete", "vente", "vendu", "vend ", "règle", "regle",
    "règlement", "reglement", "encaiss", "retrait", "virement", "paiement",
    "paie", "loyer", "salaire", "facture", "fournisseur", "client", "banque",
    "caisse", "ordinateur", "matériel", "materiel", "immobilisation",
    "marchandise", "fourniture", "prestation", "emprunt", "mobile money",
    "acquisition", "acquer", "cession", "cede", "remise", "escompte",
    "ristourne", "rabais", "honoraire", "amortissement", "dotation", "provision",
    "dépréciation", "depreciation", "impôt", "impot", "taxe", "tva", "assurance",
    "publicité", "publicite", "entretien", "réparation", "reparation", "transport",
    "carburant", "téléphone", "telephone", "internet", "capital", "apport",
    "approvisionnement", "sous-traitance", "sous traitance", "commission",
)


class ExtractionErreur(ValueError):
    """Erreur lisible par l'utilisateur lors de la lecture d'un fichier."""


@dataclass
class Extraction:
    texte: str
    methode: str
    avertissements: list[str] = field(default_factory=list)


def _nettoyer(texte: str) -> str:
    texte = texte.replace("\r\n", "\n").replace("\r", "\n")
    texte = texte.replace("\u00a0", " ").replace("\u202f", " ")
    texte = texte.replace("\ufeff", "")
    # Ligatures et guillemets fréquents dans les PDF.
    texte = texte.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    texte = texte.replace("ﬁ", "fi").replace("ﬂ", "fl")
    lignes = [re.sub(r"[ \t]+", " ", l).strip() for l in texte.split("\n")]
    return "\n".join(lignes)


def _decoder(data: bytes) -> str:
    for encodage in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encodage)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _configurer_tesseract() -> str | None:
    import pytesseract

    candidats = [
        settings_cmd(),
        shutil.which("tesseract"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        str(Path.home() / r"AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for candidat in candidats:
        if candidat and Path(candidat).exists():
            pytesseract.pytesseract.tesseract_cmd = str(candidat)
            return str(candidat)
    return None


def settings_cmd() -> str:
    from ..config import settings

    return settings.tesseract_cmd


def _tessdata() -> str | None:
    from ..config import DATA_DIR, settings

    candidats = [
        settings.tessdata_dir,
        str(DATA_DIR / "tessdata"),
    ]
    for dossier in candidats:
        if dossier and (Path(dossier) / "fra.traineddata").exists():
            return str(Path(dossier).resolve())
    return None


def ocr_disponible() -> bool:
    try:
        return _configurer_tesseract() is not None
    except Exception:
        return False


def _ocr_image(image, avertissements: list[str]) -> str:
    import pytesseract
    from PIL import Image

    if _configurer_tesseract() is None:
        raise ExtractionErreur(
            "La lecture des images nécessite Tesseract OCR. Installez-le "
            "(https://github.com/UB-Mannheim/tesseract) ou collez directement le texte de l'énoncé."
        )
    from ..config import settings

    if getattr(image, "mode", None) not in ("L", "RGB"):
        image = image.convert("RGB")
    # Agrandit les petites captures pour améliorer la reconnaissance.
    if min(image.size) < 900:
        facteur = max(1, 900 // max(1, min(image.size)))
        image = image.resize((image.width * facteur, image.height * facteur), Image.LANCZOS)

    config = f"--oem 1 --psm 6"
    tessdata = _tessdata()
    if tessdata:
        config += f" --tessdata-dir {tessdata}"
    else:
        avertissements.append(
            "Modèle français Tesseract introuvable : reconnaissance limitée à l'anglais."
        )
    try:
        return pytesseract.image_to_string(image, lang=settings.ocr_langues, config=config)
    except pytesseract.TesseractError as exc:
        raise ExtractionErreur(f"Échec de la reconnaissance de texte : {exc}") from exc


def _extraire_pdf(data: bytes, avertissements: list[str]) -> str:
    try:
        from pypdf import PdfReader

        lecteur = PdfReader(io.BytesIO(data))
    except Exception as exc:  # pragma: no cover - dépend du fichier
        raise ExtractionErreur(f"PDF illisible : {exc}") from exc

    pages: list[str] = []
    pages_a_ocr: list[int] = []
    for index, page in enumerate(lecteur.pages):
        try:
            texte = page.extract_text() or ""
        except Exception:
            texte = ""
        if len(texte.strip()) < 30:
            pages_a_ocr.append(index)
        pages.append(texte)

    if pages_a_ocr and ocr_disponible():
        try:
            import pymupdf as fitz  # PyMuPDF

            document = fitz.open(stream=data, filetype="pdf")
            for index in pages_a_ocr:
                if index >= document.page_count:
                    continue
                pix = document.load_page(index).get_pixmap(dpi=200)
                from PIL import Image

                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                pages[index] = _ocr_image(image, avertissements)
                avertissements.append(f"Page {index + 1} lue par OCR (PDF scanné).")
            document.close()
        except Exception as exc:  # pragma: no cover
            avertissements.append(f"OCR du PDF partiel : {exc}")
    elif pages_a_ocr:
        avertissements.append(
            "Certaines pages semblent scannées et n'ont pas pu être lues par OCR."
        )

    texte = "\n\n".join(pages).strip()
    if not texte:
        raise ExtractionErreur(
            "Aucun texte n'a pu être extrait de ce PDF. S'il s'agit d'un scan, "
            "installez Tesseract OCR ou collez le texte manuellement."
        )
    return texte


def _extraire_docx(data: bytes, avertissements: list[str]) -> str:
    try:
        import docx

        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionErreur(f"Document Word illisible : {exc}") from exc

    morceaux = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for ligne in table.rows:
            cellules = [c.text.strip() for c in ligne.cells if c.text.strip()]
            if cellules:
                morceaux.append(" | ".join(cellules))
    return "\n".join(morceaux)


def _extraire_xlsx(data: bytes, avertissements: list[str]) -> str:
    try:
        import openpyxl

        classeur = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    except Exception as exc:
        raise ExtractionErreur(f"Classeur Excel illisible : {exc}") from exc

    morceaux: list[str] = []
    for feuille in classeur.worksheets:
        for ligne in feuille.iter_rows(values_only=True):
            cellules = [str(c).strip() for c in ligne if c is not None and str(c).strip()]
            if cellules:
                morceaux.append(" | ".join(cellules))
    return "\n".join(morceaux)


def extraire_texte(nom_fichier: str, data: bytes) -> Extraction:
    from ..config import settings

    taille_max = settings.taille_max_fichier_mo * 1024 * 1024
    if len(data) > taille_max:
        raise ExtractionErreur(
            f"Fichier trop volumineux ({len(data) / 1024 / 1024:.1f} Mo). "
            f"Limite : {settings.taille_max_fichier_mo} Mo."
        )
    if not data:
        raise ExtractionErreur("Le fichier est vide.")

    extension = Path(nom_fichier or "").suffix.lower()
    avertissements: list[str] = []
    methode = "texte"

    if extension in EXTENSIONS_TEXTE:
        texte = _decoder(data)
        if extension in {".csv", ".tsv"}:
            # Les CSV gardent une ligne par enregistrement.
            try:
                dialecte = csv.Sniffer().sniff(texte[:4000], delimiters=",;\t|")
                lignes = list(csv.reader(io.StringIO(texte), dialecte))
                texte = "\n".join(" | ".join(c for c in ligne if c.strip()) for ligne in lignes)
            except csv.Error:
                pass
        methode = "csv" if extension in {".csv", ".tsv"} else "texte"
    elif extension in EXTENSIONS_PDF:
        texte = _extraire_pdf(data, avertissements)
        methode = "pdf"
    elif extension in EXTENSIONS_IMAGE:
        from PIL import Image, ImageSequence

        try:
            image = Image.open(io.BytesIO(data))
        except Exception as exc:
            raise ExtractionErreur(f"Image illisible : {exc}") from exc
        pages = []
        for frame in ImageSequence.Iterator(image):
            pages.append(_ocr_image(frame.copy(), avertissements))
        texte = "\n\n".join(pages)
        methode = "ocr-image"
    elif extension in EXTENSIONS_WORD:
        texte = _extraire_docx(data, avertissements)
        methode = "docx"
    elif extension in EXTENSIONS_EXCEL:
        texte = _extraire_xlsx(data, avertissements)
        methode = "xlsx"
    elif extension in {".doc", ".xls"}:
        raise ExtractionErreur(
            "Les anciens formats .doc/.xls ne sont pas pris en charge. "
            "Enregistrez le fichier en .docx/.xlsx, en PDF, ou collez le texte."
        )
    else:
        raise ExtractionErreur(
            f"Format non pris en charge ({extension or 'inconnu'}). "
            "Formats acceptés : photo (JPG/PNG), PDF, Word (.docx), Excel (.xlsx), TXT, CSV."
        )

    texte = _nettoyer(texte)
    if not texte.strip():
        raise ExtractionErreur("Le fichier ne contient aucun texte exploitable.")
    return Extraction(texte=texte, methode=methode, avertissements=avertissements)


def _a_un_montant(texte: str) -> bool:
    return bool(MONTANT_RE.search(texte))


def _a_un_type(texte: str) -> bool:
    try:
        return nlp.analyser(texte).type_operation is not None
    except Exception:
        return False


def _ressemble_a_une_operation(texte: str) -> bool:
    return _a_un_type(texte) or (_a_un_montant(texte) and any(m in texte.lower() for m in MOTS_OPERATION))


def decouper_operations(texte: str) -> tuple[list[str], list[str]]:
    """Découpe un énoncé en opérations individuelles.

    Gère les listes numérotées, les dates en début de ligne, les paragraphes et
    les retours à la ligne issus de l'OCR. Retourne les opérations et des
    avertissements sur les lignes ignorées.
    """
    texte = _nettoyer(texte)
    if not texte.strip():
        return [], ["Le texte est vide."]

    # Une nouvelle phrase contenant une date commence une nouvelle opération.
    texte = re.sub(r"(?<!\d)([.;])\s*(?=" + DATE_SIMPLE + r")", r"\1\n", texte)
    texte = re.sub(r"(?<!\n)[ \t]*(?=^\s*\d{1,2}\s*[.)]\s+)", "\n", texte, flags=re.MULTILINE)

    lignes = [ligne.strip() for ligne in texte.split("\n")]

    morceaux: list[str] = []
    courant: str | None = None
    ignorees: list[str] = []

    def clore() -> None:
        nonlocal courant
        if courant and courant.strip():
            morceaux.append(re.sub(r"\s+", " ", courant).strip())
        courant = None

    for ligne in lignes:
        if not ligne:
            continue
        if CONSIGNE_RE.match(ligne) or (ligne.endswith("?") and not _a_un_montant(ligne)):
            clore()
            ignorees.append(ligne)
            continue
        commence = bool(DATE_RE.match(ligne) or NUMERO_RE.match(ligne))
        complete = _a_un_type(ligne) and _a_un_montant(ligne)

        if commence or complete:
            if courant is None:
                courant = ligne
            elif complete and (_a_un_type(courant) and _a_un_montant(courant)):
                # Deux opérations complètes à la suite, même sans date.
                clore()
                courant = ligne
            elif commence:
                clore()
                courant = ligne
            else:
                courant += " " + ligne
        else:
            if courant is None:
                if _ressemble_a_une_operation(ligne):
                    courant = ligne
                else:
                    ignorees.append(ligne)
            else:
                courant += " " + ligne
    clore()

    operations: list[str] = []
    for morceau in morceaux:
        morceau = NUMERO_RE.sub("", morceau, count=1).strip()
        if len(morceau) < 8:
            continue
        if not _ressemble_a_une_operation(morceau):
            ignorees.append(morceau)
            continue
        # Un morceau trop long est redécoupé sur les dates qu'il contient.
        if len(morceau) > 600:
            sous = re.split(
                r"(?=\b\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{2,4}\s*[:.\-])",
                morceau,
            )
            operations.extend(s.strip() for s in sous if len(s.strip()) >= 8)
        else:
            operations.append(morceau)

    avertissements: list[str] = []
    if ignorees:
        apercu = "; ".join(ignorees[:3])
        avertissements.append(
            f"{len(ignorees)} ligne(s) sans opération identifiable ont été ignorée(s) "
            f"(en-têtes, consignes ou questions) : {apercu[:200]}"
        )
    if not operations:
        avertissements.append(
            "Aucune opération n'a été détectée. Vérifiez que l'énoncé contient des dates, "
            "des montants et des verbes comme acheter, vendre, régler ou encaisser."
        )
    return operations, avertissements
