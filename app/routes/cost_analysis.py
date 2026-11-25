import io
import json
from datetime import datetime, timezone
from flask import (
    Blueprint, render_template, request, redirect, url_for, flash, 
    jsonify, send_file, session
)
from flask_login import login_required, current_user
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from app.models import (
    db, Plant, SludgeBatch, SimulationRecord, TreatmentTechnology,
    CostAnalysisRecord, TechnologyCostItem, FinancialScenarioRecord,
    get_system_setting
)
from app.engine.cost_analysis import (
    TECHNOLOGY_COST_BENCHMARKS,
    REQUIRED_COST_FIELDS,
    format_inr,
    get_cost_benchmark,
    calculate_technology_cost,
    compare_treatment_technologies,
    generate_scenario_analysis
)

cost_analysis_bp = Blueprint('cost_analysis', __name__, url_prefix='/cost-analysis')


@cost_analysis_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    active_pid = session.get('active_plant_id')
    b_q = SludgeBatch.query
    s_q = SimulationRecord.query
    h_q = CostAnalysisRecord.query
    if active_pid:
        b_q = b_q.filter_by(plant_id=active_pid)
        s_q = s_q.filter_by(plant_id=active_pid)
        h_q = h_q.filter_by(plant_id=active_pid)
    batches = b_q.order_by(SludgeBatch.generation_date.desc()).all()
    simulations = s_q.order_by(SimulationRecord.created_at.desc()).all()
    technologies = TreatmentTechnology.query.all()
    history = h_q.order_by(CostAnalysisRecord.created_at.desc()).all()
    default_plant = (db.session.get(Plant, active_pid) if active_pid else None) or current_user.plant or (plants[0] if plants else None)
    default_tariff = get_system_setting('DEFAULT_ELECTRICITY_TARIFF', 8.50, float)

    return render_template(
        'cost_analysis/index.html',
        plants=plants,
        batches=batches,
        simulations=simulations,
        technologies=technologies,
        benchmarks=TECHNOLOGY_COST_BENCHMARKS,
        history=history,
        default_plant=default_plant,
        default_tariff=default_tariff
    )


