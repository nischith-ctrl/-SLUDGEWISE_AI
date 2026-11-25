"""
SLUDGEWISE AI – Advanced Reporting Routes
Industrial Sludge Analysis, Optimisation & Management
"""

from flask import Blueprint, render_template, request, send_file, flash, redirect, url_for, session
from flask_login import login_required, current_user
from app.models import (
    Plant, SludgeBatch, WastewaterLog, LabAnalysis, HandlingIssue,
    TreatmentTechnology, RecommendationRecord, SimulationRecord,
    CostAnalysisRecord, StorageArea, SludgeInventory, StorageInspection,
    TransportRecord, DisposalRecord, ComplianceChecklistItem,
    GapAnalysisAssessment, GapAnalysisItem
)
from app.engine.reports import generate_pdf_report, generate_excel_report, REPORT_TITLES
from app.engine.diagnostics import analyze_sludge_generation, interpret_characterisation
from app.engine.simulator import compare_all_volume_reduction

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')

MODULE_METADATA = [
    {
        'key': 'assessment',
        'title': 'Master Sludge Management Assessment (16 Sections)',
        'description': 'Comprehensive master engineering dossier combining all 16 analytical, dewatering, economic, and compliance sections.',
        'icon': 'bi-award-fill',
        'category': 'Master Audit Dossier'
    },
    {
        'key': 'generation',
        'title': 'Sludge & Wastewater Generation History',
        'description': 'Daily wastewater treated (m³), wet sludge generated (kg), moisture %, dry solids mass, and sludge generation rate (kg/m³).',
        'icon': 'bi-water',
        'category': 'Operations & Diagnostics'
    },
    {
        'key': 'characterisation',
        'title': 'Laboratory Characterisation & Toxicity',
        'description': 'pH, total solids, TSS, COD, heavy metals (Cr, Pb, Cd, Ni), phenolic compounds, and laboratory report certificates.',
        'icon': 'bi-shield-check',
        'category': 'Operations & Diagnostics'
    },
    {
        'key': 'handling',
        'title': 'Sludge Handling Difficulties & Root Causes',
        'description': 'Operational thickening, dewatering and drying issues, severity levels, root-cause analyses, and suggested corrective actions.',
        'icon': 'bi-gear-wide-connected',
        'category': 'Operations & Diagnostics'
    },
    {
        'key': 'recommendations',
        'title': 'Treatment Technology Recommendations',
        'description': 'Hybrid explainable multi-criteria scoring, top recommended technology, ranked alternatives, technical requirements, and tradeoffs.',
        'icon': 'bi-cpu-fill',
        'category': 'Hybrid AI Decision Engine'
    },
    {
        'key': 'simulator',
        'title': 'Volume Reduction & Moisture Simulation',
        'description': 'Engineering mass balances, dry solids conservation, estimated final wet mass, water removed, and mass reduction percentages.',
        'icon': 'bi-calculator-fill',
        'category': 'Hybrid AI Decision Engine'
    },
    {
        'key': 'cost_analysis',
        'title': 'Treatment Cost Analysis & Tech Comparison',
        'description': 'Comprehensive CAPEX, OPEX, daily electricity, chemicals, labour, maintenance, transport, disposal, and 3-scenario sensitivity audits.',
        'icon': 'bi-currency-rupee',
        'category': 'Hybrid AI Decision Engine'
    },
    {
        'key': 'inventory',
        'title': 'Storage Inventory & Yard Holding Register',
        'description': 'Batch-wise inventory tracking wet mass, moisture %, conserved dry solids, storage bays, and holding statuses.',
        'icon': 'bi-boxes',
        'category': 'Custody & Logistics'
    },
    {
        'key': 'inspections',
        'title': 'Storage Area Safety Inspections',
        'description': 'Environmental checklists: leakage/spillage, leachate accumulation, container damage, labelling, ventilation, and condition escalations.',
        'icon': 'bi-clipboard-check',
        'category': 'Custody & Logistics'
    },
    {
        'key': 'transport',
        'title': 'Hazardous Waste Transportation Register',
        'description': 'Form 10 manifest tracking, authorized vehicle & driver credentials, dispatch quantities, checkpoints, and arrival confirmations.',
        'icon': 'bi-truck',
        'category': 'Custody & Logistics'
    },
    {
        'key': 'disposal',
        'title': 'Final Disposal & Facility Co-Processing',
        'description': 'Authorised TSDF secured landfill entombment, cement kiln AFR co-processing, weighbridge receipts, and destruction certificates.',
        'icon': 'bi-check-circle-fill',
        'category': 'Custody & Logistics'
    },
    {
        'key': 'compliance',
        'title': 'SPCB / CPCB Regulatory Compliance Checklist',
        'description': 'Statutory checklist compliance status across characterisation, storage, transport, and disposal with audit trails.',
        'icon': 'bi-file-earmark-check',
        'category': 'Compliance & Regulatory'
    },
    {
        'key': 'lifecycle_master',
        'title': 'Complete Sludge Lifecycle Master Dossier',
        'description': 'Comprehensive end-to-end master dossier documenting the complete chain of custody from generation to final certified disposal.',
        'icon': 'bi-diagram-3-fill',
        'category': 'Master Audit Dossier'
    }
]


