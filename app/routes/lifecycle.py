import os
import io
import uuid
from datetime import datetime, date, timedelta, timezone
from werkzeug.utils import secure_filename
from flask import (
    Blueprint, render_template, request, redirect, url_for, flash, 
    jsonify, current_app, send_from_directory, send_file, session
)
from flask_login import login_required, current_user
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from app.models import (
    db, Plant, SludgeBatch, StorageArea, SludgeInventory, 
    StorageAssignment, StorageInspection, TransportRecord, 
    TransportStatusHistory, DisposalRecord, UploadedDocument
)
from app.engine.lifecycle import (
    assign_batch_to_storage,
    transfer_sludge_between_areas,
    record_storage_inspection,
    validate_and_dispatch_transport,
    update_transport_status,
    record_final_disposal_confirmation,
    get_batch_lifecycle_timeline,
    create_batch_with_inventory,
    DISPOSAL_METHODS,
    STORAGE_TYPES,
    VALID_TRANSPORT_TRANSITIONS
)

lifecycle_bp = Blueprint('lifecycle', __name__, url_prefix='/lifecycle')


def allowed_file(filename):
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in current_app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'png', 'jpg', 'jpeg', 'xlsx', 'csv', 'txt'})


def save_uploaded_file(file_obj, doc_type, batch_id=None, inspection_id=None, transport_id=None, disposal_id=None):
    """Securely uploads and saves an audit document."""
    if not file_obj or file_obj.filename == '':
        return None

    if not allowed_file(file_obj.filename):
        return None

    orig_name = secure_filename(file_obj.filename)
    unique_suffix = uuid.uuid4().hex[:8]
    stored_name = f"{unique_suffix}_{orig_name}"
    upload_dir = current_app.config.get('UPLOAD_FOLDER', os.path.join(current_app.root_path, 'static', 'uploads', 'reports'))
    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(upload_dir, stored_name)
    file_obj.save(file_path)

    file_size = os.path.getsize(file_path)
    mime_type = file_obj.mimetype or 'application/pdf'

    doc = UploadedDocument(
        document_type=doc_type,
        original_filename=orig_name,
        stored_filename=stored_name,
        file_size_bytes=file_size,
        mime_type=mime_type,
        uploaded_by=current_user.full_name,
        uploaded_at=datetime.now(timezone.utc),
        batch_id=batch_id,
        inspection_id=inspection_id,
        transport_record_id=transport_id,
        disposal_record_id=disposal_id
    )
    db.session.add(doc)
    db.session.flush()

    return stored_name


# ---------------- 1. Lifecycle Overview Dashboard ----------------

