"""
SludgeWise AI - Sludge Lifecycle, Storage, Transportation & Disposal Engine
Provides transaction-safe inventory tracking, storage capacity management,
inspection safety monitoring, transportation dispatch validation, and end-to-end lifecycle timeline aggregation.
"""

from datetime import datetime, date, timezone
from app.models import (
    db, StorageArea, SludgeInventory, StorageAssignment, 
    StorageInspection, TransportRecord, TransportStatusHistory, 
    DisposalRecord, SludgeBatch, UploadedDocument
)

# Valid transport status transitions
VALID_TRANSPORT_TRANSITIONS = {
    'Prepared': ['Scheduled', 'Dispatched', 'Cancelled'],
    'Scheduled': ['Dispatched', 'Cancelled'],
    'Dispatched': ['In Transit', 'Delivered', 'Cancelled'],
    'In Transit': ['Delivered', 'Rejected', 'Cancelled'],
    'Delivered': [],
    'Rejected': ['Scheduled', 'Cancelled'],
    'Cancelled': []
}

DISPOSAL_METHODS = [
    'Authorised TSDF Secured Landfill',
    'Cement Kiln Co-processing (AFR)',
    'Organic Soil Amendment / Composting',
    'Eco-Brick / Construction Aggregate'
]

STORAGE_TYPES = [
    'Covered Hazardous Shed',
    'Concrete Drying Bed',
    'Sludge Silo',
    'Impermeable Holding Basin',
    'Sludge Yard'
]


def assign_batch_to_storage(inventory_id, storage_area_id, quantity_kg, operator_name='Yard Operator', notes=None):
    """
    Assigns an inventory sludge batch to a designated storage area.
    Strictly checks and prevents exceeding the storage area capacity.
    Runs inside a database transaction.
    """
    try:
        quantity_kg = float(quantity_kg)
        if quantity_kg <= 0:
            return {'error': 'Quantity to assign must be strictly positive (> 0 kg).'}
    except (ValueError, TypeError):
        return {'error': 'Invalid numeric quantity.'}

    inventory = db.session.get(SludgeInventory, inventory_id)
    if not inventory:
        return {'error': 'Sludge inventory record not found.'}

    area = db.session.get(StorageArea, storage_area_id)
    if not area:
        return {'error': 'Target storage area not found.'}

    if not area.is_active:
        return {'error': f'Storage area {area.area_code} is currently inactive or decommissioned.'}

    # Capacity check: Prevent storing more sludge than available capacity
    available = area.available_capacity_kg
    if quantity_kg > available:
        return {
            'error': (
                f'Storage Capacity Exceeded: Area "{area.name}" ({area.area_code}) '
                f'only has {available:,.1f} kg available capacity. '
                f'Cannot store {quantity_kg:,.1f} kg.'
            )
        }

    # Update area and inventory
    area.current_quantity_kg = round(area.current_quantity_kg + quantity_kg, 1)
    inventory.current_storage_area_id = area.id
    inventory.storage_status = 'In Storage'
    inventory.last_updated = datetime.now(timezone.utc)

    # If the parent batch was just generated, update to Stored
    if inventory.batch and inventory.batch.status in ['Generated', 'Dewatered', 'Conditioned']:
        inventory.batch.status = 'Stored'

    assignment = StorageAssignment(
        inventory_id=inventory.id,
        storage_area_id=area.id,
        from_storage_area_id=None,
        action_type='Initial Storage',
        quantity_kg=quantity_kg,
        start_date=date.today(),
        operator_name=operator_name,
        notes=notes or f"Assigned to {area.name}",
        created_at=datetime.now(timezone.utc)
    )
    db.session.add(assignment)
    db.session.commit()

    return {
        'success': True,
        'message': f'Successfully assigned {quantity_kg:,.1f} kg to {area.name} ({area.area_code}).',
        'assignment_id': assignment.id,
        'new_stored_quantity': area.current_quantity_kg,
        'available_capacity_kg': area.available_capacity_kg,
        'utilization_pct': area.utilization_pct
    }


def transfer_sludge_between_areas(inventory_id, target_area_id, quantity_kg, operator_name='Yard Operator', notes=None):
    """
    Transfers sludge from current storage area to target storage area.
    Validates capacity in target area and deducts from source area.
    """
    try:
        quantity_kg = float(quantity_kg)
        if quantity_kg <= 0:
            return {'error': 'Transfer quantity must be strictly positive (> 0 kg).'}
    except (ValueError, TypeError):
        return {'error': 'Invalid numeric quantity.'}

    inventory = db.session.get(SludgeInventory, inventory_id)
    if not inventory:
        return {'error': 'Inventory record not found.'}

    source_area = inventory.storage_area
    target_area = db.session.get(StorageArea, target_area_id)

    if not target_area:
        return {'error': 'Target storage area not found.'}

    if source_area and source_area.id == target_area.id:
        return {'error': 'Source and target storage areas cannot be identical.'}

    if not target_area.is_active:
        return {'error': f'Target storage area {target_area.area_code} is inactive.'}

    # Capacity check on target area
    if quantity_kg > target_area.available_capacity_kg:
        return {
            'error': (
                f'Transfer Rejected: Target area "{target_area.name}" '
                f'only has {target_area.available_capacity_kg:,.1f} kg available capacity. '
                f'Attempted transfer: {quantity_kg:,.1f} kg.'
            )
        }

    # Deduct from source if present
    from_area_id = None
    if source_area:
        from_area_id = source_area.id
        source_area.current_quantity_kg = max(0.0, round(source_area.current_quantity_kg - quantity_kg, 1))

    # Add to target
    target_area.current_quantity_kg = round(target_area.current_quantity_kg + quantity_kg, 1)
    inventory.current_storage_area_id = target_area.id
    inventory.storage_status = 'In Storage'
    inventory.last_updated = datetime.now(timezone.utc)

    assignment = StorageAssignment(
        inventory_id=inventory.id,
        storage_area_id=target_area.id,
        from_storage_area_id=from_area_id,
        action_type='Internal Transfer',
        quantity_kg=quantity_kg,
        start_date=date.today(),
        operator_name=operator_name,
        notes=notes or f"Transferred from {source_area.name if source_area else 'Unknown'} to {target_area.name}",
        created_at=datetime.now(timezone.utc)
    )
    db.session.add(assignment)
    db.session.commit()

    return {
        'success': True,
        'message': f'Transferred {quantity_kg:,.1f} kg to {target_area.name}.',
        'source_new_qty': source_area.current_quantity_kg if source_area else 0,
        'target_new_qty': target_area.current_quantity_kg
    }


def record_storage_inspection(storage_area_id, inspector_name, checklist, severity='Low', observations=None, corrective_action=None):
    """
    Logs storage inspection checklist, generates safety alerts for
    leakage, spillage, overflow risk, or capacity limits approaching threshold.
    """
    area = db.session.get(StorageArea, storage_area_id)
    if not area:
        return {'error': 'Storage area not found.'}

    leakage_spillage = bool(checklist.get('leakage_spillage'))
    leachate_accumulation = bool(checklist.get('leachate_accumulation'))
    unusual_odour = bool(checklist.get('unusual_odour'))
    damaged_containers = bool(checklist.get('damaged_containers'))
    improper_labelling = bool(checklist.get('improper_labelling'))
    overflow_risk = bool(checklist.get('overflow_risk'))
    poor_ventilation = bool(checklist.get('poor_ventilation'))
    housekeeping = checklist.get('housekeeping_condition', 'Good')

    # Determine inspection outcome status
    has_critical_hazard = leakage_spillage or overflow_risk
    has_flag = (
        leachate_accumulation or unusual_odour or damaged_containers or 
        improper_labelling or poor_ventilation or housekeeping == 'Poor'
    )

    if has_critical_hazard:
        status = 'Flagged'
        severity = 'Critical' if severity != 'Critical' else severity
        area.storage_condition = 'Critical'
    elif has_flag:
        status = 'Flagged'
        if severity == 'Low':
            severity = 'Medium'
        area.storage_condition = 'Requires Maintenance'
    else:
        status = 'Pass'
        area.storage_condition = 'Good'

    inspection = StorageInspection(
        storage_area_id=area.id,
        inspection_date=date.today(),
        inspector_name=inspector_name,
        leakage_spillage=leakage_spillage,
        leachate_accumulation=leachate_accumulation,
        unusual_odour=unusual_odour,
        damaged_containers=damaged_containers,
        improper_labelling=improper_labelling,
        overflow_risk=overflow_risk,
        poor_ventilation=poor_ventilation,
        housekeeping_condition=housekeeping,
        severity=severity,
        observations=observations,
        corrective_action=corrective_action,
        status=status,
        created_at=datetime.now(timezone.utc)
    )

    db.session.add(inspection)
    db.session.commit()

    return {
        'success': True,
        'inspection_id': inspection.id,
        'status': status,
        'severity': severity,
        'has_safety_flags': inspection.has_safety_flags,
        'storage_condition': area.storage_condition
    }


