from __future__ import annotations

import io
from datetime import datetime
from typing import Optional

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.core.config import get_settings
from app.models import (
    Department,
    DocumentRequest,
    DocumentTemplate,
    DocumentType,
    InstitutionSettings,
    StudentProfile,
    User,
)

settings = get_settings()

# CampusFlow brand colors for refined institutional PDFs
FOREST = colors.HexColor("#416354")
CHARCOAL = colors.HexColor("#26332E")
SAGE = colors.HexColor("#DCE8DF")
IVORY = colors.HexColor("#F7F8F4")
MUTED = colors.HexColor("#617069")
BORDER = colors.HexColor("#CBD5CE")


def _wrap_text(text: str, font_name: str, font_size: int, max_width: float, pdf: canvas.Canvas) -> list[str]:
    paragraphs = text.split("\n")
    lines: list[str] = []
    for para in paragraphs:
        if not para.strip():
            lines.append("")
            continue
        words = para.split()
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if pdf.stringWidth(candidate, font_name, font_size) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def render_issued_document_pdf(
    *,
    request: DocumentRequest,
    student: User,
    student_profile: Optional[StudentProfile],
    department: Department,
    doc_type: DocumentType,
    template: Optional[DocumentTemplate],
    institution: Optional[InstitutionSettings],
    document_reference_number: str,
    verification_code: str,
    signatory_name: str,
    signatory_title: str,
    signature_status: str,
    issued_at: datetime,
    approval_history: list[dict[str, str]],
) -> bytes:
    """Generate a calm, authentic institutional PDF certificate with embedded QR verification code."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margin = 22 * mm

    inst_name = institution.institution_name if institution else settings.DEMO_INSTITUTION_NAME
    inst_email = institution.support_email if institution else "studentservices@alderwood.edu"
    inst_phone = institution.support_phone if institution else "+1 (555) 014-8200"

    # Subtle outer frame
    pdf.setFillColor(colors.white)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)

    # Top sage accent band
    pdf.setFillColor(IVORY)
    pdf.rect(0, height - 42 * mm, width, 42 * mm, fill=1, stroke=0)
    pdf.setStrokeColor(SAGE)
    pdf.setLineWidth(1.5)
    pdf.line(margin, height - 42 * mm, width - margin, height - 42 * mm)

    # Institution heading
    pdf.setFillColor(FOREST)
    pdf.setFont("Times-Bold", 20)
    pdf.drawString(margin, height - 22 * mm, inst_name)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 9.5)
    pdf.drawString(margin, height - 29 * mm, f"Office of Academic Records & Student Services  •  {inst_email}")
    pdf.drawString(margin, height - 34 * mm, f"Document issued via CampusFlow  •  {inst_phone}")

    # Reference metadata
    pdf.setFillColor(CHARCOAL)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawRightString(width - margin, height - 21 * mm, f"Ref: {document_reference_number}")
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(MUTED)
    pdf.drawRightString(width - margin, height - 27 * mm, f"Issued: {issued_at.strftime('%d %B %Y')}")
    pdf.drawRightString(width - margin, height - 33 * mm, f"Application: {request.reference_number}")

    # Title heading
    heading = template.title_heading if template else doc_type.name.upper()
    y = height - 60 * mm
    pdf.setFillColor(FOREST)
    pdf.setFont("Times-Bold", 17)
    pdf.drawCentredString(width / 2, y, heading)
    pdf.setStrokeColor(SAGE)
    pdf.setLineWidth(1)
    pdf.line(width / 2 - 42 * mm, y - 4 * mm, width / 2 + 42 * mm, y - 4 * mm)

    # Build body text from template placeholders
    field_map = {fv.field_key: fv.value_text or "" for fv in request.field_values}
    reg_no = student_profile.registration_number if student_profile else "N/A"
    programme = student_profile.degree_programme if student_profile else "Academic Programme"
    year_num = str(student_profile.year) if student_profile else "-"
    sem_num = str(student_profile.semester) if student_profile else "-"

    raw_body = (
        template.body_template
        if template
        else (
            "This is to certify that {student_name} (Registration No.: {registration_number}) is a bonafide student "
            "enrolled in {degree_programme}, Department of {department_name}, Year {year}, Semester {semester} "
            "at {institution_name}.\n\n"
            "Purpose of request: {purpose_summary}\n\n"
            "This record has been processed and approved through the authorized CampusFlow approval workflow."
        )
    )
    context = {
        "student_name": student.full_name,
        "registration_number": reg_no,
        "department_name": department.name,
        "degree_programme": programme,
        "year": year_num,
        "semester": sem_num,
        "institution_name": inst_name,
        "purpose_summary": request.purpose_summary or field_map.get("purpose", "Official academic requirement"),
        "issue_date": issued_at.strftime("%d %B %Y"),
        "reference_number": document_reference_number,
        **field_map,
    }

    class _SafeDict(dict):
        def __missing__(self, key):
            return "—"

    rendered_body = raw_body.format_map(_SafeDict(context))

    # Draw body
    y -= 18 * mm
    pdf.setFillColor(CHARCOAL)
    pdf.setFont("Times-Roman", 11.5)
    body_lines = _wrap_text(rendered_body, "Times-Roman", 11.5, width - 2 * margin, pdf)
    for line in body_lines:
        if y < 95 * mm:
            break
        if line == "":
            y -= 4.5 * mm
            continue
        pdf.drawString(margin, y, line)
        y -= 6 * mm

    # Student details box
    box_top = min(y - 8 * mm, height - 135 * mm)
    box_top = max(box_top, 115 * mm)
    pdf.setFillColor(IVORY)
    pdf.setStrokeColor(BORDER)
    pdf.setLineWidth(0.75)
    pdf.roundRect(margin, box_top - 30 * mm, width - 2 * margin, 30 * mm, 4, fill=1, stroke=1)

    pdf.setFillColor(FOREST)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(margin + 6 * mm, box_top - 7 * mm, "RECORD SUMMARY")
    pdf.setFillColor(CHARCOAL)
    pdf.setFont("Helvetica", 9.5)
    pdf.drawString(margin + 6 * mm, box_top - 14 * mm, f"Student: {student.full_name}")
    pdf.drawString(margin + 6 * mm, box_top - 20 * mm, f"Registration No.: {reg_no}")
    pdf.drawString(margin + 6 * mm, box_top - 26 * mm, f"Programme: {programme}")

    col2 = width / 2 + 4 * mm
    pdf.drawString(col2, box_top - 14 * mm, f"Department: {department.name}")
    pdf.drawString(col2, box_top - 20 * mm, f"Year / Semester: Year {year_num}, Sem {sem_num}")
    pdf.drawString(col2, box_top - 26 * mm, f"Verification ID: {verification_code}")

    # Approval chain record
    hist_y = box_top - 40 * mm
    pdf.setFillColor(FOREST)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(margin, hist_y, "VERIFIED APPROVAL RECORD")
    hist_y -= 6 * mm
    pdf.setFont("Helvetica", 8.5)
    pdf.setFillColor(MUTED)
    for item in approval_history[:5]:
        pdf.drawString(
            margin + 2 * mm,
            hist_y,
            f"✓  {item['stage_name']} — {item['office_label']}  ({item['decided_at']})",
        )
        hist_y -= 5 * mm

    # Signature & QR verification area
    footer_y = 48 * mm
    pdf.setStrokeColor(BORDER)
    pdf.line(margin, footer_y + 22 * mm, width - margin, footer_y + 22 * mm)

    # Left: Signatory status (no fabricated signature!)
    pdf.setFillColor(CHARCOAL)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(margin, footer_y + 10 * mm, signatory_name)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(margin, footer_y + 4.5 * mm, signatory_title)

    status_label = (
        "Digitally issued & institutionally signed"
        if signature_status == "institutionally_signed"
        else "System-generated official record (not hand-signed)"
    )
    pdf.setFillColor(FOREST if signature_status == "institutionally_signed" else MUTED)
    pdf.setFont("Helvetica-Oblique", 8)
    pdf.drawString(margin, footer_y - 1.5 * mm, status_label)

    # Right: QR code linking to public verification page
    verify_url = f"{settings.FRONTEND_URL.rstrip('/')}/verify/{verification_code}"
    qr = qrcode.QRCode(version=1, box_size=4, border=1)
    qr.add_data(verify_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#26332E", back_color="#FFFFFF")
    qr_bytes = io.BytesIO()
    qr_img.save(qr_bytes, format="PNG")
    qr_bytes.seek(0)

    qr_size = 24 * mm
    pdf.drawImage(
        ImageReader(qr_bytes),
        width - margin - qr_size,
        footer_y - 4 * mm,
        width=qr_size,
        height=qr_size,
    )
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7.5)
    pdf.drawRightString(width - margin - qr_size - 4 * mm, footer_y + 9 * mm, "Scan to verify record")
    pdf.setFillColor(CHARCOAL)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawRightString(width - margin - qr_size - 4 * mm, footer_y + 4 * mm, verification_code)

    # Bottom disclaimer
    notice = (
        template.issuance_notice
        if template
        else "System-generated record issued via CampusFlow. Verify authenticity using the QR code above."
    )
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 7)
    notice_lines = _wrap_text(notice, "Helvetica", 7, width - 2 * margin, pdf)
    ny = 20 * mm
    for nline in notice_lines[:2]:
        pdf.drawCentredString(width / 2, ny, nline)
        ny -= 3.5 * mm

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
