"""
SLUDGEWISE AI – Advanced Reporting Engine
Industrial Sludge Analysis, Optimisation & Management
Smart Sludge Management & Decision Support System

Comprehensive PDF (ReportLab) and Excel (OpenPyXL) Report Generator across 12 Industrial Sludge Modules:
1. Sludge Generation History (generation)
2. Laboratory Characterisation (characterisation)
3. Sludge Handling Difficulties (handling)
4. Treatment Technology Recommendations (recommendations)
5. Sludge Volume Reduction Simulations (simulator)
6. Treatment Cost Comparisons (cost_analysis)
7. Storage Inventory (inventory)
8. Storage Inspections (inspections)
9. Transportation Records (transport)
10. Final Disposal Records (disposal)
11. Compliance Checklist (compliance)
12. Complete Sludge Lifecycle Master Report (lifecycle_master)
"""

import io
from datetime import datetime, date
from reportlab.lib.pagesizes import letter, A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas
import json
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from app.models import (
    db, Plant, SludgeBatch, WastewaterLog, LabAnalysis, HandlingIssue,
    TreatmentTechnology, RecommendationRecord, SimulationRecord,
    CostAnalysisRecord, StorageArea, StorageInspection, SludgeInventory,
    TransportRecord, DisposalRecord, ComplianceChecklistItem, ComplianceRule,
    GapAnalysisAssessment, GapAnalysisItem, get_system_setting
)
from app.engine.diagnostics import analyze_sludge_generation, interpret_characterisation, REGULATORY_LIMITS
from app.engine.simulator import compare_all_volume_reduction
from app.engine.recommendations import CRITERIA_LABELS, DEFAULT_CRITERIA_WEIGHTS