@reports_bp.route('/', methods=['GET'])
@login_required
def index():
    """
    Central Reports Hub: One-click PDF & Excel download for all 12 modules.
    """
    plants = Plant.query.all()
    selected_plant_id = request.args.get('plant_id', type=int) or session.get('active_plant_id')
    batches = SludgeBatch.query.order_by(SludgeBatch.generation_date.desc()).all()

    return render_template(
        'reports/index.html',
        modules=MODULE_METADATA,
        plants=plants,
        selected_plant_id=selected_plant_id,
        batches=batches
    )


@reports_bp.route('/assessment', methods=['GET'])
@login_required
def assessment_view():
    """
    Interactive online view of the complete 16-section Sludge Management Assessment.
    """
    plants = Plant.query.all()
    selected_plant_id = request.args.get('plant_id', type=int) or session.get('active_plant_id')
    plant = Plant.query.filter_by(id=selected_plant_id).first() if selected_plant_id else (plants[0] if plants else None)

    # 1. Sludge Generation Summary
    logs = WastewaterLog.query.filter_by(plant_id=plant.id).all() if plant else []
    gen_analysis = analyze_sludge_generation(logs)

    # 2. Laboratory Characterisation
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first() if plant else None
    lab_interp = interpret_characterisation(latest_lab) if latest_lab else None

    # 3. Handling Issues
    thickening_issues = HandlingIssue.query.filter_by(plant_id=plant.id, process_stage='Thickening').all() if plant else []
    dewatering_issues = HandlingIssue.query.filter_by(plant_id=plant.id, process_stage='Dewatering').all() if plant else []
    drying_issues = HandlingIssue.query.filter(
        HandlingIssue.plant_id == plant.id,
        HandlingIssue.process_stage.ilike('%Drying%')
    ).all() if plant else []

    # 4. Volume Reduction Simulation (using average daily wet sludge, not cumulative period total)
    g_cnt = gen_analysis['overall_stats'].get('count', 0)
    g_tot = gen_analysis['overall_stats'].get('total_wet_sludge_kg', 0.0)
    ref_mass = round(g_tot / g_cnt, 1) if g_cnt > 0 and g_tot > 0 else 10000.0
    ref_moist = gen_analysis['overall_stats']['avg_moisture'] or 96.0
    vol_comp = compare_all_volume_reduction(initial_wet_mass_kg=ref_mass, initial_moisture_pct=ref_moist)

    # 5. Technology Recommendation
    latest_rec = RecommendationRecord.query.filter_by(plant_id=plant.id).order_by(RecommendationRecord.created_at.desc()).first() if plant else None

    # 6. Cost Analysis
    cost_rec = CostAnalysisRecord.query.filter_by(plant_id=plant.id).order_by(CostAnalysisRecord.created_at.desc()).first() if plant else None

    # 7. Gap Analysis
    gap_ass = GapAnalysisAssessment.query.filter_by(plant_id=plant.id).order_by(GapAnalysisAssessment.assessment_date.desc()).first() if plant else None

    # 8. Storage, Transport & Disposal
    storage_areas = StorageArea.query.filter_by(plant_id=plant.id).all() if plant else []
    inventories = SludgeInventory.query.filter_by(plant_id=plant.id).all() if plant else []
    trans_recs = TransportRecord.query.join(SludgeInventory).filter(SludgeInventory.plant_id == plant.id).all() if plant else []
    disp_recs = DisposalRecord.query.join(SludgeInventory).filter(SludgeInventory.plant_id == plant.id).all() if plant else []

    # 9. Compliance
    comp_items = ComplianceChecklistItem.query.filter_by(plant_id=plant.id).all() if plant else []

    return render_template(
        'reports/assessment.html',
        plant=plant,
        plants=plants,
        selected_plant_id=plant.id if plant else None,
        gen_analysis=gen_analysis,
        latest_lab=latest_lab,
        lab_interp=lab_interp,
        thickening_issues=thickening_issues,
        dewatering_issues=dewatering_issues,
        drying_issues=drying_issues,
        vol_comp=vol_comp,
        latest_rec=latest_rec,
        cost_rec=cost_rec,
        gap_ass=gap_ass,
        storage_areas=storage_areas,
        inventories=inventories,
        trans_recs=trans_recs,
        disp_recs=disp_recs,
        comp_items=comp_items
    )


@reports_bp.route('/export/pdf/<report_type>', methods=['GET'])
@login_required
def export_pdf(report_type):
    """
    Streams a downloadable PDF report generated with ReportLab.
    """
    if report_type not in REPORT_TITLES:
        flash("Invalid report type requested.", "danger")
        return redirect(url_for('reports.index'))

    plant_id = request.args.get('plant_id', type=int)
    batch_id = request.args.get('batch_id', type=int)

    buf = generate_pdf_report(report_type, plant_id=plant_id, batch_id=batch_id)
    filename = f"SLUDGEWISE_{report_type.upper()}_{plant_id or 'ALL'}.pdf"

    return send_file(
        buf,
        as_attachment=True,
        download_name=filename,
        mimetype='application/pdf'
    )


@reports_bp.route('/export/excel/<report_type>', methods=['GET'])
@login_required
def export_excel(report_type):
    """
    Streams a downloadable Microsoft Excel spreadsheet (.xlsx) generated with OpenPyXL.
    """
    if report_type not in REPORT_TITLES:
        flash("Invalid report type requested.", "danger")
        return redirect(url_for('reports.index'))

    plant_id = request.args.get('plant_id', type=int)

    buf = generate_excel_report(report_type, plant_id=plant_id)
    filename = f"SLUDGEWISE_{report_type.upper()}_{plant_id or 'ALL'}.xlsx"

    return send_file(
        buf,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
