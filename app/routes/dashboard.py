from flask import Blueprint, render_template, jsonify, request, session
from flask_login import login_required, current_user
from app.models import (
    db, Plant, SludgeBatch, DewateringLog, DisposalManifest, 
    LabAnalysis, WastewaterLog, HandlingIssue,
    RecommendationRecord, TreatmentTechnology, SimulationRecord,
    CostAnalysisRecord, StorageArea, SludgeInventory, StorageInspection,
    TransportRecord, DisposalRecord
)
from app.engine.ai_optimizer import forecast_sludge_and_storage
from app.engine.predictive_brain import (
    compute_h2s_confined_space_risk,
    detect_multivariate_ocems_anomalies,
    evaluate_circular_valorisation_and_carbon_credits,
)
from app.engine.nvidia_nim import get_nim_status

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@login_required
def index():
    plants = Plant.query.all()
    active_pid = request.args.get('plant_id', type=int) or session.get('active_plant_id')

    batch_q = SludgeBatch.query
    if active_pid:
        batch_q = batch_q.filter_by(plant_id=active_pid)
    batches = batch_q.order_by(SludgeBatch.generation_date.desc()).all()
    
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
    ww_q = WastewaterLog.query
    if active_pid:
        ww_q = ww_q.filter_by(plant_id=active_pid)
    ww_logs = ww_q.order_by(WastewaterLog.log_date.desc()).all()
    total_ww_treated_m3 = sum(w.wastewater_treated_m3 for w in ww_logs) if ww_logs else 0.0
    total_wet_sludge_kg = sum(w.wet_sludge_kg for w in ww_logs) if ww_logs else 0.0
    total_dry_solids_kg = sum(w.dry_solids_kg for w in ww_logs) if ww_logs else 0.0
    avg_gen_rate_kg_m3 = (total_wet_sludge_kg / total_ww_treated_m3) if total_ww_treated_m3 > 0 else 0.0

    # Latest Lab Analyses
    lab_q = LabAnalysis.query
    if active_pid:
        lab_q = lab_q.filter_by(plant_id=active_pid)
    recent_lab_tests = lab_q.order_by(LabAnalysis.test_date.desc()).limit(4).all()

    # Outstanding Handling Issues
    iss_q = HandlingIssue.query.filter(HandlingIssue.status != 'Resolved')
    if active_pid:
        iss_q = iss_q.filter_by(plant_id=active_pid)
    outstanding_issues = iss_q.order_by(HandlingIssue.reported_at.desc()).limit(5).all()

    # Recommendations Metrics
    rec_q = RecommendationRecord.query
    if active_pid:
        rec_q = rec_q.filter_by(plant_id=active_pid)
    recommendations_list = rec_q.order_by(RecommendationRecord.created_at.desc()).all()
    recommendations_count = len(recommendations_list)
    latest_recommendation = recommendations_list[0] if recommendations_list else None

    # Determine most frequently recommended technology
    tech_counts = {}
    for r in recommendations_list:
        tech_counts[r.top_technology_name] = tech_counts.get(r.top_technology_name, 0) + 1
    most_frequent_tech = max(tech_counts, key=tech_counts.get) if tech_counts else "Awaiting Runs"

    technologies_list = TreatmentTechnology.query.all()

    # Volume Simulator Metrics
    sim_q = SimulationRecord.query
    if active_pid:
        sim_q = sim_q.filter_by(plant_id=active_pid)
    simulations_list = sim_q.order_by(SimulationRecord.created_at.desc()).all()
    simulations_count = len(simulations_list)
    latest_simulation = simulations_list[0] if simulations_list else None
    avg_mass_reduction = round(sum(s.mass_reduction_pct for s in simulations_list) / simulations_count, 1) if simulations_count else 0.0
    total_sim_water_removed_kg = round(sum(s.water_removed_kg for s in simulations_list), 1) if simulations_count else 0.0

    # Cost Analysis Metrics
    cost_q = CostAnalysisRecord.query
    if active_pid:
        cost_q = cost_q.filter_by(plant_id=active_pid)
    cost_analyses_list = cost_q.order_by(CostAnalysisRecord.created_at.desc()).all()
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

    # Sludge Storage, Inventory & Logistics Metrics
    sa_q = StorageArea.query.filter_by(is_active=True)
    if active_pid:
        sa_q = sa_q.filter_by(plant_id=active_pid)
    storage_areas_list = sa_q.all()
    total_sludge_in_storage = sum(a.current_quantity_kg for a in storage_areas_list)
    active_storage_areas_count = len(storage_areas_list)
    total_storage_cap = sum(a.capacity_kg for a in storage_areas_list)
    storage_capacity_utilization = round((total_sludge_in_storage / total_storage_cap * 100.0), 1) if total_storage_cap > 0 else 0.0

    inv_q = SludgeInventory.query
    if active_pid:
        inv_q = inv_q.filter_by(plant_id=active_pid)
    inventories_list = inv_q.all()
    batches_awaiting_transport = sum(1 for inv in inventories_list if inv.disposal_status in ['Stored', 'Scheduled for Transport'])
    batches_in_transit = sum(1 for inv in inventories_list if inv.disposal_status == 'In Transit')
    batches_awaiting_disposal = sum(1 for inv in inventories_list if inv.disposal_status in ['In Transit', 'Delivered to Facility'] and not inv.disposal_records)

    flagged_insp_q = StorageInspection.query.filter(StorageInspection.status == 'Flagged')
    if active_pid:
        flagged_insp_q = flagged_insp_q.join(StorageArea).filter(StorageArea.plant_id == active_pid)
    unresolved_safety_alerts = (
        flagged_insp_q.count() +
        sum(1 for a in storage_areas_list if a.is_capacity_warning)
    )

    # Regulatory Compliance Metrics
    from app.engine.compliance import evaluate_compliance_status
    compliance_eval = evaluate_compliance_status(plant_id=active_pid)
    outstanding_compliance_tasks = compliance_eval['pending_count'] + compliance_eval['requires_review_count']
    compliance_score_pct = compliance_eval['compliance_score_pct']
    compliance_alerts_count = len(compliance_eval['active_alerts'])

    # AI 7-Day Yield & Yard Days-to-Full Forecast
    ai_forecast = forecast_sludge_and_storage(
        ww_logs,
        storage_areas_list,
        assumed_cake_ds_pct=avg_dryness_pct if avg_dryness_pct >= 18.0 else 32.0
    )

    ref_plant = db.session.get(Plant, active_pid) if active_pid else (plants[0] if plants else None)
    latest_lab_one = recent_lab_tests[0] if recent_lab_tests else None
    ocems_guard = detect_multivariate_ocems_anomalies(ww_logs[:14], ref_plant.industry_type if ref_plant else "Textile")
    h2s_summary = compute_h2s_confined_space_risk(
        ph=latest_lab_one.ph if latest_lab_one else 6.8,
        sulphide_mg_kg=latest_lab_one.sulphide_mg_kg if latest_lab_one else 26.0,
        organic_fraction_pct=latest_lab_one.organic_fraction_pct if latest_lab_one else 52.0,
        moisture_pct=latest_lab_one.moisture_pct if latest_lab_one else 84.0,
        holding_days=5.0,
        is_enclosed_or_pit=True
    )
    avg_daily_ds = round(total_dry_solids_kg / max(1, len(ww_logs)), 1) if ww_logs else 400.0
    circular_economy = evaluate_circular_valorisation_and_carbon_credits(
        daily_dry_solids_kg=avg_daily_ds,
        cake_moisture_pct=round(100.0 - (avg_dryness_pct if avg_dryness_pct > 10 else 30.0), 1),
        calorific_value_kcal_kg=latest_lab_one.calorific_value_kcal_kg if latest_lab_one else 2100.0,
        organic_fraction_pct=latest_lab_one.organic_fraction_pct if latest_lab_one else 50.0,
        is_heavy_metal_hazardous=(hazardous_count > 0)
    )
    nim_status = get_nim_status()

    recent_batches = batches[:5]

    return render_template(
        'dashboard.html',
        ocems_guard=ocems_guard,
        h2s_summary=h2s_summary,
        circular_economy=circular_economy,
        nim_status=nim_status,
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
        # Regulatory Compliance
        outstanding_compliance_tasks=outstanding_compliance_tasks,
        compliance_score_pct=compliance_score_pct,
        compliance_alerts_count=compliance_alerts_count,
        ai_forecast=ai_forecast
    )

