import os
import uuid
from datetime import datetime, date
from werkzeug.utils import secure_filename
from flask import (
    Blueprint, render_template, request, redirect, url_for, flash, 
    current_app, send_from_directory, session
)
from flask_login import login_required, current_user
from app.models import db, Plant, SludgeBatch, LabAnalysis
from app.engine.diagnostics import REGULATORY_LIMITS, interpret_characterisation
from app.engine.ai_optimizer import SAMPLE_NABL_CERTIFICATES

characterisation_bp = Blueprint('characterisation', __name__, url_prefix='/characterisation')

def allowed_file(filename):
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in current_app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'png', 'jpg', 'jpeg'})

@characterisation_bp.route('/', methods=['GET'])
@login_required
def index():
    plants = Plant.query.all()
    raw_pid = request.args.get('plant_id')
    selected_plant_id = int(raw_pid) if (raw_pid and raw_pid.isdigit()) else (None if raw_pid == '' else session.get('active_plant_id'))
    compliance_filter = request.args.get('compliance')

    query = LabAnalysis.query

    if selected_plant_id:
        query = query.filter(LabAnalysis.plant_id == selected_plant_id)

    if compliance_filter == 'compliant':
        query = query.filter(LabAnalysis.is_compliant == True)
    elif compliance_filter == 'hazardous':
        query = query.filter(LabAnalysis.is_compliant == False)

    analyses = query.order_by(LabAnalysis.test_date.desc()).all()

    total_tests = len(analyses)
    compliant_count = sum(1 for a in analyses if a.is_compliant)
    hazardous_count = sum(1 for a in analyses if not a.is_compliant)

    return render_template(
        'characterisation/list.html',
        analyses=analyses,
        plants=plants,
        selected_plant_id=selected_plant_id,
        compliance_filter=compliance_filter,
        total_tests=total_tests,
        compliant_count=compliant_count,
        hazardous_count=hazardous_count,
        REGULATORY_LIMITS=REGULATORY_LIMITS
    )

@characterisation_bp.route('/new', methods=['GET', 'POST'])
@login_required
def new():
    plants = Plant.query.all()
    batches = SludgeBatch.query.order_by(SludgeBatch.generation_date.desc()).all()
    default_plant = current_user.plant or (plants[0] if plants else None)

    if request.method == 'POST':
        try:
            plant_id = int(request.form.get('plant_id'))
            batch_id_raw = request.form.get('batch_id')
            batch_id = int(batch_id_raw) if batch_id_raw and batch_id_raw != '' else None

            sample_code = request.form.get('sample_code', '').strip()
            if not sample_code:
                sample_code = f"LAB-{date.today().strftime('%Y%m')}-{uuid.uuid4().hex[:5].upper()}"

            test_date_str = request.form.get('test_date')
            test_date = datetime.strptime(test_date_str, '%Y-%m-%d').date() if test_date_str else date.today()

            # Physico-chemical properties
            ph = float(request.form.get('ph', 7.0))
            moisture_pct = float(request.form.get('moisture_pct', 95.0))
            total_solids_pct = float(request.form.get('total_solids_pct', max(0.0, 100.0 - moisture_pct)))
            tss_mg_l = float(request.form.get('tss_mg_l', 30000.0))
            cod_mg_kg = float(request.form.get('cod_mg_kg', 40000.0))
            oil_grease_mg_kg = float(request.form.get('oil_grease_mg_kg', 50.0))
            phenol_mg_kg = float(request.form.get('phenol_mg_kg', 1.0))
            sulphide_mg_kg = float(request.form.get('sulphide_mg_kg', 10.0))

            # Heavy metals
            chromium_cr = float(request.form.get('chromium_cr', 0.0))
            lead_pb = float(request.form.get('lead_pb', 0.0))
            cadmium_cd = float(request.form.get('cadmium_cd', 0.0))
            nickel_ni = float(request.form.get('nickel_ni', 0.0))
            zinc_zn = float(request.form.get('zinc_zn', 0.0))
            copper_cu = float(request.form.get('copper_cu', 0.0))
            arsenic_as = float(request.form.get('arsenic_as', 0.0))

            # Additional parameters
            organic_fraction_pct = float(request.form.get('organic_fraction_pct', 50.0))
            calorific_value_kcal_kg = float(request.form.get('calorific_value_kcal_kg', 1800.0))
            tclp_pass = True if request.form.get('tclp_pass') == 'yes' else False

            lab_name = request.form.get('lab_name', 'Central Analytical Laboratory').strip()
            tested_by = request.form.get('tested_by', current_user.full_name).strip()
            remarks = request.form.get('remarks', '').strip()

            # Handle File Upload
            report_filename = None
            if 'report_file' in request.files:
                file = request.files['report_file']
                if file and file.filename != '':
                    if allowed_file(file.filename):
                        sec_name = secure_filename(file.filename)
                        unique_prefix = uuid.uuid4().hex[:8]
                        report_filename = f"{unique_prefix}_{sec_name}"
                        
                        upload_dir = current_app.config['UPLOAD_FOLDER']
                        os.makedirs(upload_dir, exist_ok=True)
                        file.save(os.path.join(upload_dir, report_filename))
                    else:
                        flash("Invalid report file format. Allowed formats: PDF, PNG, JPG, JPEG, CSV, XLSX.", "warning")

            analysis = LabAnalysis(
                sample_code=sample_code,
                plant_id=plant_id,
                batch_id=batch_id,
                test_date=test_date,
                ph=ph,
                moisture_pct=moisture_pct,
                total_solids_pct=total_solids_pct,
                tss_mg_l=tss_mg_l,
                cod_mg_kg=cod_mg_kg,
                oil_grease_mg_kg=oil_grease_mg_kg,
                phenol_mg_kg=phenol_mg_kg,
                sulphide_mg_kg=sulphide_mg_kg,
                chromium_cr=chromium_cr,
                lead_pb=lead_pb,
                cadmium_cd=cadmium_cd,
                nickel_ni=nickel_ni,
                zinc_zn=zinc_zn,
                copper_cu=copper_cu,
                arsenic_as=arsenic_as,
                organic_fraction_pct=organic_fraction_pct,
                calorific_value_kcal_kg=calorific_value_kcal_kg,
                tclp_pass=tclp_pass,
                lab_name=lab_name,
                tested_by=tested_by,
                remarks=remarks,
                report_filename=report_filename
            )

            # Evaluate CPCB Compliance automatically
            analysis.evaluate_compliance()

            # If linked to a batch, update the batch's hazardous_class
            if batch_id:
                batch = db.session.get(SludgeBatch, batch_id)
                if batch:
                    batch.hazardous_class = (
                        "Non-Hazardous (Bio-solids)" if analysis.is_compliant 
                        else "Hazardous - Category A (Heavy Metals)"
                    )

            db.session.add(analysis)
            db.session.commit()

            status_type = "success" if analysis.is_compliant else "danger"
            flash(
                f"Laboratory Report #{analysis.sample_code} saved! "
                f"Evaluation: {analysis.compliance_summary}",
                status_type
            )
            return redirect(url_for('characterisation.detail', id=analysis.id))

        except Exception as e:
            db.session.rollback()
            flash(f"Error logging laboratory analysis: {str(e)}", "danger")

    return render_template(
        'characterisation/form.html',
        plants=plants,
        batches=batches,
        default_plant=default_plant,
        REGULATORY_LIMITS=REGULATORY_LIMITS,
        sample_certs=SAMPLE_NABL_CERTIFICATES
    )