@lifecycle_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    raw_pid = request.args.get('plant_id')
    active_pid = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))

    sa_q = StorageArea.query
    inv_q = SludgeInventory.query
    tr_q = TransportRecord.query.join(SludgeBatch)
    disp_q = DisposalRecord.query.join(SludgeBatch)
    insp_q = StorageInspection.query.join(StorageArea)

    if active_pid:
        sa_q = sa_q.filter(StorageArea.plant_id == active_pid)
        inv_q = inv_q.filter(SludgeInventory.plant_id == active_pid)
        tr_q = tr_q.filter(SludgeBatch.plant_id == active_pid)
        disp_q = disp_q.filter(SludgeBatch.plant_id == active_pid)
        insp_q = insp_q.filter(StorageArea.plant_id == active_pid)

    storage_areas = sa_q.order_by(StorageArea.area_code).all()
    inventories = inv_q.all()
    transports = tr_q.order_by(TransportRecord.dispatch_date.desc()).all()
    disposals = disp_q.order_by(DisposalRecord.receipt_date.desc()).all()
    inspections = insp_q.order_by(StorageInspection.inspection_date.desc()).all()

    # Storage metrics
    total_capacity = sum(a.capacity_kg for a in storage_areas)
    total_stored = sum(a.current_quantity_kg for a in storage_areas)
    overall_utilization = round((total_stored / total_capacity * 100.0), 1) if total_capacity > 0 else 0.0

    # Safety Alerts
    capacity_alerts = [a for a in storage_areas if a.is_capacity_warning]
    unresolved_inspections = [i for i in inspections if i.status == 'Flagged' or i.has_safety_flags]
    
    # Overdue inspection check (> 7 days since last inspection)
    overdue_areas = []
    today = date.today()
    for a in storage_areas:
        last_insp = a.latest_inspection
        if not last_insp or (today - last_insp.inspection_date).days > 7:
            overdue_areas.append(a)

    # Status counts
    batches_in_storage = sum(1 for inv in inventories if inv.storage_status == 'In Storage')
    batches_awaiting_transport = sum(1 for inv in inventories if inv.disposal_status in ['Stored', 'Scheduled for Transport'])
    batches_in_transit = sum(1 for inv in inventories if inv.disposal_status == 'In Transit')
    batches_disposed = sum(1 for inv in inventories if 'Disposed' in inv.disposal_status)

    return render_template(
        'lifecycle/index.html',
        plants=plants,
        storage_areas=storage_areas,
        inventories=inventories,
        transports=transports,
        disposals=disposals,
        inspections=inspections,
        total_capacity=total_capacity,
        total_stored=total_stored,
        overall_utilization=overall_utilization,
        capacity_alerts=capacity_alerts,
        unresolved_inspections=unresolved_inspections,
        overdue_areas=overdue_areas,
        batches_in_storage=batches_in_storage,
        batches_awaiting_transport=batches_awaiting_transport,
        batches_in_transit=batches_in_transit,
        batches_disposed=batches_disposed
    )


# ---------------- 2. Storage Areas Management ----------------

@lifecycle_bp.route('/storage', methods=['GET'])
@login_required
def storage_list():
    plants = Plant.query.all()
    raw_pid = request.args.get('plant_id')
    selected_plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))
    
    query = StorageArea.query
    if selected_plant_id:
        query = query.filter_by(plant_id=selected_plant_id)
    
    areas = query.order_by(StorageArea.area_code).all()
    batches = SludgeBatch.query.order_by(SludgeBatch.generation_date.desc()).all()
    inventories = SludgeInventory.query.filter(SludgeInventory.storage_status != 'Disposed').all()

    return render_template(
        'lifecycle/storage_list.html',
        areas=areas,
        plants=plants,
        selected_plant_id=selected_plant_id,
        batches=batches,
        inventories=inventories,
        storage_types=STORAGE_TYPES
    )


@lifecycle_bp.route('/storage/new', methods=['GET', 'POST'])
@login_required
def storage_new():
    if request.method == 'GET':
        return redirect(url_for('lifecycle.storage_list'))

    if current_user.role not in ['Admin', 'Plant Engineer']:
        flash("Permission Denied: Only Admins and Plant Engineers can create storage areas.", "danger")
        return redirect(url_for('lifecycle.storage_list'))

    try:
        plant_id = int(request.form.get('plant_id'))
        area_code = request.form.get('area_code', '').strip().upper()
        name = request.form.get('name', '').strip()
        location = request.form.get('location', '').strip()
        storage_type = request.form.get('storage_type', 'Covered Hazardous Shed')
        capacity_kg = float(request.form.get('capacity_kg', 50000.0))
        warning_pct = float(request.form.get('warning_threshold_pct', 85.0))
        operator = request.form.get('responsible_operator', current_user.full_name).strip()

        if capacity_kg <= 0:
            flash("Capacity must be strictly positive (> 0 kg).", "danger")
            return redirect(url_for('lifecycle.storage_list'))

        existing = StorageArea.query.filter_by(area_code=area_code).first()
        if existing:
            flash(f"Storage area code {area_code} already exists. Please choose a unique code.", "warning")
            return redirect(url_for('lifecycle.storage_list'))

        area = StorageArea(
            plant_id=plant_id,
            area_code=area_code,
            name=name,
            location=location,
            storage_type=storage_type,
            capacity_kg=capacity_kg,
            current_quantity_kg=0.0,
            storage_condition='Good',
            responsible_operator=operator,
            warning_threshold_pct=warning_pct,
            created_at=datetime.now(timezone.utc)
        )
        db.session.add(area)
        db.session.commit()
        flash(f"Storage Area '{name}' ({area_code}) created successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error creating storage area: {str(e)}", "danger")

    return redirect(url_for('lifecycle.storage_list'))