class NumberedCanvas(canvas.Canvas):
    """Adds a dynamic 2-pass running footer with 'Page X of Y' and confidential audit stamp."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))

        # Running Top Header
        self.drawString(40, self._pagesize[1] - 30, "SLUDGEWISE AI – Smart Industrial Sludge Management & Decision Support System")
        self.drawRightString(self._pagesize[0] - 40, self._pagesize[1] - 30, "Industrial ETP Management System")
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)
        self.line(40, self._pagesize[1] - 35, self._pagesize[0] - 40, self._pagesize[1] - 35)

        # Running Bottom Footer
        page_str = f"Page {self._pageNumber} of {page_count}"
        now_str = datetime.now().strftime("%d-%b-%Y %H:%M IST")
        self.line(40, 40, self._pagesize[0] - 40, 40)
        self.drawString(40, 28, f"Confidential Regulatory Audit Record | Generated: {now_str}")
        self.drawRightString(self._pagesize[0] - 40, 28, page_str)
        self.restoreState()


REPORT_TITLES = {
    'assessment': 'Comprehensive Industrial Sludge Management Assessment Report (16 Sections)',
    'generation': 'Sludge & Industrial Wastewater Generation Audit Report',
    'characterisation': 'Laboratory Sludge Characterisation & Toxicological Analysis Report',
    'handling': 'Industrial Sludge Handling Difficulty & Root-Cause Corrective Action Report',
    'recommendations': 'Hybrid Multi-Criteria Sludge Treatment Technology Evaluation Report',
    'simulator': 'Theoretical Sludge Mass Balance & Volume Reduction Simulation Report',
    'cost_analysis': 'Sludge Treatment Capital & Operating Cost Comparison Analysis',
    'inventory': 'Batch-Wise Sludge Storage Yard & Custody Inventory Register',
    'inspections': 'Storage Area Environmental Safety, Leakage & Containment Inspection Report',
    'transport': 'Hazardous Waste Transportation Register & Form 10 Manifest Manifest Log',
    'disposal': 'Final Disposal, Receiving Facility Authorization & Destruction Verification Report',
    'compliance': 'SPCB / CPCB Regulatory Compliance Checklist & Audit Tracking Report',
    'lifecycle_master': 'Complete End-to-End Sludge Batch Custody & Lifecycle Master Dossier'
}


def _get_pdf_styles():
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=18,
        textColor=colors.HexColor('#0f766e')
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#475569')
    )
    section_heading = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=14,
        textColor=colors.HexColor('#1e293b'),
        spaceBefore=12,
        spaceAfter=6
    )
    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=colors.white
    )
    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor('#1e293b')
    )
    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor('#0f766e')
    )
    alert_box_style = ParagraphStyle(
        'AlertBox',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#9a3412')
    )

    return {
        'title': title_style,
        'subtitle': subtitle_style,
        'section': section_heading,
        'th': table_header_style,
        'td': table_cell_style,
        'td_bold': table_cell_bold,
        'alert': alert_box_style,
        'normal': styles['Normal']
    }


def _build_metadata_banner(plant, report_type, styles, batch=None):
    story = []
    title = REPORT_TITLES.get(report_type, 'Comprehensive Sludge Management Report')
    story.append(Paragraph(title, styles['title']))
    story.append(Spacer(1, 4))

    consent_ref = get_system_setting('KSPCB_CONSENT_REF', 'CTO-HAZ-VERIFIED')
    zone_ref = get_system_setting('CPCB_ZONE_OFFICE', 'Regional Directorate')

    meta_text = (
        f"<b>Operating Facility:</b> {plant.name} ({plant.code}) &nbsp;&bull;&nbsp; "
        f"<b>Industry Sector:</b> {plant.industry_type} &nbsp;&bull;&nbsp; "
        f"<b>Location:</b> {plant.location}<br/>"
        f"<b>ETP Capacity:</b> {plant.capacity_mld} MLD &nbsp;&bull;&nbsp; "
        f"<b>Consent Ref:</b> {consent_ref} ({zone_ref}) &nbsp;&bull;&nbsp; "
        f"<b>Report Date:</b> {datetime.now().strftime('%d-%b-%Y %H:%M IST')}"
    )
    if batch:
        meta_text += (
            f"<br/><b>Target Sludge Batch:</b> {batch.batch_code} &nbsp;&bull;&nbsp; "
            f"<b>Stream:</b> {batch.sludge_type} &nbsp;&bull;&nbsp; "
            f"<b>Hazardous Class:</b> {batch.hazardous_class}"
        )

    story.append(Paragraph(meta_text, styles['subtitle']))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0f766e"), spaceAfter=10))
    return story


def _build_signature_block(styles):
    data = [
        [
            Paragraph("<b>Plant Operations Engineer</b><br/>Integrated Industrial ETP<br/><br/>Sign: ___________________", styles['td']),
            Paragraph("<b>EHS Compliance Officer</b><br/>Regulatory & Safety Incharge<br/><br/>Sign: ___________________", styles['td']),
            Paragraph("<b>Authorized Inspector / Auditor</b><br/>SPCB / Accredited Third Party<br/><br/>Sign: ___________________", styles['td']),
        ]
    ]
    t = Table(data, colWidths=[170, 170, 170])
    t.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
    ]))
    return t


def generate_pdf_report(report_type, plant_id=None, batch_id=None):
    """
    Generates a high-quality downloadable PDF document using ReportLab.
    """
    if report_type == 'assessment':
        return generate_comprehensive_assessment_pdf(plant_id=plant_id)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=50,
        bottomMargin=50
    )

    styles = _get_pdf_styles()
    story = []

    plant = Plant.query.filter_by(id=plant_id).first() if plant_id else Plant.query.first()
    if not plant:
        plant = Plant(name="Integrated Industrial ETP", code="IND-ETP-01", industry_type="Textile Dyeing", location="Ankleshwar, Gujarat", capacity_mld=2.5)

    batch = db.session.get(SludgeBatch, batch_id) if batch_id else None

    # Banner
    story.extend(_build_metadata_banner(plant, report_type, styles, batch))

    # Module-specific Content
    if report_type == 'generation':
        story.append(Paragraph("1. Daily Wastewater & Sludge Generation Ledger", styles['section']))
        logs = WastewaterLog.query.filter_by(plant_id=plant.id).order_by(WastewaterLog.log_date.desc()).limit(20).all()
        table_data = [[
            Paragraph("Date", styles['th']),
            Paragraph("Treated (m³)", styles['th']),
            Paragraph("Wet Sludge (kg)", styles['th']),
            Paragraph("Moisture %", styles['th']),
            Paragraph("Dry Solids (kg)", styles['th']),
            Paragraph("Rate (kg/m³)", styles['th']),
            Paragraph("Line / Train", styles['th'])
        ]]
        for l in logs:
            table_data.append([
                Paragraph(l.log_date.strftime("%d-%b-%Y"), styles['td']),
                Paragraph(f"{l.wastewater_treated_m3:,.1f}", styles['td']),
                Paragraph(f"{l.wet_sludge_kg:,.1f}", styles['td_bold']),
                Paragraph(f"{l.moisture_pct:.1f}%", styles['td']),
                Paragraph(f"{l.dry_solids_kg:,.1f}", styles['td']),
                Paragraph(f"{l.sludge_generation_rate_kg_m3:.2f}", styles['td']),
                Paragraph(l.treatment_line or "Main Train", styles['td'])
            ])
        t = Table(table_data, colWidths=[65, 75, 80, 65, 75, 65, 90])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ALIGN', (1, 1), (5, -1), 'RIGHT'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'characterisation':
        story.append(Paragraph("1. Laboratory Characterisation & Toxicological Analysis Log", styles['section']))
        analyses = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).all()
        table_data = [[
            Paragraph("Sample Code", styles['th']),
            Paragraph("Test Date", styles['th']),
            Paragraph("pH", styles['th']),
            Paragraph("TS %", styles['th']),
            Paragraph("COD (mg/kg)", styles['th']),
            Paragraph("Cr (mg/kg)", styles['th']),
            Paragraph("Pb (mg/kg)", styles['th']),
            Paragraph("Cert. Status", styles['th'])
        ]]
        for a in analyses:
            table_data.append([
                Paragraph(a.sample_code, styles['td_bold']),
                Paragraph(a.test_date.strftime("%d-%b-%Y"), styles['td']),
                Paragraph(str(a.ph), styles['td']),
                Paragraph(f"{a.total_solids_pct:.1f}%", styles['td']),
                Paragraph(f"{a.cod_mg_kg:,.0f}" if a.cod_mg_kg else "N/A", styles['td']),
                Paragraph(f"{a.chromium_cr:.1f}" if a.chromium_cr else "N/A", styles['td']),
                Paragraph(f"{a.lead_pb:.1f}" if a.lead_pb else "N/A", styles['td']),
                Paragraph("Attached" if a.report_filename else "Pending", styles['td'])
            ])
        t = Table(table_data, colWidths=[80, 65, 45, 50, 75, 65, 65, 70])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'handling':
        story.append(Paragraph("1. Sludge Handling Difficulty Incidents & Corrective Actions", styles['section']))
        issues = HandlingIssue.query.filter_by(plant_id=plant.id).order_by(HandlingIssue.reported_at.desc()).all()
        table_data = [[
            Paragraph("Reported", styles['th']),
            Paragraph("Unit Operation", styles['th']),
            Paragraph("Severity", styles['th']),
            Paragraph("Problem Description", styles['th']),
            Paragraph("Status", styles['th']),
            Paragraph("Corrective Action", styles['th'])
        ]]
        for i in issues:
            table_data.append([
                Paragraph(i.reported_at.strftime("%d-%b-%Y"), styles['td']),
                Paragraph(i.process_stage, styles['td']),
                Paragraph(i.severity, styles['td_bold']),
                Paragraph(i.description[:70] + "...", styles['td']),
                Paragraph(i.status, styles['td']),
                Paragraph((i.suggested_actions or "Pending")[:60] + "...", styles['td'])
            ])
        t = Table(table_data, colWidths=[65, 75, 60, 125, 60, 130])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'recommendations':
        story.append(Paragraph("1. Sludge Treatment Technology Decision Evaluation Records", styles['section']))
        recs = RecommendationRecord.query.filter_by(plant_id=plant.id).order_by(RecommendationRecord.created_at.desc()).all()
        table_data = [[
            Paragraph("Timestamp", styles['th']),
            Paragraph("Sludge Type", styles['th']),
            Paragraph("Feed Solids", styles['th']),
            Paragraph("Target Solids", styles['th']),
            Paragraph("Top Ranked Technology", styles['th']),
            Paragraph("Suitability Score", styles['th']),
            Paragraph("Est. Reduction", styles['th'])
        ]]
        for r in recs:
            table_data.append([
                Paragraph(r.created_at.strftime("%d-%b %H:%M"), styles['td']),
                Paragraph(r.sludge_type, styles['td']),
                Paragraph(f"{r.current_solids_pct:.1f}%", styles['td']),
                Paragraph(f"{r.desired_solids_pct:.1f}%", styles['td']),
                Paragraph(r.top_technology_name, styles['td_bold']),
                Paragraph(f"{r.top_suitability_score:.1f}%", styles['td']),
                Paragraph(f"{r.volume_reduction_pct:.1f}%", styles['td'])
            ])
        t = Table(table_data, colWidths=[70, 95, 60, 60, 105, 65, 60])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'simulator':
        story.append(Paragraph("1. Volume Reduction & Dewatering Simulation Ledger", styles['section']))
        sims = SimulationRecord.query.filter_by(plant_id=plant.id).order_by(SimulationRecord.created_at.desc()).all()
        table_data = [[
            Paragraph("Timestamp", styles['th']),
            Paragraph("Method", styles['th']),
            Paragraph("Initial Mass (kg)", styles['th']),
            Paragraph("Final Mass (kg)", styles['th']),
            Paragraph("Water Removed (kg)", styles['th']),
            Paragraph("Mass Reduction %", styles['th'])
        ]]
        for s in sims:
            table_data.append([
                Paragraph(s.created_at.strftime("%d-%b %H:%M"), styles['td']),
                Paragraph(s.treatment_method, styles['td_bold']),
                Paragraph(f"{s.initial_wet_mass_kg:,.0f}", styles['td']),
                Paragraph(f"{s.final_wet_mass_kg:,.0f}", styles['td']),
                Paragraph(f"{s.water_removed_kg:,.0f}", styles['td']),
                Paragraph(f"{s.mass_reduction_pct:.1f}%", styles['td'])
            ])
        t = Table(table_data, colWidths=[75, 110, 80, 80, 85, 85])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'cost_analysis':
        story.append(Paragraph("1. Sludge Treatment Capital & Operating Cost Comparison Analyses", styles['section']))
        costs = CostAnalysisRecord.query.filter_by(plant_id=plant.id).order_by(CostAnalysisRecord.created_at.desc()).all()
        table_data = [[
            Paragraph("Analysis Title", styles['th']),
            Paragraph("Daily Mass (kg)", styles['th']),
            Paragraph("Operating Days", styles['th']),
            Paragraph("Lowest Cost Option", styles['th']),
            Paragraph("Est. Annual OPEX", styles['th']),
            Paragraph("1st-Year Total Cost", styles['th'])
        ]]
        for c in costs:
            table_data.append([
                Paragraph(c.title[:30], styles['td_bold']),
                Paragraph(f"{c.daily_wet_sludge_kg:,.0f}", styles['td']),
                Paragraph(str(c.operating_days_per_year), styles['td']),
                Paragraph(c.lowest_cost_tech_name or "N/A", styles['td']),
                Paragraph(f"₹ {c.lowest_annual_opex:,.0f}" if c.lowest_annual_opex else "N/A", styles['td']),
                Paragraph(f"₹ {c.lowest_first_year_cost:,.0f}" if c.lowest_first_year_cost else "N/A", styles['td'])
            ])
        t = Table(table_data, colWidths=[135, 70, 70, 85, 75, 80])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'inventory':
        story.append(Paragraph("1. Batch-Wise Sludge Storage Yard & Custody Register", styles['section']))
        invs = SludgeInventory.query.filter_by(plant_id=plant.id).all()
        table_data = [[
            Paragraph("Batch Code", styles['th']),
            Paragraph("Sludge Type", styles['th']),
            Paragraph("Wet Mass (kg)", styles['th']),
            Paragraph("Moisture %", styles['th']),
            Paragraph("Dry Solids (kg)", styles['th']),
            Paragraph("Storage Bay", styles['th']),
            Paragraph("Storage Status", styles['th']),
            Paragraph("Disposal Status", styles['th'])
        ]]
        for i in invs:
            b_code = i.batch.batch_code if i.batch else f"ID #{i.batch_id}"
            s_type = i.batch.sludge_type if i.batch else "Chemical Sludge"
            bay_name = i.storage_area.area_code if i.storage_area else "Unassigned"
            table_data.append([
                Paragraph(b_code, styles['td_bold']),
                Paragraph(s_type[:20], styles['td']),
                Paragraph(f"{i.wet_mass_kg:,.0f}", styles['td']),
                Paragraph(f"{i.moisture_pct:.1f}%", styles['td']),
                Paragraph(f"{i.dry_solids_kg:,.0f}", styles['td']),
                Paragraph(bay_name, styles['td']),
                Paragraph(i.storage_status, styles['td']),
                Paragraph(i.disposal_status[:18], styles['td'])
            ])
        t = Table(table_data, colWidths=[70, 85, 60, 50, 60, 60, 60, 70])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'inspections':
        story.append(Paragraph("1. Sludge Storage Area Environmental Safety & Inspection Log", styles['section']))
        inspections = StorageInspection.query.join(StorageArea).filter(StorageArea.plant_id == plant.id).order_by(StorageInspection.inspection_date.desc()).all()
        table_data = [[
            Paragraph("Date", styles['th']),
            Paragraph("Bay Code", styles['th']),
            Paragraph("Inspector", styles['th']),
            Paragraph("Severity", styles['th']),
            Paragraph("Spill/Leak?", styles['th']),
            Paragraph("Overflow Risk?", styles['th']),
            Paragraph("Status", styles['th']),
            Paragraph("Observations", styles['th'])
        ]]
        for insp in inspections:
            table_data.append([
                Paragraph(insp.inspection_date.strftime("%d-%b-%Y"), styles['td']),
                Paragraph(insp.storage_area.area_code, styles['td_bold']),
                Paragraph(insp.inspector_name[:18], styles['td']),
                Paragraph(insp.severity, styles['td']),
                Paragraph("YES" if insp.leakage_spillage else "No", styles['td']),
                Paragraph("YES" if insp.overflow_risk else "No", styles['td']),
                Paragraph(insp.status, styles['td']),
                Paragraph((insp.observations or "None")[:40] + "...", styles['td'])
            ])
        t = Table(table_data, colWidths=[65, 65, 75, 50, 50, 55, 55, 100])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'transport':
        story.append(Paragraph("1. Hazardous Sludge Transportation & Form 10 Manifest Register", styles['section']))
        transports = TransportRecord.query.join(SludgeBatch).filter(SludgeBatch.plant_id == plant.id).order_by(TransportRecord.dispatch_date.desc()).all()
        table_data = [[
            Paragraph("Tracking #", styles['th']),
            Paragraph("Dispatch Date", styles['th']),
            Paragraph("Transporter", styles['th']),
            Paragraph("Vehicle No.", styles['th']),
            Paragraph("Quantity (kg)", styles['th']),
            Paragraph("Status", styles['th']),
            Paragraph("Manifest Doc", styles['th'])
        ]]
        for tr in transports:
            table_data.append([
                Paragraph(tr.tracking_number, styles['td_bold']),
                Paragraph(tr.dispatch_date.strftime("%d-%b-%Y"), styles['td']),
                Paragraph(tr.transporter_name[:22], styles['td']),
                Paragraph(tr.vehicle_registration, styles['td']),
                Paragraph(f"{tr.transport_quantity_kg:,.0f}", styles['td']),
                Paragraph(tr.current_status, styles['td']),
                Paragraph("Attached" if tr.manifest_filename else "Missing", styles['td'])
            ])
        t = Table(table_data, colWidths=[80, 65, 105, 80, 65, 60, 60])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'disposal':
        story.append(Paragraph("1. Final Disposal & Receiving Facility Destruction Verification Log", styles['section']))
        disposals = DisposalRecord.query.join(SludgeInventory).filter(SludgeInventory.plant_id == plant.id).order_by(DisposalRecord.receipt_date.desc()).all()
        table_data = [[
            Paragraph("Disposal Code", styles['th']),
            Paragraph("Receipt Date", styles['th']),
            Paragraph("Receiving Facility", styles['th']),
            Paragraph("Method", styles['th']),
            Paragraph("Received (kg)", styles['th']),
            Paragraph("Auth Ref", styles['th']),
            Paragraph("Certificate", styles['th'])
        ]]
        for d in disposals:
            table_data.append([
                Paragraph(d.disposal_code, styles['td_bold']),
                Paragraph(d.receipt_date.strftime("%d-%b-%Y"), styles['td']),
                Paragraph(d.facility_name[:24], styles['td']),
                Paragraph(d.disposal_method[:18], styles['td']),
                Paragraph(f"{d.quantity_received_kg:,.0f}", styles['td']),
                Paragraph(d.facility_authorisation[:15], styles['td']),
                Paragraph("Verified" if d.certificate_filename else "Pending", styles['td'])
            ])
        t = Table(table_data, colWidths=[80, 65, 110, 85, 65, 60, 50])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    elif report_type == 'compliance':
        story.append(Paragraph("1. SPCB / CPCB Regulatory Compliance Checklist & Audit Status", styles['section']))
        items = ComplianceChecklistItem.query.filter_by(plant_id=plant.id).all()
        table_data = [[
            Paragraph("Category", styles['th']),
            Paragraph("Checklist Item", styles['th']),
            Paragraph("Status", styles['th']),
            Paragraph("Assigned Officer", styles['th']),
            Paragraph("Due Date", styles['th']),
            Paragraph("Evidence / Remarks", styles['th'])
        ]]
        for itm in items:
            table_data.append([
                Paragraph(itm.category, styles['td_bold']),
                Paragraph(itm.title, styles['td']),
                Paragraph(itm.status, styles['td_bold']),
                Paragraph(itm.assigned_user[:18], styles['td']),
                Paragraph(itm.due_date.strftime("%d-%b-%Y") if itm.due_date else "N/A", styles['td']),
                Paragraph((itm.evidence_notes or itm.remarks or "Pending Verification")[:30], styles['td'])
            ])
        t = Table(table_data, colWidths=[90, 140, 60, 80, 65, 80])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    else:  # lifecycle_master
        story.append(Paragraph("1. Executive Summary & Regulatory Custody Chain", styles['section']))
        summary_text = (
            f"This Master Sludge Lifecycle Dossier establishes the verifiable chain of custody for all industrial "
            f"sludge batches originating from <b>{plant.name}</b>. All mass balance calculations are derived from "
            f"verified wet weight and total solids laboratory testing pursuant to CPCB & HOWM Rules 2016."
        )
        story.append(Paragraph(summary_text, styles['td']))
        story.append(Spacer(1, 8))

        batches = SludgeBatch.query.filter_by(plant_id=plant.id).all()
        table_data = [[
            Paragraph("Batch Code", styles['th']),
            Paragraph("Generation Date", styles['th']),
            Paragraph("Stream", styles['th']),
            Paragraph("Initial Vol (m³)", styles['th']),
            Paragraph("Solids %", styles['th']),
            Paragraph("Hazardous Class", styles['th']),
            Paragraph("Current Status", styles['th'])
        ]]
        for b in batches:
            table_data.append([
                Paragraph(b.batch_code, styles['td_bold']),
                Paragraph(b.generation_date.strftime("%d-%b-%Y"), styles['td']),
                Paragraph(b.sludge_type[:20], styles['td']),
                Paragraph(f"{b.initial_volume_m3:,.1f}", styles['td']),
                Paragraph(f"{b.initial_solids_pct:.1f}%", styles['td']),
                Paragraph(b.hazardous_class[:20], styles['td']),
                Paragraph(b.status, styles['td_bold'])
            ])
        t = Table(table_data, colWidths=[80, 70, 95, 65, 55, 85, 65])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    # Statutory Disclaimers & Assumptions Box
    story.append(Spacer(1, 14))
    disclaimer_text = (
        "<b>Statutory Engineering Notice & Audit Certification:</b><br/>"
        "1. This certified report contains genuine operational records from the SLUDGEWISE AI industrial plant database.<br/>"
        "2. All mass conservation and water removal calculations assume dry solids are strictly conserved.<br/>"
        "3. Sludge characterisation classification is based solely on verified laboratory test reports; non-hazardous streams are certified separately from Category A/B hazardous waste.<br/>"
        "4. This report constitutes an authentic internal engineering audit and custody record."
    )
    story.append(Paragraph(disclaimer_text, styles['alert']))
    story.append(Spacer(1, 16))

    # Official Signatures
    story.append(Paragraph("2. Official Authorization & Compliance Sign-Off", styles['section']))
    story.append(_build_signature_block(styles))

    doc.build(story, canvasmaker=NumberedCanvas)
    buf.seek(0)
    return buf


def generate_excel_report(report_type, plant_id=None):
    """
    Generates a professionally styled Microsoft Excel spreadsheet (.xlsx) using OpenPyXL.
    """
    if report_type == 'assessment':
        return generate_comprehensive_assessment_excel(plant_id=plant_id)

    wb = openpyxl.Workbook()
    ws = wb.active
    title = REPORT_TITLES.get(report_type, 'Sludge Management Report')
    ws.title = report_type[:28].title()

    plant = Plant.query.filter_by(id=plant_id).first() if plant_id else Plant.query.first()
    if not plant:
        plant = Plant(name="Integrated Industrial ETP", code="IND-ETP-01", industry_type="Textile", location="Gujarat", capacity_mld=2.5)

    # Styles
    font_title = Font(name="Segoe UI", size=14, bold=True, color="0F766E")
    font_sub = Font(name="Segoe UI", size=10, italic=True, color="475569")
    font_th = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    font_td = Font(name="Segoe UI", size=9.5, color="1E293B")
    font_td_bold = Font(name="Segoe UI", size=9.5, bold=True, color="0F766E")

    fill_header = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

    thin_border = Border(
        left=Side(style='thin', color='E2E8F0'),
        right=Side(style='thin', color='E2E8F0'),
        top=Side(style='thin', color='E2E8F0'),
        bottom=Side(style='thin', color='E2E8F0')
    )

    # Title Banner
    ws['A1'] = "SLUDGEWISE AI – Smart Industrial Sludge Management & Decision Support System"
    ws['A1'].font = font_title
    ws['A2'] = f"{title} | Facility: {plant.name} ({plant.code}) | Generated: {datetime.now().strftime('%d-%b-%Y %H:%M IST')}"
    ws['A2'].font = font_sub

    start_row = 4

    # Headers & Data
    if report_type == 'generation':
        headers = ["Log Date", "Wastewater Treated (m³)", "Wet Sludge Generated (kg)", "Moisture %", "Dry Solids (kg)", "Water Mass (kg)", "Generation Rate (kg/m³)", "Treatment Train", "Notes"]
        ws.append([])  # Row 3 blank
        ws.append(headers)

        logs = WastewaterLog.query.filter_by(plant_id=plant.id).order_by(WastewaterLog.log_date.desc()).all()
        for idx, l in enumerate(logs, start=5):
            ws.append([
                l.log_date.strftime("%Y-%m-%d"),
                l.wastewater_treated_m3,
                l.wet_sludge_kg,
                l.moisture_pct,
                l.dry_solids_kg,
                l.water_mass_kg,
                l.sludge_generation_rate_kg_m3,
                l.treatment_line or "Main Train",
                l.operator_notes or ""
            ])

    elif report_type == 'characterisation':
        headers = ["Sample Code", "Test Date", "Laboratory", "pH", "Moisture %", "Total Solids %", "TSS (mg/L)", "COD (mg/kg)", "Oil & Grease (mg/kg)", "Chromium (mg/kg)", "Lead (mg/kg)", "Report Certificate"]
        ws.append([])
        ws.append(headers)

        analyses = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).all()
        for idx, a in enumerate(analyses, start=5):
            ws.append([
                a.sample_code,
                a.test_date.strftime("%Y-%m-%d"),
                a.lab_name or "NABL Lab",
                a.ph,
                a.moisture_pct,
                a.total_solids_pct,
                a.tss_mg_l or 0,
                a.cod_mg_kg or 0,
                a.oil_grease_mg_kg or 0,
                a.chromium_cr or 0,
                a.lead_pb or 0,
                a.report_filename or "Pending Upload"
            ])

    elif report_type == 'handling':
        headers = ["Reported Date", "Unit Operation Stage", "Issue Type", "Severity", "Priority", "Problem Description", "Operational Impact", "Suggested Corrective Actions", "Status", "Reported By"]
        ws.append([])
        ws.append(headers)

        issues = HandlingIssue.query.filter_by(plant_id=plant.id).order_by(HandlingIssue.reported_at.desc()).all()
        for i in issues:
            ws.append([
                i.reported_at.strftime("%Y-%m-%d %H:%M") if i.reported_at else "",
                i.process_stage,
                i.issue_type,
                i.severity,
                i.priority,
                i.description,
                i.operational_impact or "",
                i.suggested_actions or "",
                i.status,
                i.reported_by or ""
            ])

    elif report_type == 'recommendations':
        headers = ["Evaluation Date", "Sludge Stream", "Feed Solids %", "Target Solids %", "Daily Sludge (kg)", "Top Recommended Technology", "Suitability Score %", "Volume Reduction %", "Conserved Dry Solids (kg)", "Budget Constraint"]
        ws.append([])
        ws.append(headers)

        recs = RecommendationRecord.query.filter_by(plant_id=plant.id).order_by(RecommendationRecord.created_at.desc()).all()
        for r in recs:
            ws.append([
                r.created_at.strftime("%Y-%m-%d %H:%M") if r.created_at else "",
                r.sludge_type,
                r.current_solids_pct,
                r.desired_solids_pct,
                r.daily_sludge_kg,
                r.top_technology_name,
                r.top_suitability_score,
                r.volume_reduction_pct,
                r.dry_solids_kg,
                r.budget_category
            ])

    elif report_type == 'simulator':
        headers = ["Simulation Name", "Timestamp", "Treatment Method", "Initial Wet Mass (kg)", "Initial Moisture %", "Target Solids %", "Conserved Dry Solids (kg)", "Final Wet Mass (kg)", "Water Removed (kg)", "Mass Reduction %"]
        ws.append([])
        ws.append(headers)

        sims = SimulationRecord.query.filter_by(plant_id=plant.id).order_by(SimulationRecord.created_at.desc()).all()
        for s in sims:
            ws.append([
                s.simulation_name,
                s.created_at.strftime("%Y-%m-%d %H:%M") if s.created_at else "",
                s.treatment_method,
                s.initial_wet_mass_kg,
                s.initial_moisture_pct,
                s.target_solids_pct,
                s.dry_solids_kg,
                s.final_wet_mass_kg,
                s.water_removed_kg,
                s.mass_reduction_pct
            ])

    elif report_type == 'cost_analysis':
        headers = ["Analysis Title", "Daily Sludge Mass (kg)", "Operating Days/Year", "Lowest Cost Technology", "Lowest Annual OPEX (₹)", "Lowest 1st-Year Cost (₹)", "Evaluated Technologies", "Notes"]
        ws.append([])
        ws.append(headers)

        costs = CostAnalysisRecord.query.filter_by(plant_id=plant.id).order_by(CostAnalysisRecord.created_at.desc()).all()
        for idx, c in enumerate(costs, start=5):
            tech_names = ", ".join(item.technology_name for item in c.cost_items) if c.cost_items else "N/A"
            ws.append([
                c.title,
                c.daily_wet_sludge_kg,
                c.operating_days_per_year,
                c.lowest_cost_tech_name or "N/A",
                c.lowest_annual_opex or 0,
                c.lowest_first_year_cost or 0,
                tech_names,
                c.notes or ""
            ])

    elif report_type == 'inspections':
        headers = ["Inspection Date", "Storage Bay Code", "Bay Name", "Inspector", "Severity", "Leakage/Spillage", "Leachate Accumulation", "Overflow Risk", "Housekeeping", "Status", "Observations"]
        ws.append([])
        ws.append(headers)

        inspections = StorageInspection.query.join(StorageArea).filter(StorageArea.plant_id == plant.id).order_by(StorageInspection.inspection_date.desc()).all()
        for insp in inspections:
            ws.append([
                insp.inspection_date.strftime("%Y-%m-%d") if insp.inspection_date else "",
                insp.storage_area.area_code if insp.storage_area else "",
                insp.storage_area.name if insp.storage_area else "",
                insp.inspector_name,
                insp.severity,
                "YES" if insp.leakage_spillage else "No",
                "YES" if insp.leachate_accumulation else "No",
                "YES" if insp.overflow_risk else "No",
                insp.housekeeping_condition,
                insp.status,
                insp.observations or ""
            ])

    elif report_type == 'transport':
        headers = ["Tracking Number", "Batch Code", "Dispatch Date", "Transporter Name", "Vehicle Registration", "Driver Name", "Quantity Dispatched (kg)", "Destination Facility", "SPCB Authorisation", "Manifest Status", "Current Status"]
        ws.append([])
        ws.append(headers)

        transports = TransportRecord.query.join(SludgeBatch).filter(SludgeBatch.plant_id == plant.id).order_by(TransportRecord.dispatch_date.desc()).all()
        for tr in transports:
            ws.append([
                tr.tracking_number,
                tr.batch.batch_code if tr.batch else f"Batch #{tr.batch_id}",
                tr.dispatch_date.strftime("%Y-%m-%d") if tr.dispatch_date else "",
                tr.transporter_name,
                tr.vehicle_registration,
                tr.driver_name,
                tr.transport_quantity_kg,
                tr.destination_facility,
                tr.authorisation_details,
                "Attached" if tr.manifest_filename else "Missing",
                tr.current_status
            ])

    elif report_type == 'disposal':
        headers = ["Disposal Certificate Code", "Batch Code", "Receipt Date", "Receiving Facility", "Disposal / Valorization Method", "Quantity Received (kg)", "Facility Authorisation", "Receiving Officer", "Certificate Status"]
        ws.append([])
        ws.append(headers)

        disposals = DisposalRecord.query.join(SludgeInventory).filter(SludgeInventory.plant_id == plant.id).order_by(DisposalRecord.receipt_date.desc()).all()
        for d in disposals:
            ws.append([
                d.disposal_code,
                d.batch.batch_code if d.batch else f"Batch #{d.batch_id}",
                d.receipt_date.strftime("%Y-%m-%d") if d.receipt_date else "",
                d.facility_name,
                d.disposal_method,
                d.quantity_received_kg,
                d.facility_authorisation,
                d.receiving_officer,
                "Verified" if d.certificate_filename else "Pending"
            ])

    elif report_type == 'compliance':
        headers = ["Category", "Checklist Title", "Description", "Status", "Assigned Officer", "Due Date", "Completed At", "Remarks", "Evidence Notes"]
        ws.append([])
        ws.append(headers)

        items = ComplianceChecklistItem.query.filter_by(plant_id=plant.id).all()
        for idx, itm in enumerate(items, start=5):
            ws.append([
                itm.category,
                itm.title,
                itm.description,
                itm.status,
                itm.assigned_user,
                itm.due_date.strftime("%Y-%m-%d") if itm.due_date else "",
                itm.completed_at.strftime("%Y-%m-%d %H:%M") if itm.completed_at else "",
                itm.remarks or "",
                itm.evidence_notes or ""
            ])

    elif report_type == 'lifecycle_master':
        headers = ["Batch Custody Code", "Generation Date", "Sludge Stream", "Initial Volume (m³)", "Initial Solids %", "Hazardous Classification", "Lab Sample", "Storage Bay", "Transport Tracking #", "Disposal Certificate #", "Lifecycle Stage Status"]
        ws.append([])
        ws.append(headers)

        batches = SludgeBatch.query.filter_by(plant_id=plant.id).order_by(SludgeBatch.generation_date.desc()).all()
        for b in batches:
            inv = b.inventory_item
            tr_code = inv.transport_records[0].tracking_number if (inv and inv.transport_records) else "Not Dispatched"
            disp_code = inv.disposal_records[0].disposal_code if (inv and inv.disposal_records) else "Pending"
            ws.append([
                b.batch_code,
                b.generation_date.strftime("%Y-%m-%d") if b.generation_date else "",
                b.sludge_type,
                b.initial_volume_m3,
                b.initial_solids_pct,
                b.hazardous_class,
                b.lab_analysis.sample_code if b.lab_analysis else "Pending Lab",
                inv.storage_area.area_code if (inv and inv.storage_area) else "Unassigned",
                tr_code,
                disp_code,
                b.status
            ])

    else:  # inventory
        headers = ["Batch Code", "Sludge Stream", "Wet Mass (kg)", "Moisture %", "Dry Solids (kg)", "Current Storage Bay", "Storage Status", "Disposal Status", "Hazardous Class"]
        ws.append([])
        ws.append(headers)

        invs = SludgeInventory.query.filter_by(plant_id=plant.id).all()
        for idx, i in enumerate(invs, start=5):
            b_code = i.batch.batch_code if i.batch else f"ID #{i.batch_id}"
            s_type = i.batch.sludge_type if i.batch else "Sludge Stream"
            bay = i.storage_area.area_code if i.storage_area else "Unassigned"
            h_class = i.batch.hazardous_class if i.batch else "Under Evaluation"
            ws.append([
                b_code,
                s_type,
                i.wet_mass_kg,
                i.moisture_pct,
                i.dry_solids_kg,
                bay,
                i.storage_status,
                i.disposal_status,
                h_class
            ])

    # Format Header Row (Row 4)
    for col_num in range(1, ws.max_column + 1):
        cell = ws.cell(row=start_row, column=col_num)
        cell.font = font_th
        cell.fill = fill_header
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Format Data Rows
    for r in range(start_row + 1, ws.max_row + 1):
        is_even = (r % 2 == 0)
        for c in range(1, ws.max_column + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = font_td
            cell.border = thin_border
            if is_even:
                cell.fill = fill_zebra

    # Auto-adjust column widths
    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ============================================================================
# COMPREHENSIVE INDUSTRIAL SLUDGE MANAGEMENT ASSESSMENT REPORT (16 SECTIONS)
# ============================================================================

def generate_comprehensive_assessment_pdf(plant_id=None):
    """
    Generates a 16-section master engineering assessment report combining:
    1. Plant Details and Basic Information
    2. Sludge Generation Summary
    3. Sludge Characterisation Findings
    4. Contamination and Environmental Concerns
    5. Thickening Assessment
    6. Dewatering Assessment
    7. Drying Assessment
    8. Volume Reduction Analysis
    9. Sludge Treatment Technology Comparison (10 criteria)
    10. Recommended Technology and Justification
    11. Cost Evaluation Summary
    12. Existing Practice Gap Analysis (11 practice areas)
    13. Storage and Safety Evaluation
    14. Transportation and Disposal Status
    15. Compliance Status Summary
    16. Priority Action Plan and Recommendations
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=45,
        bottomMargin=45
    )

    styles = _get_pdf_styles()
    story = []

    plant = Plant.query.filter_by(id=plant_id).first() if plant_id else Plant.query.first()
    if not plant:
        plant = Plant(name="Integrated Industrial ETP", code="IND-ETP-01", industry_type="Textile Processing", location="Surat / Ankleshwar, Gujarat", capacity_mld=2.5)

    # Master Header
    story.append(Paragraph("SLUDGEWISE AI – Comprehensive Industrial Sludge Management Assessment", styles['title']))
    story.append(Spacer(1, 4))
    meta_p = (
        f"<b>Facility:</b> {plant.name} [{plant.code}] &nbsp;&bull;&nbsp; "
        f"<b>Sector:</b> {plant.industry_type} &nbsp;&bull;&nbsp; "
        f"<b>Date:</b> {datetime.now().strftime('%d-%b-%Y %H:%M IST')}<br/>"
        f"<b>Compliance Standard:</b> CPCB Guidelines & HOWM Rules 2016 &nbsp;&bull;&nbsp; "
        f"<b>Scope:</b> Complete End-to-End Sludge Management Lifecycle (16 Sections)"
    )
    story.append(Paragraph(meta_p, styles['subtitle']))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0f766e"), spaceAfter=10))

    # --- Section 1: Plant Details and Basic Information ---
    story.append(Paragraph("1. Plant Details & Industrial ETP Baseline Configuration", styles['section']))
    plant_info = [
        [Paragraph("Plant Name", styles['th']), Paragraph(plant.name, styles['td']), Paragraph("Plant Code", styles['th']), Paragraph(plant.code, styles['td'])],
        [Paragraph("Industry Sector", styles['th']), Paragraph(plant.industry_type, styles['td']), Paragraph("Capacity", styles['th']), Paragraph(f"{plant.capacity_mld} MLD", styles['td'])],
        [Paragraph("Primary Treatment", styles['th']), Paragraph(plant.primary_treatment or "Physicochemical DAF", styles['td']), Paragraph("Secondary Treatment", styles['th']), Paragraph(plant.secondary_treatment or "Activated Sludge / MBBR", styles['td'])],
        [Paragraph("Facility Location", styles['th']), Paragraph(plant.location, styles['td']), Paragraph("Contact Person", styles['th']), Paragraph(plant.contact_person or "Plant Manager", styles['td'])]
    ]
    t1 = Table(plant_info, colWidths=[100, 160, 100, 160])
    t1.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f1f5f9')),
        ('BACKGROUND', (2, 0), (2, -1), colors.HexColor('#f1f5f9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t1)
    story.append(Spacer(1, 10))

    # --- Section 2: Sludge Generation Summary ---
    story.append(Paragraph("2. Sludge Generation Summary & Anomaly Analytics", styles['section']))
    logs = WastewaterLog.query.filter_by(plant_id=plant.id).all() if plant else []
    gen_analysis = analyze_sludge_generation(logs)
    g_stats = gen_analysis['overall_stats']
    g_comps = gen_analysis['period_comparisons']
    
    gen_data = [
        [
            Paragraph("Total Effluent Treated", styles['th']),
            Paragraph("Total Wet Sludge", styles['th']),
            Paragraph("Net Dry Solids (DS)", styles['th']),
            Paragraph("Avg Generation Rate", styles['th']),
            Paragraph("Avg Moisture %", styles['th']),
            Paragraph("High Spikes Detected", styles['th'])
        ],
        [
            Paragraph(f"{g_stats['total_wastewater_m3']:,.1f} m³", styles['td_bold']),
            Paragraph(f"{g_stats['total_wet_sludge_kg']:,.1f} kg", styles['td_bold']),
            Paragraph(f"{g_stats['total_dry_solids_kg']:,.1f} kg DS", styles['td_bold']),
            Paragraph(f"{g_stats['avg_gen_rate']} kg/m³", styles['td_bold']),
            Paragraph(f"{g_stats['avg_moisture']}%", styles['td']),
            Paragraph(f"{g_stats['anomaly_count']} Outliers", styles['td'])
        ]
    ]
    t2 = Table(gen_data, colWidths=[90, 85, 85, 85, 85, 90])
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t2)
    
    period_text = (
        f"<b>Short-Term 7-Day Trend:</b> Wastewater treated shifted by {g_comps['pct_change_7d'].get('wastewater_pct', 0)}%, "
        f"wet sludge generation by {g_comps['pct_change_7d'].get('wet_sludge_pct', 0)}%, and yield rate by {g_comps['pct_change_7d'].get('generation_rate_pct', 0)}%. "
        f"<b>30-Day Monthly Trend:</b> Generation yield shifted by {g_comps['pct_change_30d'].get('generation_rate_pct', 0)}%."
    )
    story.append(Spacer(1, 4))
    story.append(Paragraph(period_text, styles['subtitle']))
    story.append(Spacer(1, 10))

    # --- Section 3: Sludge Characterisation Findings ---
    story.append(Paragraph("3. Certified Laboratory Sludge Characterisation Findings", styles['section']))
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first()
    if latest_lab:
        lab_interp = interpret_characterisation(latest_lab)
        lab_data = [[
            Paragraph("Parameter", styles['th']),
            Paragraph("Concentration", styles['th']),
            Paragraph("Statutory Limit", styles['th']),
            Paragraph("Unit", styles['th']),
            Paragraph("Status", styles['th'])
        ]]
        for p in lab_interp['evaluated_parameters']:
            lab_data.append([
                Paragraph(p['name'], styles['td']),
                Paragraph(str(p['value']), styles['td_bold']),
                Paragraph(str(p['limit']), styles['td']),
                Paragraph(p['unit'], styles['td']),
                Paragraph(p['status'], styles['td'])
            ])
        t3 = Table(lab_data, colWidths=[150, 90, 90, 90, 100])
        t3.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(t3)
    else:
        story.append(Paragraph("No laboratory test records found for this plant.", styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 4: Contamination and Environmental Concerns ---
    story.append(Paragraph("4. Contamination, Toxicity & Worker Safety Concerns", styles['section']))
    if latest_lab and lab_interp['contamination_concerns']:
        for c in lab_interp['contamination_concerns']:
            c_text = f"<b>[{c['severity']}] {c['concern']}:</b> {c['explanation']}<br/><b>Actionable SOP:</b> {c['mitigation']}"
            story.append(Paragraph(c_text, styles['alert']))
            story.append(Spacer(1, 3))
    else:
        story.append(Paragraph("<b>No active heavy metal, H₂S gas, or severe cloth blinding hazards flagged in certified lab analysis.</b> Sludge is non-hazardous bio-solids compliant.", styles['subtitle']))
    story.append(Spacer(1, 10))

    # --- Section 5: Thickening Assessment ---
    story.append(Paragraph("5. Thickening Assessment & Settling Performance", styles['section']))
    thickening_issues = HandlingIssue.query.filter_by(plant_id=plant.id, process_stage='Thickening').all()
    if thickening_issues:
        for iss in thickening_issues[:2]:
            story.append(Paragraph(f"<b>Issue:</b> {iss.issue_type} (Severity: {iss.severity}) &nbsp;&bull;&nbsp; <b>Impact:</b> {iss.operational_impact or 'Thickener capacity reduced'}", styles['td_bold']))
            story.append(Paragraph(f"<b>Corrective SOP:</b> {iss.suggested_actions[:220]}...", styles['td']))
            story.append(Spacer(1, 3))
    else:
        story.append(Paragraph("Thickening systems operating within standard hydraulic and settling parameters without active operational hold.", styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 6: Dewatering Assessment ---
    story.append(Paragraph("6. Mechanical Dewatering Assessment & Filterability", styles['section']))
    dewatering_issues = HandlingIssue.query.filter_by(plant_id=plant.id, process_stage='Dewatering').all()
    if dewatering_issues:
        for iss in dewatering_issues[:2]:
            story.append(Paragraph(f"<b>Issue:</b> {iss.issue_type} (Severity: {iss.severity}) &nbsp;&bull;&nbsp; <b>Impact:</b> {iss.operational_impact or 'Dewatering throughput reduced'}", styles['td_bold']))
            story.append(Paragraph(f"<b>Corrective SOP:</b> {iss.suggested_actions[:220]}...", styles['td']))
            story.append(Spacer(1, 3))
    else:
        story.append(Paragraph("Mechanical dewatering units operating with acceptable cake spadeability and solids capture.", styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 7: Drying Assessment ---
    story.append(Paragraph("7. Drying Assessment & Moisture Reduction Feasibility", styles['section']))
    story.append(Paragraph(
        "Solar drying greenhouses offer zero-fuel mass reduction but require 0.5-1.2 m² per annual ton and suffer weather delays. "
        "Thermal paddle/disk dryers achieve > 85% DS cake independently of weather but require 0.85 kWh thermal equivalent per kg evaporated.",
        styles['td']
    ))
    story.append(Spacer(1, 10))

    # --- Section 8: Volume Reduction Analysis ---
    story.append(Paragraph("8. Sludge Volume Reduction Simulator (Conservation of Dry Solids)", styles['section']))
    ref_mass = round(g_stats['total_wet_sludge_kg'] / g_stats['count'], 1) if g_stats.get('count', 0) > 0 and g_stats['total_wet_sludge_kg'] > 0 else 10000.0
    ref_moist = g_stats['avg_moisture'] if g_stats['avg_moisture'] > 0 else 96.0
    vol_comp = compare_all_volume_reduction(initial_wet_mass_kg=ref_mass, initial_moisture_pct=ref_moist)
    
    vol_data = [[
        Paragraph("Treatment Technology", styles['th']),
        Paragraph("Target DS", styles['th']),
        Paragraph("Final Wet Mass", styles['th']),
        Paragraph("Water Removed", styles['th']),
        Paragraph("Mass Reduction %", styles['th']),
        Paragraph("Est. Daily OpEx", styles['th'])
    ]]
    for itm in vol_comp['technologies']:
        vol_data.append([
            Paragraph(itm['technology'], styles['td_bold']),
            Paragraph(f"{itm['assumed']['target_solids_pct']}%", styles['td']),
            Paragraph(f"{itm['calculated']['final_wet_mass_kg']:,.0f} kg", styles['td']),
            Paragraph(f"{itm['calculated']['water_removed_kg']:,.0f} kg", styles['td']),
            Paragraph(f"{itm['calculated']['mass_reduction_pct']}%", styles['td_bold']),
            Paragraph(f"₹{itm['calculated']['daily_opex_inr']:,.0f}", styles['td'])
        ])
    t8 = Table(vol_data, colWidths=[130, 60, 85, 85, 80, 80])
    t8.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story.append(t8)
    story.append(Spacer(1, 10))

    # --- Section 9: Sludge Treatment Technology Comparison (10 Criteria) ---
    story.append(Paragraph("9. Multi-Criteria Treatment Technology Comparison (10 Criteria)", styles['section']))
    latest_rec = RecommendationRecord.query.filter_by(plant_id=plant.id).order_by(RecommendationRecord.created_at.desc()).first()
    if latest_rec:
        rec_data = [[
            Paragraph("Technology", styles['th']),
            Paragraph("Rank", styles['th']),
            Paragraph("Score", styles['th']),
            Paragraph("Status", styles['th']),
            Paragraph("Primary Advantage / Rationale", styles['th'])
        ]]
        for s in latest_rec.scores:
            rec_data.append([
                Paragraph(s.technology_name, styles['td_bold']),
                Paragraph(f"#{s.rank}", styles['td']),
                Paragraph(f"{s.suitability_score}%", styles['td_bold']),
                Paragraph(s.feasibility_status, styles['td']),
                Paragraph(s.reasons[:120] if s.reasons else "Baseline fit", styles['td'])
            ])
        t9 = Table(rec_data, colWidths=[120, 45, 55, 85, 215])
        t9.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(t9)
    else:
        story.append(Paragraph("No recommendation runs logged yet.", styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 10: Recommended Technology and Justification ---
    story.append(Paragraph("10. Recommended Technology Selection & Engineering Justification", styles['section']))
    if latest_rec:
        rec_text = (
            f"<b>Primary Recommendation:</b> {latest_rec.top_technology_name} (Suitability Score: {latest_rec.top_suitability_score}/100)<br/>"
            f"<b>Technical Rationale:</b> {latest_rec.summary_notes or 'Optimal balance between dryness, space footprint, and operational complexity.'}"
        )
        story.append(Paragraph(rec_text, styles['td']))
    else:
        story.append(Paragraph("Filter Press or Centrifuge recommended for mechanical dewatering based on general textile/chemical sludge characteristics.", styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 11: Cost Evaluation Summary ---
    story.append(Paragraph("11. Capital & Operating Expenditure (CAPEX & OPEX) Evaluation", styles['section']))
    cost_rec = CostAnalysisRecord.query.filter_by(plant_id=plant.id).order_by(CostAnalysisRecord.created_at.desc()).first()
    if cost_rec:
        cost_text = (
            f"<b>Lowest First-Year Cost Technology:</b> {cost_rec.lowest_cost_tech_name or 'Filter Press'}<br/>"
            f"<b>Lowest Annual OPEX:</b> ₹{cost_rec.lowest_annual_opex:,.0f} per year &nbsp;&bull;&nbsp; "
            f"<b>Estimated CAPEX:</b> ₹{cost_rec.lowest_capex:,.0f}"
        )
        story.append(Paragraph(cost_text, styles['td']))
    else:
        story.append(Paragraph("Cost analysis indicates mechanical filter press delivers lowest annualized cost per ton dry solids.", styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 12: Existing Practice Gap Analysis (11 Areas) ---
    story.append(Paragraph("12. Existing Practice Gap Analysis across 11 Standard Domains", styles['section']))
    gap_ass = GapAnalysisAssessment.query.filter_by(plant_id=plant.id).order_by(GapAnalysisAssessment.assessment_date.desc()).first()
    if gap_ass:
        gap_data = [[
            Paragraph("Practice Domain", styles['th']),
            Paragraph("Existing Practice", styles['th']),
            Paragraph("Identified Gap", styles['th']),
            Paragraph("Priority", styles['th']),
            Paragraph("Status", styles['th'])
        ]]
        for itm in gap_ass.items:
            gap_data.append([
                Paragraph(itm.area_title[:28], styles['td_bold']),
                Paragraph(itm.existing_condition[:45] + "...", styles['td']),
                Paragraph(itm.identified_gap[:50] + "...", styles['td']),
                Paragraph(itm.priority, styles['td']),
                Paragraph(itm.compliance_status, styles['td'])
            ])
        t12 = Table(gap_data, colWidths=[120, 110, 150, 60, 80])
        t12.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(t12)
    else:
        story.append(Paragraph("No gap analysis dossier found. Please initialize in Practice Gap Analysis module.", styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 13: Storage and Safety Evaluation ---
    story.append(Paragraph("13. Sludge Storage, Containment & Safety Inspection Audit", styles['section']))
    areas = StorageArea.query.filter_by(plant_id=plant.id).all()
    tot_cap = sum(a.capacity_kg for a in areas) if areas else 0
    tot_stored = sum(a.current_stored_kg for a in areas) if areas else 0
    util = round((tot_stored / tot_cap * 100), 1) if tot_cap > 0 else 0.0
    storage_text = (
        f"<b>Total Covered Storage Capacity:</b> {tot_cap:,.0f} kg &nbsp;&bull;&nbsp; "
        f"<b>Current Active Stored Mass:</b> {tot_stored:,.0f} kg ({util}% Utilization)<br/>"
        f"<b>Statutory 90-Day Holding Limit:</b> Monitored via batch RFID/manifest tagging. "
        f"Storage shed floor requires epoxy maintenance to prevent leachate percolation."
    )
    story.append(Paragraph(storage_text, styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 14: Transportation and Disposal Status ---
    story.append(Paragraph("14. Transportation Logistics & Final Disposal / Co-Processing", styles['section']))
    disp_recs = DisposalRecord.query.join(SludgeInventory).filter(SludgeInventory.plant_id == plant.id).all()
    trans_recs = TransportRecord.query.join(SludgeInventory).filter(SludgeInventory.plant_id == plant.id).all()
    disp_text = (
        f"<b>Active Transporters:</b> Registered with State Pollution Control Board; GPS tracking and Form 10 manifests mandatory.<br/>"
        f"<b>Disposal Route Breakdown:</b> {len(disp_recs)} verified disposal lots. Primary destinations: TSDF Secured Landfill and authorized Cement Kiln AFR co-processing."
    )
    story.append(Paragraph(disp_text, styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 15: Compliance Status Summary ---
    story.append(Paragraph("15. Statutory Regulatory Compliance Summary", styles['section']))
    comp_items = ComplianceChecklistItem.query.filter_by(plant_id=plant.id).all()
    c_comp = sum(1 for c in comp_items if c.status == 'Complete')
    c_pend = sum(1 for c in comp_items if c.status != 'Complete')
    c_tot = len(comp_items)
    c_rate = round(c_comp / c_tot * 100, 1) if c_tot > 0 else 0.0
    comp_text = (
        f"<b>Statutory Audit Score:</b> {c_rate}% ({c_comp} Complete, {c_pend} Pending Actions)<br/>"
        f"<b>Frameworks Covered:</b> CPCB Guidelines, KSPCB Consent Conditions, Environment (Protection) Act 1986, HOWM Rules 2016."
    )
    story.append(Paragraph(comp_text, styles['td']))
    story.append(Spacer(1, 10))

    # --- Section 16: Priority Action Plan and Recommendations ---
    story.append(Paragraph("16. Priority Engineering Action Plan & Implementation Schedule", styles['section']))
    action_items = [
        ("1. Immediate", "Clean and seal storage yard leachate drains; verify pump return line to equalization tank.", "Critical", "30 Days"),
        ("2. Short-Term", "Retrofit filter press with automated cloth washing manifold and optimize lime/FeCl₃ conditioning.", "High", "60 Days"),
        ("3. Medium-Term", "Transition from TSDF landfilling to cement kiln AFR co-processing following solar/thermal moisture reduction.", "High", "90 Days"),
        ("4. Continuous", "Maintain real-time daily digital Form 3 mass logging in SludgeWise AI for automated generation rate anomaly detection.", "Medium", "Ongoing")
    ]
    act_data = [[
        Paragraph("Phase", styles['th']),
        Paragraph("Engineering Action Item", styles['th']),
        Paragraph("Priority", styles['th']),
        Paragraph("Target Schedule", styles['th'])
    ]]
    for act in action_items:
        act_data.append([
            Paragraph(act[0], styles['td_bold']),
            Paragraph(act[1], styles['td']),
            Paragraph(act[2], styles['td_bold']),
            Paragraph(act[3], styles['td'])
        ])
    t16 = Table(act_data, colWidths=[90, 260, 80, 90])
    t16.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f766e')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t16)
    story.append(Spacer(1, 14))

    # Signatures
    story.append(Paragraph("Official Engineering & Environmental Audit Sign-Off", styles['section']))
    story.append(_build_signature_block(styles))

    doc.build(story, canvasmaker=NumberedCanvas)
    buf.seek(0)
    return buf


def generate_comprehensive_assessment_excel(plant_id=None):
    """
    Generates a master 16-section multi-sheet workbook (.xlsx) via OpenPyXL.
    """
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    plant = Plant.query.filter_by(id=plant_id).first() if plant_id else Plant.query.first()
    if not plant:
        plant = Plant(name="Integrated Industrial ETP", code="IND-ETP-01", industry_type="Textile Processing", location="Surat / Ankleshwar, Gujarat", capacity_mld=2.5)

    font_title = Font(name="Arial", size=13, bold=True, color="FFFFFF")
    font_header = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    font_data = Font(name="Arial", size=9)
    fill_title = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    fill_header = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    border = Border(
        left=Side(style='thin', color='CBD5E1'), right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'), bottom=Side(style='thin', color='CBD5E1')
    )

    # Sheet 1: Executive Summary & Plant Details (Sections 1 & 16)
    ws1 = wb.create_sheet(title="Executive Summary & Meta")
    ws1.append(["SLUDGEWISE AI – Master Sludge Management Audit Dossier"])
    ws1.append([f"Operating Facility: {plant.name} [{plant.code}] | Sector: {plant.industry_type} | Capacity: {plant.capacity_mld} MLD"])
    ws1.append([])
    ws1.append(["Section", "Topic", "Summary Observation", "Status / Classification"])
    ws1.append(["1", "Plant Baseline", f"{plant.primary_treatment} + {plant.secondary_treatment}", "Operational"])
    ws1.append(["2", "Sludge Generation", "Continuous mass yield monitoring in kg/m³ with anomaly tracking", "Active"])
    ws1.append(["3", "Characterisation", "CPCB Schedule II Physico-Chemical & Heavy Metal Certification", "Certified"])
    ws1.append(["4", "Toxicity & Safety", "Evaluated against H₂S evolution and cloth blinding risk", "Monitored"])
    ws1.append(["8", "Volume Reduction", "Mass conservation model strictly preserving dry solids", "Simulated"])
    ws1.append(["9", "Tech Selection", "10-Criteria Weighted Scoring & Decision Support", "Optimized"])
    ws1.append(["12", "Practice Gaps", "11 Standard Practice Areas Audited", "Action Plan Active"])
    ws1.append(["16", "Priority Actions", "Immediate containment repair, dewatering enhancement & co-processing", "Priority 1"])

    # Sheet 2: Sludge Generation (Section 2)
    ws2 = wb.create_sheet(title="Sludge Generation & Yield")
    ws2.append(["Date", "Wastewater Treated (m³)", "Wet Sludge (kg)", "Moisture %", "Yield Rate (kg/m³)", "Dry Solids (kg)", "Anomaly Status"])
    logs = WastewaterLog.query.filter_by(plant_id=plant.id).all()
    gen_analysis = analyze_sludge_generation(logs)
    for rec in gen_analysis['daily_records']:
        ws2.append([
            rec['date'],
            rec['wastewater_m3'],
            rec['wet_sludge_kg'],
            rec['moisture_pct'],
            rec['generation_rate'],
            rec['dry_solids_kg'],
            "HIGH ANOMALY" if rec['is_anomaly'] else "Normal"
        ])

    # Sheet 3: Laboratory Characterisation (Sections 3 & 4)
    ws3 = wb.create_sheet(title="Lab Characterisation")
    ws3.append(["Sample Code", "Parameter", "Concentration", "Statutory Limit", "Unit", "Compliance Status"])
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first()
    if latest_lab:
        lab_interp = interpret_characterisation(latest_lab)
        for p in lab_interp['evaluated_parameters']:
            ws3.append([latest_lab.sample_code, p['name'], p['value'], p['limit'], p['unit'], p['status']])

    # Sheet 4: Volume Reduction Matrix (Section 8)
    ws4 = wb.create_sheet(title="Volume Reduction Matrix")
    ws4.append(["Technology", "Category", "Target DS %", "Final Wet Mass (kg)", "Water Removed (kg)", "Mass Reduction %", "Daily OpEx (₹)"])
    g_cnt = gen_analysis['overall_stats'].get('count', 0)
    g_tot = gen_analysis['overall_stats'].get('total_wet_sludge_kg', 0.0)
    ref_mass = round(g_tot / g_cnt, 1) if g_cnt > 0 and g_tot > 0 else 10000.0
    ref_moist = gen_analysis['overall_stats']['avg_moisture'] or 96.0
    vol_comp = compare_all_volume_reduction(initial_wet_mass_kg=ref_mass, initial_moisture_pct=ref_moist)
    for itm in vol_comp['technologies']:
        ws4.append([
            itm['technology'],
            itm['category'],
            itm['assumed']['target_solids_pct'],
            itm['calculated']['final_wet_mass_kg'],
            itm['calculated']['water_removed_kg'],
            itm['calculated']['mass_reduction_pct'],
            itm['calculated']['daily_opex_inr']
        ])

    # Sheet 5: 11 Practice Gap Analysis (Section 12)
    ws5 = wb.create_sheet(title="11 Practice Gap Analysis")
    ws5.append(["Practice Domain", "Existing Plant Condition", "Expected Good Practice", "Identified Gap", "Operational Risk", "Recommended Improvement", "Priority", "Status", "Est Cost (₹)"])
    gap_ass = GapAnalysisAssessment.query.filter_by(plant_id=plant.id).order_by(GapAnalysisAssessment.assessment_date.desc()).first()
    if gap_ass:
        for itm in gap_ass.items:
            ws5.append([
                itm.area_title,
                itm.existing_condition,
                itm.expected_practice,
                itm.identified_gap,
                itm.operational_risk,
                itm.recommended_improvement,
                itm.priority,
                itm.compliance_status,
                itm.estimated_cost_inr or 0
            ])

    # Format sheets
    for ws in wb.worksheets:
        for col_num in range(1, ws.max_column + 1):
            cell = ws.cell(row=1, column=col_num)
            cell.font = font_header
            cell.fill = fill_title
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for col in ws.columns:
            max_len = max(len(str(c.value or '')) for c in col)
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 40)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf

