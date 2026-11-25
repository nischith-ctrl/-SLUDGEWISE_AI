from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(32), default='Plant Engineer')  # Admin, Plant Engineer, EHS Officer, Operator
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='users')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'


class Plant(db.Model):
    __tablename__ = 'plants'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(32), unique=True, nullable=False)
    industry_type = db.Column(db.String(80), nullable=False)  # Textile, Pharma, Chemical, Dairy, CETP
    location = db.Column(db.String(150), nullable=False)
    capacity_mld = db.Column(db.Float, default=1.0)  # Million Litres per Day
    primary_treatment = db.Column(db.String(100), default='Physicochemical Coagulation / DAF')
    secondary_treatment = db.Column(db.String(100), default='Extended Aeration Activated Sludge (ASP)')
    contact_person = db.Column(db.String(100), nullable=True)
    contact_phone = db.Column(db.String(30), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    users = db.relationship('User', back_populates='plant')
    batches = db.relationship('SludgeBatch', back_populates='plant', cascade='all, delete-orphan')
    wastewater_logs = db.relationship('WastewaterLog', back_populates='plant', cascade='all, delete-orphan')
    handling_issues = db.relationship('HandlingIssue', back_populates='plant', cascade='all, delete-orphan')
    lab_analyses = db.relationship('LabAnalysis', back_populates='plant', cascade='all, delete-orphan')
    recommendations = db.relationship('RecommendationRecord', back_populates='plant', cascade='all, delete-orphan')
    simulations = db.relationship('SimulationRecord', back_populates='plant', cascade='all, delete-orphan')
    cost_analyses = db.relationship('CostAnalysisRecord', back_populates='plant', cascade='all, delete-orphan')
    storage_areas = db.relationship('StorageArea', back_populates='plant', cascade='all, delete-orphan')
    inventories = db.relationship('SludgeInventory', back_populates='plant', cascade='all, delete-orphan')
    gap_analyses = db.relationship('GapAnalysisAssessment', back_populates='plant', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Plant {self.name} [{self.code}]>'


class WastewaterLog(db.Model):
    __tablename__ = 'wastewater_logs'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    log_date = db.Column(db.Date, nullable=False, default=date.today)
    
    # Measurements
    wastewater_treated_m3 = db.Column(db.Float, nullable=False)  # Daily effluent treated in m³
    wet_sludge_kg = db.Column(db.Float, nullable=False)          # Wet sludge generated in kg
    moisture_pct = db.Column(db.Float, nullable=False)           # Moisture % (e.g. 96.5%)
    
    # Automated Engineering Computations
    sludge_generation_rate_kg_m3 = db.Column(db.Float, nullable=False, default=0.0)  # kg/m³
    dry_solids_kg = db.Column(db.Float, nullable=False, default=0.0)                 # kg DS
    water_mass_kg = db.Column(db.Float, nullable=False, default=0.0)                 # kg H₂O
    
    treatment_line = db.Column(db.String(80), default='Primary Physicochemical + MBBR')
    operator_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='wastewater_logs')

    def calculate_metrics(self):
        """Calculates dry solids, water mass, and generation rate automatically."""
        if self.wastewater_treated_m3 and self.wastewater_treated_m3 > 0:
            self.sludge_generation_rate_kg_m3 = round(self.wet_sludge_kg / self.wastewater_treated_m3, 3)
        else:
            self.sludge_generation_rate_kg_m3 = 0.0

        moisture_fraction = (self.moisture_pct or 0.0) / 100.0
        solids_fraction = max(0.0, 1.0 - moisture_fraction)

        self.water_mass_kg = round(self.wet_sludge_kg * moisture_fraction, 2)
        self.dry_solids_kg = round(self.wet_sludge_kg * solids_fraction, 2)

    def __repr__(self):
        return f'<WastewaterLog {self.log_date} ({self.wet_sludge_kg} kg)>'


class SludgeBatch(db.Model):
    __tablename__ = 'sludge_batches'

    id = db.Column(db.Integer, primary_key=True)
    batch_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    generation_date = db.Column(db.Date, default=date.today)
    sludge_type = db.Column(db.String(60), nullable=False)  
    # Primary Chemical Sludge, Secondary Biological Sludge, Combined Sludge, DAF Float Sludge
    
    initial_volume_m3 = db.Column(db.Float, nullable=False)  # Raw wet sludge volume
    initial_solids_pct = db.Column(db.Float, nullable=False, default=3.0)  # % Total Solids (DS)
    initial_tss_mg_l = db.Column(db.Float, default=30000.0)
    ph = db.Column(db.Float, default=7.2)
    
    status = db.Column(db.String(40), default='Generated')  
    # Generated, Conditioned, Dewatered, Stored, Dispatched, Disposed
    
    hazardous_class = db.Column(db.String(60), default='Under Evaluation')  
    # Non-Hazardous (Bio-solids), Hazardous - Sched I/II (TSDF/AFR Required), Exempt
    
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='batches')
    lab_analysis = db.relationship('LabAnalysis', back_populates='batch', uselist=False, cascade='all, delete-orphan')
    dewatering_log = db.relationship('DewateringLog', back_populates='batch', uselist=False, cascade='all, delete-orphan')
    disposal_manifest = db.relationship('DisposalManifest', back_populates='batch', uselist=False, cascade='all, delete-orphan')
    handling_issues = db.relationship('HandlingIssue', back_populates='batch')

    @property
    def lab_analyses(self):
        return [self.lab_analysis] if self.lab_analysis else []

    def __repr__(self):
        return f'<SludgeBatch {self.batch_code} ({self.status})>'


class LabAnalysis(db.Model):
    __tablename__ = 'lab_analyses'

    id = db.Column(db.Integer, primary_key=True)
    sample_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), unique=True, nullable=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    test_date = db.Column(db.Date, default=date.today)
    
    # Physico-chemical characterization with standard ETP units
    ph = db.Column(db.Float, default=7.2)                              # pH units
    moisture_pct = db.Column(db.Float, default=96.5)                   # %
    total_solids_pct = db.Column(db.Float, default=3.5)                # %
    tss_mg_l = db.Column(db.Float, default=35000.0)                    # mg/L
    cod_mg_kg = db.Column(db.Float, default=45000.0)                   # mg/kg dry basis
    oil_grease_mg_kg = db.Column(db.Float, default=120.0)              # mg/kg dry basis
    phenol_mg_kg = db.Column(db.Float, default=2.5)                    # mg/kg dry basis
    sulphide_mg_kg = db.Column(db.Float, default=15.0)                 # mg/kg dry basis
    
    # Heavy metals (mg/kg dry basis) for CPCB / EPA Schedule II regulatory compliance
    chromium_cr = db.Column(db.Float, default=12.0)                    # mg/kg (Limit: 50 mg/kg)
    lead_pb = db.Column(db.Float, default=8.0)                         # mg/kg (Limit: 50 mg/kg)
    cadmium_cd = db.Column(db.Float, default=1.5)                      # mg/kg (Limit: 5 mg/kg)
    nickel_ni = db.Column(db.Float, default=14.0)                      # mg/kg (Limit: 50 mg/kg)
    zinc_zn = db.Column(db.Float, default=180.0)                       # mg/kg (Limit: 250 mg/kg)
    copper_cu = db.Column(db.Float, default=65.0)                      # mg/kg (Limit: 100 mg/kg)
    arsenic_as = db.Column(db.Float, default=0.8)                      # mg/kg (Limit: 5 mg/kg)
    
    # Extended metrics
    organic_fraction_pct = db.Column(db.Float, default=45.0)           # Volatile solids %
    calorific_value_kcal_kg = db.Column(db.Float, default=1800.0)      # kcal/kg
    tclp_pass = db.Column(db.Boolean, default=True)                    # Leachate criteria
    
    # Metadata & Report Upload
    lab_name = db.Column(db.String(120), default='Central Analytical Laboratory')
    tested_by = db.Column(db.String(100), default='Lab Quality Officer')
    remarks = db.Column(db.Text, nullable=True)
    report_filename = db.Column(db.String(255), nullable=True)          # Stored filename
    is_compliant = db.Column(db.Boolean, default=True)
    compliance_summary = db.Column(db.String(255), default='Meets CPCB Non-Hazardous Bio-Solids Limits')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    batch = db.relationship('SludgeBatch', back_populates='lab_analysis')
    plant = db.relationship('Plant', back_populates='lab_analyses')

    def evaluate_compliance(self):
        """Rule-based CPCB / EPA heavy metal and toxicant evaluation."""
        violations = []
        if (self.chromium_cr or 0) > 50.0:
            violations.append(f"Cr ({self.chromium_cr} mg/kg > 50)")
        if (self.lead_pb or 0) > 50.0:
            violations.append(f"Pb ({self.lead_pb} mg/kg > 50)")
        if (self.cadmium_cd or 0) > 5.0:
            violations.append(f"Cd ({self.cadmium_cd} mg/kg > 5)")
        if (self.nickel_ni or 0) > 50.0:
            violations.append(f"Ni ({self.nickel_ni} mg/kg > 50)")
        if (self.zinc_zn or 0) > 250.0:
            violations.append(f"Zn ({self.zinc_zn} mg/kg > 250)")
        if (self.copper_cu or 0) > 100.0:
            violations.append(f"Cu ({self.copper_cu} mg/kg > 100)")
        if (self.arsenic_as or 0) > 5.0:
            violations.append(f"As ({self.arsenic_as} mg/kg > 5)")
        if (self.phenol_mg_kg or 0) > 10.0:
            violations.append(f"Phenol ({self.phenol_mg_kg} mg/kg > 10)")
        if (self.sulphide_mg_kg or 0) > 50.0:
            violations.append(f"Sulphide ({self.sulphide_mg_kg} mg/kg > 50)")

        if violations or not self.tclp_pass:
            self.is_compliant = False
            viol_str = ", ".join(violations) if violations else "Failed TCLP Leachate test"
            self.compliance_summary = f"HAZARDOUS: Exceeds limits in {viol_str}"
        else:
            self.is_compliant = True
            self.compliance_summary = "Non-Hazardous: Compliant with CPCB Schedule II & Eco-safe disposal"

    def __repr__(self):
        return f'<LabAnalysis {self.sample_code} ({self.compliance_summary})>'


class HandlingIssue(db.Model):
    __tablename__ = 'handling_issues'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=True)
    
    process_stage = db.Column(db.String(60), nullable=False)
    # Thickening, Dewatering, Drying & Cake Storage
    
    issue_type = db.Column(db.String(100), nullable=False)
    # Filter Cloth Blinding, Excessive Polymer Consumption, Pin-floc in Filtrate, 
    # High Cake Moisture, Odor & H2S Evolution, Centrifuge High Torque, Thermal Dryer Crusting
    
    severity = db.Column(db.String(20), default='Medium')  # Low, Medium, High, Critical
    priority = db.Column(db.String(20), default='Medium')  # Low, Medium, High, Critical
    description = db.Column(db.Text, nullable=False)
    operational_impact = db.Column(db.Text, nullable=True)
    
    # Explainable Hybrid Engineering Guidance
    possible_causes = db.Column(db.Text, nullable=True)
    suggested_actions = db.Column(db.Text, nullable=True)
    
    status = db.Column(db.String(20), default='Open')  # Open, In-Progress, Resolved
    reported_by = db.Column(db.String(100), default='Plant Operator')
    reported_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolution_notes = db.Column(db.Text, nullable=True)

    plant = db.relationship('Plant', back_populates='handling_issues')
    batch = db.relationship('SludgeBatch', back_populates='handling_issues')

    def __repr__(self):
        return f'<HandlingIssue #{self.id} [{self.process_stage}] - {self.status}>'


class DewateringLog(db.Model):
    __tablename__ = 'dewatering_logs'

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), unique=True, nullable=False)
    operator_name = db.Column(db.String(100), default='Operator On-Duty')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    equipment_type = db.Column(db.String(80), default='Plate & Frame Filter Press')
    # Filter Press, Decanter Centrifuge, Belt Filter Press, Screw Press
    
    polymer_type = db.Column(db.String(80), default='Cationic Polyacrylamide (CPAM)')
    polymer_dose_kg_t_ds = db.Column(db.Float, default=4.5)  # kg active polymer per metric ton dry solids
    cycle_time_mins = db.Column(db.Integer, default=120)
    
    final_cake_solids_pct = db.Column(db.Float, default=32.0)  # Cake dryness %
    cake_produced_tons = db.Column(db.Float, default=8.5)
    filtrate_turbidity_ntu = db.Column(db.Float, default=45.0)
    energy_kwh = db.Column(db.Float, default=85.0)
    operating_cost_inr = db.Column(db.Float, default=4200.0)

    batch = db.relationship('SludgeBatch', back_populates='dewatering_log')


class DisposalManifest(db.Model):
    __tablename__ = 'disposal_manifests'

    id = db.Column(db.Integer, primary_key=True)
    manifest_number = db.Column(db.String(40), unique=True, nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), unique=True, nullable=False)
    dispatch_date = db.Column(db.Date, default=date.today)
    
    disposal_route = db.Column(db.String(80), default='Cement Kiln Co-processing (AFR)')
    # Cement Kiln Co-processing (AFR), TSDF Secured Landfill, Organic Soil Amendment / Composting, Eco-Brick Making
    
    authorized_facility = db.Column(db.String(150), default='UltraTech Cement Co-Processing Unit, Gujarat')
    transporter = db.Column(db.String(120), default='GreenWay Clean Logistics Pvt Ltd')
    vehicle_number = db.Column(db.String(30), default='GJ-06-AB-9921')
    net_weight_tons = db.Column(db.Float, default=8.5)
    
    form_10_status = db.Column(db.String(40), default='Issued')  # Draft, Issued, In-Transit, Acknowledged
    safety_officer_approval = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    batch = db.relationship('SludgeBatch', back_populates='disposal_manifest')


class TreatmentTechnology(db.Model):
    __tablename__ = 'treatment_technologies'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    category = db.Column(db.String(60), nullable=False)  # Thickening, Mechanical Dewatering, Thermal Drying
    
    # Technical boundary ranges
    feed_solids_min_pct = db.Column(db.Float, default=0.5)
    feed_solids_max_pct = db.Column(db.Float, default=10.0)
    output_solids_min_pct = db.Column(db.Float, default=15.0)
    output_solids_max_pct = db.Column(db.Float, default=35.0)
    
    land_footprint = db.Column(db.String(30), default='Moderate')  # Minimal, Compact, Moderate, Large
    power_demand = db.Column(db.String(30), default='Moderate')    # Very Low, Low, Moderate, High, Very High
    capex_level = db.Column(db.String(30), default='Medium')       # Low, Medium, High
    opex_level = db.Column(db.String(30), default='Medium')        # Low, Medium, High
    odor_containment = db.Column(db.String(30), default='Good')    # Open/Poor, Moderate, Fully Enclosed/Excellent
    is_continuous = db.Column(db.Boolean, default=True)            # Continuous vs Batch

    advantages = db.Column(db.Text, nullable=False)
    disadvantages = db.Column(db.Text, nullable=False)
    technical_requirements = db.Column(db.Text, nullable=False)
    safety_considerations = db.Column(db.Text, nullable=False)

    scores = db.relationship('TechnologyScore', back_populates='technology')

    def __repr__(self):
        return f'<TreatmentTechnology {self.name}>'


class RecommendationRecord(db.Model):
    __tablename__ = 'recommendation_records'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Input Parameters
    sludge_type = db.Column(db.String(80), nullable=False)
    current_moisture_pct = db.Column(db.Float, nullable=False)
    current_solids_pct = db.Column(db.Float, nullable=False)
    daily_sludge_kg = db.Column(db.Float, nullable=False)
    desired_solids_pct = db.Column(db.Float, nullable=False)
    available_land = db.Column(db.String(60), default='Moderate (50-200 m²)')
    electricity_availability = db.Column(db.String(60), default='Standard 3-Phase Grid')
    budget_category = db.Column(db.String(60), default='Balanced CapEx/OpEx')
    operational_mode = db.Column(db.String(60), default='Continuous 24/7 Automated')
    handling_difficulty = db.Column(db.String(80), default='Standard')
    weights_json = db.Column(db.Text, nullable=True)

    # Verified Engineering Mass Balance Computations
    dry_solids_kg = db.Column(db.Float, nullable=False)
    initial_water_kg = db.Column(db.Float, nullable=False)
    final_sludge_kg = db.Column(db.Float, nullable=False)
    water_removed_kg = db.Column(db.Float, nullable=False)
    volume_reduction_pct = db.Column(db.Float, nullable=False)

    # Primary Decision Outcome
    top_technology_name = db.Column(db.String(80), nullable=False)
    top_suitability_score = db.Column(db.Float, nullable=False)
    summary_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='recommendations')
    batch = db.relationship('SludgeBatch')
    creator = db.relationship('User')
    scores = db.relationship('TechnologyScore', back_populates='recommendation', cascade='all, delete-orphan', order_by='TechnologyScore.rank')

    def __repr__(self):
        return f'<RecommendationRecord #{self.id} -> {self.top_technology_name} ({self.top_suitability_score}%)>'


class TechnologyScore(db.Model):
    __tablename__ = 'technology_scores'

    id = db.Column(db.Integer, primary_key=True)
    recommendation_id = db.Column(db.Integer, db.ForeignKey('recommendation_records.id'), nullable=False)
    technology_id = db.Column(db.Integer, db.ForeignKey('treatment_technologies.id'), nullable=True)
    
    technology_name = db.Column(db.String(80), nullable=False)
    suitability_score = db.Column(db.Float, nullable=False)  # 0 to 100
    rank = db.Column(db.Integer, nullable=False)             # 1 to 7
    is_recommended = db.Column(db.Boolean, default=False)
    feasibility_status = db.Column(db.String(40), default='Feasible') # Feasible, Conditionally Feasible, Not Recommended
    criterion_scores_json = db.Column(db.Text, nullable=True) # JSON of individual scores for 10 criteria

    reasons = db.Column(db.Text, nullable=True)      # Explainable positive & negative factors
    limitations = db.Column(db.Text, nullable=True)  # Constraints / Safety warnings

    recommendation = db.relationship('RecommendationRecord', back_populates='scores')
    technology = db.relationship('TreatmentTechnology', back_populates='scores')

    def __repr__(self):
        return f'<TechnologyScore #{self.id} [{self.technology_name}]: Score {self.suitability_score} (Rank {self.rank})>'


class SimulationRecord(db.Model):
    __tablename__ = 'simulation_records'

    id = db.Column(db.Integer, primary_key=True)
    simulation_name = db.Column(db.String(120), nullable=False)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    treatment_method = db.Column(db.String(80), nullable=False)
    # Gravity Thickening, Filter Press, Belt Filter Press, Centrifuge, Screw Press, Solar Drying, Thermal Drying

    # Input Parameters
    initial_wet_mass_kg = db.Column(db.Float, nullable=False)
    initial_moisture_pct = db.Column(db.Float, nullable=False)
    initial_solids_pct = db.Column(db.Float, nullable=False)
    target_solids_pct = db.Column(db.Float, nullable=False)

    # Theoretical Engineering Calculations
    dry_solids_kg = db.Column(db.Float, nullable=False)
    initial_water_kg = db.Column(db.Float, nullable=False)
    final_wet_mass_kg = db.Column(db.Float, nullable=False)
    final_water_kg = db.Column(db.Float, nullable=False)
    water_removed_kg = db.Column(db.Float, nullable=False)
    mass_reduction_pct = db.Column(db.Float, nullable=False)

    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='simulations')
    batch = db.relationship('SludgeBatch')
    creator = db.relationship('User')

    def __repr__(self):
        return f'<SimulationRecord #{self.id} [{self.treatment_method}] - {self.mass_reduction_pct}% reduction>'


class CostAnalysisRecord(db.Model):
    __tablename__ = 'cost_analysis_records'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=True)
    simulation_id = db.Column(db.Integer, db.ForeignKey('simulation_records.id'), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # Reference sludge parameters
    daily_wet_sludge_kg = db.Column(db.Float, nullable=False, default=10000.0)
    daily_dry_solids_kg = db.Column(db.Float, nullable=False, default=400.0)
    operating_days_per_year = db.Column(db.Integer, default=330)
    notes = db.Column(db.Text, nullable=True)

    # Comparison summary & validity
    is_valid_comparison = db.Column(db.Boolean, default=True)
    lowest_cost_tech_name = db.Column(db.String(80), nullable=True)
    lowest_annual_opex = db.Column(db.Float, nullable=True)
    lowest_first_year_cost = db.Column(db.Float, nullable=True)
    lowest_capex = db.Column(db.Float, nullable=True)
    comparison_status = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='cost_analyses')
    batch = db.relationship('SludgeBatch')
    simulation = db.relationship('SimulationRecord')
    creator = db.relationship('User')
    cost_items = db.relationship('TechnologyCostItem', back_populates='analysis', cascade='all, delete-orphan')
    scenarios = db.relationship('FinancialScenarioRecord', back_populates='analysis', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<CostAnalysisRecord #{self.id} "{self.title}">'


class TechnologyCostItem(db.Model):
    __tablename__ = 'technology_cost_items'

    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(db.Integer, db.ForeignKey('cost_analysis_records.id'), nullable=False)
    technology_name = db.Column(db.String(80), nullable=False)
    technology_id = db.Column(db.Integer, db.ForeignKey('treatment_technologies.id'), nullable=True)

    # Capital Expenditure (CAPEX in ₹)
    equipment_cost = db.Column(db.Float, default=0.0)
    installation_cost = db.Column(db.Float, default=0.0)
    civil_cost = db.Column(db.Float, default=0.0)
    additional_setup_cost = db.Column(db.Float, default=0.0)
    total_capex = db.Column(db.Float, default=0.0)

    # Operating Expenditure Inputs (OPEX)
    daily_electricity_kwh = db.Column(db.Float, default=0.0)
    electricity_tariff = db.Column(db.Float, default=8.50)         # ₹/kWh
    daily_chemical_kg = db.Column(db.Float, default=0.0)
    chemical_cost_per_kg = db.Column(db.Float, default=180.0)      # ₹/kg
    daily_labour_cost = db.Column(db.Float, default=0.0)           # ₹/day
    daily_maintenance_cost = db.Column(db.Float, default=0.0)      # ₹/day
    daily_transport_cost = db.Column(db.Float, default=0.0)        # ₹/day
    daily_disposal_mass_kg = db.Column(db.Float, default=0.0)      # kg/day
    disposal_cost_per_kg = db.Column(db.Float, default=1.60)       # ₹/kg
    operating_days = db.Column(db.Integer, default=330)

    # Calculated OPEX Outputs
    daily_electricity_cost = db.Column(db.Float, default=0.0)
    daily_chemical_cost = db.Column(db.Float, default=0.0)
    daily_disposal_cost = db.Column(db.Float, default=0.0)
    daily_opex = db.Column(db.Float, default=0.0)
    annual_opex = db.Column(db.Float, default=0.0)
    first_year_total_cost = db.Column(db.Float, default=0.0)
    cost_per_kg_wet_sludge = db.Column(db.Float, nullable=True)
    cost_per_kg_dry_solids = db.Column(db.Float, nullable=True)

    # Validation & Incomplete Data Tracking
    is_complete = db.Column(db.Boolean, default=True)
    missing_fields = db.Column(db.Text, nullable=True)

    analysis = db.relationship('CostAnalysisRecord', back_populates='cost_items')
    technology = db.relationship('TreatmentTechnology')

    def __repr__(self):
        return f'<TechnologyCostItem #{self.id} [{self.technology_name}]>'


class FinancialScenarioRecord(db.Model):
    __tablename__ = 'financial_scenario_records'

    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(db.Integer, db.ForeignKey('cost_analysis_records.id'), nullable=False)
    scenario_name = db.Column(db.String(80), nullable=False)       # Optimistic, Normal, High-Cost, Custom
    description = db.Column(db.Text, nullable=True)

    tariff_multiplier = db.Column(db.Float, default=1.0)
    chemical_multiplier = db.Column(db.Float, default=1.0)
    labour_multiplier = db.Column(db.Float, default=1.0)
    disposal_multiplier = db.Column(db.Float, default=1.0)
    days_multiplier = db.Column(db.Float, default=1.0)
    results_json = db.Column(db.Text, nullable=True)               # Serialized technology results

    analysis = db.relationship('CostAnalysisRecord', back_populates='scenarios')

    def __repr__(self):
        return f'<FinancialScenarioRecord #{self.id} [{self.scenario_name}]>'


# ---------------- Phase 6: Storage, Inventory, Transportation & Disposal Models ----------------

class StorageArea(db.Model):
    __tablename__ = 'storage_areas'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    area_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(150), nullable=False)
    storage_type = db.Column(db.String(80), nullable=False)
    # Covered Hazardous Shed, Concrete Drying Bed, Sludge Silo, Impermeable Holding Basin, Sludge Yard
    capacity_kg = db.Column(db.Float, nullable=False)
    current_quantity_kg = db.Column(db.Float, default=0.0)
    storage_condition = db.Column(db.String(40), default='Good') # Good, Adequate, Requires Maintenance, Critical
    responsible_operator = db.Column(db.String(100), default='Yard Operations Officer')
    is_active = db.Column(db.Boolean, default=True)
    warning_threshold_pct = db.Column(db.Float, default=85.0)
    max_storage_days_limit = db.Column(db.Integer, default=90)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='storage_areas')
    assignments = db.relationship('StorageAssignment', back_populates='storage_area', foreign_keys='StorageAssignment.storage_area_id', cascade='all, delete-orphan')
    inspections = db.relationship('StorageInspection', back_populates='storage_area', cascade='all, delete-orphan', order_by='StorageInspection.inspection_date.desc()')
    inventories = db.relationship('SludgeInventory', back_populates='storage_area')

    @property
    def current_stored_kg(self):
        return self.current_quantity_kg or 0.0

    @property
    def available_capacity_kg(self):
        return max(0.0, round(self.capacity_kg - self.current_quantity_kg, 1))

    @property
    def utilization_pct(self):
        return round((self.current_quantity_kg / self.capacity_kg) * 100.0, 1) if self.capacity_kg > 0 else 0.0

    @property
    def is_capacity_warning(self):
        return self.utilization_pct >= self.warning_threshold_pct

    @property
    def latest_inspection(self):
        return self.inspections[0] if self.inspections else None

    def __repr__(self):
        return f'<StorageArea {self.area_code} ({self.utilization_pct}% full)>'


class SludgeInventory(db.Model):
    __tablename__ = 'sludge_inventories'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), unique=True, nullable=False)
    current_storage_area_id = db.Column(db.Integer, db.ForeignKey('storage_areas.id'), nullable=True)

    wet_mass_kg = db.Column(db.Float, nullable=False)
    moisture_pct = db.Column(db.Float, nullable=False)
    dry_solids_kg = db.Column(db.Float, nullable=False)

    storage_status = db.Column(db.String(40), default='In Storage')  # In Storage, Transferring, Dispatched, Disposed
    disposal_status = db.Column(db.String(50), default='Stored')     # Stored, Scheduled for Transport, In Transit, Disposed / Co-Processed
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='inventories')
    batch = db.relationship('SludgeBatch', backref=db.backref('inventory_item', uselist=False))
    storage_area = db.relationship('StorageArea', back_populates='inventories')
    storage_assignments = db.relationship('StorageAssignment', back_populates='inventory_item', cascade='all, delete-orphan')
    transport_records = db.relationship('TransportRecord', back_populates='inventory_item', cascade='all, delete-orphan')
    disposal_records = db.relationship('DisposalRecord', back_populates='inventory_item', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<SludgeInventory Batch {self.batch.batch_code if self.batch else self.batch_id} - {self.wet_mass_kg} kg>'


class StorageAssignment(db.Model):
    __tablename__ = 'storage_assignments'

    id = db.Column(db.Integer, primary_key=True)
    inventory_id = db.Column(db.Integer, db.ForeignKey('sludge_inventories.id'), nullable=False)
    storage_area_id = db.Column(db.Integer, db.ForeignKey('storage_areas.id'), nullable=False)
    from_storage_area_id = db.Column(db.Integer, db.ForeignKey('storage_areas.id'), nullable=True)

    action_type = db.Column(db.String(40), default='Initial Storage') # Initial Storage, Internal Transfer, Removal / Dispatch
    quantity_kg = db.Column(db.Float, nullable=False)
    start_date = db.Column(db.Date, default=date.today)
    end_date = db.Column(db.Date, nullable=True)
    operator_name = db.Column(db.String(100), default='Yard Operator')
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    inventory_item = db.relationship('SludgeInventory', back_populates='storage_assignments')
    storage_area = db.relationship('StorageArea', foreign_keys=[storage_area_id], back_populates='assignments')
    from_storage_area = db.relationship('StorageArea', foreign_keys=[from_storage_area_id])

    def __repr__(self):
        return f'<StorageAssignment #{self.id} -> {self.action_type} ({self.quantity_kg} kg)>'


class StorageInspection(db.Model):
    __tablename__ = 'storage_inspections'

    id = db.Column(db.Integer, primary_key=True)
    storage_area_id = db.Column(db.Integer, db.ForeignKey('storage_areas.id'), nullable=False)
    inspection_date = db.Column(db.Date, default=date.today)
    inspector_name = db.Column(db.String(100), nullable=False)

    # Checklist
    leakage_spillage = db.Column(db.Boolean, default=False)
    leachate_accumulation = db.Column(db.Boolean, default=False)
    unusual_odour = db.Column(db.Boolean, default=False)
    damaged_containers = db.Column(db.Boolean, default=False)
    improper_labelling = db.Column(db.Boolean, default=False)
    overflow_risk = db.Column(db.Boolean, default=False)
    poor_ventilation = db.Column(db.Boolean, default=False)
    housekeeping_condition = db.Column(db.String(30), default='Good') # Good, Fair, Poor

    severity = db.Column(db.String(20), default='Low') # Low, Medium, High, Critical
    observations = db.Column(db.Text, nullable=True)
    corrective_action = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(30), default='Pass') # Pass, Flagged, Under Remediation, Resolved
    resolved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    storage_area = db.relationship('StorageArea', back_populates='inspections')
    documents = db.relationship('UploadedDocument', back_populates='inspection', cascade='all, delete-orphan')

    @property
    def has_safety_flags(self):
        return any([
            self.leakage_spillage,
            self.leachate_accumulation,
            self.unusual_odour,
            self.damaged_containers,
            self.improper_labelling,
            self.overflow_risk,
            self.poor_ventilation,
            self.housekeeping_condition == 'Poor'
        ])

    def __repr__(self):
        return f'<StorageInspection #{self.id} [{self.storage_area.area_code if self.storage_area else self.storage_area_id}] - {self.status}>'