@cost_analysis_bp.route('/compare', methods=['POST'])
@login_required
def compare():
    try:
        plant_id = int(request.form.get('plant_id'))
        title = request.form.get('title', '').strip()
        batch_id_raw = request.form.get('batch_id')
        batch_id = int(batch_id_raw) if batch_id_raw and batch_id_raw != '' else None

        simulation_id_raw = request.form.get('simulation_id')
        simulation_id = int(simulation_id_raw) if simulation_id_raw and simulation_id_raw != '' else None

        daily_wet_sludge_kg = float(request.form.get('daily_wet_sludge_kg', 10000.0))
        daily_dry_solids_kg = float(request.form.get('daily_dry_solids_kg', 400.0))
        operating_days_per_year = int(request.form.get('operating_days_per_year', 330))
        notes = request.form.get('notes', '').strip()
        save_record = True if request.form.get('save_record') == 'yes' else False

        selected_techs = request.form.getlist('selected_technologies')
        if not selected_techs or len(selected_techs) < 2:
            flash("Please select at least two technologies to perform a comparison.", "warning")
            return redirect(url_for('cost_analysis.index'))

        if not title:
            tech_abbr = " vs ".join([t.split()[0] for t in selected_techs[:3]])
            title = f"Cost Evaluation ({tech_abbr}) - {datetime.now().strftime('%d-%b %H:%M')}"

        tech_items_input = []
        for tech in selected_techs:
            prefix = f"tech_{tech}_"
            
            # Helper to retrieve float or None
            def get_val(key, default=None):
                val = request.form.get(f"{prefix}{key}")
                if val is None or str(val).strip() == '':
                    return default
                return float(val)

            # Retrieve form fields
            item_data = {
                'technology_name': tech,
                'equipment_cost': get_val('equipment_cost'),
                'installation_cost': get_val('installation_cost'),
                'civil_cost': get_val('civil_cost'),
                'additional_setup_cost': get_val('additional_setup_cost'),
                'daily_electricity_kwh': get_val('daily_electricity_kwh'),
                'electricity_tariff': get_val('electricity_tariff', 8.50),
                'daily_chemical_kg': get_val('daily_chemical_kg'),
                'chemical_cost_per_kg': get_val('chemical_cost_per_kg', 180.0),
                'daily_labour_cost': get_val('daily_labour_cost'),
                'daily_maintenance_cost': get_val('daily_maintenance_cost'),
                'daily_transport_cost': get_val('daily_transport_cost'),
                'daily_disposal_mass_kg': get_val('daily_disposal_mass_kg'),
                'disposal_cost_per_kg': get_val('disposal_cost_per_kg', 1.60),
                'operating_days': int(request.form.get(f"{prefix}operating_days", operating_days_per_year) or operating_days_per_year)
            }
            tech_items_input.append(item_data)

        # Run financial comparison engine
        comparison = compare_treatment_technologies(
            tech_items_input,
            daily_wet_sludge_kg=daily_wet_sludge_kg,
            daily_dry_solids_kg=daily_dry_solids_kg
        )

        if 'error' in comparison:
            flash(comparison['error'], "danger")
            return redirect(url_for('cost_analysis.index'))

        # Run scenario sensitivity analysis
        scenario_results = generate_scenario_analysis(tech_items_input)

        if save_record:
            # Create master comparison record
            record = CostAnalysisRecord(
                title=title,
                plant_id=plant_id,
                batch_id=batch_id,
                simulation_id=simulation_id,
                created_by_id=current_user.id,
                daily_wet_sludge_kg=daily_wet_sludge_kg,
                daily_dry_solids_kg=daily_dry_solids_kg,
                operating_days_per_year=operating_days_per_year,
                notes=notes,
                is_valid_comparison=comparison['all_complete'],
                comparison_status=comparison['comparison_status'],
                created_at=datetime.now(timezone.utc)
            )

            if comparison['lowest_cost_option']:
                record.lowest_cost_tech_name = comparison['lowest_cost_option']['lowest_annual_opex']['technology_name']
                record.lowest_annual_opex = comparison['lowest_cost_option']['lowest_annual_opex']['annual_opex']
                record.lowest_first_year_cost = comparison['lowest_cost_option']['lowest_first_year']['first_year_total_cost']
                record.lowest_capex = comparison['lowest_cost_option']['lowest_capex']['total_capex']

            db.session.add(record)
            db.session.flush()

            # Save individual technology cost items
            for res in comparison['items']:
                t_obj = TreatmentTechnology.query.filter_by(name=res['technology_name']).first()
                cost_item = TechnologyCostItem(
                    analysis_id=record.id,
                    technology_name=res['technology_name'],
                    technology_id=t_obj.id if t_obj else None,
                    # CAPEX
                    equipment_cost=res['equipment_cost'],
                    installation_cost=res['installation_cost'],
                    civil_cost=res['civil_cost'],
                    additional_setup_cost=res['additional_setup_cost'],
                    total_capex=res['total_capex'],
                    # OPEX inputs
                    daily_electricity_kwh=res['daily_electricity_kwh'],
                    electricity_tariff=res['electricity_tariff'],
                    daily_chemical_kg=res['daily_chemical_kg'],
                    chemical_cost_per_kg=res['chemical_cost_per_kg'],
                    daily_labour_cost=res['daily_labour_cost'],
                    daily_maintenance_cost=res['daily_maintenance_cost'],
                    daily_transport_cost=res['daily_transport_cost'],
                    daily_disposal_mass_kg=res['daily_disposal_mass_kg'],
                    disposal_cost_per_kg=res['disposal_cost_per_kg'],
                    operating_days=res['operating_days'],
                    # OPEX calculated outputs
                    daily_electricity_cost=res['daily_electricity_cost'],
                    daily_chemical_cost=res['daily_chemical_cost'],
                    daily_disposal_cost=res['daily_disposal_cost'],
                    daily_opex=res['daily_opex'],
                    annual_opex=res['annual_opex'],
                    first_year_total_cost=res['first_year_total_cost'],
                    cost_per_kg_wet_sludge=res['cost_per_kg_wet_sludge'],
                    cost_per_kg_dry_solids=res['cost_per_kg_dry_solids'],
                    is_complete=res['is_complete'],
                    missing_fields=", ".join(res['missing_fields']) if res['missing_fields'] else None
                )
                db.session.add(cost_item)

            # Save scenarios
            for s_name, s_data in scenario_results.items():
                sc_rec = FinancialScenarioRecord(
                    analysis_id=record.id,
                    scenario_name=s_name,
                    description=s_data['description'],
                    results_json=json.dumps(s_data['tech_results'])
                )
                db.session.add(sc_rec)

            db.session.commit()
            flash(f"Cost analysis '{title}' successfully saved to database.", "success")
            return redirect(url_for('cost_analysis.detail', id=record.id))

        # If not saved, render preview with dynamic data
        plants = Plant.query.all()
        plant = db.session.get(Plant, plant_id)
        batch = db.session.get(SludgeBatch, batch_id) if batch_id else None
        simulation = db.session.get(SimulationRecord, simulation_id) if simulation_id else None

        return render_template(
            'cost_analysis/detail.html',
            analysis=None,
            preview_mode=True,
            title=title,
            plant=plant,
            batch=batch,
            simulation=simulation,
            daily_wet_sludge_kg=daily_wet_sludge_kg,
            daily_dry_solids_kg=daily_dry_solids_kg,
            operating_days_per_year=operating_days_per_year,
            notes=notes,
            comparison=comparison,
            scenarios=scenario_results,
            created_at=datetime.now()
        )

    except Exception as e:
        db.session.rollback()
        flash(f"Error during cost evaluation: {str(e)}", "danger")
        return redirect(url_for('cost_analysis.index'))


