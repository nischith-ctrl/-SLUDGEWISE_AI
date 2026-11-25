"""
SLUDGEWISE AI – Non-Destructive Production Database Bootstrap Engine
Ensures essential system entities (Admin/Engineer users, Plants, Technologies, Compliance Rules)
are safely and idempotently initialized in production (PostgreSQL / SQLite) without ever dropping
tables or modifying existing user data.
"""

from datetime import datetime, date, timedelta, timezone
import os
from app.models import (
    db, User, Plant, TreatmentTechnology, StorageArea, SludgeBatch,
    SludgeInventory, StorageAssignment, WastewaterLog, LabAnalysis, HandlingIssue,
    ComplianceRule, GapAnalysisAssessment
)
from app.engine.recommendations import TREATMENT_TECHNOLOGIES_CATALOG
from app.engine.compliance import seed_compliance_framework
from app.engine.gap_analysis import create_default_gap_assessment
from app.engine.diagnostics import get_diagnostic_recommendation


def seed_default_accounts_if_empty():
    """
    Safely seeds default users and baseline configuration ONLY if the User table is completely empty.
    Strictly idempotent: if ANY user already exists, it does nothing and exits immediately.
    Never executes db.drop_all().
    """
    try:
        # 1. Idempotency Check: if users already exist, do NOT touch anything
        if User.query.first():
            return False

        # 2. Primary Industrial Facility
        primary_plant = Plant.query.filter_by(code="IND-ETP-01").first()
        if not primary_plant:
            primary_plant = Plant(
                name="Integrated Industrial ETP - Unit 1",
                code="IND-ETP-01",
                industry_type="Textile Dyeing & Finishing",
                location="GIDC Industrial Estate, Ankleshwar, Gujarat",
                capacity_mld=3.5,
                primary_treatment="Flash Mixing + Coagulation (Alum/FeCl3) + DAF",
                secondary_treatment="Moving Bed Biofilm Reactor (MBBR) + Clarifier",
                contact_person="Ramesh Patel (Head of EHS)",
                contact_phone="+91 98250 12345"
            )
            db.session.add(primary_plant)
            db.session.flush()

        # Secondary demo facilities if not present
        if not Plant.query.filter_by(code="APX-CETP-04").first():
            pharma_plant = Plant(
                name="Apex Bio-Pharma CETP",
                code="APX-CETP-04",
                industry_type="Bulk Drugs & APIs",
                location="SIPCOT Industrial Complex, Ranipet, Tamil Nadu",
                capacity_mld=2.0,
                primary_treatment="Neutralization + Fenton Oxidation + Primary Settler",
                secondary_treatment="Activated Sludge Process (ASP) with Extended Aeration",
                contact_person="Dr. S. Sundaram",
                contact_phone="+91 94440 67890"
            )
            db.session.add(pharma_plant)

        if not Plant.query.filter_by(code="GPD-ETP-02").first():
            dairy_plant = Plant(
                name="GreenPastures Dairy & Agro ETP",
                code="GPD-ETP-02",
                industry_type="Food & Dairy Processing",
                location="Baramati MIDC, Maharashtra",
                capacity_mld=1.2,
                primary_treatment="Screening + Dissolved Air Flotation (DAF)",
                secondary_treatment="Upflow Anaerobic Sludge Blanket (UASB) + Polishing",
                contact_person="Kavita Deshmukh",
                contact_phone="+91 91234 56789"
            )
            db.session.add(dairy_plant)

        db.session.flush()

        # 3. System Default Accounts (with password hashing and env overrides)
        admin_username = os.environ.get('ADMIN_USERNAME', 'admin').strip() or 'admin'
        admin_email = os.environ.get('ADMIN_EMAIL', 'admin@sludgewise.ai').strip() or 'admin@sludgewise.ai'
        admin_password = os.environ.get('ADMIN_PASSWORD', 'Admin@123')
        admin_full_name = os.environ.get('ADMIN_FULL_NAME', 'Lead EHS Systems Admin').strip() or 'Lead EHS Systems Admin'

        admin_user = User(
            username=admin_username,
            email=admin_email,
            full_name=admin_full_name,
            role="Admin",
            plant_id=primary_plant.id
        )
        admin_user.set_password(admin_password)

        engineer_user = User(
            username="engineer",
            email="engineer@sludgewise.ai",
            full_name="Ramesh Patel",
            role="Plant Engineer",
            plant_id=primary_plant.id
        )
        engineer_user.set_password("Engineer@123")

        ehs_user = User(
            username="ehs",
            email="ehs@sludgewise.ai",
            full_name="Ananya Sharma",
            role="EHS Officer",
            plant_id=primary_plant.id
        )
        ehs_user.set_password("Ehs@123")

        operator_user = User(
            username="operator",
            email="operator@sludgewise.ai",
            full_name="Dinesh Verma",
            role="Operator",
            plant_id=primary_plant.id
        )
        operator_user.set_password("Operator@123")

        db.session.add_all([admin_user, engineer_user, ehs_user, operator_user])
        db.session.commit()

        # 4. Treatment Technologies (if empty)
        if TreatmentTechnology.query.count() == 0:
            for name, data in TREATMENT_TECHNOLOGIES_CATALOG.items():
                tech = TreatmentTechnology(
                    name=name,
                    category=data['category'],
                    feed_solids_min_pct=data['feed_solids_min_pct'],
                    feed_solids_max_pct=data['feed_solids_max_pct'],
                    output_solids_min_pct=data['output_solids_min_pct'],
                    output_solids_max_pct=data['output_solids_max_pct'],
                    land_footprint=data['land_footprint'],
                    power_demand=data['power_demand'],
                    capex_level=data['capex_level'],
                    opex_level=data['opex_level'],
                    odor_containment=data['odor_containment'],
                    is_continuous=data['is_continuous'],
                    advantages=data['advantages'],
                    disadvantages=data['disadvantages'],
                    technical_requirements=data['technical_requirements'],
                    safety_considerations=data['safety_considerations']
                )
                db.session.add(tech)
            db.session.commit()

        # 5. Statutory Compliance Rules (if empty)
        if ComplianceRule.query.count() == 0:
            seed_compliance_framework(plant_id=primary_plant.id)

        # 6. Storage Areas (if empty)
        if StorageArea.query.count() == 0:
            sa1 = StorageArea(
                plant_id=primary_plant.id,
                area_code="SA-IND-BAY01",
                name="Covered Hazardous Sludge Bay 1",
                location="North Perimeter ETP Block",
                storage_type="Covered Hazardous Shed",
                capacity_kg=60000.0,
                current_quantity_kg=18500.0,
                storage_condition="Good",
                responsible_operator="Mahesh Solanki",
                warning_threshold_pct=85.0,
                max_storage_days_limit=90
            )
            sa2 = StorageArea(
                plant_id=primary_plant.id,
                area_code="SA-IND-DRY02",
                name="Concrete Solar Drying Yard 2",
                location="South-East Drying Beds",
                storage_type="Concrete Drying Bed",
                capacity_kg=40000.0,
                current_quantity_kg=8000.0,
                storage_condition="Good",
                responsible_operator="Dinesh Rathod",
                warning_threshold_pct=80.0,
                max_storage_days_limit=60
            )
            db.session.add_all([sa1, sa2])
            db.session.commit()

        # 7. Baseline Practice Gap Assessment (if empty)
        if GapAnalysisAssessment.query.count() == 0:
            create_default_gap_assessment(
                plant_id=primary_plant.id,
                title="Baseline Sludge Management Gap Assessment - Unit 1",
                assessor_name="Ramesh Patel (Head of EHS)"
            )

        # 8. Baseline Wastewater Logs & Batches (if empty, so live telemetry and KPIs work)
        if WastewaterLog.query.count() == 0:
            today = date.today()
            daily_records = [
                (today - timedelta(days=6), 2850.0, 8550.0, 96.8, "Flash Coagulation (FeCl3) + MBBR"),
                (today - timedelta(days=5), 3100.0, 9610.0, 96.5, "PAC + Polyelectrolyte + Clarifier"),
                (today - timedelta(days=4), 2950.0, 8850.0, 96.2, "Alum + DAF High Load Stream"),
                (today - timedelta(days=3), 3200.0, 9920.0, 96.4, "Flash Coagulation + Primary Clarifier"),
                (today - timedelta(days=2), 3050.0, 9450.0, 96.7, "Dual Polymer + Chemical Precipitation"),
                (today - timedelta(days=1), 3300.0, 10230.0, 96.6, "Ferric Sulphate + Dissolved Air Flotation"),
                (today, 3150.0, 9765.0, 96.5, "Alum + High Molecular Weight Anionic Polymer")
            ]
            for log_date, ww_m3, wet_kg, moist_pct, t_line in daily_records:
                log = WastewaterLog(
                    plant_id=primary_plant.id,
                    log_date=log_date,
                    wastewater_treated_m3=ww_m3,
                    wet_sludge_kg=wet_kg,
                    moisture_pct=moist_pct,
                    treatment_line=t_line,
                    operator_notes="Automated telemetry and flow balance verified."
                )
                log.calculate_metrics()
                db.session.add(log)
            db.session.commit()

        # 9. Baseline Sludge Batches (if empty)
        if SludgeBatch.query.count() == 0:
            today = date.today()
            b1 = SludgeBatch(
                batch_code="IND-2026-B081",
                plant_id=primary_plant.id,
                generation_date=today - timedelta(days=2),
                sludge_type="Primary Chemical Sludge",
                initial_volume_m3=45.0,
                initial_solids_pct=3.2,
                initial_tss_mg_l=32000.0,
                ph=7.6,
                status="Dispatched",
                hazardous_class="Non-Hazardous (Bio-solids)",
                notes="Alum and polyacrylamide conditioned floc from primary clarifier."
            )
            db.session.add(b1)
            db.session.flush()

            l1 = LabAnalysis(
                sample_code="LAB-IND-2026-081",
                batch_id=b1.id,
                plant_id=primary_plant.id,
                test_date=today - timedelta(days=2),
                ph=7.4,
                moisture_pct=96.8,
                total_solids_pct=3.2,
                tss_mg_l=32000.0,
                cod_mg_kg=48000.0,
                oil_grease_mg_kg=85.0,
                phenol_mg_kg=2.4,
                sulphide_mg_kg=14.0,
                chromium_cr=8.5,
                lead_pb=4.2,
                cadmium_cd=0.8,
                nickel_ni=9.1,
                zinc_zn=115.0,
                copper_cu=34.0,
                arsenic_as=0.4,
                organic_fraction_pct=52.0,
                calorific_value_kcal_kg=2200.0,
                tclp_pass=True,
                lab_name="Central Analytical Laboratory",
                tested_by="Dr. S. K. Mehta (Senior Chemist)",
                remarks="Low heavy metal profile. High organic fraction suitable for cement kiln AFR co-processing."
            )
            l1.evaluate_compliance()
            db.session.add(l1)

            rec1 = get_diagnostic_recommendation("Dewatering", "Filter Cloth Blinding & Poor Cake Release")
            issue1 = HandlingIssue(
                plant_id=primary_plant.id,
                batch_id=b1.id,
                process_stage="Dewatering",
                issue_type="Filter Cloth Blinding & Poor Cake Release",
                severity="High",
                priority="High",
                operational_impact=rec1.get('operational_impact', 'Filtration cycle doubled; manual scraping risk'),
                description="Recessed plate filter press chamber experiencing heavy sticky cake adherence.",
                possible_causes=rec1['causes'],
                suggested_actions=rec1['actions'],
                status="In-Progress",
                reported_by="Dinesh Verma (Filter Press Operator)",
                reported_at=datetime.now(timezone.utc) - timedelta(hours=6)
            )
            db.session.add(issue1)
            db.session.flush()

            # 10. Baseline Sludge Inventory & Storage Assignment so Custody Yard works immediately
            if SludgeInventory.query.count() == 0:
                sa_primary = StorageArea.query.filter_by(plant_id=primary_plant.id).first()
                b2 = SludgeBatch(
                    batch_code="IND-2026-B084",
                    plant_id=primary_plant.id,
                    generation_date=today - timedelta(days=1),
                    sludge_type="Combined Sludge",
                    initial_volume_m3=38.0,
                    initial_solids_pct=3.5,
                    initial_tss_mg_l=35000.0,
                    ph=7.3,
                    status="Stored",
                    hazardous_class="Non-Hazardous (Bio-solids)",
                    notes="Filter press cake stored in Bay 1 awaiting AFR co-processing dispatch."
                )
                db.session.add(b2)
                db.session.flush()

                inv_boot = SludgeInventory(
                    plant_id=primary_plant.id,
                    batch_id=b2.id,
                    current_storage_area_id=sa_primary.id if sa_primary else None,
                    wet_mass_kg=4200.0,
                    moisture_pct=68.0,
                    dry_solids_kg=1344.0,
                    storage_status="In Storage",
                    disposal_status="Stored"
                )
                db.session.add(inv_boot)
                db.session.flush()

                if sa_primary:
                    sa_primary.current_quantity_kg = 4200.0
                    assign_boot = StorageAssignment(
                        inventory_id=inv_boot.id,
                        storage_area_id=sa_primary.id,
                        action_type="Initial Storage",
                        quantity_kg=4200.0,
                        start_date=today - timedelta(days=1),
                        operator_name="Mahesh Solanki",
                        notes="Initial filter press cake transfer into Bay 1."
                    )
                    db.session.add(assign_boot)

            db.session.commit()

        return True  # Bootstrap successfully completed

    except Exception as e:
        db.session.rollback()
        return False


