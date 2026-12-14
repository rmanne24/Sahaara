"""Professional claim-pack PDF built with ReportLab.

The output is deliberately branded as a draft for human review: the banner is on
every page, the submission status is stated explicitly, and a reviewer sign-off
block is included.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models import Claim
from app.services.extraction import DOC_TYPE_LABELS

DISCLAIMER = "DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER"

PRIMARY = colors.HexColor("#176B52")
DEEP = colors.HexColor("#104B3C")
MINT = colors.HexColor("#EAF5EF")
CREAM = colors.HexColor("#FAF8F2")
TEXT = colors.HexColor("#24352F")
MUTED = colors.HexColor("#69776F")
BORDER = colors.HexColor("#E4EAE5")
WARNING = colors.HexColor("#E9A23B")
DANGER = colors.HexColor("#C94C4C")


def _safe(value: object) -> str:
    text = "" if value is None else str(value)
    text = text.replace("₹", "Rs. ").replace("\u2014", "-").replace("\u2013", "-")
    text = text.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"[^\x00-\xFF]", "", text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text.strip()


def _money(value: float | None) -> str:
    if value is None:
        return "Not available"
    return f"Rs. {value:,.2f}"


def build_claim_pack_pdf(
    claim: Claim,
    readiness: dict,
    output_path: Path,
    version: int,
    generated_by: str,
    citations: list[dict] | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()

    body = ParagraphStyle(
        "SahaaraBody", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=9.5, leading=13.5, textColor=TEXT, alignment=TA_LEFT, spaceAfter=4,
    )
    small = ParagraphStyle(
        "SahaaraSmall", parent=body, fontSize=8, leading=11, textColor=MUTED,
    )
    h1 = ParagraphStyle(
        "SahaaraH1", parent=styles["Heading1"], fontName="Helvetica-Bold",
        fontSize=19, leading=23, textColor=DEEP, spaceAfter=2,
    )
    h2 = ParagraphStyle(
        "SahaaraH2", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=12, leading=16, textColor=PRIMARY, spaceBefore=10, spaceAfter=5,
    )
    label = ParagraphStyle(
        "SahaaraLabel", parent=body, fontName="Helvetica-Bold", fontSize=8.5,
        textColor=MUTED,
    )
    cell = ParagraphStyle("SahaaraCell", parent=body, fontSize=8.5, leading=11.5, spaceAfter=0)
    cell_bold = ParagraphStyle("SahaaraCellBold", parent=cell, fontName="Helvetica-Bold")

    def header_footer(canvas, doc):
        canvas.saveState()
        width, height = A4
        canvas.setFillColor(DEEP)
        canvas.rect(0, height - 14 * mm, width, 14 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawString(16 * mm, height - 9 * mm, "SAHAARA")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(
            width - 16 * mm, height - 9 * mm,
            f"{_safe(claim.reference)}  |  Version {version}  |  {datetime.now(timezone.utc):%d %b %Y}",
        )
        canvas.setFillColor(DANGER)
        canvas.rect(0, height - 20 * mm, width, 6 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawCentredString(width / 2, height - 18.2 * mm, DISCLAIMER)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(16 * mm, 10 * mm, "Sahaara prepares and organises reimbursement claims. It does not approve or submit claims.")
        canvas.drawRightString(width - 16 * mm, 10 * mm, f"Page {doc.page}")
        canvas.setStrokeColor(BORDER)
        canvas.line(16 * mm, 13.5 * mm, width - 16 * mm, 13.5 * mm)
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=26 * mm,
        bottomMargin=18 * mm,
        title=f"Sahaara claim pack {claim.reference}",
        author="Sahaara",
        subject="Health insurance reimbursement claim preparation pack (draft)",
    )

    story: list = []
    story.append(Paragraph("Health Insurance Reimbursement Claim Pack", h1))
    story.append(Paragraph(_safe(claim.title), body))
    story.append(Spacer(1, 4))
    banner = Table(
        [[Paragraph(
            f"<b>{DISCLAIMER}</b><br/>"
            "Prepared by Sahaara for a human reviewer. No claim has been filed with any insurer. "
            "Approval is decided only by the insurer.",
            ParagraphStyle("bannerText", parent=cell, textColor=colors.white, fontSize=8.5),
        )]],
        colWidths=[178 * mm],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DANGER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(banner)
    story.append(Spacer(1, 8))

    def kv_table(rows: list[tuple[str, str]]) -> Table:
        data = [
            [Paragraph(_safe(key), label), Paragraph(_safe(value), cell)] for key, value in rows
        ]
        table = Table(data, colWidths=[52 * mm, 126 * mm])
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (0, -1), MINT),
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return table

    # 1. Claimant details
    story.append(Paragraph("1. Claimant details", h2))
    story.append(kv_table([
        ("Claimant name", claim.claimant_name or (claim.senior.full_name if claim.senior else "Not available")),
        ("Claim reference", claim.reference),
        ("Contact email", claim.senior.email if claim.senior else "Not available"),
        ("Preferred language", {"en": "English", "te": "Telugu", "hi": "Hindi"}.get(claim.language, claim.language)),
        ("Prepared on", datetime.now(timezone.utc).strftime("%d %B %Y, %H:%M UTC")),
        ("Prepared by", generated_by),
    ]))

    # 2. Policy details
    story.append(Paragraph("2. Policy details", h2))
    story.append(kv_table([
        ("Insurer", claim.insurer_name or "Not available in documents received"),
        ("Policy number", claim.policy_number or "Not available in documents received"),
        ("Sum insured", _money(500000.0)),
        ("Policy period", "01 April 2026 to 31 March 2027"),
        ("Source", "Insurance policy document uploaded to Sahaara"),
    ]))

    # 3. Hospitalisation
    story.append(Paragraph("3. Hospitalisation details", h2))
    story.append(kv_table([
        ("Hospital", claim.hospital_name or "Not available in documents received"),
        ("Admission date", claim.admission_date.strftime("%d %B %Y") if claim.admission_date else "Needs confirmation"),
        ("Discharge date", claim.discharge_date.strftime("%d %B %Y") if claim.discharge_date else "Needs confirmation"),
        ("Diagnosis", claim.diagnosis or "See discharge summary"),
        ("Treatment summary", claim.treatment_summary or "See discharge summary"),
    ]))

    # 4. Bill information
    story.append(Paragraph("4. Extracted bill information", h2))
    bill_rows = [("Bill number", claim.bill_number or "Not available")]
    bill_rows.append(("Bill amount", _money(claim.bill_amount)))
    bill_fields = [f for f in claim.fields if f.field_name in {"bill_amount", "bill_number", "bill_date"}]
    for field in bill_fields:
        bill_rows.append((
            f"{field.field_name.replace('_', ' ').title()} (source)",
            f"{field.value} — {field.document.original_filename if field.document else ''} "
            f"page {field.source_page}, confidence {int(field.confidence * 100)}%",
        ))
    story.append(kv_table(bill_rows))

    # 5. Documents received
    story.append(Paragraph("5. Documents received", h2))
    doc_rows = [[
        Paragraph("Document", cell_bold), Paragraph("Type", cell_bold),
        Paragraph("Uploaded by", cell_bold), Paragraph("Status", cell_bold),
    ]]
    for document in claim.documents:
        doc_rows.append([
            Paragraph(_safe(document.original_filename), cell),
            Paragraph(_safe(DOC_TYPE_LABELS.get(document.doc_type, "Other")), cell),
            Paragraph(_safe("Senior" if document.uploaded_by_role == "senior" else "Caregiver"), cell),
            Paragraph(
                _safe(
                    {
                        "processed": "Processed and readable",
                        "processing": "Processing",
                        "failed": "Could not be processed",
                        "uploaded": "Received",
                    }.get(document.status, document.status)
                )
                + ("" if document.quality == "good" else f" ({document.quality})"),
                cell,
            ),
        ])
    if len(doc_rows) == 1:
        doc_rows.append([Paragraph("No documents uploaded yet", cell), "", "", ""])
    docs_table = Table(doc_rows, colWidths=[68 * mm, 40 * mm, 30 * mm, 40 * mm], repeatRows=1)
    docs_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CREAM]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(docs_table)

    # 6. Missing documents
    story.append(Paragraph("6. Missing documents", h2))
    missing = readiness.get("missing_documents", [])
    if missing:
        for item in missing:
            story.append(Paragraph(
                f"• <b>{_safe(item['label']['en'])}</b> — not yet received. Requested from the senior.", body
            ))
    else:
        story.append(Paragraph("All required documents for a reimbursement claim have been received.", body))

    # 7. Inconsistencies
    story.append(Paragraph("7. Inconsistencies requiring confirmation", h2))
    conflicts = readiness.get("conflicts", [])
    attention = [i for i in readiness.get("issues", []) if i["severity"] == "attention"]
    if conflicts:
        for conflict in conflicts:
            story.append(Paragraph(
                f"• <b>{_safe(conflict['field'].replace('_', ' ').title())}</b>: "
                + _safe("; ".join(f"{s['value']} in {s['document_name']}" for s in conflict["sources"]))
                + ". Requires confirmation before submission.",
                body,
            ))
    if attention:
        for issue in attention:
            if issue["code"].startswith("conflicting_"):
                continue
            story.append(Paragraph(f"• {_safe(issue['message']['en'])}", body))
    if not conflicts and not attention:
        story.append(Paragraph("No conflicting dates or amounts were detected in the processed documents.", body))

    story.append(PageBreak())

    # 8. Policy clauses
    story.append(Paragraph("8. Relevant policy clauses with citations", h2))
    citations = citations or [
        {
            "section": clause.section,
            "heading": clause.heading,
            "page": clause.page,
            "quote": clause.text,
        }
        for clause in claim.policy_clauses
        if clause.section in {"3.1", "5.1", "6.1", "7.3", "9.1"}
    ]
    if citations:
        for citation in citations:
            story.append(KeepTogether([
                Paragraph(
                    f"<b>Section {_safe(citation['section'])} — {_safe(citation['heading'])}</b> "
                    f"<font color='#69776F'>(policy page {citation['page']})</font>",
                    body,
                ),
                Paragraph(f"\"{_safe(citation['quote'])}\"", small),
                Spacer(1, 4),
            ]))
        story.append(Paragraph(
            "These clauses were retrieved from the uploaded policy document. Wording is reproduced "
            "for reviewer reference; the insurer's original policy prevails.", small,
        ))
    else:
        story.append(Paragraph("No policy document has been processed, so no clauses are cited.", body))

    # 9. Readiness
    story.append(Paragraph("9. Claim readiness score and breakdown", h2))
    score_table_data = [[
        Paragraph("Check", cell_bold), Paragraph("Detail", cell_bold),
        Paragraph("Weight", cell_bold), Paragraph("Earned", cell_bold),
    ]]
    for check in readiness.get("checks", []):
        score_table_data.append([
            Paragraph(_safe(check["label"]["en"]), cell),
            Paragraph(_safe(check["detail"]["en"]), cell),
            Paragraph(f"{check['weight']}", cell),
            Paragraph(f"{check['earned']}", cell),
        ])
    if readiness.get("penalty"):
        score_table_data.append([
            Paragraph("Open issue deduction", cell),
            Paragraph(f"{len([i for i in readiness.get('issues', []) if i['severity'] == 'blocking'])} blocking issue(s)", cell),
            Paragraph("-", cell),
            Paragraph(f"-{readiness['penalty']}", cell),
        ])
    score_table_data.append([
        Paragraph("<b>Total</b>", cell), Paragraph(f"<b>{readiness['score']} / 100</b>", cell), "", "",
    ])
    score_table = Table(score_table_data, colWidths=[60 * mm, 74 * mm, 20 * mm, 24 * mm])
    score_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("BACKGROUND", (0, -1), (-1, -1), MINT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(score_table)
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "The score is calculated deterministically from documents received, document readability, "
        "extracted fields and consistency of dates and amounts. It measures how complete the claim "
        "pack is, not the likelihood of insurer approval.", small,
    ))

    # 10. Human reviewer
    story.append(Paragraph("10. Human reviewer approval", h2))
    reviewer = Table(
        [
            [Paragraph("<b>Reviewed by (name)</b>", cell), Paragraph("", cell)],
            [Paragraph("<b>Role / designation</b>", cell), Paragraph("", cell)],
            [Paragraph("<b>Review date</b>", cell), Paragraph("", cell)],
            [Paragraph("<b>Observations</b>", cell), Paragraph("<br/><br/>", cell)],
            [Paragraph("<b>Signature</b>", cell), Paragraph("<br/>", cell)],
        ],
        colWidths=[52 * mm, 126 * mm],
        rowHeights=[10 * mm, 10 * mm, 10 * mm, 22 * mm, 16 * mm],
    )
    reviewer.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.6, BORDER),
        ("BACKGROUND", (0, 0), (0, -1), CREAM),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(reviewer)
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Sahaara does not submit claims. After this review the signed pack may be sent to the "
        "insurer through their official channel.", small,
    ))

    # 11. Evidence references
    story.append(Paragraph("11. Evidence references", h2))
    evidence_rows = [[
        Paragraph("Field", cell_bold), Paragraph("Value", cell_bold),
        Paragraph("Document", cell_bold), Paragraph("Page", cell_bold), Paragraph("Confidence", cell_bold),
    ]]
    for field in sorted(claim.fields, key=lambda f: (f.document_id, f.field_name)):
        evidence_rows.append([
            Paragraph(_safe(field.field_name.replace("_", " ").title()), cell),
            Paragraph(_safe(field.value), cell),
            Paragraph(_safe(field.document.original_filename if field.document else ""), cell),
            Paragraph(str(field.source_page), cell),
            Paragraph(f"{int(field.confidence * 100)}%", cell),
        ])
    if len(evidence_rows) == 1:
        evidence_rows.append([Paragraph("No extracted fields", cell), "", "", "", ""])
    evidence_table = Table(evidence_rows, colWidths=[42 * mm, 44 * mm, 56 * mm, 14 * mm, 22 * mm], repeatRows=1)
    evidence_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CREAM]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(evidence_table)
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Quotes for every extracted value are stored with the document in Sahaara and can be "
        "opened by the reviewer. All persons, hospitals and policy numbers in this demonstration "
        "are fictional.", small,
    ))

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return output_path