@cost_analysis_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    analysis = db.session.get(CostAnalysisRecord, id)
    if not analysis:
        flash("Cost analysis record not found.", "danger")
        return redirect(url_for('cost_analysis.index'))

    # Reconstruct comparison dictionary
    items_data = []
    baseline_raw_annual = (analysis.daily_wet_sludge_kg * 1.60 * analysis.operating_days_per_year) if analysis.daily_wet_sludge_kg > 0 else 0.0
    for ci in analysis.cost_items:
        five_yr_npv = round(ci.total_capex + sum(ci.annual_opex / ((1.10) ** yr) for yr in range(1, 6)), 2)
        ann_sav = baseline_raw_annual - ci.annual_opex
        payback_m = round((ci.total_capex / ann_sav) * 12.0, 1) if (ci.total_capex > 0 and ann_sav > 0) else None
        carbon_day = round((ci.daily_electricity_kwh * 0.71) + (ci.daily_chemical_kg * 2.4) + ((ci.daily_disposal_mass_kg / 1000.0) * 85.0), 1)
        items_data.append({
            'technology_name': ci.technology_name,
            'is_complete': ci.is_complete,
            'missing_fields': ci.missing_fields.split(', ') if ci.missing_fields else [],
            'equipment_cost': ci.equipment_cost,
            'installation_cost': ci.installation_cost,
            'civil_cost': ci.civil_cost,
            'additional_setup_cost': ci.additional_setup_cost,
            'total_capex': ci.total_capex,
            'daily_electricity_kwh': ci.daily_electricity_kwh,
            'electricity_tariff': ci.electricity_tariff,
            'daily_electricity_cost': ci.daily_electricity_cost,
            'daily_chemical_kg': ci.daily_chemical_kg,
            'chemical_cost_per_kg': ci.chemical_cost_per_kg,
            'daily_chemical_cost': ci.daily_chemical_cost,
            'daily_labour_cost': ci.daily_labour_cost,
            'daily_maintenance_cost': ci.daily_maintenance_cost,
            'daily_transport_cost': ci.daily_transport_cost,
            'daily_disposal_mass_kg': ci.daily_disposal_mass_kg,
            'disposal_cost_per_kg': ci.disposal_cost_per_kg,
            'daily_disposal_cost': ci.daily_disposal_cost,
            'operating_days': ci.operating_days,
            'daily_opex': ci.daily_opex,
            'annual_opex': ci.annual_opex,
            'first_year_total_cost': ci.first_year_total_cost,
            'five_year_total_cost': round(ci.total_capex + ci.annual_opex * 5.0, 2),
            'five_year_npv': five_yr_npv,
            'payback_months': payback_m,
            'daily_carbon_kg_co2e': carbon_day,
            'cost_per_kg_wet_sludge': ci.cost_per_kg_wet_sludge,
            'cost_per_kg_dry_solids': ci.cost_per_kg_dry_solids,
            'breakdown_pct': {
                'electricity': round((ci.daily_electricity_cost / ci.daily_opex * 100), 1) if ci.daily_opex > 0 else 0,
                'chemical': round((ci.daily_chemical_cost / ci.daily_opex * 100), 1) if ci.daily_opex > 0 else 0,
                'labour': round((ci.daily_labour_cost / ci.daily_opex * 100), 1) if ci.daily_opex > 0 else 0,
                'maintenance': round((ci.daily_maintenance_cost / ci.daily_opex * 100), 1) if ci.daily_opex > 0 else 0,
                'transport': round((ci.daily_transport_cost / ci.daily_opex * 100), 1) if ci.daily_opex > 0 else 0,
                'disposal': round((ci.daily_disposal_cost / ci.daily_opex * 100), 1) if ci.daily_opex > 0 else 0
            }
        })

    lowest_cost_option = None
    if analysis.is_valid_comparison and analysis.lowest_cost_tech_name:
        best_item = next((x for x in items_data if x['technology_name'] == analysis.lowest_cost_tech_name), None)
        best_daily = best_item['daily_opex'] if best_item else (round(analysis.lowest_annual_opex / analysis.operating_days_per_year, 2) if analysis.operating_days_per_year else 0.0)
        lowest_cost_option = {
            'lowest_annual_opex': {
                'technology_name': analysis.lowest_cost_tech_name,
                'annual_opex': analysis.lowest_annual_opex,
                'daily_opex': best_daily,
                'formatted_annual': format_inr(analysis.lowest_annual_opex)
            },
            'lowest_first_year': {
                'first_year_total_cost': analysis.lowest_first_year_cost,
                'formatted_first_year': format_inr(analysis.lowest_first_year_cost)
            },
            'lowest_capex': {
                'total_capex': analysis.lowest_capex,
                'formatted_capex': format_inr(analysis.lowest_capex)
            }
        }

    comparison = {
        'items': items_data,
        'tech_items': items_data,
        'all_complete': analysis.is_valid_comparison,
        'lowest_cost_option': lowest_cost_option,
        'comparison_status': analysis.comparison_status
    }

    # Reconstruct scenario dict
    scenarios = {}
    for sc in analysis.scenarios:
        scenarios[sc.scenario_name] = {
            'description': sc.description,
            'tech_results': json.loads(sc.results_json) if sc.results_json else []
        }

    return render_template(
        'cost_analysis/detail.html',
        analysis=analysis,
        preview_mode=False,
        title=analysis.title,
        plant=analysis.plant,
        batch=analysis.batch,
        simulation=analysis.simulation,
        daily_wet_sludge_kg=analysis.daily_wet_sludge_kg,
        daily_dry_solids_kg=analysis.daily_dry_solids_kg,
        operating_days_per_year=analysis.operating_days_per_year,
        notes=analysis.notes,
        comparison=comparison,
        scenarios=scenarios,
        created_at=analysis.created_at
    )


