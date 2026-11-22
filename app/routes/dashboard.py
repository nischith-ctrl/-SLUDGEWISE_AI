from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from app.models import (
    db, Plant, SludgeBatch, DewateringLog, DisposalManifest, 
    LabAnalysis, WastewaterLog, HandlingIssue,
    RecommendationRecord, TreatmentTechnology, SimulationRecord,
    CostAnalysisRecord, StorageArea, SludgeInventory, StorageInspection,
    TransportRecord, DisposalRecord
)

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@login_required
def index():
    plants = Plant.query.all()
    batches = SludgeBatch.query.order_by(SludgeBatch.generation_date.desc()).all()
    
    # Sludge Batch Operational Metrics
    total_raw_sludge_m3 = sum(b.initial_volume_m3 for b in batches) if batches else 0.0
    total_cake_tons = sum(b.dewatering_log.cake_produced_tons for b in batches if b.dewatering_log) if batches else 0.0
    hazardous_count = sum(1 for b in batches if 'Hazardous' in (b.hazardous_class or ''))
    non_hazardous_count = sum(1 for b in batches if 'Non-Hazardous' in (b.hazardous_class or ''))
    
    dewatered_logs = [b.dewatering_log for b in batches if b.dewatering_log]
    avg_dryness_pct = (
        sum(log.final_cake_solids_pct for log in dewatered_logs) / len(dewatered_logs)
    ) if dewatered_logs else 0.0

    # Wastewater Logs Real Metrics
    ww_logs = WastewaterLog.query.order_by(WastewaterLog.log_date.desc()).all()
    total_ww_treated_m3 = sum(w.wastewater_treated_m3 for w in ww_logs) if ww_logs else 0.0
    total_wet_sludge_kg = sum(w.wet_sludge_kg for w in ww_logs) if ww_logs else 0.0
    total_dry_solids_kg = sum(w.dry_solids_kg for w in ww_logs) if ww_logs else 0.0
    avg_gen_rate_kg_m3 = (total_wet_sludge_kg / total_ww_treated_m3) if total_ww_treated_m3 > 0 else 0.0

    # Latest Lab Analyses
    recent_lab_tests = LabAnalysis.query.order_by(LabAnalysis.test_date.desc()).limit(4).all()

    # Outstanding Handling Issues
    outstanding_issues = HandlingIssue.query.filter(
        HandlingIssue.status != 'Resolved'
    ).order_by(HandlingIssue.reported_at.desc()).limit(5).all()

    # Recommendations Metrics (Phase 3)
    recommendations_list = RecommendationRecord.query.order_by(RecommendationRecord.created_at.desc()).all()
    recommendations_count = len(recommendations_list)
    latest_recommendation = recommendations_list[0] if recommendations_list else None

    # Determine most frequently recommended technology
    tech_counts = {}
    for r in recommendations_list:
        tech_counts[r.top_technology_name] = tech_counts.get(r.top_technology_name, 0) + 1
    most_frequent_tech = max(tech_counts, key=tech_counts.get) if tech_counts else "Awaiting Runs"

    technologies_list = TreatmentTechnology.query.all()

    # Volume Simulator Metrics (Phase 4)
    simulations_list = SimulationRecord.query.order_by(SimulationRecord.created_at.desc()).all()
    simulations_count = len(simulations_list)
    latest_simulation = simulations_list[0] if simulations_list else None
    avg_mass_reduction = round(sum(s.mass_reduction_pct for s in simulations_list) / simulations_count, 1) if simulations_count else 0.0
    total_sim_water_removed_kg = round(sum(s.water_removed_kg for s in simulations_list), 1) if simulations_count else 0.0

    # Cost Analysis Metrics (Phase 5)
    cost_analyses_list = CostAnalysisRecord.query.order_by(CostAnalysisRecord.created_at.desc()).all()
    cost_analyses_count = len(cost_analyses_list)
    latest_cost_analysis = cost_analyses_list[0] if cost_analyses_list else None
    valid_analyses = [c for c in cost_analyses_list if c.is_valid_comparison and c.lowest_annual_opex]
    
    if valid_analyses:
        best_analysis = min(valid_analyses, key=lambda x: x.lowest_annual_opex)
        lowest_cost_tech_overall = best_analysis.lowest_cost_tech_name
        est_annual_opex = best_analysis.lowest_annual_opex
    elif cost_analyses_list:
        lowest_cost_tech_overall = "Data Incomplete"
        est_annual_opex = None
    else:
        lowest_cost_tech_overall = "Awaiting Analyses"
        est_annual_opex = None

    # Phase 6: Sludge Storage, Inventory & Logistics Metrics
    storage_areas_list = StorageArea.query.filter_by(is_active=True).all()
    total_sludge_in_storage = sum(a.current_quantity_kg for a in storage_areas_list)
    active_storage_areas_count = len(storage_areas_list)
    total_storage_cap = sum(a.capacity_kg for a in storage_areas_list)
    storage_capacity_utilization = round((total_sludge_in_storage / total_storage_cap * 100.0), 1) if total_storage_cap > 0 else 0.0

    inventories_list = SludgeInventory.query.all()
    batches_awaiting_transport = sum(1 for inv in inventories_list if inv.disposal_status in ['Stored', 'Scheduled for Transport'])
    batches_in_transit = sum(1 for inv in inventories_list if inv.disposal_status == 'In Transit')
    batches_awaiting_disposal = sum(1 for inv in inventories_list if inv.disposal_status in ['In Transit', 'Delivered to Facility'] and not inv.disposal_records)

    unresolved_safety_alerts = (
        StorageInspection.query.filter(StorageInspection.status == 'Flagged').count() +
        sum(1 for a in storage_areas_list if a.is_capacity_warning)
    )

    # Phase 7 & 8: Regulatory Compliance Metrics
    from app.engine.compliance import evaluate_compliance_status
    compliance_eval = evaluate_compliance_status()
    outstanding_compliance_tasks = compliance_eval['pending_count'] + compliance_eval['requires_review_count']
    compliance_score_pct = compliance_eval['compliance_score_pct']
    compliance_alerts_count = len(compliance_eval['active_alerts'])

    recent_batches = batches[:5]

    return render_template(
        'dashboard.html',
        plants=plants,
        recent_batches=recent_batches,
        total_batches=len(batches),
        total_raw_sludge_m3=round(total_raw_sludge_m3, 1),
        total_cake_tons=round(total_cake_tons, 1),
        hazardous_count=hazardous_count,
        non_hazardous_count=non_hazardous_count,
        avg_dryness_pct=round(avg_dryness_pct, 1),
        # Wastewater Generation Real Metrics
        total_ww_treated_m3=round(total_ww_treated_m3, 1),
        total_wet_sludge_kg=round(total_wet_sludge_kg, 1),
        total_dry_solids_kg=round(total_dry_solids_kg, 1),
        avg_gen_rate_kg_m3=round(avg_gen_rate_kg_m3, 3),
        ww_logs_count=len(ww_logs),
        # Lab & Issues
        recent_lab_tests=recent_lab_tests,
        outstanding_issues=outstanding_issues,
        # Recommendations (Phase 3)
        recommendations_count=recommendations_count,
        latest_recommendation=latest_recommendation,
        most_frequent_tech=most_frequent_tech,
        technologies_list=technologies_list,
        # Volume Simulator (Phase 4)
        simulations_count=simulations_count,
        latest_simulation=latest_simulation,
        avg_mass_reduction=avg_mass_reduction,
        total_sim_water_removed_kg=total_sim_water_removed_kg,
        # Cost Analysis (Phase 5)
        cost_analyses_count=cost_analyses_count,
        latest_cost_analysis=latest_cost_analysis,
        lowest_cost_tech_overall=lowest_cost_tech_overall,
        est_annual_opex=est_annual_opex,
        # Storage, Inventory & Logistics (Phase 6)
        total_sludge_in_storage=round(total_sludge_in_storage, 1),
        active_storage_areas_count=active_storage_areas_count,
        storage_capacity_utilization=storage_capacity_utilization,
        batches_awaiting_transport=batches_awaiting_transport,
        batches_in_transit=batches_in_transit,
        batches_awaiting_disposal=batches_awaiting_disposal,
        unresolved_safety_alerts=unresolved_safety_alerts,
        # Regulatory Compliance (Phase 7 & 8)
        outstanding_compliance_tasks=outstanding_compliance_tasks,
        compliance_score_pct=compliance_score_pct,
        compliance_alerts_count=compliance_alerts_count
    )