class TransportRecord(db.Model):
    __tablename__ = 'transport_records'

    id = db.Column(db.Integer, primary_key=True)
    tracking_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    inventory_id = db.Column(db.Integer, db.ForeignKey('sludge_inventories.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=False)

    transporter_name = db.Column(db.String(120), nullable=False)
    vehicle_registration = db.Column(db.String(40), nullable=False)
    driver_name = db.Column(db.String(100), nullable=False)
    driver_contact = db.Column(db.String(30), nullable=True)

    dispatch_date = db.Column(db.Date, default=date.today)
    dispatch_time = db.Column(db.String(20), default='09:00')
    transport_quantity_kg = db.Column(db.Float, nullable=False)
    destination_facility = db.Column(db.String(150), nullable=False)
    authorisation_details = db.Column(db.String(150), nullable=False)

    current_status = db.Column(db.String(30), default='Prepared') # Prepared, Scheduled, Dispatched, In Transit, Delivered, Rejected, Cancelled
    manifest_filename = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    inventory_item = db.relationship('SludgeInventory', back_populates='transport_records')
    batch = db.relationship('SludgeBatch')
    status_history = db.relationship('TransportStatusHistory', back_populates='transport_record', cascade='all, delete-orphan', order_by='TransportStatusHistory.timestamp.desc()')
    disposal_record = db.relationship('DisposalRecord', back_populates='transport_record', uselist=False, cascade='all, delete-orphan')
    documents = db.relationship('UploadedDocument', back_populates='transport_record', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<TransportRecord {self.tracking_number} ({self.current_status})>'


class TransportStatusHistory(db.Model):
    __tablename__ = 'transport_status_history'

    id = db.Column(db.Integer, primary_key=True)
    transport_record_id = db.Column(db.Integer, db.ForeignKey('transport_records.id'), nullable=False)
    previous_status = db.Column(db.String(30), nullable=True)
    new_status = db.Column(db.String(30), nullable=False)
    updated_by = db.Column(db.String(100), default='Logistics Coordinator')
    location_checkpoint = db.Column(db.String(120), nullable=True)
    remarks = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    transport_record = db.relationship('TransportRecord', back_populates='status_history')

    def __repr__(self):
        return f'<TransportStatusHistory {self.previous_status} -> {self.new_status}>'


class DisposalRecord(db.Model):
    __tablename__ = 'disposal_records'

    id = db.Column(db.Integer, primary_key=True)
    disposal_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    inventory_id = db.Column(db.Integer, db.ForeignKey('sludge_inventories.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=False)
    transport_record_id = db.Column(db.Integer, db.ForeignKey('transport_records.id'), nullable=True)

    facility_name = db.Column(db.String(150), nullable=False)
    facility_address = db.Column(db.String(200), nullable=False)
    facility_authorisation = db.Column(db.String(120), nullable=False)
    disposal_method = db.Column(db.String(80), nullable=False) # TSDF Secured Landfill, Cement Kiln Co-processing (AFR), Organic Soil Composting, Eco-Bricks
    quantity_received_kg = db.Column(db.Float, nullable=False)
    receipt_date = db.Column(db.Date, default=date.today)
    receiving_officer = db.Column(db.String(100), nullable=False)
    is_confirmed = db.Column(db.Boolean, default=True)

    weighbridge_slip_filename = db.Column(db.String(255), nullable=True)
    certificate_filename = db.Column(db.String(255), nullable=True)
    remarks = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    inventory_item = db.relationship('SludgeInventory', back_populates='disposal_records')
    batch = db.relationship('SludgeBatch')
    transport_record = db.relationship('TransportRecord', back_populates='disposal_record')
    documents = db.relationship('UploadedDocument', back_populates='disposal_record', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<DisposalRecord {self.disposal_code} ({self.disposal_method})>'


class UploadedDocument(db.Model):
    __tablename__ = 'uploaded_documents'

    id = db.Column(db.Integer, primary_key=True)
    document_type = db.Column(db.String(60), nullable=False)
    # Transport Manifest, Weighbridge Slip, Facility Authorisation, Disposal Certificate, Inspection Report
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)
    mime_type = db.Column(db.String(100), default='application/pdf')
    uploaded_by = db.Column(db.String(100), default='Operator')
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey('storage_inspections.id'), nullable=True)
    transport_record_id = db.Column(db.Integer, db.ForeignKey('transport_records.id'), nullable=True)
    disposal_record_id = db.Column(db.Integer, db.ForeignKey('disposal_records.id'), nullable=True)

    batch = db.relationship('SludgeBatch')
    inspection = db.relationship('StorageInspection', back_populates='documents')
    transport_record = db.relationship('TransportRecord', back_populates='documents')
    disposal_record = db.relationship('DisposalRecord', back_populates='documents')

    def __repr__(self):
        return f'<UploadedDocument [{self.document_type}] {self.original_filename}>'


# ---------------- Phase 7 & 8: Regulatory Compliance & System Models ----------------

class ComplianceRule(db.Model):
    __tablename__ = 'compliance_rules'

    id = db.Column(db.Integer, primary_key=True)
    rule_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    framework = db.Column(db.String(80), nullable=False)
    # CPCB, KSPCB, Environment (Protection) Act 1986, HOWM Rules 2016, Site-Specific Consent Condition
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    # Sludge Characterisation, Storage and Handling, Transportation, Disposal, General EHS
    description = db.Column(db.Text, nullable=False)
    legal_reference = db.Column(db.String(255), nullable=False)
    # Official statutory rule/sub-rule or consent condition clause
    is_site_specific = db.Column(db.Boolean, default=False)
    is_hazardous_only = db.Column(db.Boolean, default=False)
    # Clarifies that not all sludge is classified hazardous; depends on verified characterisation

    # Verification status: Verified vs Verification Required
    verification_status = db.Column(db.String(40), default='Verified')  # Verified, Verification Required
    user_configured_requirement = db.Column(db.Text, nullable=True)
    official_reference_document = db.Column(db.String(255), nullable=True)

    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plant = db.relationship('Plant')
    checklist_items = db.relationship('ComplianceChecklistItem', back_populates='rule')

    def __repr__(self):
        return f'<ComplianceRule {self.rule_code} [{self.framework}]>'


class ComplianceChecklistItem(db.Model):
    __tablename__ = 'compliance_checklist_items'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('sludge_batches.id'), nullable=True)
    rule_id = db.Column(db.Integer, db.ForeignKey('compliance_rules.id'), nullable=True)

    category = db.Column(db.String(80), nullable=False)
    # Sludge Characterisation, Storage and Handling, Transportation, Disposal
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(40), default='Pending')  # Complete, Pending, Requires Review

    evidence_notes = db.Column(db.Text, nullable=True)
    evidence_document_id = db.Column(db.Integer, db.ForeignKey('uploaded_documents.id'), nullable=True)
    assigned_user = db.Column(db.String(120), default='Environmental Safety Officer')
    due_date = db.Column(db.Date, nullable=True)
    review_date = db.Column(db.Date, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    remarks = db.Column(db.Text, nullable=True)
    created_by = db.Column(db.String(100), default='System Administrator')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    plant = db.relationship('Plant')
    batch = db.relationship('SludgeBatch')
    rule = db.relationship('ComplianceRule', back_populates='checklist_items')
    evidence_document = db.relationship('UploadedDocument')
    audit_logs = db.relationship('ComplianceAuditLog', back_populates='checklist_item', cascade='all, delete-orphan', order_by='ComplianceAuditLog.timestamp.desc()')

    @property
    def is_overdue(self):
        if self.status != 'Complete' and self.due_date:
            return self.due_date < date.today()
        return False

    def __repr__(self):
        return f'<ComplianceChecklistItem #{self.id} [{self.category}] - {self.status}>'


class ComplianceAuditLog(db.Model):
    __tablename__ = 'compliance_audit_logs'

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('compliance_checklist_items.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False)
    # Created, Status Updated, Evidence Attached, Remarks Added, Review Scheduled
    previous_status = db.Column(db.String(40), nullable=True)
    new_status = db.Column(db.String(40), nullable=True)
    changed_by = db.Column(db.String(120), nullable=False)
    remarks = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    checklist_item = db.relationship('ComplianceChecklistItem', back_populates='audit_logs')

    def __repr__(self):
        return f'<ComplianceAuditLog #{self.id} [{self.action}] by {self.changed_by}>'


class SystemSetting(db.Model):
    __tablename__ = 'system_settings'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=True)
    setting_key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    setting_value = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    plant = db.relationship('Plant')

    def __repr__(self):
        return f'<SystemSetting {self.setting_key}={self.setting_value}>'


def get_system_setting(key, default=None, cast=str):
    """Safely retrieves a configured SystemSetting value with fallback default."""
    try:
        rec = SystemSetting.query.filter_by(setting_key=key).first()
        if rec and rec.setting_value is not None and str(rec.setting_value).strip() != '':
            raw = str(rec.setting_value).strip()
            if cast is float:
                return float(raw)
            if cast is int:
                return int(float(raw))
            return cast(raw)
    except Exception:
        pass
    return default



# ---------------- Sludge Management Gap Analysis Models ----------------

class GapAnalysisAssessment(db.Model):
    __tablename__ = 'gap_analysis_assessments'

    id = db.Column(db.Integer, primary_key=True)
    plant_id = db.Column(db.Integer, db.ForeignKey('plants.id'), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    assessment_date = db.Column(db.Date, default=date.today)
    assessor_name = db.Column(db.String(120), default='Senior ETP Process Engineer')
    overall_score_pct = db.Column(db.Float, default=0.0)  # Compliance / Best practice readiness score %
    high_priority_gaps_count = db.Column(db.Integer, default=0)
    summary_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    plant = db.relationship('Plant', back_populates='gap_analyses')
    items = db.relationship('GapAnalysisItem', back_populates='assessment', cascade='all, delete-orphan', order_by='GapAnalysisItem.id')

    def calculate_summary(self):
        if not self.items:
            self.overall_score_pct = 0.0
            self.high_priority_gaps_count = 0
            return {
                'overall_score': 0.0,
                'overall_score_pct': 0.0,
                'high_priority_gaps_count': 0,
                'compliance_rate': 0.0,
                'total_items': 0
            }
        compliant_count = sum(1 for it in self.items if it.compliance_status in ('Compliant', 'Good Practice'))
        partial_count = sum(1 for it in self.items if it.compliance_status in ('Partially Compliant', 'Improvement In Progress'))
        total = len(self.items)
        self.overall_score_pct = round(((compliant_count * 1.0 + partial_count * 0.5) / total) * 100, 1)
        self.high_priority_gaps_count = sum(1 for it in self.items if it.priority in ('High', 'Critical') and it.compliance_status not in ('Compliant', 'Good Practice'))
        return {
            'overall_score': self.overall_score_pct,
            'overall_score_pct': self.overall_score_pct,
            'high_priority_gaps_count': self.high_priority_gaps_count,
            'compliance_rate': self.overall_score_pct,
            'total_items': total
        }

    def __repr__(self):
        return f'<GapAnalysisAssessment #{self.id} "{self.title}" ({self.overall_score_pct}%)>'


class GapAnalysisItem(db.Model):
    __tablename__ = 'gap_analysis_items'

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey('gap_analysis_assessments.id'), nullable=False)

    # 11 Standard Practice Areas:
    # 1. Sludge generation measurement
    # 2. Laboratory characterisation
    # 3. Thickening
    # 4. Dewatering
    # 5. Drying
    # 6. Storage
    # 7. Odour control
    # 8. Leachate management
    # 9. Transportation
    # 10. Final disposal
    # 11. Documentation and compliance
    area_key = db.Column(db.String(60), nullable=False)
    area_title = db.Column(db.String(120), nullable=False)

    existing_condition = db.Column(db.Text, nullable=False)
    expected_practice = db.Column(db.Text, nullable=False)
    identified_gap = db.Column(db.Text, nullable=False)
    operational_risk = db.Column(db.Text, nullable=False)
    recommended_improvement = db.Column(db.Text, nullable=False)

    priority = db.Column(db.String(20), default='Medium')  # Low, Medium, High, Critical
    compliance_status = db.Column(db.String(40), default='Major Gap')  # Compliant, Partially Compliant, Major Gap, Not Implemented
    target_completion_date = db.Column(db.Date, nullable=True)
    responsible_person = db.Column(db.String(120), default='ETP In-Charge')
    estimated_cost_inr = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assessment = db.relationship('GapAnalysisAssessment', back_populates='items')

    def __repr__(self):
        return f'<GapAnalysisItem #{self.id} [{self.area_title}] - {self.compliance_status}>'