@cost_analysis_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    analysis = db.session.get(CostAnalysisRecord, id)
    if not analysis:
        flash("Record not found.", "danger")
        return redirect(url_for('cost_analysis.index'))

    # Role permission check
    if current_user.role not in ['Admin', 'Plant Engineer'] and analysis.created_by_id != current_user.id:
        flash("Access Denied: Only Admins and Plant Engineers can modify financial analyses.", "danger")
        return redirect(url_for('cost_analysis.detail', id=analysis.id))

    if request.method == 'POST':
        analysis.title = request.form.get('title', analysis.title).strip()
        analysis.notes = request.form.get('notes', analysis.notes).strip()
        analysis.operating_days_per_year = int(request.form.get('operating_days_per_year', analysis.operating_days_per_year))
        
        # Update cost items if edited
        for item in analysis.cost_items:
            p = f"item_{item.id}_"
            item.equipment_cost = float(request.form.get(f"{p}equipment_cost", item.equipment_cost))
            item.installation_cost = float(request.form.get(f"{p}installation_cost", item.installation_cost))
            item.civil_cost = float(request.form.get(f"{p}civil_cost", item.civil_cost))
            item.additional_setup_cost = float(request.form.get(f"{p}additional_setup_cost", item.additional_setup_cost))
            item.total_capex = round(item.equipment_cost + item.installation_cost + item.civil_cost + item.additional_setup_cost, 2)

            item.daily_electricity_kwh = float(request.form.get(f"{p}daily_electricity_kwh", item.daily_electricity_kwh))
            item.electricity_tariff = float(request.form.get(f"{p}electricity_tariff", item.electricity_tariff))
            item.daily_electricity_cost = round(item.daily_electricity_kwh * item.electricity_tariff, 2)

            item.daily_chemical_kg = float(request.form.get(f"{p}daily_chemical_kg", item.daily_chemical_kg))
            item.chemical_cost_per_kg = float(request.form.get(f"{p}chemical_cost_per_kg", item.chemical_cost_per_kg))
            item.daily_chemical_cost = round(item.daily_chemical_kg * item.chemical_cost_per_kg, 2)

            item.daily_labour_cost = round(float(request.form.get(f"{p}daily_labour_cost", item.daily_labour_cost)), 2)
            item.daily_maintenance_cost = round(float(request.form.get(f"{p}daily_maintenance_cost", item.daily_maintenance_cost)), 2)
            item.daily_transport_cost = round(float(request.form.get(f"{p}daily_transport_cost", item.daily_transport_cost)), 2)

            item.daily_disposal_mass_kg = float(request.form.get(f"{p}daily_disposal_mass_kg", item.daily_disposal_mass_kg))
            item.disposal_cost_per_kg = float(request.form.get(f"{p}disposal_cost_per_kg", item.disposal_cost_per_kg))
            item.daily_disposal_cost = round(item.daily_disposal_mass_kg * item.disposal_cost_per_kg, 2)

            item.operating_days = analysis.operating_days_per_year

            # Recalculate totals
            item.daily_opex = round(
                item.daily_electricity_cost + item.daily_chemical_cost + item.daily_labour_cost +
                item.daily_maintenance_cost + item.daily_transport_cost + item.daily_disposal_cost,
                2
            )
            item.annual_opex = round(item.daily_opex * item.operating_days, 2)
            item.first_year_total_cost = round(item.total_capex + item.annual_opex, 2)

            if analysis.daily_wet_sludge_kg > 0:
                item.cost_per_kg_wet_sludge = round(item.daily_opex / analysis.daily_wet_sludge_kg, 4)
            if analysis.daily_dry_solids_kg > 0:
                item.cost_per_kg_dry_solids = round(item.daily_opex / analysis.daily_dry_solids_kg, 4)

        # Recalculate lowest cost
        sorted_items = sorted(analysis.cost_items, key=lambda x: x.annual_opex)
        analysis.lowest_cost_tech_name = sorted_items[0].technology_name
        analysis.lowest_annual_opex = sorted_items[0].annual_opex
        analysis.lowest_first_year_cost = min(analysis.cost_items, key=lambda x: x.first_year_total_cost).first_year_total_cost
        analysis.lowest_capex = min(analysis.cost_items, key=lambda x: x.total_capex).total_capex

        db.session.commit()
        flash("Cost analysis successfully updated.", "success")
        return redirect(url_for('cost_analysis.detail', id=analysis.id))

    return render_template('cost_analysis/edit.html', analysis=analysis)


