"""Génération du PDF d'une attestation (reportlab) à partir du contenu figé à la délivrance."""

from datetime import date
from io import BytesIO
from pathlib import Path

from django.conf import settings
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas

from .models import TrainingCertificate

LOGO = Path(__file__).parent / "assets" / "logo-mark.png"
GREEN, GOLD, INK, MUTED, RED = (
    HexColor("#0b5d2a"),
    HexColor("#c8962a"),
    HexColor("#1f2a24"),
    HexColor("#5b655f"),
    HexColor("#b42318"),
)

NOTICE = (
    "Cette attestation est un document de suivi délivré par la plateforme Artimets, à la demande de l'organisme ou du "
    "formateur qui a dispensé la formation. Elle ne constitue ni un diplôme, ni une certification reconnue par l'État. "
    "Son authenticité peut être vérifiée en ligne avec l'identifiant ci-dessus."
)


def _date(value: str | None) -> str:
    return date.fromisoformat(value).strftime("%d/%m/%Y") if value else "—"


def _centered(pdf, text, y, font, size, color=INK, width=None, leading=None):
    """Écrit un texte centré, retourné à la ligne si nécessaire ; renvoie l'ordonnée suivante."""
    page_width = landscape(A4)[0]
    pdf.setFont(font, size)
    pdf.setFillColor(color)
    lines = simpleSplit(text, font, size, width or page_width - 150)
    for line in lines:
        pdf.drawCentredString(page_width / 2, y, line)
        y -= leading or size * 1.35
    return y


def render_certificate(certificate: TrainingCertificate) -> bytes:
    data = certificate.snapshot
    buffer = BytesIO()
    page_width, page_height = landscape(A4)
    pdf = canvas.Canvas(buffer, pagesize=landscape(A4))
    pdf.setTitle(f"Attestation {certificate.code}")
    pdf.setAuthor("Artimets")
    pdf.setSubject("Attestation de formation (document de suivi, non officiel)")

    pdf.setStrokeColor(GREEN)
    pdf.setLineWidth(3)
    pdf.rect(24, 24, page_width - 48, page_height - 48)
    pdf.setStrokeColor(GOLD)
    pdf.setLineWidth(1)
    pdf.rect(32, 32, page_width - 64, page_height - 64)

    y = page_height - 70
    if LOGO.exists():
        pdf.drawImage(ImageReader(str(LOGO)), page_width / 2 - 24, y - 30, 48, 48, mask="auto")
    y = _centered(pdf, "Artimets", y - 50, "Helvetica-Bold", 22, GREEN)
    y = _centered(pdf, "Apprendre • Travailler • Entreprendre • Transmettre", y - 2, "Helvetica", 9, MUTED)
    y = _centered(pdf, "ATTESTATION DE FORMATION", y - 22, "Helvetica-Bold", 26, INK)

    y = _centered(pdf, "Artimets atteste que", y - 14, "Helvetica", 12, MUTED)
    y = _centered(pdf, data["learner_name"], y - 6, "Helvetica-Bold", 22, GREEN)
    hours = f" ({data['duration_hours']} heures)" if data.get("duration_hours") else ""
    y = _centered(
        pdf,
        f"a suivi la formation « {data['training_title']} », dispensée par {data['provider_name']}, "
        f"du {_date(data.get('start_date'))} au {_date(data.get('end_date'))}{hours}.",
        y - 8,
        "Helvetica",
        13,
    )
    skills = data.get("skills") or []
    if skills:
        y = _centered(pdf, "Compétences validées par le formateur :", y - 8, "Helvetica-Bold", 11, INK)
        listing = " · ".join(f"{s['name']}" + (f" ({s['level']})" if s.get("level") else "") for s in skills)
        y = _centered(pdf, listing, y - 2, "Helvetica", 11, INK, width=page_width - 200)

    pdf.setStrokeColor(GOLD)
    pdf.line(80, 130, page_width - 80, 130)
    issued = certificate.issued_at.strftime("%d/%m/%Y")
    _centered(pdf, f"Délivrée le {issued} — Identifiant : {certificate.code}", 112, "Helvetica-Bold", 11, INK)
    _centered(
        pdf,
        f"Vérification : {settings.PUBLIC_APP_URL}/verification-attestation/{certificate.code}",
        97,
        "Helvetica",
        9,
        GREEN,
    )
    _centered(pdf, NOTICE, 80, "Helvetica-Oblique", 8, MUTED, width=page_width - 160, leading=10)

    if not certificate.is_valid:
        pdf.saveState()
        pdf.setFillColor(RED)
        pdf.setFont("Helvetica-Bold", 60)
        pdf.translate(page_width / 2, page_height / 2 - 20)
        pdf.rotate(25)
        pdf.drawCentredString(0, 0, "ATTESTATION ANNULÉE")
        pdf.restoreState()

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
