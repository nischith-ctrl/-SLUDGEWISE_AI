"""
SLUDGEWISE AI – Field Worker Vision & Voice Guardian + Grounded NIM Copilot Routes
"""

from datetime import date
from flask import Blueprint, render_template, request, jsonify, session
from flask_login import login_required, current_user

from app.models import (
    db, Plant, SludgeBatch, LabAnalysis, WastewaterLog, DewateringLog,
    StorageArea, TransportRecord, DisposalRecord, HandlingIssue,
    RecommendationRecord, SimulationRecord, CostAnalysisRecord,
    ComplianceChecklistItem, GapAnalysisAssessment, get_system_setting
)
from app.engine.worker_guardian import (
    FIELD_PRESET_SCENES,
    generate_preset_field_image_data_url,
    analyze_field_worker_inspection,
)
from app.engine.sludge_copilot import (
    build_comprehensive_sludge_context,
    ask_sludgewise_copilot,
)
from app.engine.predictive_brain import (
    compute_h2s_confined_space_risk,
    detect_multivariate_ocems_anomalies,
    evaluate_circular_valorisation_and_carbon_credits,
)
from app.engine.nvidia_nim import get_nim_status

worker_guardian_bp = Blueprint("worker_guardian", __name__, url_prefix="/worker-assist")


def _build_plant_live_snapshot(plant) -> dict:
    if not plant:
        return {"plant_name": "Enterprise Multi-Plant View"}
    batches = SludgeBatch.query.filter_by(plant_id=plant.id).order_by(SludgeBatch.generation_date.desc()).all()
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first()
    ww_logs = WastewaterLog.query.filter_by(plant_id=plant.id).order_by(WastewaterLog.log_date.desc()).limit(14).all()
    areas = StorageArea.query.filter_by(plant_id=plant.id, is_active=True).all()

    tot_cap = sum(a.capacity_kg for a in areas)
    tot_cur = sum(a.current_quantity_kg for a in areas)
    util = round((tot_cur / tot_cap) * 100.0, 1) if tot_cap > 0 else 0.0
    avg_ds = round(sum(w.dry_solids_kg for w in ww_logs) / max(1, len(ww_logs)), 1) if ww_logs else 380.0

    h2s = compute_h2s_confined_space_risk(
        ph=latest_lab.ph if latest_lab else 6.9,
        sulphide_mg_kg=latest_lab.sulphide_mg_kg if latest_lab else 24.0,
        organic_fraction_pct=latest_lab.organic_fraction_pct if latest_lab else 52.0,
        moisture_pct=latest_lab.moisture_pct if latest_lab else 84.0,
        holding_days=6.0,
        is_enclosed_or_pit=True
    )
    ocems = detect_multivariate_ocems_anomalies(ww_logs, plant.industry_type)
    circ = evaluate_circular_valorisation_and_carbon_credits(
        daily_dry_solids_kg=avg_ds,
        cake_moisture_pct=70.0,
        calorific_value_kcal_kg=latest_lab.calorific_value_kcal_kg if latest_lab else 2100.0,
        organic_fraction_pct=latest_lab.organic_fraction_pct if latest_lab else 50.0,
        is_heavy_metal_hazardous=bool(latest_lab and not latest_lab.is_compliant)
    )

    return {
        "plant_id": plant.id,
        "plant_name": plant.name,
        "industry_type": plant.industry_type,
        "batches_count": len(batches),
        "hazardous_batches": sum(1 for b in batches if "Hazardous" in (b.hazardous_class or "")),
        "yard_utilization_pct": util,
        "stored_sludge_kg": round(tot_cur, 0),
        "yard_capacity_kg": round(tot_cap, 0),
        "latest_ph": latest_lab.ph if latest_lab else 7.1,
        "latest_sulphide_mg_kg": latest_lab.sulphide_mg_kg if latest_lab else 22.0,
        "latest_cr_mg_kg": latest_lab.chromium_cr if latest_lab else 14.0,
        "peak_h2s_ppm": h2s["disturbed_burst_h2s_ppm"],
        "ptw_status": h2s["ptw_status"],
        "ocems_integrity_pct": ocems["ocems_integrity_score_pct"],
        "ocems_anomalies_count": len(ocems["anomalies"]),
        "recommended_circular_route": circ["recommended_circular_route"],
        "avoided_tco2e_yr": circ["avoided_tco2e_yr"],
        "ccts_credit_inr_yr": circ["india_ccts_carbon_credit_inr_yr"],
    }