@dashboard_bp.route('/api/dashboard/charts')
@login_required
def charts_api():
    batches = SludgeBatch.query.all()
    
    # 1. Sludge type breakdown
    type_counts = {}
    for b in batches:
        t = b.sludge_type or 'Other'
        type_counts[t] = type_counts.get(t, 0) + b.initial_volume_m3

    # 2. Dewatering equipment performance
    logs = DewateringLog.query.all()
    equip_performance = {}
    equip_counts = {}
    for l in logs:
        eq = l.equipment_type
        equip_performance[eq] = equip_performance.get(eq, 0.0) + l.final_cake_solids_pct
        equip_counts[eq] = equip_counts.get(eq, 0) + 1
    
    equip_avg = {
        k: round(equip_performance[k] / equip_counts[k], 1) for k in equip_performance
    }

    # 3. Wastewater Treatment vs Sludge Generation History (Last 10 records)
    ww_records = WastewaterLog.query.order_by(WastewaterLog.log_date.asc()).limit(10).all()
    ww_dates = [r.log_date.strftime('%d-%b') for r in ww_records]
    ww_treated = [round(r.wastewater_treated_m3, 1) for r in ww_records]
    sludge_gen_kg = [round(r.wet_sludge_kg, 1) for r in ww_records]
    moisture_trend = [round(r.moisture_pct, 1) for r in ww_records]

    return jsonify({
        'sludge_types': {
            'labels': list(type_counts.keys()),
            'data': [round(v, 1) for v in type_counts.values()]
        },
        'equipment_dryness': {
            'labels': list(equip_avg.keys()),
            'data': list(equip_avg.values())
        },
        'generation_trend': {
            'labels': ww_dates,
            'wastewater_m3': ww_treated,
            'sludge_kg': sludge_gen_kg,
            'moisture_pct': moisture_trend
        }
    })
