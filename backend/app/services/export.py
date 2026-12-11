from __future__ import annotations

import io
from datetime import date
from decimal import Decimal
from html import escape
from typing import Any

import pymupdf
from docx import Document
from docx.shared import Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Dossier, EcritureValidee, Exercice, Suggestion
from .bilan import generer_bilan


def _fmt(valeur: Decimal | int | float | str) -> str:
    try:
        n = float(valeur)
    except (TypeError, ValueError):
        return str(valeur)
    return f"{n:,.0f}".replace(",", " ") + " FCFA"


def _nombre(valeur: Decimal | int | float | str) -> float:
    try:
        return float(valeur)
    except (TypeError, ValueError):
        return 0.0


def _date_fr(valeur: date | None) -> str:
    if valeur is None:
        return "—"
    return valeur.strftime("%d/%m/%Y")


def _nom_exercice(exercice: Exercice) -> str:
    if exercice.libelle:
        return exercice.libelle
    return f"Exercice {exercice.date_debut.year}"


def _collecter(
    db: Session, dossier: Dossier, exercice: Exercice
) -> tuple[list[EcritureValidee], dict[int, Suggestion], Any]:
    ecritures = list(
        db.scalars(
            select(EcritureValidee)
            .where(
                EcritureValidee.dossier_id == dossier.id,
                EcritureValidee.exercice_id == exercice.id,
            )
            .order_by(EcritureValidee.date_operation, EcritureValidee.id)
        )
    )
    suggestions = {
        s.id: s
        for s in db.scalars(
            select(Suggestion).where(
                Suggestion.dossier_id == dossier.id,
                Suggestion.exercice_id == exercice.id,
            )
        )
    }
    bilan = generer_bilan(db, dossier, exercice)
    return ecritures, suggestions, bilan


def _comptes(ecriture: EcritureValidee, sens: str) -> str:
    return (
        ", ".join(
            f"{l.compte_numero} {l.libelle}"
            for l in ecriture.lignes
            if (sens == "debit" and _nombre(l.debit) > 0)
            or (sens == "credit" and _nombre(l.credit) > 0)
        )
        or "—"
    )


def expliquer_exercice(db: Session, dossier: Dossier, exercice: Exercice) -> dict[str, Any]:
    """Renvoie la démarche pédagogique et le détail des opérations d'un exercice."""
    ecritures, suggestions, bilan = _collecter(db, dossier, exercice)
    etapes, operations = _methode(dossier, exercice, ecritures, suggestions, bilan)
    return {
        "etapes": etapes,
        "operations": operations,
        "nb_ecritures": len(ecritures),
        "total_actif_net": bilan.total_actif_net,
        "total_passif": bilan.total_passif,
        "resultat": bilan.resultat,
        "equilibre": bilan.equilibre,
    }


def _methode(
    dossier: Dossier,
    exercice: Exercice,
    ecritures: list[EcritureValidee],
    suggestions: dict[int, Suggestion],
    bilan: Any,
) -> tuple[list[str], list[dict[str, str]]]:
    total_debit = sum(_nombre(e.total_debit) for e in ecritures)
    etapes = [
        f"Lecture et découpage de l'énoncé en {len(ecritures)} écriture(s) comptable(s).",
        "Qualification de chaque flux (achat, vente, règlement, encaissement, trésorerie) "
        "selon le référentiel SYSCOHADA révisé 2018.",
        "Imputation au débit du compte qui reçoit et au crédit du compte qui fournit, "
        "avec les intitulés officiels du plan comptable.",
        f"Contrôle d'équilibre : débit {_fmt(total_debit)} = crédit "
        f"{_fmt(sum(_nombre(e.total_credit) for e in ecritures))}.",
        "Enregistrement au journal de l'exercice puis report au bilan "
        f"({_fmt(bilan.total_actif_net)} à l'actif, {_fmt(bilan.total_passif)} au passif).",
    ]
    operations: list[dict[str, str]] = []
    for e in ecritures:
        suggestion = suggestions.get(e.suggestion_id)
        principe = ""
        if suggestion is not None:
            principe = suggestion.justification or (
                suggestion.question or "Imputation validée selon la règle SYSCOHADA."
            )
        operations.append(
            {
                "libelle": e.libelle,
                "debit": _comptes(e, "debit"),
                "credit": _comptes(e, "credit"),
                "principe": principe,
            }
        )
    return etapes, operations


