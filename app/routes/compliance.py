"""
SLUDGEWISE AI – Regulatory Compliance Management Routes
Industrial Environmental Protection & SPCB/CPCB Regulatory Management
"""

import os
import uuid
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, jsonify, session
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app.models import (
    db, Plant, SludgeBatch, ComplianceRule, ComplianceChecklistItem,
    ComplianceAuditLog, UploadedDocument
)
from app.engine.compliance import (
    evaluate_compliance_status, seed_compliance_framework, update_checklist_item
)

compliance_bp = Blueprint('compliance', __name__, url_prefix='/compliance')


@compliance_bp.route('/', methods=['GET'])
@login_required
def index():
    """
    Dedicated Compliance Dashboard:
    - Overview of compliance posture (score %, completed, pending, overdue, missing docs)
    - Active alerts summary
    - Upcoming review dates
    - Recent compliance activity audit trail
    """
    raw_pid = request.args.get('plant_id')
    selected_plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))
    plants = Plant.query.all()
    
    # Ensure baseline statutory rules exist
    seed_compliance_framework(selected_plant_id)

    status_data = evaluate_compliance_status(selected_plant_id)
    recent_audits = ComplianceAuditLog.query.order_by(ComplianceAuditLog.timestamp.desc()).limit(10).all()
    framework_rules = ComplianceRule.query.all()

    return render_template(
        'compliance/index.html',
        plants=plants,
        selected_plant_id=selected_plant_id,
        metrics=status_data,
        active_alerts=status_data['active_alerts'],
        recent_audits=recent_audits,
        framework_rules=framework_rules
    )


@compliance_bp.route('/checklist', methods=['GET'])
@login_required
def checklist():
    """
    Full editable compliance checklist register:
    - Sludge Characterisation
    - Storage and Handling
    - Transportation
    - Disposal
    """
    category_filter = request.args.get('category')
    status_filter = request.args.get('status')
    raw_pid = request.args.get('plant_id')
    plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))

    query = ComplianceChecklistItem.query
    if category_filter:
        query = query.filter(ComplianceChecklistItem.category == category_filter)
    if status_filter:
        query = query.filter(ComplianceChecklistItem.status == status_filter)
    if plant_id:
        query = query.filter(ComplianceChecklistItem.plant_id == plant_id)

    items = query.order_by(ComplianceChecklistItem.due_date.asc()).all()
    plants = Plant.query.all()

    return render_template(
        'compliance/checklist.html',
        items=items,
        plants=plants,
        category_filter=category_filter,
        status_filter=status_filter,
        selected_plant_id=plant_id
    )


@compliance_bp.route('/checklist/<int:item_id>/update', methods=['POST'])
@login_required
def checklist_update(item_id):
    """
    Updates status, remarks, review date, and evidence for a compliance checklist item.
    """
    new_status = request.form.get('status', 'Pending')
    remarks = request.form.get('remarks', '').strip()
    evidence_notes = request.form.get('evidence_notes', '').strip()
    review_date_str = request.form.get('review_date')
    
    review_date = None
    if review_date_str:
        try:
            review_date = datetime.strptime(review_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass

    # Handle optional evidence document upload
    evidence_doc_id = None
    evidence_file = request.files.get('evidence_file')
    if evidence_file and evidence_file.filename != '':
        filename = secure_filename(evidence_file.filename)
        ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
        allowed = current_app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'png', 'jpg', 'jpeg', 'xlsx', 'csv', 'txt'})
        if ext not in allowed:
            flash("Invalid evidence file type. Allowed formats: PDF, PNG, JPG, XLSX, CSV, TXT.", "danger")
            return redirect(request.referrer or url_for('compliance.checklist'))
        upload_folder = current_app.config.get('UPLOAD_FOLDER', os.path.join(current_app.root_path, 'static', 'uploads', 'reports'))
        os.makedirs(upload_folder, exist_ok=True)
        stored_filename = f"EVID_{uuid.uuid4().hex[:8]}_{filename}"
        file_path = os.path.join(upload_folder, stored_filename)
        evidence_file.save(file_path)

        doc = UploadedDocument(
            document_type='Compliance Evidence Document',
            original_filename=filename,
            stored_filename=stored_filename,
            file_size_bytes=os.path.getsize(file_path),
            uploaded_by=current_user.full_name
        )
        db.session.add(doc)
        db.session.flush()
        evidence_doc_id = doc.id

    res = update_checklist_item(
        item_id=item_id,
        status=new_status,
        user_name=current_user.full_name,
        remarks=remarks,
        evidence_notes=evidence_notes,
        evidence_doc_id=evidence_doc_id,
        review_date=review_date
    )

    if 'error' in res:
        flash(res['error'], "danger")
    else:
        flash(res['message'], "success")

    return redirect(request.referrer or url_for('compliance.checklist'))