@dashboard_bp.route('/api/dashboard/charts')
@login_required
def charts_api():
    active_pid = request.args.get('plant_id', type=int) or session.get('active_plant_id')

    batch_q = SludgeBatch.query
    if active_pid:
        batch_q = batch_q.filter_by(plant_id=active_pid)
    batches = batch_q.all()
    
    # 1. Sludge type breakdown
    type_counts = {}
    for b in batches:
        t = b.sludge_type or 'Other'
        type_counts[t] = type_counts.get(t, 0) + b.initial_volume_m3

    # 2. Dewatering equipment performance
    log_q = DewateringLog.query.join(SludgeBatch)
    if active_pid:
        log_q = log_q.filter(SludgeBatch.plant_id == active_pid)
    logs = log_q.all()
    equip_performance = {}
    equip_counts = {}
    for l in logs:
        eq = l.equipment_type
        equip_performance[eq] = equip_performance.get(eq, 0.0) + l.final_cake_solids_pct
        equip_counts[eq] = equip_counts.get(eq, 0) + 1
    
    equip_avg = {
        k: round(equip_performance[k] / equip_counts[k], 1) for k in equip_performance
    }

    # 3. Wastewater Treatment vs Sludge Generation History (Most Recent 10 records in chronological order)
    ww_q = WastewaterLog.query
    if active_pid:
        ww_q = ww_q.filter_by(plant_id=active_pid)
    latest_ww = ww_q.order_by(WastewaterLog.log_date.desc(), WastewaterLog.id.desc()).limit(10).all()
    ww_records = list(reversed(latest_ww))
    ww_dates = [r.log_date.strftime('%d-%b') for r in ww_records]
    ww_treated = [round(r.wastewater_treated_m3, 1) for r in ww_records]
    sludge_gen_kg = [round(r.wet_sludge_kg, 1) for r in ww_records]
    moisture_trend = [round(r.moisture_pct, 1) for r in ww_records]

    sa_q = StorageArea.query.filter_by(is_active=True)
    if active_pid:
        sa_q = sa_q.filter_by(plant_id=active_pid)
    forecast = forecast_sludge_and_storage(ww_records, sa_q.all())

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
        },
        'forecast_7d': forecast['forecast_days']
    })