def sync_production_admin_from_env():
    """
    Synchronizes the project owner's administrator account using production environment variables:
    ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_USERNAME, ADMIN_FULL_NAME.
    Preserves all existing data. Never exposes passwords. Idempotent.
    """
    admin_password = os.environ.get('ADMIN_PASSWORD')
    admin_email = os.environ.get('ADMIN_EMAIL')
    admin_username = os.environ.get('ADMIN_USERNAME')
    admin_full_name = os.environ.get('ADMIN_FULL_NAME')

    # If no custom admin credentials are provided in the environment, skip sync
    if not (admin_password or admin_email):
        return False

    try:
        primary_plant = Plant.query.first()
        plant_id = primary_plant.id if primary_plant else None

        # Look for existing admin user by username, email, or role
        admin_user = None
        if admin_username:
            admin_user = User.query.filter_by(username=admin_username).first()
        if not admin_user and admin_email:
            admin_user = User.query.filter_by(email=admin_email).first()
        if not admin_user:
            admin_user = User.query.filter_by(role='Admin').first()

        if admin_user:
            if admin_email:
                admin_user.email = admin_email
            if admin_username:
                admin_user.username = admin_username
            if admin_full_name:
                admin_user.full_name = admin_full_name
            if admin_password:
                admin_user.set_password(admin_password)
            db.session.commit()
            return True
        else:
            new_admin = User(
                username=admin_username or "admin",
                email=admin_email or "admin@sludgewise.ai",
                full_name=admin_full_name or "Project Owner Administrator",
                role="Admin",
                plant_id=plant_id
            )
            new_admin.set_password(admin_password or "Admin@123")
            db.session.add(new_admin)
            db.session.commit()
            return True
    except Exception:
        db.session.rollback()
        return False