@compliance_bp.route('/checklist/new', methods=['GET', 'POST'])
@login_required
def checklist_new():
    """
    Adds a new site-specific or custom statutory checklist item.
    """
    if request.method == 'POST':
        plant_id = request.form.get('plant_id', type=int)
        category = request.form.get('category')
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        assigned_user = request.form.get('assigned_user', 'Environmental Safety Officer').strip()
        due_date_str = request.form.get('due_date')

        if not all([plant_id, category, title, description]):
            flash("All mandatory fields (Plant, Category, Title, Description) must be provided.", "danger")
            return redirect(url_for('compliance.checklist_new'))

        due_date = None
        if due_date_str:
            try:
                due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass

        item = ComplianceChecklistItem(
            plant_id=plant_id,
            category=category,
            title=title,
            description=description,
            assigned_user=assigned_user,
            due_date=due_date,
            status='Pending',
            created_by=current_user.full_name
        )
        db.session.add(item)
        db.session.flush()

        # Audit Log
        audit = ComplianceAuditLog(
            item_id=item.id,
            action='Created',
            previous_status=None,
            new_status='Pending',
            changed_by=current_user.full_name,
            remarks=f"Custom compliance task created by {current_user.full_name}."
        )
        db.session.add(audit)
        db.session.commit()

        flash(f'Compliance obligation "{title}" successfully registered.', "success")
        return redirect(url_for('compliance.checklist'))

    plants = Plant.query.all()
    return render_template('compliance/checklist_new.html', plants=plants)


@compliance_bp.route('/framework', methods=['GET'])
@login_required
def framework_list():
    """
    Regulatory Framework Library:
    - CPCB Guidelines
    - KSPCB Consent Order Requirements
    - Environment (Protection) Act, 1986
    - Hazardous and Other Wastes Rules, 2016 (HOWM)
    Clearly distinguishes general references vs site-specific vs verified evidence vs 'Verification Required'.
    """
    framework_filter = request.args.get('framework')
    query = ComplianceRule.query
    if framework_filter:
        query = query.filter(ComplianceRule.framework == framework_filter)

    rules = query.order_by(ComplianceRule.is_site_specific.asc(), ComplianceRule.rule_code.asc()).all()
    frameworks = db.session.query(ComplianceRule.framework).distinct().all()
    framework_names = [f[0] for f in frameworks]

    return render_template(
        'compliance/framework.html',
        rules=rules,
        framework_names=framework_names,
        selected_framework=framework_filter
    )


@compliance_bp.route('/framework/<int:rule_id>/edit', methods=['GET', 'POST'])
@login_required
def framework_edit(rule_id):
    """
    Allows Environmental Officers and Admins to configure site-specific requirements
    and update rules marked as 'Verification Required'.
    """
    rule = db.session.get(ComplianceRule, rule_id)
    if not rule:
        flash("Regulatory rule not found.", "danger")
        return redirect(url_for('compliance.framework_list'))

    if request.method == 'POST':
        if current_user.role not in ['Admin', 'Plant Engineer', 'EHS Officer']:
            flash("Permission Denied: Only EHS Officers, Plant Engineers, and Admins can update statutory rules.", "danger")
            return redirect(url_for('compliance.framework_list'))
        rule.verification_status = request.form.get('verification_status', 'Verified')
        rule.user_configured_requirement = request.form.get('user_configured_requirement', '').strip()
        rule.official_reference_document = request.form.get('official_reference_document', '').strip()
        db.session.commit()

        flash(f'Statutory reference "{rule.title}" updated successfully.', "success")
        return redirect(url_for('compliance.framework_list'))

    return render_template('compliance/framework_edit.html', rule=rule)


@compliance_bp.route('/alerts', methods=['GET'])
@login_required
def alerts_center():
    """
    Dedicated compliance alerts hub showing missing documents, unverified authorisations,
    overdue inspections, and active storage safety hazards.
    """
    status_data = evaluate_compliance_status()
    return render_template(
        'compliance/alerts.html',
        alerts=status_data['active_alerts'],
        critical_count=status_data['critical_alerts_count'],
        high_count=status_data['high_alerts_count'],
        medium_count=status_data['medium_alerts_count']
    )
