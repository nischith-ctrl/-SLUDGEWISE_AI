"""
SLUDGEWISE AI – AI Process Optimizer & Multi-Stage Train Synthesis Routes
"""

from datetime import date
from flask import Blueprint, render_template, request, jsonify, session
from flask_login import login_required, current_user

from app.models import db, Plant, SludgeBatch, LabAnalysis, WastewaterLog, StorageArea, get_system_setting
from app.engine.ai_optimizer import (
    get_trained_polymer_models,
    optimize_polymer_conditioning,
    optimize_treatment_trains,
    forecast_sludge_and_storage,
    parse_lab_certificate_text,
    extract_text_from_uploaded_bytes,
    SAMPLE_NABL_CERTIFICATES
)

ai_optimizer_bp = Blueprint('ai_optimizer', __name__, url_prefix='/ai-optimizer')


@ai_optimizer_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    active_pid = request.args.get('plant_id', type=int) or session.get('active_plant_id')
    plant = db.session.get(Plant, active_pid) if active_pid else (current_user.plant or (plants[0] if plants else None))

    batches = SludgeBatch.query.filter_by(plant_id=plant.id).order_by(SludgeBatch.generation_date.desc()).all() if plant else []
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first() if plant else None
    ww_logs = WastewaterLog.query.filter_by(plant_id=plant.id).order_by(WastewaterLog.log_date.asc()).all() if plant else []
    storage_areas = StorageArea.query.filter_by(plant_id=plant.id, is_active=True).all() if plant else []

    avg_daily_wet = round(sum(l.wet_sludge_kg for l in ww_logs[-7:]) / len(ww_logs[-7:]), 0) if ww_logs else 10000.0
    default_tariff = get_system_setting('DEFAULT_ELECTRICITY_TARIFF', 8.50, float)

    initial_poly_params = {
        'daily_wet_sludge_kg': avg_daily_wet,
        'feed_ts_pct': latest_lab.total_solids_pct if (latest_lab and latest_lab.total_solids_pct <= 10.0) else 3.5,
        'ph': latest_lab.ph if latest_lab else 7.2,
        'oil_grease_mg_kg': latest_lab.oil_grease_mg_kg if latest_lab else 110.0,
        'organic_fraction_pct': latest_lab.organic_fraction_pct if latest_lab else 48.0,
        'svi_ml_g': 125.0,
        'equipment_type': 'Filter Press',
        'current_polymer_dose_kg_t_ds': 7.5,
        'polymer_price_inr_kg': 185.0,
        'disposal_cost_inr_kg': 1.60
    }
    poly_result = optimize_polymer_conditioning(initial_poly_params)

    initial_train_params = {
        'daily_wet_sludge_kg': avg_daily_wet,
        'initial_moisture_pct': 96.5,
        'available_land_m2': 250.0,
        'calorific_value_kcal_kg': latest_lab.calorific_value_kcal_kg if latest_lab else 2100.0,
        'has_waste_heat': True,
        'electricity_tariff': default_tariff,
        'polymer_cost_kg': 180.0,
        'disposal_cost_kg': 2.20
    }
    train_result = optimize_treatment_trains(initial_train_params)
    forecast_result = forecast_sludge_and_storage(ww_logs, storage_areas)

    return render_template(
        'ai_optimizer/index.html',
        plants=plants,
        plant=plant,
        batches=batches,
        latest_lab=latest_lab,
        poly_result=poly_result,
        train_result=train_result,
        forecast_result=forecast_result,
        sample_certs=SAMPLE_NABL_CERTIFICATES,
        default_tariff=default_tariff
    )


@ai_optimizer_bp.route('/api/polymer-optimize', methods=['POST'])
@login_required
def api_polymer_optimize():
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        res = optimize_polymer_conditioning(payload)
        return jsonify(res)
    except Exception as exc:
        return jsonify({'error': f'ML optimization failed: {exc}'}), 400


@ai_optimizer_bp.route('/api/train-optimize', methods=['POST'])
@login_required
def api_train_optimize():
    payload = request.get_json(silent=True) or request.form.to_dict()
    if isinstance(payload.get('has_waste_heat'), str):
        payload['has_waste_heat'] = payload['has_waste_heat'].lower() in ('true', '1', 'yes', 'on')
    try:
        res = optimize_treatment_trains(payload)
        return jsonify(res)
    except Exception as exc:
        return jsonify({'error': f'Train synthesis failed: {exc}'}), 400


@ai_optimizer_bp.route('/api/parse-lab-report', methods=['POST'])
@login_required
def api_parse_lab_report():
    raw_text = ''
    if 'file' in request.files and request.files['file'].filename:
        up = request.files['file']
        raw_bytes = up.read()
        raw_text = extract_text_from_uploaded_bytes(raw_bytes, up.filename)
    else:
        data = request.get_json(silent=True) or request.form.to_dict()
        preset_key = data.get('preset_key')
        if preset_key and preset_key in SAMPLE_NABL_CERTIFICATES:
            raw_text = SAMPLE_NABL_CERTIFICATES[preset_key]['raw_text']
        else:
            raw_text = data.get('raw_text', '')

    result = parse_lab_certificate_text(raw_text)
    if 'error' in result:
        return jsonify(result), 400
    result['raw_preview'] = raw_text[:600]
    return jsonify(result)


@ai_optimizer_bp.route('/api/simulate-anomaly', methods=['POST'])
@login_required
def api_simulate_anomaly():
    """Injects a realistic high-TSS production batch dump telemetry event for live SCADA demonstration."""
    data = request.get_json(silent=True) or request.form.to_dict()
    plant_id = data.get('plant_id') or session.get('active_plant_id')
    plant = db.session.get(Plant, int(plant_id)) if plant_id else (current_user.plant or Plant.query.first())
    if not plant:
        return jsonify({'error': 'No facility configured.'}), 400

    spike_log = WastewaterLog(
        plant_id=plant.id,
        log_date=date.today(),
        wastewater_treated_m3=2650.0,
        wet_sludge_kg=23850.0,  # 9.0 kg/m3 spike (>2.5x normal baseline)
        moisture_pct=96.4,
        treatment_line='Flash Coagulation + Emergency Surge Clarifier',
        operator_notes='[SCADA Telemetry Spike] Upstream reactive dye-bath dump & coagulant surge detected.'
    )
    spike_log.calculate_metrics()
    db.session.add(spike_log)
    db.session.commit()

    return jsonify({
        'success': True,
        'log_id': spike_log.id,
        'plant_name': plant.name,
        'generation_rate_kg_m3': spike_log.sludge_generation_rate_kg_m3,
        'wet_sludge_kg': spike_log.wet_sludge_kg,
        'dry_solids_kg': spike_log.dry_solids_kg,
        'message': f"Logged surge event ({spike_log.wet_sludge_kg:,.0f} kg wet sludge, {spike_log.sludge_generation_rate_kg_m3} kg/m³) for {plant.name}."
    })


@ai_optimizer_bp.route('/api/recalibrate', methods=['POST'])
@login_required
def api_recalibrate():
    """Fuses live SQLAlchemy DewateringLog plant observations with the benchmark dataset and recalibrates Conformal Quantile GBDT."""
    bundle = get_trained_polymer_models(force_recalibrate=True)
    return jsonify({
        'success': True,
        'metrics': bundle['metrics'],
        'message': f"Recalibrated Hybrid Conformal GBDT ({bundle['metrics']['training_samples']} train + {bundle['metrics']['plant_logs_fused']} live plant logs; R²={bundle['metrics']['r2_cake_ds']})."
    })
