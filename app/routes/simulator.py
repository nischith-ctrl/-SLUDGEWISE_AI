import io
import csv
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect, url_for, flash, 
    jsonify, Response, send_file, session
)
from flask_login import login_required, current_user
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from app.models import db, Plant, SludgeBatch, SimulationRecord
from app.engine.simulator import (
    TREATMENT_METHOD_BENCHMARKS,
    simulate_volume_reduction,
    generate_scenario_matrix,
    compare_all_volume_reduction,
    TECHNOLOGY_OPERATIONAL_PROFILES
)

simulator_bp = Blueprint('simulator', __name__, url_prefix='/simulator')

@simulator_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    active_pid = session.get('active_plant_id')
    batches_q = SludgeBatch.query
    hist_q = SimulationRecord.query
    if active_pid:
        batches_q = batches_q.filter_by(plant_id=active_pid)
        hist_q = hist_q.filter_by(plant_id=active_pid)
    batches = batches_q.order_by(SludgeBatch.generation_date.desc()).all()
    history = hist_q.order_by(SimulationRecord.created_at.desc()).all()
    default_plant = (db.session.get(Plant, active_pid) if active_pid else None) or current_user.plant or (plants[0] if plants else None)

    return render_template(
        'simulator/index.html',
        plants=plants,
        batches=batches,
        history=history,
        benchmarks=TREATMENT_METHOD_BENCHMARKS,
        default_plant=default_plant,
        simulation_result=None,
        scenarios=None,
        form_params=None
    )

@simulator_bp.route('/simulate', methods=['POST'])
@login_required
def simulate():
    plants = Plant.query.all()
    batches = SludgeBatch.query.order_by(SludgeBatch.generation_date.desc()).all()
    history = SimulationRecord.query.order_by(SimulationRecord.created_at.desc()).all()

    try:
        plant_id = int(request.form.get('plant_id'))
        batch_id_raw = request.form.get('batch_id')
        batch_id = int(batch_id_raw) if batch_id_raw and batch_id_raw != '' else None

        simulation_name = request.form.get('simulation_name', '').strip()
        treatment_method = request.form.get('treatment_method', 'Filter Press')
        initial_wet_mass_kg = float(request.form.get('initial_wet_mass_kg', 10000.0))
        initial_moisture_pct = float(request.form.get('initial_moisture_pct', 96.0))
        target_solids_pct = float(request.form.get('target_solids_pct', 35.0))
        notes = request.form.get('notes', '').strip()
        save_record = True if request.form.get('save_record') == 'yes' else False

        if not simulation_name:
            simulation_name = f"{treatment_method} Simulation - {datetime.utcnow().strftime('%d-%b %H:%M')}"

        # Run engineering calculation
        result = simulate_volume_reduction(
            initial_wet_mass_kg=initial_wet_mass_kg,
            initial_moisture_pct=initial_moisture_pct,
            target_solids_pct=target_solids_pct,
            treatment_method=treatment_method
        )

        if 'error' in result:
            flash(result['error'], "danger")
            return redirect(url_for('simulator.index'))

        # Run multi-scenario matrix
        scenarios = generate_scenario_matrix(
            initial_wet_mass_kg=initial_wet_mass_kg,
            initial_moisture_pct=initial_moisture_pct
        )

        # Run multi-technology comparative analysis across all 7 methods
        comparison_all = compare_all_volume_reduction(
            initial_wet_mass_kg=initial_wet_mass_kg,
            initial_moisture_pct=initial_moisture_pct,
            custom_targets={treatment_method: target_solids_pct}
        )

        form_params = {
            'plant_id': plant_id,
            'batch_id': batch_id,
            'simulation_name': simulation_name,
            'treatment_method': treatment_method,
            'initial_wet_mass_kg': initial_wet_mass_kg,
            'initial_moisture_pct': initial_moisture_pct,
            'target_solids_pct': target_solids_pct,
            'notes': notes
        }

        saved_id = None
        if save_record:
            record = SimulationRecord(
                simulation_name=simulation_name,
                plant_id=plant_id,
                batch_id=batch_id,
                created_by_id=current_user.id,
                treatment_method=treatment_method,
                initial_wet_mass_kg=initial_wet_mass_kg,
                initial_moisture_pct=initial_moisture_pct,
                initial_solids_pct=result['initial_solids_pct'],
                target_solids_pct=target_solids_pct,
                dry_solids_kg=result['dry_solids_kg'],
                initial_water_kg=result['initial_water_kg'],
                final_wet_mass_kg=result['final_wet_mass_kg'],
                final_water_kg=result['final_water_kg'],
                water_removed_kg=result['water_removed_kg'],
                mass_reduction_pct=result['mass_reduction_pct'],
                notes=notes
            )
            db.session.add(record)
            db.session.commit()
            saved_id = record.id
            flash(
                f"Simulation saved to history! Theoretical Mass Reduction: {result['mass_reduction_pct']}%, "
                f"Water Removed: {result['water_removed_kg']} kg.",
                "success"
            )

        return render_template(
            'simulator/index.html',
            plants=plants,
            batches=batches,
            history=history,
            benchmarks=TREATMENT_METHOD_BENCHMARKS,
            default_plant=db.session.get(Plant, plant_id),
            simulation_result=result,
            scenarios=scenarios,
            comparison_all=comparison_all,
            form_params=form_params,
            saved_id=saved_id
        )

    except Exception as e:
        db.session.rollback()
        flash(f"Simulation calculation error: {str(e)}", "danger")
        return redirect(url_for('simulator.index'))