@lifecycle_bp.route('/storage/<int:id>', methods=['GET'])
@login_required
def storage_detail(id):
    area = db.session.get(StorageArea, id)
    if not area:
        flash("Storage area not found.", "danger")
        return redirect(url_for('lifecycle.storage_list'))

    assignments = StorageAssignment.query.filter_by(storage_area_id=area.id).order_by(StorageAssignment.created_at.desc()).all()
    inspections = StorageInspection.query.filter_by(storage_area_id=area.id).order_by(StorageInspection.inspection_date.desc()).all()
    active_inventories = SludgeInventory.query.filter_by(current_storage_area_id=area.id).all()
    other_areas = StorageArea.query.filter(StorageArea.id != area.id, StorageArea.is_active == True).all()

    return render_template(
        'lifecycle/storage_detail.html',
        area=area,
        assignments=assignments,
        inspections=inspections,
        active_inventories=active_inventories,
        other_areas=other_areas
    )


@lifecycle_bp.route('/storage/<int:id>/edit', methods=['POST'])
@login_required
def storage_edit(id):
    if current_user.role not in ['Admin', 'Plant Engineer']:
        flash("Permission Denied: Only Admins and Plant Engineers can edit storage areas.", "danger")
        return redirect(url_for('lifecycle.storage_detail', id=id))

    area = db.session.get(StorageArea, id)
    if not area:
        flash("Storage area not found.", "danger")
        return redirect(url_for('lifecycle.storage_list'))

    try:
        area.name = request.form.get('name', area.name).strip()
        area.location = request.form.get('location', area.location).strip()
        area.storage_type = request.form.get('storage_type', area.storage_type)
        area.storage_condition = request.form.get('storage_condition', area.storage_condition)
        area.responsible_operator = request.form.get('responsible_operator', area.responsible_operator).strip()
        new_cap = float(request.form.get('capacity_kg', area.capacity_kg))

        if new_cap < area.current_quantity_kg:
            flash(f"Cannot reduce capacity to {new_cap:,.1f} kg because {area.current_quantity_kg:,.1f} kg is currently stored.", "danger")
            return redirect(url_for('lifecycle.storage_detail', id=id))

        area.capacity_kg = new_cap
        area.warning_threshold_pct = float(request.form.get('warning_threshold_pct', area.warning_threshold_pct))
        db.session.commit()
        flash(f"Storage area {area.area_code} updated successfully.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error updating storage area: {str(e)}", "danger")

    return redirect(url_for('lifecycle.storage_detail', id=id))


@lifecycle_bp.route('/storage/assign', methods=['POST'])
@login_required
def storage_assign():
    inventory_id = int(request.form.get('inventory_id'))
    storage_area_id = int(request.form.get('storage_area_id'))
    quantity_kg = float(request.form.get('quantity_kg', 0.0))
    notes = request.form.get('notes', '').strip()

    res = assign_batch_to_storage(
        inventory_id=inventory_id,
        storage_area_id=storage_area_id,
        quantity_kg=quantity_kg,
        operator_name=current_user.full_name,
        notes=notes
    )

    if 'error' in res:
        flash(res['error'], "danger")
    else:
        flash(res['message'], "success")

    return redirect(request.referrer or url_for('lifecycle.storage_list'))


@lifecycle_bp.route('/storage/transfer', methods=['POST'])
@login_required
def storage_transfer():
    inventory_id = int(request.form.get('inventory_id'))
    target_area_id = int(request.form.get('target_area_id'))
    quantity_kg = float(request.form.get('quantity_kg', 0.0))
    notes = request.form.get('notes', '').strip()

    res = transfer_sludge_between_areas(
        inventory_id=inventory_id,
        target_area_id=target_area_id,
        quantity_kg=quantity_kg,
        operator_name=current_user.full_name,
        notes=notes
    )

    if 'error' in res:
        flash(res['error'], "danger")
    else:
        flash(res['message'], "success")

    return redirect(request.referrer or url_for('lifecycle.storage_list'))