@worker_guardian_bp.route("/", methods=["GET"])
@login_required
def index():
    plants = Plant.query.all()
    active_pid = request.args.get("plant_id", type=int) or session.get("active_plant_id")
    plant = db.session.get(Plant, active_pid) if active_pid else (current_user.plant or (plants[0] if plants else None))
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first() if plant else None
    areas = StorageArea.query.filter_by(plant_id=plant.id, is_active=True).all() if plant else []

    initial_h2s = compute_h2s_confined_space_risk(
        ph=latest_lab.ph if latest_lab else 6.2,
        sulphide_mg_kg=latest_lab.sulphide_mg_kg if latest_lab else 38.0,
        organic_fraction_pct=latest_lab.organic_fraction_pct if latest_lab else 58.0,
        moisture_pct=88.0,
        holding_days=6.0,
        is_enclosed_or_pit=True,
        forced_ventilation_on=False
    )

    return render_template(
        "worker_guardian/index.html",
        plants=plants,
        plant=plant,
        latest_lab=latest_lab,
        storage_areas=areas,
        presets=FIELD_PRESET_SCENES,
        initial_preview=generate_preset_field_image_data_url("sump_septic_h2s"),
        initial_h2s=initial_h2s,
        nim_status=get_nim_status(),
    )


@worker_guardian_bp.route("/api/inspect", methods=["POST"])
@login_required
def api_inspect():
    active_pid = session.get("active_plant_id")
    plant = db.session.get(Plant, active_pid) if active_pid else (current_user.plant or Plant.query.first())
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first() if plant else None

    image_input = None
    if "image_file" in request.files and request.files["image_file"].filename:
        image_input = request.files["image_file"].read()
        data = request.form.to_dict()
    else:
        data = request.get_json(silent=True) or request.form.to_dict()
        image_input = data.get("image_data_url") or None

    preset_key = data.get("preset_key", "sump_septic_h2s")
    p_meta = FIELD_PRESET_SCENES.get(preset_key, FIELD_PRESET_SCENES["sump_septic_h2s"])

    def _to_bool(val, default=False):
        if val is None:
            return default
        if isinstance(val, bool):
            return val
        return str(val).lower() in ("1", "true", "yes", "on")

    ctx = {
        "ph": float(data.get("ph") or p_meta["default_ph"]),
        "sulphide_mg_kg": float(data.get("sulphide_mg_kg") or (latest_lab.sulphide_mg_kg if latest_lab and not data.get("preset_key") else p_meta["default_sulphide_mg_kg"])),
        "organic_fraction_pct": float(data.get("organic_fraction_pct") or p_meta["default_vss_pct"]),
        "holding_days": float(data.get("holding_days") or p_meta["default_holding_days"]),
        "ambient_temp_c": float(data.get("ambient_temp_c") or 32.0),
        "is_enclosed": _to_bool(data.get("is_enclosed"), p_meta["is_enclosed"]),
        "forced_ventilation_on": _to_bool(data.get("forced_ventilation_on"), False),
        "is_hazardous_metals": bool(latest_lab and not latest_lab.is_compliant),
        "location_tag": data.get("location_tag") or p_meta["location_tag"],
    }

    res = analyze_field_worker_inspection(
        image_input=image_input,
        preset_key=preset_key,
        inspection_mode=data.get("inspection_mode", p_meta["mode"]),
        plant_context=ctx,
        worker_question=data.get("worker_question", "")
    )
    return jsonify(res)


