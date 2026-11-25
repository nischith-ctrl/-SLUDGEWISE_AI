import json
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_required, current_user
from app.models import (
    db, Plant, SludgeBatch, TreatmentTechnology, 
    RecommendationRecord, TechnologyScore
)
from app.engine.recommendations import (
    TREATMENT_TECHNOLOGIES_CATALOG,
    DEFAULT_CRITERIA_WEIGHTS,
    CRITERIA_LABELS,
    calculate_sludge_mass_balance,
    evaluate_treatment_technologies
)

recommendations_bp = Blueprint('recommendations', __name__, url_prefix='/recommendations')

@recommendations_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    active_pid = session.get('active_plant_id')
    batches_q = SludgeBatch.query
    hist_q = RecommendationRecord.query
    if active_pid:
        batches_q = batches_q.filter_by(plant_id=active_pid)
        hist_q = hist_q.filter_by(plant_id=active_pid)
    batches = batches_q.order_by(SludgeBatch.generation_date.desc()).all()
    history = hist_q.order_by(RecommendationRecord.created_at.desc()).all()
    technologies = TreatmentTechnology.query.all()

    default_plant = (db.session.get(Plant, active_pid) if active_pid else None) or current_user.plant or (plants[0] if plants else None)

    return render_template(
        'recommendations/index.html',
        plants=plants,
        batches=batches,
        history=history,
        technologies=technologies,
        tech_catalog=TREATMENT_TECHNOLOGIES_CATALOG,
        default_plant=default_plant,
        default_weights=DEFAULT_CRITERIA_WEIGHTS,
        criteria_labels=CRITERIA_LABELS,
        evaluation_result=None,
        mass_balance=None,
        form_params=None
    )

@recommendations_bp.route('/generate', methods=['POST'])
@login_required
def generate():
    plants = Plant.query.all()
    batches = SludgeBatch.query.order_by(SludgeBatch.generation_date.desc()).all()
    history = RecommendationRecord.query.order_by(RecommendationRecord.created_at.desc()).all()
    technologies = TreatmentTechnology.query.all()

    try:
        plant_id = int(request.form.get('plant_id'))
        batch_id_raw = request.form.get('batch_id')
        batch_id = int(batch_id_raw) if batch_id_raw and batch_id_raw != '' else None

        sludge_type = request.form.get('sludge_type', 'Combined Sludge')
        current_moisture_pct = float(request.form.get('current_moisture_pct', 96.0))
        daily_sludge_kg = float(request.form.get('daily_sludge_kg', 5000.0))
        desired_solids_pct = float(request.form.get('desired_solids_pct', 30.0))

        available_land = request.form.get('available_land', 'Moderate (50-200 m²)')
        electricity_availability = request.form.get('electricity_availability', 'Standard 3-Phase Grid')
        budget_category = request.form.get('budget_category', 'Balanced CapEx/OpEx')
        operational_mode = request.form.get('operational_mode', 'Continuous 24/7 Automated')
        handling_difficulty = request.form.get('handling_difficulty', 'Standard')

        save_record = True if request.form.get('save_record') == 'yes' else False

        # 1. Engineering Mass Balance
        mass_balance = calculate_sludge_mass_balance(
            wet_sludge_kg=daily_sludge_kg,
            current_moisture_pct=current_moisture_pct,
            desired_solids_pct=desired_solids_pct
        )

        if not mass_balance:
            flash("Invalid input values. Please check sludge mass, moisture, and target solids.", "danger")
            return redirect(url_for('recommendations.index'))

        # Optional Engineer Custom Weights for 10 criteria
        custom_weights = {}
        for crit in DEFAULT_CRITERIA_WEIGHTS.keys():
            val = request.form.get(f'weight_{crit}')
            if val is not None and val != '':
                try:
                    custom_weights[crit] = float(val)
                except ValueError:
                    pass

        # 2. Multi-Criteria Evaluation & Ranking
        eval_params = {
            'sludge_type': sludge_type,
            'current_moisture_pct': current_moisture_pct,
            'daily_sludge_kg': daily_sludge_kg,
            'desired_solids_pct': desired_solids_pct,
            'available_land': available_land,
            'electricity_availability': electricity_availability,
            'budget_category': budget_category,
            'operational_mode': operational_mode,
            'handling_difficulty': handling_difficulty
        }
        if custom_weights:
            eval_params['weights'] = custom_weights

        evaluation_result = evaluate_treatment_technologies(eval_params)

        # 3. Optional Database Persistence
        saved_record_id = None
        if save_record:
            rec_record = RecommendationRecord(
                plant_id=plant_id,
                batch_id=batch_id,
                created_by_id=current_user.id,
                sludge_type=sludge_type,
                current_moisture_pct=current_moisture_pct,
                current_solids_pct=mass_balance['current_solids_pct'],
                daily_sludge_kg=daily_sludge_kg,
                desired_solids_pct=desired_solids_pct,
                available_land=available_land,
                electricity_availability=electricity_availability,
                budget_category=budget_category,
                operational_mode=operational_mode,
                handling_difficulty=handling_difficulty,
                weights_json=json.dumps(evaluation_result.get('weights_used', {})),
                dry_solids_kg=mass_balance['dry_solids_kg'],
                initial_water_kg=mass_balance['initial_water_kg'],
                final_sludge_kg=mass_balance['final_sludge_kg'],
                water_removed_kg=mass_balance['water_removed_kg'],
                volume_reduction_pct=mass_balance['volume_reduction_pct'],
                top_technology_name=evaluation_result['top_technology'],
                top_suitability_score=evaluation_result['top_score'],
                summary_notes=evaluation_result['summary']
            )
            db.session.add(rec_record)
            db.session.flush()

            # Save scores for each of the 7 technologies
            for item in evaluation_result['ranked_technologies']:
                tech_db = TreatmentTechnology.query.filter_by(name=item['name']).first()
                tech_score = TechnologyScore(
                    recommendation_id=rec_record.id,
                    technology_id=tech_db.id if tech_db else None,
                    technology_name=item['name'],
                    suitability_score=item['score'],
                    rank=item['rank'],
                    is_recommended=item['is_recommended'],
                    feasibility_status=item['feasibility_status'],
                    criterion_scores_json=json.dumps(item.get('criterion_scores', {})),
                    reasons="\n".join(item['reasons']),
                    limitations="\n".join(item['limitations'])
                )
                db.session.add(tech_score)

            db.session.commit()
            saved_record_id = rec_record.id
            flash(
                f"Treatment recommendation generated & archived successfully! "
                f"Top Technology: {evaluation_result['top_technology']} ({evaluation_result['top_score']}% Suitability)",
                "success"
            )

        return render_template(
            'recommendations/index.html',
            plants=plants,
            batches=batches,
            history=history,
            technologies=technologies,
            tech_catalog=TREATMENT_TECHNOLOGIES_CATALOG,
            default_plant=db.session.get(Plant, plant_id),
            default_weights=evaluation_result.get('weights_used', DEFAULT_CRITERIA_WEIGHTS),
            criteria_labels=CRITERIA_LABELS,
            evaluation_result=evaluation_result,
            mass_balance=mass_balance,
            form_params=eval_params,
            saved_record_id=saved_record_id
        )

    except Exception as e:
        db.session.rollback()
        flash(f"Error generating recommendation: {str(e)}", "danger")
        return redirect(url_for('recommendations.index'))