@simulator_bp.route('/compare', methods=['GET', 'POST'])
@login_required
def compare_view():
    plants = Plant.query.all()
    default_plant = current_user.plant or (plants[0] if plants else None)

    initial_wet_mass_kg = 10000.0
    initial_moisture_pct = 96.0
    custom_targets = {}
    cost_assumptions = {
        'electricity_tariff': 8.50,
        'chemical_cost_per_kg': 180.0,
        'disposal_cost_per_kg': 1.60
    }

    if request.method == 'POST':
        try:
            initial_wet_mass_kg = float(request.form.get('initial_wet_mass_kg', 10000.0))
            initial_moisture_pct = float(request.form.get('initial_moisture_pct', 96.0))
            cost_assumptions['electricity_tariff'] = float(request.form.get('electricity_tariff', 8.50))
            cost_assumptions['chemical_cost_per_kg'] = float(request.form.get('chemical_cost_per_kg', 180.0))
            cost_assumptions['disposal_cost_per_kg'] = float(request.form.get('disposal_cost_per_kg', 1.60))

            for tech in TECHNOLOGY_OPERATIONAL_PROFILES.keys():
                val = request.form.get(f"target_ds_{tech.replace(' ', '_')}")
                if val:
                    try:
                        custom_targets[tech] = float(val)
                    except ValueError:
                        pass
        except Exception as e:
            flash(f"Error processing inputs: {str(e)}", "danger")

    comparison = compare_all_volume_reduction(
        initial_wet_mass_kg=initial_wet_mass_kg,
        initial_moisture_pct=initial_moisture_pct,
        custom_targets=custom_targets,
        cost_assumptions=cost_assumptions
    )

    return render_template(
        'simulator/compare.html',
        plants=plants,
        default_plant=default_plant,
        comparison=comparison,
        profiles=TECHNOLOGY_OPERATIONAL_PROFILES,
        initial_wet_mass_kg=initial_wet_mass_kg,
        initial_moisture_pct=initial_moisture_pct,
        custom_targets=custom_targets,
        cost_assumptions=cost_assumptions
    )


@simulator_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    record = db.session.get(SimulationRecord, id)
    if not record:
        flash("Simulation record not found.", "danger")
        return redirect(url_for('simulator.index'))

    # Re-run scenario matrix for detail view
    scenarios = generate_scenario_matrix(
        initial_wet_mass_kg=record.initial_wet_mass_kg,
        initial_moisture_pct=record.initial_moisture_pct
    )

    return render_template(
        'simulator/detail.html',
        record=record,
        scenarios=scenarios,
        benchmarks=TREATMENT_METHOD_BENCHMARKS
    )

@simulator_bp.route('/export/pdf/<int:id>', methods=['GET'])
@login_required
def export_pdf(id):
    """Clean printable report optimized for PDF print/export."""
    record = db.session.get(SimulationRecord, id)
    if not record:
        flash("Record not found.", "danger")
        return redirect(url_for('simulator.index'))

    scenarios = generate_scenario_matrix(
        initial_wet_mass_kg=record.initial_wet_mass_kg,
        initial_moisture_pct=record.initial_moisture_pct
    )

    return render_template(
        'simulator/print_report.html',
        record=record,
        scenarios=scenarios,
        benchmarks=TREATMENT_METHOD_BENCHMARKS
    )