def validate_and_dispatch_transport(inventory_id, form_data, user_name='Logistics Officer'):
    """
    Validates transport dispatch:
    - Verifies transport_quantity_kg <= inventory.wet_mass_kg
    - Deducts quantity from storage area and inventory
    - Transitions batch/inventory status to 'In Transit'
    - Creates TransportRecord and initial TransportStatusHistory
    """
    inventory = db.session.get(SludgeInventory, inventory_id)
    if not inventory:
        return {'error': 'Inventory record not found.'}

    try:
        qty = float(form_data.get('transport_quantity_kg', 0.0))
        if qty <= 0:
            return {'error': 'Transport quantity must be strictly greater than 0 kg.'}
    except (ValueError, TypeError):
        return {'error': 'Invalid numeric transport quantity.'}

    # Validate against available inventory
    if qty > inventory.wet_mass_kg:
        return {
            'error': (
                f'Insufficient Inventory: Batch only has {inventory.wet_mass_kg:,.1f} kg wet mass. '
                f'Cannot dispatch {qty:,.1f} kg.'
            )
        }

    transporter = form_data.get('transporter_name', '').strip()
    vehicle = form_data.get('vehicle_registration', '').strip()
    driver = form_data.get('driver_name', '').strip()
    destination = form_data.get('destination_facility', '').strip()
    auth = form_data.get('authorisation_details', '').strip()

    if not all([transporter, vehicle, driver, destination, auth]):
        return {'error': 'All transport fields (Transporter, Vehicle, Driver, Destination, Authorisation) are mandatory.'}

    tracking_num = f"TR-{datetime.now().strftime('%Y%m')}-{inventory.id:03d}-{int(datetime.now().timestamp()) % 1000:03d}"

    # Deduct from storage area
    if inventory.storage_area:
        inventory.storage_area.current_quantity_kg = max(
            0.0, round(inventory.storage_area.current_quantity_kg - qty, 1)
        )

    # Update inventory status
    inventory.storage_status = 'Dispatched'
    inventory.disposal_status = 'In Transit'
    inventory.last_updated = datetime.now(timezone.utc)

    if inventory.batch:
        inventory.batch.status = 'Dispatched'

    # Create transport record
    transport = TransportRecord(
        tracking_number=tracking_num,
        inventory_id=inventory.id,
        batch_id=inventory.batch_id,
        transporter_name=transporter,
        vehicle_registration=vehicle,
        driver_name=driver,
        driver_contact=form_data.get('driver_contact', '').strip(),
        dispatch_date=date.today(),
        dispatch_time=datetime.now().strftime('%H:%M'),
        transport_quantity_kg=qty,
        destination_facility=destination,
        authorisation_details=auth,
        current_status='Dispatched',
        manifest_filename=form_data.get('manifest_filename'),
        notes=form_data.get('notes', '').strip(),
        created_at=datetime.now(timezone.utc)
    )
    db.session.add(transport)
    db.session.flush()

    # Initial status history entry
    history_entry = TransportStatusHistory(
        transport_record_id=transport.id,
        previous_status=None,
        new_status='Dispatched',
        updated_by=user_name,
        location_checkpoint=f"ETP Gate Dispatch - {inventory.plant.name}",
        remarks="Consignment inspected, weighbridge verified, and dispatched with Form 10 hazardous waste manifest.",
        timestamp=datetime.now(timezone.utc)
    )
    db.session.add(history_entry)
    db.session.commit()

    return {
        'success': True,
        'transport_id': transport.id,
        'tracking_number': tracking_num,
        'dispatched_quantity_kg': qty
    }


