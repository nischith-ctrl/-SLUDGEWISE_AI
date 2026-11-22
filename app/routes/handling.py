from datetime import datetime, timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app.models import db, Plant, SludgeBatch, HandlingIssue
from app.engine.diagnostics import HANDLING_KNOWLEDGE_BASE, get_diagnostic_recommendation

handling_bp = Blueprint('handling', __name__, url_prefix='/handling')

@handling_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    selected_stage = request.args.get('stage')
    selected_status = request.args.get('status')
    selected_plant_id = request.args.get('plant_id', type=int)

    query = HandlingIssue.query

    if selected_plant_id:
        query = query.filter(HandlingIssue.plant_id == selected_plant_id)
    if selected_stage:
        query = query.filter(HandlingIssue.process_stage == selected_stage)
    if selected_status:
        query = query.filter(HandlingIssue.status == selected_status)

    issues = query.order_by(HandlingIssue.reported_at.desc()).all()

    # Metrics
    open_issues = [i for i in issues if i.status == 'Open']
    in_progress_issues = [i for i in issues if i.status == 'In-Progress']
    resolved_issues = [i for i in issues if i.status == 'Resolved']
    critical_count = sum(1 for i in issues if i.severity == 'Critical' and i.status != 'Resolved')

    stages = ['Thickening', 'Dewatering', 'Drying & Cake Storage']
    batches = SludgeBatch.query.order_by(SludgeBatch.generation_date.desc()).all()

    return render_template(
        'handling/index.html',
        issues=issues,
        open_issues=open_issues,
        in_progress_issues=in_progress_issues,
        resolved_issues=resolved_issues,
        critical_count=critical_count,
        plants=plants,
        batches=batches,
        stages=stages,
        knowledge_base=HANDLING_KNOWLEDGE_BASE,
        selected_stage=selected_stage or '',
        selected_status=selected_status or '',
        selected_plant_id=selected_plant_id
    )

@handling_bp.route('/add', methods=['POST'])
@login_required
def add():
    try:
        plant_id = int(request.form.get('plant_id'))
        batch_id_raw = request.form.get('batch_id')
        batch_id = int(batch_id_raw) if batch_id_raw and batch_id_raw != '' else None

        process_stage = request.form.get('process_stage')
        issue_type = request.form.get('issue_type')
        severity = request.form.get('severity', 'Medium')
        description = request.form.get('description', '').strip()

        # Hybrid Intelligence Suggestions
        rec = get_diagnostic_recommendation(process_stage, issue_type)
        possible_causes = request.form.get('possible_causes', '').strip() or rec['causes']
        suggested_actions = request.form.get('suggested_actions', '').strip() or rec['actions']
        operational_impact = request.form.get('operational_impact', '').strip() or rec.get('operational_impact', '')
        priority = request.form.get('priority', '').strip() or rec.get('priority', severity)

        new_issue = HandlingIssue(
            plant_id=plant_id,
            batch_id=batch_id,
            process_stage=process_stage,
            issue_type=issue_type,
            severity=severity,
            priority=priority,
            description=description,
            operational_impact=operational_impact,
            possible_causes=possible_causes,
            suggested_actions=suggested_actions,
            status='Open',
            reported_by=current_user.full_name
        )

        db.session.add(new_issue)
        db.session.commit()

        flash(
            f"Handling difficulty logged: [{process_stage}] {issue_type}. "
            "Rule-based corrective actions generated.",
            "warning" if severity in ['High', 'Critical'] else "info"
        )
    except Exception as e:
        db.session.rollback()
        flash(f"Error logging handling issue: {str(e)}", "danger")

    return redirect(url_for('handling.index'))

@handling_bp.route('/status/<int:id>', methods=['POST'])
@login_required
def update_status(id):
    issue = db.session.get(HandlingIssue, id)
    if not issue:
        flash("Handling record not found.", "danger")
        return redirect(url_for('handling.index'))

    new_status = request.form.get('status')
    resolution_notes = request.form.get('resolution_notes', '').strip()

    if new_status in ['Open', 'In-Progress', 'Resolved']:
        issue.status = new_status
        if resolution_notes:
            issue.resolution_notes = resolution_notes

        if new_status == 'Resolved':
            issue.resolved_at = datetime.now(timezone.utc)
        
        db.session.commit()
        flash(f"Issue #{issue.id} marked as '{new_status}'.", "success")

    return redirect(url_for('handling.index'))

@handling_bp.route('/api/diagnose', methods=['GET'])
@login_required
def diagnose_api():
    stage = request.args.get('stage', '')
    issue_type = request.args.get('issue_type', '')
    rec = get_diagnostic_recommendation(stage, issue_type)
    return jsonify(rec)
