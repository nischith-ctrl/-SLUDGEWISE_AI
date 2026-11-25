from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_required, current_user
from app.models import db, Plant, WastewaterLog, StorageArea
from app.engine.diagnostics import calculate_generation_metrics, analyze_sludge_generation
from app.engine.lifecycle import create_batch_with_inventory

generation_bp = Blueprint('generation', __name__, url_prefix='/generation')

@generation_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    raw_pid = request.args.get('plant_id')
    selected_plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')

    query = WastewaterLog.query

    if selected_plant_id:
        query = query.filter(WastewaterLog.plant_id == selected_plant_id)
    
    start_date = None
    end_date = None
    if start_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            query = query.filter(WastewaterLog.log_date >= start_date)
        except ValueError:
            pass

    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
            query = query.filter(WastewaterLog.log_date <= end_date)
        except ValueError:
            pass

    logs = query.order_by(WastewaterLog.log_date.desc()).all()

    # Aggregate Metrics & Analytics
    analysis = analyze_sludge_generation(logs)
    stats = analysis['overall_stats']

    return render_template(
        'generation/list.html',
        logs=logs,
        plants=plants,
        selected_plant_id=selected_plant_id,
        start_date_str=start_date_str or '',
        end_date_str=end_date_str or '',
        total_wastewater_m3=stats['total_wastewater_m3'],
        total_wet_sludge_kg=stats['total_wet_sludge_kg'],
        total_dry_solids_kg=stats['total_dry_solids_kg'],
        total_water_kg=stats['total_water_kg'],
        avg_gen_rate=stats['avg_gen_rate'],
        avg_moisture=stats['avg_moisture'],
        analysis=analysis
    )

@generation_bp.route('/analysis', methods=['GET'])
@login_required
def analysis_view():
    plants = Plant.query.all()
    raw_pid = request.args.get('plant_id')
    selected_plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))
    custom_threshold = request.args.get('threshold', type=float)

    query = WastewaterLog.query
    if selected_plant_id:
        query = query.filter(WastewaterLog.plant_id == selected_plant_id)

    logs = query.order_by(WastewaterLog.log_date.asc()).all()
    analysis = analyze_sludge_generation(logs, custom_threshold=custom_threshold)

    return render_template(
        'generation/analysis.html',
        plants=plants,
        selected_plant_id=selected_plant_id,
        custom_threshold=custom_threshold or analysis['overall_stats']['anomaly_threshold'],
        analysis=analysis,
        stats=analysis['overall_stats'],
        comparisons=analysis['period_comparisons'],
        anomalies=analysis['anomalies'],
        weekly_records=analysis['weekly_records'],
        monthly_records=analysis['monthly_records']
    )

@generation_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    plants = Plant.query.all()
    default_plant = current_user.plant or (plants[0] if plants else None)

    if request.method == 'POST':
        try:
            plant_id = int(request.form.get('plant_id'))
            log_date_str = request.form.get('log_date')
            log_date = datetime.strptime(log_date_str, '%Y-%m-%d').date() if log_date_str else date.today()
            
            wastewater_treated_m3 = float(request.form.get('wastewater_treated_m3', 0.0))
            wet_sludge_kg = float(request.form.get('wet_sludge_kg', 0.0))
            moisture_pct = float(request.form.get('moisture_pct', 0.0))
            treatment_line = request.form.get('treatment_line', 'Primary Physicochemical + Biological MBBR')
            operator_notes = request.form.get('operator_notes', '').strip()

            if wastewater_treated_m3 <= 0 or wet_sludge_kg < 0:
                flash("Wastewater treated must be greater than zero and wet sludge cannot be negative.", "danger")
                return render_template('generation/form.html', plants=plants, default_plant=default_plant)

            if not (0.0 <= moisture_pct <= 100.0):
                flash("Moisture percentage must be between 0.0% and 100.0%.", "danger")
                return render_template('generation/form.html', plants=plants, default_plant=default_plant)

            new_log = WastewaterLog(
                plant_id=plant_id,
                log_date=log_date,
                wastewater_treated_m3=wastewater_treated_m3,
                wet_sludge_kg=wet_sludge_kg,
                moisture_pct=moisture_pct,
                treatment_line=treatment_line,
                operator_notes=operator_notes
            )
            new_log.calculate_metrics()

            db.session.add(new_log)
            db.session.commit()

            flash(
                f"Generation record for {log_date} logged successfully! "
                f"Generation rate: {new_log.sludge_generation_rate_kg_m3} kg/m³, "
                f"Dry Solids: {new_log.dry_solids_kg} kg.",
                "success"
            )
            return redirect(url_for('generation.index'))
        except Exception as e:
            db.session.rollback()
            flash(f"Error logging record: {str(e)}", "danger")

    return render_template('generation/form.html', plants=plants, default_plant=default_plant, log=None)