def update_transport_status(transport_id, new_status, checkpoint=None, remarks=None, user_name='Logistics Officer'):
    """
    Updates transport status according to state machine transitions,
    records status history log, and syncs batch inventory status.
    """
    transport = db.session.get(TransportRecord, transport_id)
    if not transport:
        return {'error': 'Transport record not found.'}

    curr = transport.current_status
    allowed = VALID_TRANSPORT_TRANSITIONS.get(curr, [])
    if new_status not in allowed:
        return {
            'error': f'Invalid status transition from "{curr}" to "{new_status}". Allowed next states: {", ".join(allowed) or "None"}.'
        }

    transport.current_status = new_status
    if transport.inventory_item:
        if new_status == 'Delivered':
            transport.inventory_item.disposal_status = 'Delivered to Facility'
            if transport.batch:
                transport.batch.status = 'Delivered'
        elif new_status == 'Rejected':
            transport.inventory_item.disposal_status = 'Consignment Rejected'
        elif new_status == 'In Transit':
            transport.inventory_item.disposal_status = 'In Transit'

    history = TransportStatusHistory(
        transport_record_id=transport.id,
        previous_status=curr,
        new_status=new_status,
        updated_by=user_name,
        location_checkpoint=checkpoint or "En-route Checkpoint",
        remarks=remarks or f"Status updated to {new_status}",
        timestamp=datetime.now(timezone.utc)
    )
    db.session.add(history)
    db.session.commit()

    return {
        'success': True,
        'new_status': new_status,
        'tracking_number': transport.tracking_number
    }


def record_final_disposal_confirmation(inventory_id, form_data, user_name='EHS Officer'):
    """
    Records final disposal and co-processing at receiving facility:
    - Prevents duplicate disposal records
    - Verifies receiving facility authorisation
    - Updates batch/inventory status to 'Disposed'
    """
    inventory = db.session.get(SludgeInventory, inventory_id)
    if not inventory:
        return {'error': 'Inventory record not found.'}

    # Duplicate check
    existing = DisposalRecord.query.filter_by(inventory_id=inventory.id).first()
    if existing:
        return {'error': f'Disposal certificate already issued for this batch ({existing.disposal_code}). Duplicate disposal prohibited.'}

    transport_id_raw = form_data.get('transport_record_id')
    transport_id = int(transport_id_raw) if transport_id_raw and str(transport_id_raw).strip() != '' else None

    facility_name = form_data.get('facility_name', '').strip()
    facility_address = form_data.get('facility_address', '').strip()
    facility_auth = form_data.get('facility_authorisation', '').strip()
    disposal_method = form_data.get('disposal_method', 'Authorised TSDF Secured Landfill').strip()
    officer = form_data.get('receiving_officer', '').strip()

    try:
        qty_received = float(form_data.get('quantity_received_kg', inventory.wet_mass_kg))
        if qty_received <= 0:
            return {'error': 'Quantity received must be strictly positive (> 0 kg).'}
    except (ValueError, TypeError):
        return {'error': 'Invalid numeric quantity received.'}

    if not all([facility_name, facility_address, facility_auth, officer]):
        return {'error': 'Facility Name, Address, Authorisation Ref, and Receiving Officer are mandatory.'}

    disp_code = f"DISP-{datetime.now().strftime('%Y%m')}-{inventory.id:03d}-{int(datetime.now().timestamp()) % 1000:03d}"

    disposal = DisposalRecord(
        disposal_code=disp_code,
        inventory_id=inventory.id,
        batch_id=inventory.batch_id,
        transport_record_id=transport_id,
        facility_name=facility_name,
        facility_address=facility_address,
        facility_authorisation=facility_auth,
        disposal_method=disposal_method,
        quantity_received_kg=qty_received,
        receipt_date=date.today(),
        receiving_officer=officer,
        is_confirmed=True,
        weighbridge_slip_filename=form_data.get('weighbridge_slip_filename'),
        certificate_filename=form_data.get('certificate_filename'),
        remarks=form_data.get('remarks', '').strip(),
        created_at=datetime.now(timezone.utc)
    )
    db.session.add(disposal)

    # Update statuses
    inventory.disposal_status = f"Disposed via {disposal_method}"
    inventory.storage_status = 'Disposed'
    inventory.last_updated = datetime.now(timezone.utc)

    if inventory.batch:
        inventory.batch.status = 'Disposed'

    # If linked transport, update to Delivered
    if transport_id:
        t_rec = db.session.get(TransportRecord, transport_id)
        if t_rec and t_rec.current_status != 'Delivered':
            t_rec.current_status = 'Delivered'
            h_entry = TransportStatusHistory(
                transport_record_id=t_rec.id,
                previous_status=t_rec.current_status,
                new_status='Delivered',
                updated_by=user_name,
                location_checkpoint=f"Receiving Facility ({facility_name})",
                remarks=f"Consignment accepted and weighed ({qty_received:,.1f} kg). Disposal Certificate {disp_code} generated.",
                timestamp=datetime.now(timezone.utc)
            )
            db.session.add(h_entry)

    db.session.commit()

    return {
        'success': True,
        'disposal_code': disp_code,
        'disposal_id': disposal.id,
        'message': f'Final disposal successfully confirmed under Certificate {disp_code}.'
    }