@characterisation_bp.route('/<int:id>', methods=['GET'])
@login_required
def detail(id):
    analysis = db.session.get(LabAnalysis, id)
    if not analysis:
        flash("Laboratory record not found.", "danger")
        return redirect(url_for('characterisation.index'))

    # Run comprehensive domain interpretation
    interpretation = interpret_characterisation(analysis)

    # Build comparison breakdown with limits
    metrics = [
        {'name': 'pH', 'val': analysis.ph, 'limit': '6.5 - 8.5', 'unit': 'pH Units', 'ok': 6.5 <= (analysis.ph or 0) <= 8.5},
        {'name': 'Moisture Content', 'val': f"{analysis.moisture_pct}%", 'limit': '< 30% for AFR', 'unit': '%', 'ok': (analysis.moisture_pct or 0) < 30.0},
        {'name': 'Total Solids (DS)', 'val': f"{analysis.total_solids_pct}%", 'limit': '> 20% cake', 'unit': '%', 'ok': (analysis.total_solids_pct or 0) >= 20.0},
        {'name': 'COD', 'val': analysis.cod_mg_kg, 'limit': 'Informational', 'unit': 'mg/kg DS', 'ok': True},
        {'name': 'Oil & Grease', 'val': analysis.oil_grease_mg_kg, 'limit': '< 150 mg/kg', 'unit': 'mg/kg DS', 'ok': (analysis.oil_grease_mg_kg or 0) <= 150.0},
        {'name': 'Phenolic Compounds', 'val': analysis.phenol_mg_kg, 'limit': '10 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.phenol_mg_kg or 0) <= 10.0},
        {'name': 'Reactive Sulphide', 'val': analysis.sulphide_mg_kg, 'limit': '50 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.sulphide_mg_kg or 0) <= 50.0},
        {'name': 'Chromium (Cr)', 'val': analysis.chromium_cr, 'limit': '50 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.chromium_cr or 0) <= 50.0},
        {'name': 'Lead (Pb)', 'val': analysis.lead_pb, 'limit': '50 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.lead_pb or 0) <= 50.0},
        {'name': 'Cadmium (Cd)', 'val': analysis.cadmium_cd, 'limit': '5 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.cadmium_cd or 0) <= 5.0},
        {'name': 'Nickel (Ni)', 'val': analysis.nickel_ni, 'limit': '50 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.nickel_ni or 0) <= 50.0},
        {'name': 'Zinc (Zn)', 'val': analysis.zinc_zn, 'limit': '250 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.zinc_zn or 0) <= 250.0},
        {'name': 'Copper (Cu)', 'val': analysis.copper_cu, 'limit': '100 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.copper_cu or 0) <= 100.0},
        {'name': 'Arsenic (As)', 'val': analysis.arsenic_as, 'limit': '5 mg/kg (CPCB)', 'unit': 'mg/kg DS', 'ok': (analysis.arsenic_as or 0) <= 5.0},
    ]

    return render_template(
        'characterisation/detail.html',
        analysis=analysis,
        metrics=metrics,
        interpretation=interpretation,
        REGULATORY_LIMITS=REGULATORY_LIMITS
    )

@characterisation_bp.route('/report/<path:filename>')
@login_required
def view_report(filename):
    clean_name = secure_filename(filename)
    upload_dir = current_app.config['UPLOAD_FOLDER']
    if os.path.exists(os.path.join(upload_dir, clean_name)):
        return send_from_directory(upload_dir, clean_name)
    legacy_dir = current_app.config.get('LEGACY_UPLOAD_FOLDER')
    if legacy_dir and os.path.exists(os.path.join(legacy_dir, clean_name)):
        return send_from_directory(legacy_dir, clean_name)
    flash("Requested certificate file could not be found.", "warning")
    return redirect(url_for('characterisation.index'))