@simulator_bp.route('/export/excel/<int:id>', methods=['GET'])
@login_required
def export_excel(id):
    """Generates a professional Excel (.xlsx) file with openpyxl."""
    record = db.session.get(SimulationRecord, id)
    if not record:
        flash("Record not found.", "danger")
        return redirect(url_for('simulator.index'))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Volume Reduction Report"

    # Styling definitions
    title_font = Font(name="Arial", size=14, bold=True, color="FFFFFF")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    sub_font = Font(name="Arial", size=10, bold=True)
    body_font = Font(name="Arial", size=10)
    
    title_fill = PatternFill(start_color="064E3B", end_color="064E3B", fill_type="solid")
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    alt_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    # Title Banner
    ws.merge_cells("A1:E1")
    ws["A1"] = "SLUDGEWISE AI – Sludge Volume Reduction & Dewatering Simulation Report"
    ws["A1"].font = title_font
    ws["A1"].fill = title_fill
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    # Metadata
    meta = [
        ("Simulation Name:", record.simulation_name, "Date Generated:", record.created_at.strftime('%Y-%m-%d %H:%M')),
        ("Industrial Facility:", record.plant.name, "Treatment Method:", record.treatment_method),
        ("Batch Code:", record.batch.batch_code if record.batch else "Direct Simulation", "Industry Sector:", record.plant.industry_type)
    ]
    
    for row_idx, r in enumerate(meta, start=3):
        ws[f"A{row_idx}"] = r[0]
        ws[f"B{row_idx}"] = r[1]
        ws[f"D{row_idx}"] = r[2]
        ws[f"E{row_idx}"] = r[3]
        ws[f"A{row_idx}"].font = sub_font
        ws[f"D{row_idx}"].font = sub_font
        ws[f"B{row_idx}"].font = body_font
        ws[f"E{row_idx}"].font = body_font

    # Section 1: Mass Balance Results Header
    ws.merge_cells("A7:E7")
    ws["A7"] = "Theoretical Engineering Mass Balance (Dry Solids Conserved)"
    ws["A7"].font = header_font
    ws["A7"].fill = header_fill
    ws["A7"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[7].height = 24

    results_data = [
        ("Parameter", "Measured / Simulated Value", "Unit", "Engineering Formula / Note"),
        ("Initial Wet Sludge Mass", record.initial_wet_mass_kg, "kg/day", "Raw wet feed input"),
        ("Initial Moisture Percentage", f"{record.initial_moisture_pct}%", "% H2O", "Oven moisture analysis"),
        ("Initial Total Solids (TS)", f"{record.initial_solids_pct}%", "% DS", "100 - Moisture %"),
        ("Conserved Dry Solids Mass (DS)", record.dry_solids_kg, "kg DS/day", "Initial Wet Mass * (TS / 100)"),
        ("Initial Water Mass", record.initial_water_kg, "kg H2O/day", "Initial Wet Mass - Dry Solids"),
        ("Target Final Solids (TS)", f"{record.target_solids_pct}%", "% DS", "Target mechanical cake dryness"),
        ("Estimated Final Wet Mass", record.final_wet_mass_kg, "kg/day", "Dry Solids / (Target TS / 100)"),
        ("Final Retained Water Mass", record.final_water_kg, "kg H2O/day", "Final Wet Mass - Dry Solids"),
        ("Estimated Water Removed", record.water_removed_kg, "kg H2O extracted", "Initial Water - Final Water"),
        ("Theoretical Mass Reduction", f"{record.mass_reduction_pct}%", "% Reduction", "((Initial - Final) / Initial) * 100")
    ]

    for idx, row in enumerate(results_data, start=8):
        for c_idx, val in enumerate(row, start=1):
            cell = ws.cell(row=idx, column=c_idx, value=val)
            cell.font = sub_font if idx == 8 else body_font
            cell.border = thin_border
            if idx == 8:
                cell.fill = alt_fill
            if idx in [17, 18]:  # Highlight key results
                cell.font = Font(name="Arial", size=10, bold=True, color="047857")

    # Section 2: Scenario Comparison Header
    start_sc = 21
    ws.merge_cells(f"A{start_sc}:E{start_sc}")
    ws[f"A{start_sc}"] = "Comparative Scenario Matrix (Sensitivity to Target Solids)"
    ws[f"A{start_sc}"].font = header_font
    ws[f"A{start_sc}"].fill = header_fill
    ws[f"A{start_sc}"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[start_sc].height = 24

    scenarios = generate_scenario_matrix(record.initial_wet_mass_kg, record.initial_moisture_pct)
    sc_headers = ("Scenario Label", "Target % DS", "Est. Final Mass (kg)", "Water Extracted (kg)", "Mass Reduction (%)")
    
    for c_idx, h in enumerate(sc_headers, start=1):
        cell = ws.cell(row=start_sc+1, column=c_idx, value=h)
        cell.font = sub_font
        cell.fill = alt_fill
        cell.border = thin_border

    for idx, sc in enumerate(scenarios, start=start_sc+2):
        row_vals = (sc['label'], f"{sc['target_ds']}%", sc['final_wet_mass_kg'], sc['water_removed_kg'], f"{sc['mass_reduction_pct']}%")
        for c_idx, v in enumerate(row_vals, start=1):
            cell = ws.cell(row=idx, column=c_idx, value=v)
            cell.font = body_font
            cell.border = thin_border

    # Disclaimer note
    disc_row = start_sc + len(scenarios) + 3
    ws.merge_cells(f"A{disc_row}:E{disc_row}")
    ws[f"A{disc_row}"] = "DISCLAIMER: All calculations represent theoretical estimates assuming complete dry solids conservation. Actual plant equipment performance depends on polymer dosing, sludge compressibility, and mechanical maintenance."
    ws[f"A{disc_row}"].font = Font(name="Arial", size=8, italic=True, color="64748B")

    # Set column widths
    ws.column_dimensions['A'].width = 30
    ws.column_dimensions['B'].width = 28
    ws.column_dimensions['C'].width = 22
    ws.column_dimensions['D'].width = 22
    ws.column_dimensions['E'].width = 30

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"SLUDGEWISE_Simulation_{record.id}_{record.treatment_method.replace(' ', '_')}.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@simulator_bp.route('/export/csv/<int:id>', methods=['GET'])
@login_required
def export_csv(id):
    """Exports simulation results as clean CSV."""
    record = db.session.get(SimulationRecord, id)
    if not record:
        flash("Record not found.", "danger")
        return redirect(url_for('simulator.index'))

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["SLUDGEWISE AI – Sludge Volume Reduction Report"])
    writer.writerow(["Simulation Name", record.simulation_name])
    writer.writerow(["Facility", record.plant.name])
    writer.writerow(["Treatment Method", record.treatment_method])
    writer.writerow(["Date", record.created_at.strftime('%Y-%m-%d %H:%M')])
    writer.writerow([])
    writer.writerow(["Parameter", "Value", "Unit", "Formula / Note"])
    writer.writerow(["Initial Wet Mass", record.initial_wet_mass_kg, "kg/day", "Raw wet sludge feed"])
    writer.writerow(["Initial Moisture", record.initial_moisture_pct, "% H2O", "Sludge moisture content"])
    writer.writerow(["Initial Total Solids", record.initial_solids_pct, "% DS", "100 - Moisture %"])
    writer.writerow(["Dry Solids Mass", record.dry_solids_kg, "kg DS", "Conserved solids"])
    writer.writerow(["Initial Water Mass", record.initial_water_kg, "kg H2O", "Initial Water = Initial - Dry Solids"])
    writer.writerow(["Target Final Solids", record.target_solids_pct, "% DS", "Target mechanical dryness"])
    writer.writerow(["Estimated Final Wet Mass", record.final_wet_mass_kg, "kg/day", "Final Wet = Dry Solids / (Target % / 100)"])
    writer.writerow(["Final Water Mass", record.final_water_kg, "kg H2O", "Final Water = Final Wet - Dry Solids"])
    writer.writerow(["Estimated Water Removed", record.water_removed_kg, "kg H2O", "Water Removed = Initial Water - Final Water"])
    writer.writerow(["Theoretical Mass Reduction", record.mass_reduction_pct, "%", "((Initial - Final) / Initial) * 100"])

    output.seek(0)
    filename = f"Simulation_{record.id}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"}
    )

@simulator_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    record = db.session.get(SimulationRecord, id)
    if not record:
        flash("Record not found.", "danger")
        return redirect(url_for('simulator.index'))

    db.session.delete(record)
    db.session.commit()
    flash(f"Simulation record #{id} deleted.", "info")
    return redirect(url_for('simulator.index'))

@simulator_bp.route('/api/batch-data/<int:batch_id>', methods=['GET'])
@login_required
def batch_data_api(batch_id):
    batch = db.session.get(SludgeBatch, batch_id)
    if not batch:
        return jsonify({'error': 'Batch not found'}), 404

    initial_mass_kg = round(batch.initial_volume_m3 * 1020.0, 1)
    current_solids = batch.initial_solids_pct or 3.5
    current_moisture = round(100.0 - current_solids, 1)

    return jsonify({
        'batch_code': batch.batch_code,
        'plant_id': batch.plant_id,
        'plant_name': batch.plant.name,
        'sludge_type': batch.sludge_type,
        'initial_mass_kg': initial_mass_kg,
        'current_solids_pct': current_solids,
        'current_moisture_pct': current_moisture,
        'total_solids_pct': current_solids,
        'moisture_pct': current_moisture
    })