# ---------------- 3. Safety Inspections ----------------

@lifecycle_bp.route('/inspection/new', methods=['GET', 'POST'])
@login_required
def inspection_new():
    storage_areas = StorageArea.query.filter_by(is_active=True).all()

    if request.method == 'POST':
        try:
            storage_area_id = int(request.form.get('storage_area_id'))
            inspector_name = request.form.get('inspector_name', current_user.full_name).strip()
            severity = request.form.get('severity', 'Low')
            observations = request.form.get('observations', '').strip()
            corrective = request.form.get('corrective_action', '').strip()

            checklist = {
                'leakage_spillage': True if request.form.get('leakage_spillage') == 'yes' else False,
                'leachate_accumulation': True if request.form.get('leachate_accumulation') == 'yes' else False,
                'unusual_odour': True if request.form.get('unusual_odour') == 'yes' else False,
                'damaged_containers': True if request.form.get('damaged_containers') == 'yes' else False,
                'improper_labelling': True if request.form.get('improper_labelling') == 'yes' else False,
                'overflow_risk': True if request.form.get('overflow_risk') == 'yes' else False,
                'poor_ventilation': True if request.form.get('poor_ventilation') == 'yes' else False,
                'housekeeping_condition': request.form.get('housekeeping_condition', 'Good')
            }

            res = record_storage_inspection(
                storage_area_id=storage_area_id,
                inspector_name=inspector_name,
                checklist=checklist,
                severity=severity,
                observations=observations,
                corrective_action=corrective
            )

            if 'error' in res:
                flash(res['error'], "danger")
                return redirect(url_for('lifecycle.inspection_new'))

            # Handle optional inspection report upload
            if 'report_file' in request.files:
                file_obj = request.files['report_file']
                if file_obj and file_obj.filename != '':
                    save_uploaded_file(
                        file_obj=file_obj,
                        doc_type='Inspection Report',
                        inspection_id=res['inspection_id']
                    )

            if res['has_safety_flags']:
                flash(f"Storage Inspection logged with SAFETY ALERTS: Status flagged as '{res['status']}'. Corrective action required.", "warning")
            else:
                flash("Storage Safety Inspection completed successfully. All parameters normal (Pass).", "success")

            return redirect(url_for('lifecycle.storage_detail', id=storage_area_id))

        except Exception as e:
            db.session.rollback()
            flash(f"Error logging inspection: {str(e)}", "danger")

    selected_area_id = request.args.get('area_id', type=int)
    return render_template('lifecycle/inspection_form.html', storage_areas=storage_areas, selected_area_id=selected_area_id)


@lifecycle_bp.route('/inspection/<int:id>/resolve', methods=['POST'])
@login_required
def inspection_resolve(id):
    inspection = db.session.get(StorageInspection, id)
    if not inspection:
        flash("Inspection not found.", "danger")
        return redirect(url_for('lifecycle.index'))

    resolution_notes = request.form.get('resolution_notes', 'Corrective action implemented. Resolved.').strip()
    inspection.status = 'Resolved'
    inspection.resolved_at = datetime.now(timezone.utc)
    if inspection.corrective_action:
        inspection.corrective_action += f"\n[Resolution {datetime.now().strftime('%d-%b-%Y')} by {current_user.full_name}]: {resolution_notes}"
    else:
        inspection.corrective_action = resolution_notes

    # If no other flagged inspections in this area, return condition to Good
    remaining_flagged = StorageInspection.query.filter(
        StorageInspection.storage_area_id == inspection.storage_area_id,
        StorageInspection.status == 'Flagged',
        StorageInspection.id != inspection.id
    ).count()

    if remaining_flagged == 0:
        inspection.storage_area.storage_condition = 'Good'

    db.session.commit()
    flash(f"Inspection #{id} marked as Resolved.", "success")
    return redirect(request.referrer or url_for('lifecycle.storage_detail', id=inspection.storage_area_id))


