from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_required, current_user
from app.models import db, Plant, GapAnalysisAssessment, GapAnalysisItem
from app.engine.gap_analysis import create_default_gap_assessment, STANDARD_GAP_AREAS

gap_analysis_bp = Blueprint('gap_analysis', __name__, url_prefix='/gap-analysis')

@gap_analysis_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    raw_pid = request.args.get('plant_id')
    selected_plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))

    # If no assessment exists yet in the database, automatically seed one for the first plant
    existing_count = GapAnalysisAssessment.query.count()
    if existing_count == 0 and plants:
        create_default_gap_assessment(plants[0].id)

    query = GapAnalysisAssessment.query
    if selected_plant_id:
        query = query.filter(GapAnalysisAssessment.plant_id == selected_plant_id)

    assessments = query.order_by(GapAnalysisAssessment.assessment_date.desc(), GapAnalysisAssessment.created_at.desc()).all()

    # Calculate overall stats
    total_assessments = len(assessments)
    avg_score = round(sum(a.overall_score_pct for a in assessments) / total_assessments, 1) if total_assessments > 0 else 0.0
    total_high_priority_gaps = sum(a.high_priority_gaps_count for a in assessments)

    return render_template(
        'gap_analysis/index.html',
        assessments=assessments,
        plants=plants,
        selected_plant_id=selected_plant_id,
        total_assessments=total_assessments,
        avg_score=avg_score,
        total_high_priority_gaps=total_high_priority_gaps
    )

@gap_analysis_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    assessment = db.session.get(GapAnalysisAssessment, id)
    if not assessment:
        flash("Gap analysis assessment not found.", "danger")
        return redirect(url_for('gap_analysis.index'))

    priority_filter = request.args.get('priority')
    status_filter = request.args.get('status')

    items_query = [it for it in assessment.items]
    if priority_filter:
        items_query = [it for it in items_query if it.priority == priority_filter]
    if status_filter:
        items_query = [it for it in items_query if it.compliance_status == status_filter]

    # Stats breakdown
    all_items = assessment.items
    compliant_items = sum(1 for it in all_items if it.compliance_status in ('Compliant', 'Good Practice'))
    partial_items = sum(1 for it in all_items if it.compliance_status in ('Partially Compliant', 'Improvement In Progress'))
    major_gap_items = sum(1 for it in all_items if it.compliance_status in ('Major Gap', 'Not Implemented'))
    total_estimated_cost = sum(it.estimated_cost_inr or 0.0 for it in all_items)

    return render_template(
        'gap_analysis/detail.html',
        assessment=assessment,
        items=items_query,
        priority_filter=priority_filter or '',
        status_filter=status_filter or '',
        compliant_items=compliant_items,
        partial_items=partial_items,
        major_gap_items=major_gap_items,
        total_estimated_cost=total_estimated_cost
    )

@gap_analysis_bp.route('/new', methods=['POST'])
@login_required
def create():
    try:
        plant_id = int(request.form.get('plant_id'))
        title = request.form.get('title', '').strip()
        assessor_name = request.form.get('assessor_name', '').strip() or current_user.full_name

        assessment = create_default_gap_assessment(
            plant_id=plant_id,
            title=title if title else None,
            assessor_name=assessor_name
        )
        if assessment:
            flash(f"Gap Analysis Assessment '{assessment.title}' successfully initialized across all 11 practice domains!", "success")
            return redirect(url_for('gap_analysis.detail', id=assessment.id))
        else:
            flash("Failed to initialize gap analysis assessment.", "danger")
    except Exception as e:
        db.session.rollback()
        flash(f"Error creating assessment: {str(e)}", "danger")

    return redirect(url_for('gap_analysis.index'))

@gap_analysis_bp.route('/item/<int:item_id>/update', methods=['POST'])
@login_required
def update_item(item_id):
    item = db.session.get(GapAnalysisItem, item_id)
    if not item:
        flash("Gap analysis item not found.", "danger")
        return redirect(url_for('gap_analysis.index'))

    try:
        item.existing_condition = request.form.get('existing_condition', '').strip() or item.existing_condition
        item.identified_gap = request.form.get('identified_gap', '').strip() or item.identified_gap
        item.operational_risk = request.form.get('operational_risk', '').strip() or item.operational_risk
        item.recommended_improvement = request.form.get('recommended_improvement', '').strip() or item.recommended_improvement
        item.priority = request.form.get('priority', item.priority)
        item.compliance_status = request.form.get('compliance_status', item.compliance_status)
        item.responsible_person = request.form.get('responsible_person', '').strip() or item.responsible_person
        
        cost_str = request.form.get('estimated_cost_inr')
        if cost_str:
            try:
                item.estimated_cost_inr = float(cost_str)
            except ValueError:
                pass

        target_date_str = request.form.get('target_completion_date')
        if target_date_str:
            try:
                item.target_completion_date = datetime.strptime(target_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass

        # Recalculate summary metrics for parent assessment
        item.assessment.calculate_summary()
        db.session.commit()

        flash(f"Updated '{item.area_title}' assessment and recalculated compliance readiness.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error updating item: {str(e)}", "danger")

    return redirect(url_for('gap_analysis.detail', id=item.assessment_id))

@gap_analysis_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete(id):
    assessment = db.session.get(GapAnalysisAssessment, id)
    if not assessment:
        flash("Assessment not found.", "danger")
        return redirect(url_for('gap_analysis.index'))

    title = assessment.title
    db.session.delete(assessment)
    db.session.commit()
    flash(f"Gap Analysis Assessment '{title}' deleted.", "info")
    return redirect(url_for('gap_analysis.index'))