@generation_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    log = db.session.get(WastewaterLog, id)
    if not log:
        flash("Generation record not found.", "danger")
        return redirect(url_for('generation.index'))

    plants = Plant.query.all()

    if request.method == 'POST':
        try:
            log.plant_id = int(request.form.get('plant_id'))
            log_date_str = request.form.get('log_date')
            if log_date_str:
                log.log_date = datetime.strptime(log_date_str, '%Y-%m-%d').date()
            
            log.wastewater_treated_m3 = float(request.form.get('wastewater_treated_m3', 0.0))
            log.wet_sludge_kg = float(request.form.get('wet_sludge_kg', 0.0))
            log.moisture_pct = float(request.form.get('moisture_pct', 0.0))
            log.treatment_line = request.form.get('treatment_line', 'Primary Physicochemical + Biological MBBR')
            log.operator_notes = request.form.get('operator_notes', '').strip()

            log.calculate_metrics()
            db.session.commit()

            flash(f"Wastewater log #{log.id} successfully updated with recalculated solids balance.", "success")
            return redirect(url_for('generation.index'))
        except Exception as e:
            db.session.rollback()
            flash(f"Update failed: {str(e)}", "danger")

    return render_template('generation/form.html', plants=plants, default_plant=log.plant, log=log)

@generation_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    log = db.session.get(WastewaterLog, id)
    if not log:
        flash("Record not found.", "danger")
        return redirect(url_for('generation.index'))

    log_date = log.log_date
    db.session.delete(log)
    db.session.commit()
    flash(f"Wastewater generation record for {log_date} deleted.", "info")
    return redirect(url_for('generation.index'))

@generation_bp.route('/api/compute', methods=['POST'])
@login_required
def compute_api():
    """Live interactive calculation for frontend input changes."""
    data = request.get_json() or {}
    ww = data.get('wastewater_treated_m3') if data.get('wastewater_treated_m3') is not None else data.get('wastewater_m3')
    metrics = calculate_generation_metrics(
        ww,
        data.get('wet_sludge_kg'),
        data.get('moisture_pct')
    )
    return jsonify(metrics)


@generation_bp.route('/promote-batch/<int:id>', methods=['POST'])
@login_required
def promote_to_batch(id):
    """Promotes a daily WastewaterLog into a tracked SludgeBatch + DewateringLog + SludgeInventory."""
    log = db.session.get(WastewaterLog, id)
    if not log:
        flash("Wastewater generation log not found.", "danger")
        return redirect(url_for('generation.index'))

    init_solids_pct = round(max(0.5, 100.0 - (log.moisture_pct or 96.5)), 2)
    cake_solids_pct = float(request.form.get('cake_solids_pct', 32.0) or 32.0)
    sludge_type = request.form.get('sludge_type', 'Primary Chemical Sludge')
    est_vol_m3 = round(max(0.5, log.wet_sludge_kg / 1020.0), 2)

    # Pick an active storage bay for this plant with enough free capacity if available
    target_bay = StorageArea.query.filter_by(plant_id=log.plant_id, is_active=True).first()
    est_cake_kg = log.dry_solids_kg / (cake_solids_pct / 100.0)
    bay_id = target_bay.id if (target_bay and target_bay.available_capacity_kg >= est_cake_kg) else None

    res = create_batch_with_inventory(
        plant_id=log.plant_id,
        sludge_type=sludge_type,
        initial_volume_m3=est_vol_m3,
        initial_solids_pct=init_solids_pct,
        cake_solids_pct=cake_solids_pct,
        storage_area_id=bay_id,
        operator_name=current_user.full_name,
        generation_date=log.log_date,
        notes=f"Promoted from Wastewater Generation Log #{log.id} ({log.log_date})"
    )

    if 'error' in res:
        flash(res['error'], "danger")
        return redirect(url_for('generation.index'))

    flash(res['message'], "success")
    return redirect(url_for('lifecycle.batch_lifecycle', batch_id=res['batch_id']))