# ---------------- 4. Sludge Inventory Management ----------------

@lifecycle_bp.route('/batch/create', methods=['POST'])
@login_required
def batch_create():
    """Registers a new SludgeBatch + DewateringLog + SludgeInventory + optional StorageAssignment."""
    try:
        plant_id = int(request.form.get('plant_id') or (current_user.plant_id or Plant.query.first().id))
        sludge_type = request.form.get('sludge_type', 'Primary Chemical Sludge').strip()
        initial_volume_m3 = float(request.form.get('initial_volume_m3', 25.0))
        initial_solids_pct = float(request.form.get('initial_solids_pct', 3.5))
        cake_solids_pct = float(request.form.get('cake_solids_pct', 32.0))
        ph = float(request.form.get('ph', 7.2))
        hazardous_class = request.form.get('hazardous_class', 'Under Evaluation').strip()
        equipment_type = request.form.get('equipment_type', 'Plate & Frame Filter Press').strip()
        batch_code = request.form.get('batch_code', '').strip() or None
        notes = request.form.get('notes', '').strip() or None
        area_raw = request.form.get('storage_area_id')
        storage_area_id = int(area_raw) if area_raw and str(area_raw).strip() != '' else None
        wet_mass_raw = request.form.get('wet_cake_mass_kg')
        wet_cake_mass_kg = float(wet_mass_raw) if wet_mass_raw and str(wet_mass_raw).strip() != '' else None

        res = create_batch_with_inventory(
            plant_id=plant_id,
            sludge_type=sludge_type,
            initial_volume_m3=initial_volume_m3,
            initial_solids_pct=initial_solids_pct,
            cake_solids_pct=cake_solids_pct,
            wet_cake_mass_kg=wet_cake_mass_kg,
            ph=ph,
            hazardous_class=hazardous_class,
            storage_area_id=storage_area_id,
            equipment_type=equipment_type,
            operator_name=current_user.full_name,
            batch_code=batch_code,
            notes=notes
        )
        if 'error' in res:
            flash(res['error'], "danger")
        else:
            flash(res['message'], "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Failed to register sludge batch: {e}", "danger")

    return redirect(request.referrer or url_for('lifecycle.inventory_list'))


@lifecycle_bp.route('/inventory', methods=['GET'])
@login_required
def inventory_list():
    plants = Plant.query.all()
    storage_areas = StorageArea.query.filter_by(is_active=True).all()

    # Filters
    raw_pid = request.args.get('plant_id')
    selected_plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))
    sludge_type = request.args.get('sludge_type')
    storage_status = request.args.get('storage_status')
    disposal_status = request.args.get('disposal_status')
    location_id = request.args.get('storage_area_id', type=int)
    search_query = request.args.get('q', '').strip()

    query = SludgeInventory.query.join(SludgeBatch)

    if selected_plant_id:
        query = query.filter(SludgeInventory.plant_id == selected_plant_id)
    if sludge_type:
        query = query.filter(SludgeBatch.sludge_type == sludge_type)
    if storage_status:
        query = query.filter(SludgeInventory.storage_status == storage_status)
    if disposal_status:
        query = query.filter(SludgeInventory.disposal_status.like(f"%{disposal_status}%"))
    if location_id:
        query = query.filter(SludgeInventory.current_storage_area_id == location_id)
    if search_query:
        query = query.filter(
            (SludgeBatch.batch_code.ilike(f"%{search_query}%")) | 
            (SludgeBatch.hazardous_class.ilike(f"%{search_query}%"))
        )

    inventories = query.order_by(SludgeBatch.generation_date.desc()).all()

    total_wet_mass = sum(i.wet_mass_kg for i in inventories)
    total_dry_solids = sum(i.dry_solids_kg for i in inventories)

    return render_template(
        'lifecycle/inventory_list.html',
        inventories=inventories,
        plants=plants,
        storage_areas=storage_areas,
        total_wet_mass=total_wet_mass,
        total_dry_solids=total_dry_solids,
        selected_plant_id=selected_plant_id,
        sludge_type=sludge_type,
        storage_status=storage_status,
        disposal_status=disposal_status,
        location_id=location_id,
        search_query=search_query
    )