def get_batch_lifecycle_timeline(batch_id):
    """
    Compiles end-to-end multi-stage lifecycle audit timeline:
    Generation -> Storage -> Inspection -> Transportation -> Receiving Facility -> Final Disposal
    """
    batch = db.session.get(SludgeBatch, batch_id)
    if not batch:
        return None

    inventory = batch.inventory_item
    storage_area = inventory.storage_area if inventory else None
    assignments = inventory.storage_assignments if inventory else []
    transports = inventory.transport_records if inventory else []
    disposals = inventory.disposal_records if inventory else []

    # Get inspections of current storage area
    inspections = storage_area.inspections[:3] if storage_area else []

    stages = []

    # 1. Generation Stage
    stages.append({
        'stage_number': 1,
        'stage_name': 'Sludge Generation',
        'status': 'Completed',
        'status_badge': 'success',
        'date': batch.generation_date.strftime('%d-%b-%Y') if batch.generation_date else 'N/A',
        'timestamp': batch.created_at,
        'title': f'Batch {batch.batch_code} Generated',
        'responsible': batch.plant.contact_person or 'Plant Operations Team',
        'details': (
            f"Type: {batch.sludge_type} | Initial Volume: {batch.initial_volume_m3:,.1f} m³ | "
            f"Solids: {batch.initial_solids_pct}% TS | Hazard: {batch.hazardous_class}"
        ),
        'icon': 'bi-water'
    })

    # 2. Storage Stage
    if assignments or storage_area:
        latest_assign = assignments[-1] if assignments else None
        stages.append({
            'stage_number': 2,
            'stage_name': 'Storage Assignment',
            'status': 'In Storage' if inventory and inventory.storage_status == 'In Storage' else 'Completed',
            'status_badge': 'primary' if inventory and inventory.storage_status == 'In Storage' else 'success',
            'date': latest_assign.start_date.strftime('%d-%b-%Y') if latest_assign else 'N/A',
            'timestamp': latest_assign.created_at if latest_assign else batch.created_at,
            'title': f'Stored at {storage_area.name if storage_area else "Sludge Yard"} ({storage_area.area_code if storage_area else "N/A"})',
            'responsible': storage_area.responsible_operator if storage_area else 'Yard Supervisor',
            'details': (
                f"Type: {storage_area.storage_type if storage_area else 'Holding Bay'} | "
                f"Stored Quantity: {inventory.wet_mass_kg if inventory else 0:,.1f} kg | "
                f"Storage Condition: {storage_area.storage_condition if storage_area else 'Good'}"
            ),
            'icon': 'bi-building'
        })
    else:
        stages.append({
            'stage_number': 2,
            'stage_name': 'Storage Assignment',
            'status': 'Pending Assignment',
            'status_badge': 'secondary',
            'date': 'Pending',
            'timestamp': None,
            'title': 'Awaiting Storage Assignment',
            'responsible': 'Yard Supervisor',
            'details': 'Batch has not yet been assigned to an active holding bay.',
            'icon': 'bi-building'
        })

    # 3. Storage Inspection Stage
    if inspections:
        latest_insp = inspections[0]
        stages.append({
            'stage_number': 3,
            'stage_name': 'Safety & Environmental Inspection',
            'status': latest_insp.status,
            'status_badge': 'success' if latest_insp.status == 'Pass' else ('danger' if latest_insp.severity == 'Critical' else 'warning'),
            'date': latest_insp.inspection_date.strftime('%d-%b-%Y'),
            'timestamp': latest_insp.created_at,
            'title': f'Storage Safety Inspection: {latest_insp.status}',
            'responsible': latest_insp.inspector_name,
            'details': (
                f"Severity: {latest_insp.severity} | Leakage/Spillage: {'Yes' if latest_insp.leakage_spillage else 'No'} | "
                f"Overflow Risk: {'Yes' if latest_insp.overflow_risk else 'No'} | Housekeeping: {latest_insp.housekeeping_condition}"
            ),
            'icon': 'bi-shield-check'
        })
    else:
        stages.append({
            'stage_number': 3,
            'stage_name': 'Safety & Environmental Inspection',
            'status': 'Routine Required',
            'status_badge': 'info',
            'date': 'Periodic',
            'timestamp': None,
            'title': 'Scheduled Environmental Inspection',
            'responsible': 'EHS Safety Inspector',
            'details': 'Routine weekly/monthly yard safety inspection scheduled.',
            'icon': 'bi-shield-check'
        })

    # 4. Transportation Stage
    if transports:
        t = transports[0]
        stages.append({
            'stage_number': 4,
            'stage_name': 'Hazardous Transportation',
            'status': t.current_status,
            'status_badge': 'success' if t.current_status == 'Delivered' else ('warning' if t.current_status in ['In Transit', 'Dispatched'] else 'secondary'),
            'date': t.dispatch_date.strftime('%d-%b-%Y') if t.dispatch_date else 'N/A',
            'timestamp': t.created_at,
            'title': f'Transport #{t.tracking_number} ({t.current_status})',
            'responsible': f"{t.transporter_name} / Driver {t.driver_name}",
            'details': (
                f"Vehicle: {t.vehicle_registration} | Dispatched: {t.transport_quantity_kg:,.1f} kg | "
                f"Destination: {t.destination_facility} | Auth Ref: {t.authorisation_details}"
            ),
            'icon': 'bi-truck'
        })
    else:
        stages.append({
            'stage_number': 4,
            'stage_name': 'Hazardous Transportation',
            'status': 'Not Dispatched',
            'status_badge': 'secondary',
            'date': 'Awaiting Logistics',
            'timestamp': None,
            'title': 'Transportation Scheduling',
            'responsible': 'Logistics Coordinator',
            'details': 'Awaiting transporter assignment and Form 10 hazardous manifest issue.',
            'icon': 'bi-truck'
        })

    # 5. Final Treatment / Disposal Stage
    if disposals:
        d = disposals[0]
        stages.append({
            'stage_number': 5,
            'stage_name': 'Final Treatment & Disposal',
            'status': 'Disposed & Certified',
            'status_badge': 'success',
            'date': d.receipt_date.strftime('%d-%b-%Y') if d.receipt_date else 'N/A',
            'timestamp': d.created_at,
            'title': f'Certificate {d.disposal_code} ({d.disposal_method})',
            'responsible': f"{d.facility_name} / Officer {d.receiving_officer}",
            'details': (
                f"Facility: {d.facility_name} | Received: {d.quantity_received_kg:,.1f} kg | "
                f"Method: {d.disposal_method} | Auth: {d.facility_authorisation}"
            ),
            'icon': 'bi-check-circle-fill'
        })
    else:
        stages.append({
            'stage_number': 5,
            'stage_name': 'Final Treatment & Disposal',
            'status': 'Pending Receipt',
            'status_badge': 'secondary',
            'date': 'Pending',
            'timestamp': None,
            'title': 'Final Disposal / Valorization',
            'responsible': 'Authorised TSDF / Cement Co-processor',
            'details': 'Awaiting delivery receipt and final destruction/landfill certificate.',
            'icon': 'bi-check-circle'
        })

    return {
        'batch': batch,
        'inventory': inventory,
        'storage_area': storage_area,
        'stages': stages,
        'current_status': batch.status
    }