@recommendations_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    record = db.session.get(RecommendationRecord, id)
    if not record:
        flash("Recommendation record not found.", "danger")
        return redirect(url_for('recommendations.index'))

    weights = json.loads(record.weights_json) if record.weights_json else DEFAULT_CRITERIA_WEIGHTS

    scores_data = []
    for sc in record.scores:
        c_scores = json.loads(sc.criterion_scores_json) if sc.criterion_scores_json else {}
        scores_data.append({
            'score_obj': sc,
            'criterion_scores': c_scores
        })

    return render_template(
        'recommendations/detail.html',
        record=record,
        weights=weights,
        criteria_labels=CRITERIA_LABELS,
        scores_data=scores_data,
        tech_catalog=TREATMENT_TECHNOLOGIES_CATALOG
    )

@recommendations_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    record = db.session.get(RecommendationRecord, id)
    if not record:
        flash("Record not found.", "danger")
        return redirect(url_for('recommendations.index'))

    db.session.delete(record)
    db.session.commit()
    flash(f"Recommendation run #{id} deleted.", "info")
    return redirect(url_for('recommendations.index'))

@recommendations_bp.route('/api/batch-data/<int:batch_id>', methods=['GET'])
@login_required
def batch_data_api(batch_id):
    batch = db.session.get(SludgeBatch, batch_id)
    if not batch:
        return jsonify({'error': 'Batch not found'}), 404

    # Estimated wet sludge mass based on volume and approximate density 1020 kg/m³
    estimated_mass_kg = round(batch.initial_volume_m3 * 1020.0, 1)
    current_solids = batch.initial_solids_pct or 3.0
    current_moisture = round(100.0 - current_solids, 1)

    return jsonify({
        'batch_code': batch.batch_code,
        'plant_id': batch.plant_id,
        'plant_name': batch.plant.name,
        'sludge_type': batch.sludge_type,
        'initial_volume_m3': batch.initial_volume_m3,
        'daily_sludge_kg': estimated_mass_kg,
        'current_solids_pct': current_solids,
        'current_moisture_pct': current_moisture,
        'ph': batch.ph
    })