# ---------------- 5. Transportation Management ----------------

@lifecycle_bp.route('/transport', methods=['GET'])
@login_required
def transport_list():
    status_filter = request.args.get('status')
    query = TransportRecord.query

    if status_filter:
        query = query.filter(TransportRecord.current_status == status_filter)

    transports = query.order_by(TransportRecord.dispatch_date.desc()).all()
    inventories_ready = SludgeInventory.query.filter(
        SludgeInventory.storage_status == 'In Storage',
        SludgeInventory.disposal_status.in_(['Stored', 'Scheduled for Transport'])
    ).all()

    return render_template(
        'lifecycle/transport_list.html',
        transports=transports,
        inventories_ready=inventories_ready,
        status_filter=status_filter,
        transitions=VALID_TRANSPORT_TRANSITIONS
    )


@lifecycle_bp.route('/transport/new', methods=['GET', 'POST'])
@login_required
def transport_new():
    inventories = SludgeInventory.query.filter(
        SludgeInventory.storage_status == 'In Storage',
        SludgeInventory.disposal_status.in_(['Stored', 'Scheduled for Transport'])
    ).all()

    if request.method == 'POST':
        try:
            inventory_id = int(request.form.get('inventory_id'))
            
            form_data = {
                'transport_quantity_kg': request.form.get('transport_quantity_kg'),
                'transporter_name': request.form.get('transporter_name'),
                'vehicle_registration': request.form.get('vehicle_registration'),
                'driver_name': request.form.get('driver_name'),
                'driver_contact': request.form.get('driver_contact'),
                'destination_facility': request.form.get('destination_facility'),
                'authorisation_details': request.form.get('authorisation_details'),
                'notes': request.form.get('notes')
            }

            # Optional manifest file upload
            manifest_file = request.files.get('manifest_file')
            if manifest_file and manifest_file.filename != '':
                manifest_filename = save_uploaded_file(manifest_file, 'Transport Manifest')
                form_data['manifest_filename'] = manifest_filename

            res = validate_and_dispatch_transport(
                inventory_id=inventory_id,
                form_data=form_data,
                user_name=current_user.full_name
            )

            if 'error' in res:
                flash(res['error'], "danger")
                return redirect(url_for('lifecycle.transport_new'))

            flash(f"Transport dispatch #{res['tracking_number']} successfully generated. Batch is now In Transit.", "success")
            return redirect(url_for('lifecycle.transport_detail', id=res['transport_id']))

        except Exception as e:
            db.session.rollback()
            flash(f"Error creating transport record: {str(e)}", "danger")

    selected_inv_id = request.args.get('inventory_id', type=int)
    return render_template('lifecycle/transport_form.html', inventories=inventories, selected_inv_id=selected_inv_id)


@lifecycle_bp.route('/transport/<int:id>', methods=['GET'])
@login_required
def transport_detail(id):
    from app.engine.qr_manifest import build_form10_digital_pass
    transport = db.session.get(TransportRecord, id)
    if not transport:
        flash("Transport record not found.", "danger")
        return redirect(url_for('lifecycle.transport_list'))

    allowed_next = VALID_TRANSPORT_TRANSITIONS.get(transport.current_status, [])
    digital_pass = build_form10_digital_pass(transport)

    return render_template(
        'lifecycle/transport_detail.html',
        transport=transport,
        allowed_next=allowed_next,
        digital_pass=digital_pass
    )


@lifecycle_bp.route('/transport/<int:id>/update-status', methods=['POST'])
@login_required
def transport_status_update(id):
    new_status = request.form.get('new_status')
    checkpoint = request.form.get('location_checkpoint', '').strip()
    remarks = request.form.get('remarks', '').strip()

    res = update_transport_status(
        transport_id=id,
        new_status=new_status,
        checkpoint=checkpoint,
        remarks=remarks,
        user_name=current_user.full_name
    )

    if 'error' in res:
        flash(res['error'], "danger")
    else:
        flash(f"Transport status updated to '{new_status}'.", "success")

    return redirect(url_for('lifecycle.transport_detail', id=id))