@cost_analysis_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete(id):
    analysis = db.session.get(CostAnalysisRecord, id)
    if not analysis:
        flash("Record not found.", "danger")
        return redirect(url_for('cost_analysis.index'))

    # Role permission check: Admin & Plant Engineer only
    if current_user.role not in ['Admin', 'Plant Engineer'] and analysis.created_by_id != current_user.id:
        flash("Permission Denied: Only Admins and Plant Engineers can delete financial records.", "danger")
        return redirect(url_for('cost_analysis.detail', id=analysis.id))

    title = analysis.title
    db.session.delete(analysis)
    db.session.commit()
    flash(f"Cost analysis '{title}' was permanently deleted.", "info")
    return redirect(url_for('cost_analysis.index'))


@cost_analysis_bp.route('/<int:id>/export-excel', methods=['GET'])
@login_required
def export_excel(id):
    analysis = db.session.get(CostAnalysisRecord, id)
    if not analysis:
        flash("Record not found.", "danger")
        return redirect(url_for('cost_analysis.index'))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cost Comparison"

    # Color Palette - Professional Industrial Theme
    dark_fill = PatternFill(start_color="112233", end_color="112233", fill_type="solid")
    teal_fill = PatternFill(start_color="00A896", end_color="00A896", fill_type="solid")
    light_teal_fill = PatternFill(start_color="E0F2F1", end_color="E0F2F1", fill_type="solid")
    section_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    highlight_fill = PatternFill(start_color="D1E7DD", end_color="D1E7DD", fill_type="solid")

    font_title = Font(name="Segoe UI", size=15, bold=True, color="FFFFFF")
    font_sub = Font(name="Segoe UI", size=10, italic=True, color="666666")
    font_header = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    font_section = Font(name="Segoe UI", size=10, bold=True, color="1E293B")
    font_bold = Font(name="Segoe UI", size=10, bold=True)
    font_regular = Font(name="Segoe UI", size=10)

    thin_border = Border(
        left=Side(style='thin', color='CCCCCC'),
        right=Side(style='thin', color='CCCCCC'),
        top=Side(style='thin', color='CCCCCC'),
        bottom=Side(style='thin', color='CCCCCC')
    )

    # 1. Title Block
    ws.merge_cells('A1:G1')
    ws['A1'] = "SLUDGEWISE AI – INDUSTRIAL SLUDGE TREATMENT COST ANALYSIS REPORT"
    ws['A1'].font = font_title
    ws['A1'].fill = dark_fill
    ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 40

    ws['A2'] = f"Facility: {analysis.plant.name} | Batch: {analysis.batch.batch_code if analysis.batch else 'Plant Wide Baseline'} | Date: {analysis.created_at.strftime('%d-%b-%Y %H:%M')}"
    ws['A2'].font = font_sub
    ws.row_dimensions[2].height = 20

    # 2. Sludge Baseline Parameters
    ws['A4'] = "OPERATIONAL SLUDGE PARAMETERS"
    ws['A4'].font = font_section
    ws['A4'].fill = section_fill

    params = [
        ("Daily Wet Sludge Mass", f"{analysis.daily_wet_sludge_kg:,.1f} kg/day"),
        ("Daily Conserved Dry Solids", f"{analysis.daily_dry_solids_kg:,.1f} kg DS/day"),
        ("Annual Operating Days", f"{analysis.operating_days_per_year} days/year"),
        ("Validation Status", analysis.comparison_status or "Verified Complete")
    ]
    for idx, (lbl, val) in enumerate(params, start=5):
        ws[f'A{idx}'] = lbl
        ws[f'B{idx}'] = val
        ws[f'A{idx}'].font = font_bold
        ws[f'B{idx}'].font = font_regular

    # 3. Side-by-Side Comparison Table
    start_row = 10
    col_labels = ['Parameter', 'Category'] + [item.technology_name for item in analysis.cost_items]
    
    # Headers
    for c_idx, text in enumerate(col_labels, start=1):
        cell = ws.cell(row=start_row, column=c_idx, value=text)
        cell.font = font_header
        cell.fill = teal_fill
        cell.alignment = Alignment(horizontal='center' if c_idx > 2 else 'left', vertical='center')
    ws.row_dimensions[start_row].height = 28

    # Rows Definition
    rows_data = [
        # CAPEX section
        ("--- CAPITAL EXPENDITURE (CAPEX) ---", "CAPEX", True),
        ("Equipment Purchase Cost", "CAPEX", False, lambda x: x.equipment_cost),
        ("Installation Cost", "CAPEX", False, lambda x: x.installation_cost),
        ("Civil Construction Cost", "CAPEX", False, lambda x: x.civil_cost),
        ("Additional Setup & Electricals", "CAPEX", False, lambda x: x.additional_setup_cost),
        ("TOTAL CAPEX (One-Time ₹)", "CAPEX Total", True, lambda x: x.total_capex),
        # OPEX Inputs
        ("--- OPERATING EXPENDITURE (OPEX) ---", "OPEX", True),
        ("Daily Electricity Consumption (kWh)", "OPEX Input", False, lambda x: x.daily_electricity_kwh),
        ("Electricity Tariff (₹/kWh)", "OPEX Input", False, lambda x: x.electricity_tariff),
        ("Daily Electricity Cost (₹/day)", "OPEX Cost", False, lambda x: x.daily_electricity_cost),
        ("Daily Chemical Consumption (kg)", "OPEX Input", False, lambda x: x.daily_chemical_kg),
        ("Chemical Unit Price (₹/kg)", "OPEX Input", False, lambda x: x.chemical_cost_per_kg),
        ("Daily Chemical Cost (₹/day)", "OPEX Cost", False, lambda x: x.daily_chemical_cost),
        ("Daily Labour Cost (₹/day)", "OPEX Cost", False, lambda x: x.daily_labour_cost),
        ("Daily Maintenance Cost (₹/day)", "OPEX Cost", False, lambda x: x.daily_maintenance_cost),
        ("Daily Haulage / Transport Cost (₹/day)", "OPEX Cost", False, lambda x: x.daily_transport_cost),
        ("Daily Disposal Mass (kg/day)", "OPEX Input", False, lambda x: x.daily_disposal_mass_kg),
        ("Disposal Tipping Fee (₹/kg)", "OPEX Input", False, lambda x: x.disposal_cost_per_kg),
        ("Daily Disposal Cost (₹/day)", "OPEX Cost", False, lambda x: x.daily_disposal_cost),
        ("DAILY OPEX (₹/day)", "OPEX Total", True, lambda x: x.daily_opex),
        ("ANNUAL OPEX (₹/year)", "OPEX Total", True, lambda x: x.annual_opex),
        # Total & Unit Costs
        ("--- TOTAL & UNIT TREATMENT COSTS ---", "Summary", True),
        ("FIRST-YEAR TOTAL COST (CAPEX + OPEX ₹)", "Total", True, lambda x: x.first_year_total_cost),
        ("Cost per kg Wet Sludge (₹/kg)", "Unit Cost", False, lambda x: x.cost_per_kg_wet_sludge or 0.0),
        ("Cost per kg Dry Solids (₹/kg DS)", "Unit Cost", False, lambda x: x.cost_per_kg_dry_solids or 0.0),
        ("Completeness Status", "Validation", False, lambda x: "Complete" if x.is_complete else f"Missing: {x.missing_fields}")
    ]

    curr_row = start_row + 1
    for row_info in rows_data:
        param_name = row_info[0]
        cat = row_info[1]
        is_header = row_info[2]
        
        ws.cell(row=curr_row, column=1, value=param_name)
        ws.cell(row=curr_row, column=2, value=cat)

        if is_header:
            for col_i in range(1, len(col_labels) + 1):
                c = ws.cell(row=curr_row, column=col_i)
                c.fill = section_fill
                c.font = font_bold
        else:
            fn = row_info[3]
            for idx, item in enumerate(analysis.cost_items, start=3):
                val = fn(item)
                c = ws.cell(row=curr_row, column=idx, value=val)
                c.font = font_regular
                c.border = thin_border
                c.alignment = Alignment(horizontal='right')
                if isinstance(val, float) and "Cost" in param_name or "CAPEX" in param_name or "OPEX" in param_name:
                    c.number_format = '₹#,##0.00'

        ws.cell(row=curr_row, column=1).font = font_bold if is_header else font_regular
        ws.cell(row=curr_row, column=1).border = thin_border
        ws.cell(row=curr_row, column=2).border = thin_border
        curr_row += 1

    # Auto-adjust column widths
    ws.column_dimensions['A'].width = 38
    ws.column_dimensions['B'].width = 18
    for idx, item in enumerate(analysis.cost_items, start=3):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[col_letter].width = 24

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"SLUDGEWISE_CostAnalysis_{analysis.id}_{datetime.now().strftime('%Y%m%d')}.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@cost_analysis_bp.route('/<int:id>/print', methods=['GET'])
@login_required
def print_report(id):
    analysis = db.session.get(CostAnalysisRecord, id)
    if not analysis:
        flash("Record not found.", "danger")
        return redirect(url_for('cost_analysis.index'))

    return render_template('cost_analysis/print_report.html', analysis=analysis)