def exporter_excel(db: Session, dossier: Dossier, exercice: Exercice) -> bytes:
    ecritures, suggestions, bilan = _collecter(db, dossier, exercice)
    etapes, operations = _methode(dossier, exercice, ecritures, suggestions, bilan)

    wb = Workbook()
    vert = "0F8A5F"
    vert_fonce = "063F30"
    clair = "E7F8EF"
    bord = Side(style="thin", color="D9E8E1")
    entete_font = Font(bold=True, color="FFFFFF")
    entete_fill = PatternFill("solid", fgColor=vert)

    def entete(ws, cellules: list[str], ligne: int) -> None:
        for col, valeur in enumerate(cellules, start=1):
            c = ws.cell(row=ligne, column=col, value=valeur)
            c.font = entete_font
            c.fill = entete_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = Border(bottom=bord)

    # Feuille Journal
    ws = wb.active
    ws.title = "Journal"
    ws.merge_cells("A1:I1")
    ws["A1"] = "MR CONTA — Journal comptable"
    ws["A1"].font = Font(bold=True, size=16, color=vert_fonce)
    ws.merge_cells("A2:I2")
    ws["A2"] = (
        f"{dossier.raison_sociale} · {_nom_exercice(exercice)} · "
        f"du {_date_fr(exercice.date_debut)} au {_date_fr(exercice.date_fin)}"
    )
    ws["A2"].font = Font(size=10, color="5C6F77")
    colonnes = [
        "Date",
        "Pièce",
        "Journal",
        "Libellé",
        "Tiers",
        "Compte",
        "Intitulé",
        "Débit",
        "Crédit",
    ]
    entete(ws, colonnes, 4)
    ligne = 5
    for e in ecritures:
        for l in e.lignes:
            valeurs = [
                _date_fr(e.date_operation),
                e.reference_piece or f"ECR-{e.id}",
                e.journal_code,
                e.libelle,
                e.tiers or "—",
                l.compte_numero,
                l.libelle,
                _nombre(l.debit),
                _nombre(l.credit),
            ]
            for col, valeur in enumerate(valeurs, start=1):
                c = ws.cell(row=ligne, column=col, value=valeur)
                c.border = Border(bottom=bord)
                c.alignment = Alignment(vertical="top", wrap_text=col in (4, 7))
                if col in (8, 9):
                    c.number_format = '#,##0 "FCFA"'
                    c.alignment = Alignment(horizontal="right")
            ligne += 1
    ws.cell(row=ligne, column=7, value="TOTAL").font = Font(bold=True)
    for col, total in ((8, bilan.total_passif), (9, bilan.total_passif)):
        c = ws.cell(row=ligne, column=col, value=_nombre(total))
        c.font = Font(bold=True, color=vert_fonce)
        c.number_format = '#,##0 "FCFA"'
        c.fill = PatternFill("solid", fgColor=clair)
    ws.freeze_panes = "A5"
    largeurs = [12, 13, 10, 42, 20, 12, 32, 16, 16]
    for i, largeur in enumerate(largeurs, start=1):
        ws.column_dimensions[get_column_letter(i)].width = largeur

    # Feuille Tableau d'imputation (compte, libellé, débit, crédit)
    wi = wb.create_sheet("Imputation")
    wi.merge_cells("A1:E1")
    wi["A1"] = "MR CONTA — Tableau d'imputation"
    wi["A1"].font = Font(bold=True, size=16, color=vert_fonce)
    wi.merge_cells("A2:E2")
    wi["A2"] = (
        f"{dossier.raison_sociale} · {_nom_exercice(exercice)} — "
        "n° compte, libellé, débit, crédit"
    )
    wi["A2"].font = Font(size=10, color="5C6F77")
    entete(wi, ["Date", "N° compte", "Libellé", "Débit", "Crédit"], 4)
    ligne = 5
    for e in ecritures:
        for l in e.lignes:
            valeurs = [
                _date_fr(e.date_operation),
                l.compte_numero,
                f"{l.libelle} — {e.libelle}",
                _nombre(l.debit),
                _nombre(l.credit),
            ]
            for col, valeur in enumerate(valeurs, start=1):
                c = wi.cell(row=ligne, column=col, value=valeur)
                c.border = Border(bottom=bord)
                c.alignment = Alignment(vertical="top", wrap_text=col == 3)
                if col in (4, 5):
                    c.number_format = '#,##0 "FCFA"'
                    c.alignment = Alignment(horizontal="right")
            ligne += 1
    wi.cell(row=ligne, column=3, value="TOTAL").font = Font(bold=True)
    for col in (4, 5):
        c = wi.cell(row=ligne, column=col, value=_nombre(bilan.total_passif))
        c.font = Font(bold=True, color=vert_fonce)
        c.number_format = '#,##0 "FCFA"'
        c.fill = PatternFill("solid", fgColor=clair)
    wi.freeze_panes = "A5"
    for i, largeur in enumerate([12, 14, 52, 18, 18], start=1):
        wi.column_dimensions[get_column_letter(i)].width = largeur

    # Feuille Bilan
    wbilan = wb.create_sheet("Bilan")
    wbilan.merge_cells("A1:E1")
    wbilan["A1"] = "MR CONTA — Bilan de l'exercice"
    wbilan["A1"].font = Font(bold=True, size=16, color=vert_fonce)
    wbilan.merge_cells("A2:E2")
    wbilan["A2"] = f"{dossier.raison_sociale} · {_nom_exercice(exercice)}"
    wbilan["A2"].font = Font(size=10, color="5C6F77")
    entete(wbilan, ["Côté", "Code", "Libellé", "Net", "Amortissements"], 4)
    ligne = 5
    for cote, lignes in (("Actif", bilan.actif), ("Passif", bilan.passif)):
        for l in lignes:
            valeurs = [
                cote,
                l.code_ligne,
                l.libelle,
                _nombre(l.net),
                _nombre(l.amortissement),
            ]
            for col, valeur in enumerate(valeurs, start=1):
                c = wbilan.cell(row=ligne, column=col, value=valeur)
                c.border = Border(bottom=bord)
                if col in (4, 5):
                    c.number_format = '#,##0 "FCFA"'
                c.font = Font(
                    bold=l.niveau == "total",
                    color=vert_fonce if l.niveau == "total" else "0A2233",
                )
            ligne += 1
    for libelle, valeur in (
        ("TOTAL ACTIF NET", bilan.total_actif_net),
        ("TOTAL PASSIF", bilan.total_passif),
        ("RÉSULTAT DE L'EXERCICE", bilan.resultat),
        ("ÉCART DE CONTRÔLE", bilan.ecart),
    ):
        wbilan.cell(row=ligne, column=3, value=libelle).font = Font(
            bold=True, color=vert_fonce
        )
        c = wbilan.cell(row=ligne, column=4, value=_nombre(valeur))
        c.font = Font(bold=True, color=vert_fonce)
        c.number_format = '#,##0 "FCFA"'
        ligne += 1
    for i, largeur in enumerate([12, 12, 46, 20, 20], start=1):
        wbilan.column_dimensions[get_column_letter(i)].width = largeur

    # Feuille Méthode
    wm = wb.create_sheet("Méthode")
    wm.merge_cells("A1:D1")
    wm["A1"] = "Comment MR CONTA a traité cet exercice"
    wm["A1"].font = Font(bold=True, size=16, color=vert_fonce)
    wm.merge_cells("A2:D2")
    wm["A2"] = "Explication pédagogique de la démarche SYSCOHADA"
    wm["A2"].font = Font(size=10, color="5C6F77")
    ligne = 4
    for i, etape in enumerate(etapes, start=1):
        wm.cell(row=ligne, column=1, value=f"{i}.")
        c = wm.cell(row=ligne, column=2, value=etape)
        c.alignment = Alignment(wrap_text=True)
        wm.merge_cells(start_row=ligne, start_column=2, end_row=ligne, end_column=4)
        ligne += 1
    ligne += 1
    entete(
        wm,
        ["Libellé de l'opération", "Comptes débités", "Comptes crédités", "Principe appliqué"],
        ligne,
    )
    ligne += 1
    for op in operations:
        for col, valeur in enumerate(
            [op["libelle"], op["debit"], op["credit"], op["principe"]], start=1
        ):
            c = wm.cell(row=ligne, column=col, value=valeur)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = Border(bottom=bord)
        ligne += 1
    for i, largeur in enumerate([34, 26, 26, 54], start=1):
        wm.column_dimensions[get_column_letter(i)].width = largeur

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def exporter_word(db: Session, dossier: Dossier, exercice: Exercice) -> bytes:
    ecritures, suggestions, bilan = _collecter(db, dossier, exercice)
    etapes, operations = _methode(dossier, exercice, ecritures, suggestions, bilan)

    doc = Document()
    doc.add_heading("MR CONTA — Rapport comptable", level=0)
    p = doc.add_paragraph()
    p.add_run(f"{dossier.raison_sociale}\n").bold = True
    p.add_run(
        f"{_nom_exercice(exercice)} · du {_date_fr(exercice.date_debut)} "
        f"au {_date_fr(exercice.date_fin)}"
    )

    doc.add_heading("Comment j'ai traité cet exercice", level=1)
    for etape in etapes:
        doc.add_paragraph(etape, style="List Number")

    doc.add_heading("Tableau d'imputation et journal", level=1)
    table = doc.add_table(rows=1, cols=6)
    table.style = "Table Grid"
    entetes = ["Date", "N° compte", "Libellé", "Journal", "Débit", "Crédit"]
    for i, texte in enumerate(entetes):
        cellule = table.rows[0].cells[i]
        cellule.text = texte
        for run in cellule.paragraphs[0].runs:
            run.bold = True
    for e in ecritures:
        for l in e.lignes:
            cellules = table.add_row().cells
            valeurs = [
                _date_fr(e.date_operation),
                l.compte_numero,
                f"{l.libelle} — {e.libelle}",
                e.journal_code,
                _fmt(l.debit) if _nombre(l.debit) > 0 else "—",
                _fmt(l.credit) if _nombre(l.credit) > 0 else "—",
            ]
            for i, valeur in enumerate(valeurs):
                cellules[i].text = valeur
    total_row = table.add_row().cells
    total_row[2].text = "TOTAL"
    total_row[4].text = _fmt(bilan.total_passif)
    total_row[5].text = _fmt(bilan.total_passif)
    for cellule in total_row:
        for run in cellule.paragraphs[0].runs:
            run.bold = True

    doc.add_heading("Bilan de l'exercice", level=1)
    btable = doc.add_table(rows=1, cols=4)
    btable.style = "Table Grid"
    for i, texte in enumerate(["Côté", "Libellé", "Net", "Amortissements"]):
        btable.rows[0].cells[i].text = texte
    for cote, lignes in (("Actif", bilan.actif), ("Passif", bilan.passif)):
        for l in lignes:
            cellules = btable.add_row().cells
            cellules[0].text = cote
            cellules[1].text = l.libelle
            cellules[2].text = _fmt(l.net)
            cellules[3].text = "—" if l.niveau == "total" else _fmt(l.amortissement)
    for libelle, valeur in (
        ("Total actif net", _fmt(bilan.total_actif_net)),
        ("Total passif", _fmt(bilan.total_passif)),
        ("Résultat de l'exercice", _fmt(bilan.resultat)),
        ("Équilibre", "Oui" if bilan.equilibre else f"Écart {_fmt(bilan.ecart)}"),
    ):
        p = doc.add_paragraph()
        p.add_run(f"{libelle} : ").bold = True
        p.add_run(str(valeur))

    doc.add_heading("Détail pédagogique des opérations", level=1)
    for op in operations:
        p = doc.add_paragraph()
        p.add_run(f"{op['libelle']}\n").bold = True
        p.add_run(f"Débit : {op['debit']}\nCrédit : {op['credit']}\n{op['principe']}")
    note = doc.add_paragraph()
    run = note.add_run(
        "Document généré automatiquement par MR CONTA à partir des écritures de l'exercice."
    )
    run.italic = True
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(92, 111, 119)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def exporter_pdf(db: Session, dossier: Dossier, exercice: Exercice) -> bytes:
    ecritures, suggestions, bilan = _collecter(db, dossier, exercice)
    etapes, operations = _methode(dossier, exercice, ecritures, suggestions, bilan)
    e = escape

    lignes_journal = []
    for ecriture in ecritures:
        for l in ecriture.lignes:
            lignes_journal.append(
                "<tr>"
                f"<td>{e(_date_fr(ecriture.date_operation))}</td>"
                f"<td>{e(l.compte_numero)}</td>"
                f"<td>{e(l.libelle)} — {e(ecriture.libelle)}</td>"
                f"<td>{e(ecriture.journal_code)}</td>"
                f"<td class='num'>{e(_fmt(l.debit)) if _nombre(l.debit) > 0 else '—'}</td>"
                f"<td class='num'>{e(_fmt(l.credit)) if _nombre(l.credit) > 0 else '—'}</td>"
                "</tr>"
            )

    lignes_bilan = []
    for cote, lignes in (("Actif", bilan.actif), ("Passif", bilan.passif)):
        for l in lignes:
            classe = " class='total'" if l.niveau == "total" else ""
            lignes_bilan.append(
                f"<tr{classe}><td>{cote}</td><td>{e(l.code_ligne)}</td>"
                f"<td>{e(l.libelle)}</td><td class='num'>{e(_fmt(l.net))}</td></tr>"
            )

    operations_html = "".join(
        "<div class='op'>"
        f"<div class='op-titre'>{e(op['libelle'])}</div>"
        f"<div class='op-comptes'>Débit : {e(op['debit'])} · Crédit : {e(op['credit'])}</div>"
        f"<div class='op-principe'>{e(op['principe'])}</div>"
        "</div>"
        for op in operations
    )
    etapes_html = "".join(f"<li>{e(etape)}</li>" for etape in etapes)

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
  body {{ font-family: sans-serif; font-size: 9pt; color: #0a2233; }}
  h1 {{ color: #063f30; font-size: 20pt; margin: 0 0 4pt 0; }}
  h2 {{ color: #0f8a5f; font-size: 12pt; margin: 16pt 0 6pt 0; }}
  .meta {{ color: #5c6f77; font-size: 9pt; margin-bottom: 14pt; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 4pt; }}
  th {{ background-color: #0f8a5f; color: #ffffff; padding: 4pt; text-align: left; font-size: 8pt; }}
  td {{ border-bottom: 1px solid #d9e8e1; padding: 3pt; vertical-align: top; }}
  .num {{ text-align: right; white-space: nowrap; }}
  tr.total td {{ font-weight: bold; color: #063f30; background-color: #e7f8ef; }}
  ol {{ margin: 2pt 0 0 14pt; padding: 0; }}
  li {{ margin-bottom: 3pt; }}
  .op {{ border-bottom: 1px solid #d9e8e1; padding: 5pt 0; }}
  .op-titre {{ font-weight: bold; color: #063f30; }}
  .op-comptes {{ font-size: 8pt; color: #0f8a5f; margin: 2pt 0; }}
  .op-principe {{ font-size: 8pt; color: #5c6f77; }}
  .note {{ margin-top: 16pt; font-size: 8pt; color: #5c6f77; font-style: italic; }}
</style></head><body>
  <h1>MR CONTA — Rapport comptable</h1>
  <div class="meta">{e(dossier.raison_sociale)} · {e(_nom_exercice(exercice))} ·
    du {e(_date_fr(exercice.date_debut))} au {e(_date_fr(exercice.date_fin))}</div>
  <h2>Comment j'ai traité cet exercice</h2>
  <ol>{etapes_html}</ol>
  <h2>Tableau d'imputation et journal</h2>
  <table><thead><tr><th>Date</th><th>N° compte</th><th>Libellé</th><th>Journal</th>
    <th class="num">Débit</th><th class="num">Crédit</th></tr></thead>
    <tbody>{''.join(lignes_journal)}</tbody></table>
  <h2>Bilan de l'exercice</h2>
  <table><thead><tr><th>Côté</th><th>Code</th><th>Libellé</th><th class="num">Net</th></tr></thead>
    <tbody>{''.join(lignes_bilan)}
      <tr class="total"><td>Actif</td><td></td><td>TOTAL ACTIF NET</td>
        <td class="num">{e(_fmt(bilan.total_actif_net))}</td></tr>
      <tr class="total"><td>Passif</td><td></td><td>TOTAL PASSIF</td>
        <td class="num">{e(_fmt(bilan.total_passif))}</td></tr>
      <tr class="total"><td></td><td></td><td>RÉSULTAT DE L'EXERCICE</td>
        <td class="num">{e(_fmt(bilan.resultat))}</td></tr>
    </tbody></table>
  <h2>Détail pédagogique des opérations</h2>
  {operations_html}
  <div class="note">Document généré automatiquement par MR CONTA à partir des écritures de l'exercice.</div>
</body></html>"""

    story = pymupdf.Story(html=html)
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    more = 1
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()