# ---------------- 6. Final Disposal & Treatment Tracking ----------------

@lifecycle_bp.route('/disposal', methods=['GET'])
@login_required
def disposal_list():
    disposals = DisposalRecord.query.order_by(DisposalRecord.receipt_date.desc()).all()
    transports_in_transit = TransportRecord.query.filter(
        TransportRecord.current_status.in_(['In Transit', 'Dispatched', 'Delivered'])
    ).all()

    return render_template(
        'lifecycle/disposal_list.html',
        disposals=disposals,
        transports_in_transit=transports_in_transit,
        disposal_methods=DISPOSAL_METHODS
    )


@lifecycle_bp.route('/disposal/new', methods=['GET', 'POST'])
@login_required
def disposal_new():
    # Only batches in transit or delivered can be disposed
    eligible_transports = TransportRecord.query.filter(
        TransportRecord.current_status.in_(['In Transit', 'Delivered'])
    ).all()
    
    # Or stored batches that have completed dewatering
    eligible_inventories = SludgeInventory.query.filter(
        SludgeInventory.disposal_status.in_(['In Transit', 'Delivered to Facility', 'Stored'])
    ).all()

    if request.method == 'POST':
        try:
            inventory_id = int(request.form.get('inventory_id'))
            transport_id = request.form.get('transport_record_id')

            form_data = {
                'transport_record_id': transport_id,
                'facility_name': request.form.get('facility_name'),
                'facility_address': request.form.get('facility_address'),
                'facility_authorisation': request.form.get('facility_authorisation'),
                'disposal_method': request.form.get('disposal_method'),
                'quantity_received_kg': request.form.get('quantity_received_kg'),
                'receiving_officer': request.form.get('receiving_officer'),
                'remarks': request.form.get('remarks')
            }

            # Optional file uploads
            weighbridge_file = request.files.get('weighbridge_file')
            if weighbridge_file and weighbridge_file.filename != '':
                wb_name = save_uploaded_file(weighbridge_file, 'Weighbridge Slip')
                form_data['weighbridge_slip_filename'] = wb_name

            cert_file = request.files.get('certificate_file')
            if cert_file and cert_file.filename != '':
                c_name = save_uploaded_file(cert_file, 'Disposal Certificate')
                form_data['certificate_filename'] = c_name

            res = record_final_disposal_confirmation(
                inventory_id=inventory_id,
                form_data=form_data,
                user_name=current_user.full_name
            )

            if 'error' in res:
                flash(res['error'], "danger")
                return redirect(url_for('lifecycle.disposal_new'))

            flash(res['message'], "success")
            return redirect(url_for('lifecycle.disposal_detail', id=res['disposal_id']))

        except Exception as e:
            db.session.rollback()
            flash(f"Error recording disposal: {str(e)}", "danger")

    selected_trans_id = request.args.get('transport_id', type=int)
    selected_inv_id = request.args.get('inventory_id', type=int)

    return render_template(
        'lifecycle/disposal_form.html',
        eligible_transports=eligible_transports,
        eligible_inventories=eligible_inventories,
        disposal_methods=DISPOSAL_METHODS,
        selected_trans_id=selected_trans_id,
        selected_inv_id=selected_inv_id
    )


@lifecycle_bp.route('/disposal/<int:id>', methods=['GET'])
@login_required
def disposal_detail(id):
    disposal = db.session.get(DisposalRecord, id)
    if not disposal:
        flash("Disposal record not found.", "danger")
        return redirect(url_for('lifecycle.disposal_list'))

    return render_template('lifecycle/disposal_detail.html', disposal=disposal)


# ---------------- 7. Lifecycle Visualizer ----------------

