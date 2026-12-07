"""Generate the fictional document set used by the Sahaara demonstration.

Every name, address, hospital, policy number and amount here is invented. The
PDFs carry a real text layer, so document processing in the demo is genuine
extraction rather than fixture lookup. One bill is intentionally produced as a
blurred, low-quality photo to exercise the unreadable-document path.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

from app.services.policy_content import POLICY_CLAUSES, POLICY_META

HOSPITAL = "Sunrise Multispeciality Hospital"
HOSPITAL_ADDRESS = "142, 8th Cross, Jayanagar 4th Block, Bengaluru 560011"
PATIENT = "Lakshmi Devi"
POLICY_NUMBER = POLICY_META["policy_number"]

BASE_STYLE = getSampleStyleSheet()
BODY = ParagraphStyle("docBody", parent=BASE_STYLE["BodyText"], fontName="Helvetica", fontSize=10, leading=14)
SMALL = ParagraphStyle("docSmall", parent=BODY, fontSize=8, leading=11, textColor=colors.HexColor("#555555"))
TITLE = ParagraphStyle("docTitle", parent=BASE_STYLE["Heading1"], fontName="Helvetica-Bold", fontSize=16, leading=20, spaceAfter=6)


def _doc(path: Path, title: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = SimpleDocTemplate(
        str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm, title=title, author=HOSPITAL,
    )
    return pdf


def generate_policy(path: Path) -> Path:
    pdf = _doc(path, "Arogya Suraksha Family Health Policy")
    story = [
        Paragraph("NIRVAHA GENERAL INSURANCE CO. LTD.", TITLE),
        Paragraph("Arogya Suraksha Family Health Policy &mdash; Policy Schedule", BODY),
        Paragraph("Registered office: 5th Floor, Nirvaha House, MG Road, Pune 411001. Demo document.", SMALL),
        Spacer(1, 8),
    ]
    schedule = [
        ["Insurer", POLICY_META["insurer"]],
        ["Policy Number", POLICY_NUMBER],
        ["Product", POLICY_META["product"]],
        ["Insured Name", POLICY_META["insured_name"]],
        ["Sum Insured", "Rs. 5,00,000"],
        ["Policy Period", POLICY_META["policy_period"]],
        ["Date of Birth / Age", "12 March 1958 / 68 years"],
        ["Address", "17, 4th Main, Jayanagar 3rd Block, Bengaluru 560011"],
        ["Nominee", "Ananya Rao (Daughter)"],
    ]
    table = Table([[Paragraph(f"<b>{k}</b>", BODY), Paragraph(v, BODY)] for k, v in schedule], colWidths=[50 * mm, 120 * mm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F2F2F2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "This schedule must be read together with the policy wording. Terms used in this document "
        "have the meanings given in the policy. All persons and numbers shown are fictional and "
        "created for the Sahaara demonstration.", SMALL))
    story.append(Spacer(1, 8))

    for clause in POLICY_CLAUSES:
        story.append(Paragraph(f"Section {clause['section']} — {clause['heading']}", BODY))
        story.append(Paragraph(clause["text"], BODY))
        story.append(Paragraph(f"(Policy page {clause['page']})", SMALL))
        story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Helpline: 1800-000-000 (demonstration number). Claims must be filed within 30 days of discharge.", SMALL))
    pdf.build(story)
    return path


def generate_discharge_summary(path: Path) -> Path:
    pdf = _doc(path, "Discharge Summary")
    story = [
        Paragraph(HOSPITAL, TITLE),
        Paragraph(HOSPITAL_ADDRESS, SMALL),
        Paragraph("DISCHARGE SUMMARY", TITLE),
        Spacer(1, 6),
    ]
    rows = [
        ("Patient Name", PATIENT),
        ("Age / Sex", "68 years / Female"),
        ("Hospital", HOSPITAL),
        ("Hospitalisation Type", "In-patient (reimbursement)"),
        ("Date of Admission", "04 December 2026"),
        ("Date of Discharge", "06 December 2026"),
        ("Diagnosis", "Acute gastroenteritis with dehydration"),
        ("Treating Consultant", "Dr. Meera Krishnan, MD (Internal Medicine)"),
        ("Registration No.", "KMC/2011/44321"),
    ]
    table = Table([[Paragraph(f"<b>{k}</b>", BODY), Paragraph(v, BODY)] for k, v in rows], colWidths=[52 * mm, 118 * mm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    story.append(Spacer(1, 8))
    story.append(Paragraph("History and examination", BODY))
    story.append(Paragraph(
        "Patient presented with vomiting, loose stools and general weakness for three days. "
        "She was admitted for intravenous rehydration and observation. Blood pressure on admission "
        "was 100/64 mmHg with mild dehydration. No history of diabetes or hypertension.", BODY))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Course in hospital", BODY))
    story.append(Paragraph(
        "Treated with intravenous fluids (Ringer Lactate), injectable antibiotics and antiemetics. "
        "Stool routine examination showed no ova or cysts. Serum electrolytes corrected within 24 hours. "
        "Patient tolerated oral feeds from the second day and was discharged in stable condition.", BODY))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Investigations", BODY))
    story.append(Paragraph(
        "Complete blood count, serum electrolytes, renal function test and stool routine. "
        "See the attached investigation report dated 05 December 2026.", BODY))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Advice on discharge", BODY))
    story.append(Paragraph(
        "Soft bland diet for five days, oral rehydration solution after each loose stool, "
        "Tab Ondansetron 4 mg twice daily for two days. Review in the outpatient department after "
        "seven days or earlier if symptoms return.", BODY))
    story.append(Spacer(1, 14))
    story.append(Paragraph("Dr. Meera Krishnan, MD &nbsp;&nbsp;&nbsp; Signature: ____________________", SMALL))
    pdf.build(story)
    return path


def _bill_pdf(path: Path, bill_no: str, admission_date: str, amounts: list[tuple[str, str]], notes: str) -> Path:
    pdf = _doc(path, "Hospital Bill")
    story = [
        Paragraph(HOSPITAL, TITLE),
        Paragraph(HOSPITAL_ADDRESS, SMALL),
        Paragraph("GSTIN: 29AABCD1234E1Z5 (fictional)", SMALL),
        Spacer(1, 8),
        Paragraph("FINAL HOSPITAL BILL", TITLE),
    ]
    rows = [
        ("Bill No", bill_no),
        ("Bill Date", "06 December 2026"),
        ("Patient Name", PATIENT),
        ("Hospital", HOSPITAL),
        ("Date of Admission", admission_date),
        ("Date of Discharge", "06 December 2026"),
        ("Bill Number", bill_no),
        ("Treatment", "In-patient treatment for acute gastroenteritis"),
    ]
    table = Table([[Paragraph(f"<b>{k}</b>", BODY), Paragraph(v, BODY)] for k, v in rows], colWidths=[52 * mm, 118 * mm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    story.append(Spacer(1, 10))

    items = [["Description", "Quantity", "Rate (Rs.)", "Amount (Rs.)"]]
    for description, amount in amounts:
        items.append([description, "1", amount, amount])
    items_table = Table([[Paragraph(str(cell), BODY) for cell in row] for row in items], colWidths=[92 * mm, 22 * mm, 28 * mm, 28 * mm])
    items_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 8))
    story.append(Paragraph("<b>Total Amount: Rs. 84,500.00</b>", BODY))
    story.append(Paragraph("Amount in words: Rupees Eighty Four Thousand Five Hundred Only", SMALL))
    story.append(Spacer(1, 8))
    story.append(Paragraph(notes, SMALL))
    story.append(Paragraph("This is a computer generated bill. All details are fictional and created for the Sahaara demonstration.", SMALL))
    pdf.build(story)
    return path


def generate_bill_1(path: Path) -> Path:
    return _bill_pdf(
        path,
        bill_no="SMC/2026/1042",
        admission_date="05 December 2026",
        amounts=[
            ("Room rent - single room (2 days)", "12,000.00"),
            ("Nursing charges", "4,000.00"),
            ("Consultant fees", "15,000.00"),
            ("Pharmacy and consumables", "32,400.00"),
            ("Laboratory and investigations", "21,100.00"),
        ],
        notes="Payment received by card on 06 December 2026. Receipt no: RCPT/2026/7781.",
    )


def generate_bill_2(path: Path) -> Path:
    return _bill_pdf(
        path,
        bill_no="SMC/2026/1043",
        admission_date="05 December 2026",
        amounts=[
            ("Final consolidated hospital charges", "68,300.00"),
            ("Pharmacy take-home medicines", "9,200.00"),
            ("Doctor visit charges", "7,000.00"),
        ],
        notes="Consolidated final bill issued after insurance desk verification. This supersedes interim bill SMC/2026/1042.",
    )


def generate_unreadable_bill(path: Path) -> Path:
    """A deliberately blurred photograph of a bill."""
    width, height = 1000, 1350
    image = Image.new("RGB", (width, height), (208, 203, 194))
    draw = ImageDraw.Draw(image)
    try:
        font_big = ImageFont.truetype("arial.ttf", 44)
        font = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font_big = ImageFont.load_default()
        font = ImageFont.load_default()
    draw.text((70, 80), "SUNRISE MULTISPECIALITY", fill=(118, 112, 104), font=font_big)
    draw.text((70, 145), "HOSPITAL - BILL", fill=(118, 112, 104), font=font_big)
    draw.text((70, 240), "Bill No: SMC/2026/1041", fill=(126, 120, 112), font=font)
    draw.text((70, 300), "Patient: Lakshmi Devi", fill=(126, 120, 112), font=font)
    draw.text((70, 360), "Date: 06 December 2026", fill=(126, 120, 112), font=font)
    for index in range(9):
        top = 440 + index * 62
        draw.text((70, top), f"Service charge {index + 1}", fill=(130, 124, 116), font=font)
        draw.text((700, top), f"{(index + 1) * 4210}", fill=(130, 124, 116), font=font)
        draw.line((70, top + 44, 900, top + 44), fill=(150, 144, 136), width=2)
    draw.text((70, 1030), "Total: Rs. 79,300", fill=(120, 114, 106), font=font_big)
    # heavy blur + perspective-free rotation: unreadable on purpose
    image = image.rotate(-6.5, expand=True, fillcolor=(206, 201, 192))
    image = image.filter(ImageFilter.GaussianBlur(radius=7.5))
    image = image.filter(ImageFilter.GaussianBlur(radius=3.2))
    image.save(path, format="JPEG", quality=35)
    return path


def generate_prescription(path: Path) -> Path:
    pdf = _doc(path, "Prescription")
    story = [
        Paragraph(HOSPITAL, TITLE),
        Paragraph(HOSPITAL_ADDRESS, SMALL),
        Paragraph("PRESCRIPTION", TITLE),
        Spacer(1, 6),
        Paragraph(f"<b>Patient Name:</b> {PATIENT} &nbsp;&nbsp; <b>Age:</b> 68 / Female", BODY),
        Paragraph("<b>Date:</b> 06 December 2026 &nbsp;&nbsp; <b>OPD No:</b> OPD/2026/5567", BODY),
        Paragraph("<b>Diagnosis:</b> Acute gastroenteritis with dehydration", BODY),
        Spacer(1, 8),
        Paragraph("Rx", BODY),
        Paragraph("1. Tab Ondansetron 4 mg - 1 tablet twice daily for 2 days after food", BODY),
        Paragraph("2. Cap Probiotic - 1 capsule twice daily for 5 days", BODY),
        Paragraph("3. Oral Rehydration Solution - 1 sachet in 1 litre water after each loose stool", BODY),
        Paragraph("4. Tab Paracetamol 500 mg - if fever above 100 F, maximum three times a day", BODY),
        Spacer(1, 12),
        Paragraph("Prescription is valid for 7 days. All details are fictional.", SMALL),
        Paragraph("Dr. Meera Krishnan, MD &nbsp;&nbsp; Registration KMC/2011/44321", SMALL),
    ]
    pdf.build(story)
    return path


def generate_investigation_report(path: Path) -> Path:
    pdf = _doc(path, "Investigation Report")
    story = [
        Paragraph(HOSPITAL, TITLE),
        Paragraph("DEPARTMENT OF LABORATORY MEDICINE", SMALL),
        Paragraph("INVESTIGATION REPORT", TITLE),
        Spacer(1, 6),
        Paragraph(f"<b>Patient Name:</b> {PATIENT} &nbsp;&nbsp; <b>Age / Sex:</b> 68 / Female", BODY),
        Paragraph("<b>Hospital:</b> Sunrise Multispeciality Hospital", BODY),
        Paragraph("<b>Sample collected:</b> 05 December 2026 &nbsp;&nbsp; <b>Report date:</b> 05 December 2026", BODY),
        Paragraph("<b>Referred by:</b> Dr. Meera Krishnan, MD", BODY),
        Spacer(1, 8),
    ]
    rows = [
        ["Test", "Result", "Reference range"],
        ["Haemoglobin", "11.4 g/dL", "12.0 - 15.5 g/dL"],
        ["Total leucocyte count", "11,200 /cumm", "4,000 - 10,000 /cumm"],
        ["Platelet count", "2.1 lakh /cumm", "1.5 - 4.1 lakh /cumm"],
        ["Serum sodium", "133 mEq/L", "135 - 145 mEq/L"],
        ["Serum potassium", "3.6 mEq/L", "3.5 - 5.1 mEq/L"],
        ["Serum creatinine", "0.9 mg/dL", "0.6 - 1.1 mg/dL"],
        ["Stool routine", "No ova or cysts seen", "-"],
    ]
    table = Table([[Paragraph(str(c), BODY) for c in row] for row in rows], colWidths=[70 * mm, 55 * mm, 45 * mm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")),
    ]))
    story.append(table)
    story.append(Spacer(1, 10))
    story.append(Paragraph("Impression: Mild dehydration with leucocytosis, consistent with acute gastroenteritis.", BODY))
    story.append(Paragraph("All values are fictional and generated for the Sahaara demonstration.", SMALL))
    pdf.build(story)
    return path


def generate_bank_details(path: Path) -> Path:
    pdf = _doc(path, "Bank Details")
    story = [
        Paragraph("BANK DETAILS FOR REIMBURSEMENT", TITLE),
        Paragraph("Submitted voluntarily for a health insurance reimbursement claim.", SMALL),
        Spacer(1, 10),
    ]
    rows = [
        ("Account holder name", PATIENT),
        ("Bank name", "Sampada Cooperative Bank"),
        ("Branch", "Jayanagar 3rd Block, Bengaluru"),
        ("Account number", "XXXXXX4471"),
        ("IFSC", "SAMP0001234"),
        ("Account type", "Savings"),
        ("Cancelled cheque", "Attached - cheque number 004471"),
    ]
    table = Table([[Paragraph(f"<b>{k}</b>", BODY), Paragraph(v, BODY)] for k, v in rows], colWidths=[60 * mm, 110 * mm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    story.append(Spacer(1, 12))
    story.append(Paragraph(
        "I confirm that the above bank account belongs to me and is used only for this claim. "
        "Sampada Cooperative Bank is a fictional bank created for this demonstration.", SMALL))
    story.append(Spacer(1, 16))
    story.append(Paragraph("Signature: ____________________ &nbsp;&nbsp; Date: 07 December 2026", BODY))
    pdf.build(story)
    return path


def generate_all(directory: Path) -> dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    return {
        "policy": generate_policy(directory / "insurance_policy.pdf"),
        "discharge_summary": generate_discharge_summary(directory / "discharge_summary.pdf"),
        "hospital_bill": generate_bill_1(directory / "hospital_bill_1042.pdf"),
        "hospital_bill_second": generate_bill_2(directory / "hospital_bill_1043.pdf"),
        "hospital_bill_unreadable": generate_unreadable_bill(directory / "hospital_bill_1041_photo.jpg"),
        "prescription": generate_prescription(directory / "prescription.pdf"),
        "investigation_report": generate_investigation_report(directory / "investigation_report.pdf"),
        "bank_details": generate_bank_details(directory / "bank_details.pdf"),
    }


if __name__ == "__main__":  # pragma: no cover
    import sys

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("samples")
    for name, path in generate_all(target).items():
        print(f"{name}: {path}")