@cost_analysis_bp.route('/api/batch-data/<int:batch_id>', methods=['GET'])
@login_required
def api_batch_data(batch_id):
    batch = db.session.get(SludgeBatch, batch_id)
    if not batch:
        return jsonify({'error': 'Batch not found'}), 404

    initial_mass_kg = round(batch.initial_volume_m3 * 1020.0, 1)
    solids_pct = batch.initial_solids_pct or 3.5
    dry_solids_kg = round(initial_mass_kg * (solids_pct / 100.0), 1)

    # Check for any linked simulation for cake disposal mass
    sim = SimulationRecord.query.filter_by(batch_id=batch.id).order_by(SimulationRecord.created_at.desc()).first()
    simulated_cake_kg = sim.final_wet_mass_kg if sim else None

    return jsonify({
        'batch_id': batch.id,
        'batch_code': batch.batch_code,
        'plant_id': batch.plant_id,
        'plant_name': batch.plant.name,
        'sludge_type': batch.sludge_type,
        'daily_wet_sludge_kg': initial_mass_kg,
        'daily_dry_solids_kg': dry_solids_kg,
        'solids_pct': solids_pct,
        'simulated_cake_kg': simulated_cake_kg
    })


@cost_analysis_bp.route('/api/simulation-data/<int:sim_id>', methods=['GET'])
@login_required
def api_simulation_data(sim_id):
    sim = db.session.get(SimulationRecord, sim_id)
    if not sim:
        return jsonify({'error': 'Simulation not found'}), 404

    return jsonify({
        'simulation_id': sim.id,
        'simulation_name': sim.simulation_name,
        'treatment_method': sim.treatment_method,
        'initial_wet_mass_kg': sim.initial_wet_mass_kg,
        'dry_solids_kg': sim.dry_solids_kg,
        'final_wet_mass_kg': sim.final_wet_mass_kg,
        'target_solids_pct': sim.target_solids_pct
    })


@cost_analysis_bp.route('/api/benchmark/<path:tech_name>', methods=['GET'])
@login_required
def api_benchmark(tech_name):
    bm = get_cost_benchmark(tech_name)
    if not bm:
        return jsonify({'error': 'Benchmark not found'}), 404
    default_tariff = get_system_setting('DEFAULT_ELECTRICITY_TARIFF', 8.50, float)
    out = dict(bm)
    out['electricity_tariff'] = default_tariff
    return jsonify(out)