@lifecycle_bp.route('/batch/<int:batch_id>', methods=['GET'])
@login_required
def batch_lifecycle(batch_id):
    timeline_data = get_batch_lifecycle_timeline(batch_id)
    if not timeline_data:
        flash("Sludge batch record not found.", "danger")
        return redirect(url_for('lifecycle.index'))

    return render_template(
        'lifecycle/batch_lifecycle.html',
        batch=timeline_data['batch'],
        inventory=timeline_data['inventory'],
        storage_area=timeline_data['storage_area'],
        stages=timeline_data['stages'],
        current_status=timeline_data['current_status']
    )


@lifecycle_bp.route('/batch/<int:batch_id>/print', methods=['GET'])
@login_required
def print_lifecycle_audit(batch_id):
    timeline_data = get_batch_lifecycle_timeline(batch_id)
    if not timeline_data:
        flash("Sludge batch not found.", "danger")
        return redirect(url_for('lifecycle.index'))

    return render_template(
        'lifecycle/print_lifecycle.html',
        batch=timeline_data['batch'],
        inventory=timeline_data['inventory'],
        storage_area=timeline_data['storage_area'],
        stages=timeline_data['stages']
    )


# ---------------- 8. Document Server ----------------

@lifecycle_bp.route('/document/<filename>', methods=['GET'])
@login_required
def serve_document(filename):
    """Securely validates and serves audit files."""
    clean_name = secure_filename(filename)
    upload_dir = current_app.config.get('UPLOAD_FOLDER')
    if upload_dir and os.path.exists(os.path.join(upload_dir, clean_name)):
        return send_from_directory(upload_dir, clean_name, as_attachment=False)
    legacy_dir = current_app.config.get('LEGACY_UPLOAD_FOLDER', os.path.join(current_app.root_path, 'static', 'uploads', 'reports'))
    if legacy_dir and os.path.exists(os.path.join(legacy_dir, clean_name)):
        return send_from_directory(legacy_dir, clean_name, as_attachment=False)

    flash("The requested document could not be found on the server.", "warning")
    return redirect(request.referrer or url_for('lifecycle.index'))


# ---------------- 9. Excel Reports Exports ----------------

@lifecycle_bp.route('/export/inventory-excel', methods=['GET'])
@login_required
def export_inventory_excel():
    inventories = SludgeInventory.query.all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sludge Inventory"

    header_fill = PatternFill(start_color="112233", end_color="112233", fill_type="solid")
    font_header = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    font_regular = Font(name="Segoe UI", size=10)

    headers = [
        "Batch Code", "Plant", "Generation Date", "Sludge Type", "Wet Mass (kg)", 
        "Moisture %", "Dry Solids (kg DS)", "Storage Area", "Storage Status", "Disposal Status"
    ]
    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c_idx, value=h)
        cell.fill = header_fill
        cell.font = font_header
        cell.alignment = Alignment(horizontal='center')

    for r_idx, inv in enumerate(inventories, start=2):
        ws.cell(row=r_idx, column=1, value=inv.batch.batch_code if inv.batch else f"ID #{inv.batch_id}")
        ws.cell(row=r_idx, column=2, value=inv.plant.name)
        ws.cell(row=r_idx, column=3, value=inv.batch.generation_date.strftime('%Y-%m-%d') if inv.batch else "N/A")
        ws.cell(row=r_idx, column=4, value=inv.batch.sludge_type if inv.batch else "N/A")
        ws.cell(row=r_idx, column=5, value=inv.wet_mass_kg)
        ws.cell(row=r_idx, column=6, value=inv.moisture_pct)
        ws.cell(row=r_idx, column=7, value=inv.dry_solids_kg)
        ws.cell(row=r_idx, column=8, value=inv.storage_area.name if inv.storage_area else "Unassigned")
        ws.cell(row=r_idx, column=9, value=inv.storage_status)
        ws.cell(row=r_idx, column=10, value=inv.disposal_status)

        for col in range(1, 11):
            ws.cell(row=r_idx, column=col).font = font_regular

    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 14)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"SLUDGEWISE_Inventory_{datetime.now().strftime('%Y%m%d')}.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