@worker_guardian_bp.route("/api/h2s-simulate", methods=["POST"])
@login_required
def api_h2s_simulate():
    data = request.get_json(silent=True) or {}
    res = compute_h2s_confined_space_risk(
        ph=float(data.get("ph", 6.2)),
        sulphide_mg_kg=float(data.get("sulphide_mg_kg", 38.0)),
        organic_fraction_pct=float(data.get("organic_fraction_pct", 58.0)),
        moisture_pct=float(data.get("moisture_pct", 86.0)),
        holding_days=float(data.get("holding_days", 6.0)),
        ambient_temp_c=float(data.get("ambient_temp_c", 32.0)),
        is_enclosed_or_pit=bool(data.get("is_enclosed", True)),
        forced_ventilation_on=bool(data.get("forced_ventilation_on", False)),
    )
    return jsonify(res)


@worker_guardian_bp.route("/api/pin-hazard", methods=["POST"])
@login_required
def api_pin_hazard():
    """Logs a real HandlingIssue from the Field Worker Guardian so it lights up in SCADA & 3D Twin."""
    data = request.get_json(silent=True) or {}
    active_pid = session.get("active_plant_id")
    plant = db.session.get(Plant, int(active_pid)) if active_pid else (current_user.plant or Plant.query.first())
    if not plant:
        return jsonify({"error": "No active facility found"}), 400

    stage = data.get("process_stage", "Dewatering")
    issue_type = data.get("issue_type", "Field Vision Hazard & H2S Alert")
    severity = data.get("severity", "Critical")
    desc = data.get("description", "Logged by Floor Operator via NVIDIA NIM Vision Guardian.")
    actions = data.get("suggested_actions", "Purge sump with forced blower, verify SCBA, and adjust conditioning.")

    issue = HandlingIssue(
        plant_id=plant.id,
        process_stage=stage,
        issue_type=issue_type[:95],
        severity=severity,
        priority=severity,
        description=desc,
        operational_impact="Active 3D Digital Twin Field Hazard Beacon",
        possible_causes="Detected via Multimodal Vision & H2S pKa Kinetics",
        suggested_actions=actions,
        status="Open",
        reported_by=f"{current_user.full_name} (Field Vision HUD)"
    )
    db.session.add(issue)
    db.session.commit()

    return jsonify({
        "success": True,
        "issue_id": issue.id,
        "message": f"Hazard Beacon #{issue.id} pinned to {plant.name} 3D Digital Twin & Handling Register!"
    })


@worker_guardian_bp.route("/api/copilot", methods=["POST"])
@login_required
def api_copilot():
    data = request.get_json(silent=True) or {}
    active_pid = data.get("plant_id") or session.get("active_plant_id")
    plant = db.session.get(Plant, int(active_pid)) if active_pid else (current_user.plant or Plant.query.first())
    question = data.get("question", "")
    history = data.get("history") if isinstance(data.get("history"), list) else []
    current_path = str(data.get("current_path") or "")

    db_models = {
        "Plant": Plant,
        "WastewaterLog": WastewaterLog,
        "SludgeBatch": SludgeBatch,
        "LabAnalysis": LabAnalysis,
        "DewateringLog": DewateringLog,
        "StorageArea": StorageArea,
        "TransportRecord": TransportRecord,
        "DisposalRecord": DisposalRecord,
        "HandlingIssue": HandlingIssue,
        "RecommendationRecord": RecommendationRecord,
        "SimulationRecord": SimulationRecord,
        "CostAnalysisRecord": CostAnalysisRecord,
        "ComplianceChecklistItem": ComplianceChecklistItem,
        "GapAnalysisAssessment": GapAnalysisAssessment,
        "get_system_setting": get_system_setting,
    }
    snap = build_comprehensive_sludge_context(plant, db_models, question=question, current_path=current_path)
    res = ask_sludgewise_copilot(question, plant=plant, db_snapshot=snap, history=history, current_path=current_path)
    return jsonify(res)
