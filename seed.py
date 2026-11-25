import os
from datetime import datetime, date, timedelta
from app import create_app
from app.models import (
    db, User, Plant, SludgeBatch, LabAnalysis, DewateringLog, 
    DisposalManifest, WastewaterLog, HandlingIssue,
    TreatmentTechnology, RecommendationRecord, TechnologyScore,
    SimulationRecord, CostAnalysisRecord, TechnologyCostItem,
    FinancialScenarioRecord, StorageArea, SludgeInventory,
    StorageAssignment, StorageInspection, TransportRecord,
    TransportStatusHistory, DisposalRecord, UploadedDocument,
    ComplianceRule, ComplianceChecklistItem, ComplianceAuditLog, SystemSetting
)
from app.engine.diagnostics import get_diagnostic_recommendation
from app.engine.recommendations import (
    TREATMENT_TECHNOLOGIES_CATALOG,
    calculate_sludge_mass_balance,
    evaluate_treatment_technologies
)
from app.engine.simulator import simulate_volume_reduction
from app.engine.cost_analysis import (
    TECHNOLOGY_COST_BENCHMARKS,
    compare_treatment_technologies,
    generate_scenario_analysis
)
from app.engine.compliance import (
    seed_compliance_framework,
    update_checklist_item
)
from app.engine.gap_analysis import create_default_gap_assessment
import json

app = create_app()

def seed_database():
    with app.app_context():
        # Ensure uploads directory exists
        upload_dir = app.config.get('UPLOAD_FOLDER', os.path.join(app.root_path, 'static', 'uploads', 'reports'))
        os.makedirs(upload_dir, exist_ok=True)
        
        # Create a sample PDF certificate mock
        sample_report_path = os.path.join(upload_dir, "SAMPLE_CERT_ANALYTICAL_LAB_01.pdf")
        if not os.path.exists(sample_report_path):
            with open(sample_report_path, "wb") as f:
                f.write(b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>>>endobj\nxref\n0 4\n0000000000 65535 f\n0000000010 00000 n\n0000000060 00000 n\n0000000115 00000 n\ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n212\n%%EOF\n")

        # Drop all and recreate schema
        db.drop_all()
        db.create_all()
        print("Database schema created successfully.")

        # 1. Seed Industrial Plants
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

        db.session.add_all([primary_plant, pharma_plant, dairy_plant])
        db.session.commit()
        print("Industrial plants seeded.")

        # 2. Seed Users
        admin_user = User(
            username="admin",
            email="admin@sludgewise.ai",
            full_name="Lead EHS Systems Admin",
            role="Admin",
            plant_id=primary_plant.id
        )
        admin_user.set_password("Admin@123")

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
        print("Users seeded: admin, engineer, ehs, operator.")

        # 3. Seed Wastewater & Sludge Generation Tracker Records (Last 7 Days)
        today = date.today()
        daily_records = [
            (today - timedelta(days=6), 2850.0, 8550.0, 96.8, "Flash Coagulation (FeCl3) + MBBR"),
            (today - timedelta(days=5), 3100.0, 9610.0, 96.5, "PAC + Polyelectrolyte + Clarifier"),
            (today - timedelta(days=4), 2950.0, 8850.0, 96.2, "Alum + DAF High Load Stream"),
            (today - timedelta(days=3), 3200.0, 9920.0, 96.4, "Flash Coagulation + Primary Clarifier"),
            (today - timedelta(days=2), 3400.0, 10880.0, 96.6, "Normal Production Run"),
            (today - timedelta(days=1), 3350.0, 10385.0, 96.3, "High Color Dyeing Stream Shift"),
            (today, 3250.0, 10075.0, 96.5, "Current Operational Shift")
        ]

        for log_date, ww_m3, wet_kg, moisture, line in daily_records:
            log = WastewaterLog(
                plant_id=primary_plant.id,
                log_date=log_date,
                wastewater_treated_m3=ww_m3,
                wet_sludge_kg=wet_kg,
                moisture_pct=moisture,
                treatment_line=line,
                operator_notes="Standard chemical coagulant dosage maintained. Floc formation stable."
            )
            log.calculate_metrics()
            db.session.add(log)

        # Also add a couple records for other plants
        log_pharma = WastewaterLog(
            plant_id=pharma_plant.id,
            log_date=today,
            wastewater_treated_m3=1800.0,
            wet_sludge_kg=7200.0,
            moisture_pct=97.0,
            treatment_line="Fenton Oxidation + Tertiary Neutralization",
            operator_notes="High COD solvent washdown treated."
        )
        log_pharma.calculate_metrics()
        db.session.add(log_pharma)

        db.session.commit()
        print("Historical wastewater generation tracker records seeded.")

        # 4. Seed Realistic Sludge Batches
        # Batch 1: Primary Textile Chemical Sludge (Sent to Cement Kiln AFR)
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
        db.session.commit()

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
            remarks="Low heavy metal profile. High organic fraction suitable for cement kiln AFR co-processing.",
            report_filename="SAMPLE_CERT_ANALYTICAL_LAB_01.pdf"
        )
        l1.evaluate_compliance()

        d1 = DewateringLog(
            batch_id=b1.id,
            operator_name="Dinesh Verma",
            equipment_type="Plate & Frame Filter Press",
            polymer_type="Cationic Polyacrylamide (CPAM)",
            polymer_dose_kg_t_ds=4.2,
            cycle_time_mins=110,
            final_cake_solids_pct=34.5,
            cake_produced_tons=4.17,
            filtrate_turbidity_ntu=28.0,
            energy_kwh=62.0,
            operating_cost_inr=3800.0
        )
        m1 = DisposalManifest(
            manifest_number="MNF-2026-00441",
            batch_id=b1.id,
            dispatch_date=today - timedelta(days=1),
            disposal_route="Cement Kiln Co-processing (AFR)",
            authorized_facility="UltraTech Cement Co-Processing Unit, Gujarat",
            transporter="GreenWay Clean Logistics Pvt Ltd",
            vehicle_number="GJ-16-AB-8102",
            net_weight_tons=4.17,
            form_10_status="In-Transit",
            safety_officer_approval=True
        )
        db.session.add_all([l1, d1, m1])

        # Batch 2: Pharma Chemical Sludge with Heavy Metals (Sent to TSDF Secured Landfill)
        b2 = SludgeBatch(
            batch_code="APX-2026-H019",
            plant_id=pharma_plant.id,
            generation_date=today - timedelta(days=1),
            sludge_type="Combined/Tertiary Sludge",
            initial_volume_m3=60.0,
            initial_solids_pct=2.8,
            initial_tss_mg_l=28000.0,
            ph=6.4,
            status="Dewatered",
            hazardous_class="Hazardous - Category A (Heavy Metals)",
            notes="Contains tertiary heavy metal precipitates from catalyst wash stream."
        )
        db.session.add(b2)
        db.session.commit()

        l2 = LabAnalysis(
            sample_code="LAB-APX-2026-019",
            batch_id=b2.id,
            plant_id=pharma_plant.id,
            test_date=today - timedelta(days=1),
            ph=6.2,
            moisture_pct=97.2,
            total_solids_pct=2.8,
            tss_mg_l=28000.0,
            cod_mg_kg=78000.0,
            oil_grease_mg_kg=240.0,
            phenol_mg_kg=14.5,  # Exceeds threshold (10)
            sulphide_mg_kg=62.0,  # Exceeds threshold (50)
            chromium_cr=78.0,     # Exceeds threshold (50)
            lead_pb=65.0,         # Exceeds threshold (50)
            cadmium_cd=12.5,      # Exceeds threshold (5)
            nickel_ni=42.0,
            zinc_zn=410.0,        # Exceeds threshold (250)
            copper_cu=145.0,      # Exceeds threshold (100)
            arsenic_as=5.2,       # Exceeds threshold (5)
            organic_fraction_pct=34.0,
            calorific_value_kcal_kg=950.0,
            tclp_pass=False,
            lab_name="SGS Environmental Testing Services",
            tested_by="P. Murugan",
            remarks="Exceeds multiple CPCB Schedule II thresholds for Cr, Pb, Cd, Zn, Phenols. Classified as Hazardous Schedule I Waste.",
            report_filename="SAMPLE_CERT_ANALYTICAL_LAB_01.pdf"
        )
        l2.evaluate_compliance()

        d2 = DewateringLog(
            batch_id=b2.id,
            operator_name="P. Murugan",
            equipment_type="Decanter Centrifuge",
            polymer_type="Polyaluminum Chloride (PAC) + Lime",
            polymer_dose_kg_t_ds=6.5,
            cycle_time_mins=90,
            final_cake_solids_pct=26.8,
            cake_produced_tons=6.27,
            filtrate_turbidity_ntu=72.0,
            energy_kwh=94.0,
            operating_cost_inr=5600.0
        )
        m2 = DisposalManifest(
            manifest_number="MNF-2026-00442",
            batch_id=b2.id,
            dispatch_date=today,
            disposal_route="TSDF Secured Landfill",
            authorized_facility="Tamil Nadu Waste Management Ltd (TNWML TSDF), Gummidipoondi",
            transporter="HazMat Safe Haulage Services",
            vehicle_number="TN-04-E-4519",
            net_weight_tons=6.27,
            form_10_status="Issued",
            safety_officer_approval=True
        )
        db.session.add_all([l2, d2, m2])

        # Batch 3: Dairy Biological Sludge (Suitable for Organic Soil Conditioning / Composting)
        b3 = SludgeBatch(
            batch_code="GPD-2026-O012",
            plant_id=dairy_plant.id,
            generation_date=today,
            sludge_type="Secondary Biological Sludge",
            initial_volume_m3=30.0,
            initial_solids_pct=2.1,
            initial_tss_mg_l=21000.0,
            ph=7.1,
            status="Dewatered",
            hazardous_class="Non-Hazardous (Bio-solids)",
            notes="Wasted activated sludge from dairy biological reactor. High nitrogen/phosphorus."
        )
        db.session.add(b3)
        db.session.commit()

        l3 = LabAnalysis(
            sample_code="LAB-GPD-2026-012",
            batch_id=b3.id,
            plant_id=dairy_plant.id,
            test_date=today,
            ph=7.2,
            moisture_pct=97.9,
            total_solids_pct=2.1,
            tss_mg_l=21000.0,
            cod_mg_kg=35000.0,
            oil_grease_mg_kg=35.0,
            phenol_mg_kg=0.2,
            sulphide_mg_kg=4.0,
            chromium_cr=1.2,
            lead_pb=0.6,
            cadmium_cd=0.1,
            nickel_ni=1.5,
            zinc_zn=45.0,
            copper_cu=18.0,
            arsenic_as=0.05,
            organic_fraction_pct=76.0,
            calorific_value_kcal_kg=2900.0,
            tclp_pass=True,
            lab_name="AgroClean Soil & Water Testing",
            tested_by="Kavita Deshmukh",
            remarks="Excellent bio-solids nutrient profile. Heavy metals negligible. Approved for co-composting."
        )
        l3.evaluate_compliance()

        d3 = DewateringLog(
            batch_id=b3.id,
            operator_name="Sanjay Mane",
            equipment_type="Multi-Disc Screw Press",
            polymer_type="Cationic Polyacrylamide (CPAM)",
            polymer_dose_kg_t_ds=3.8,
            cycle_time_mins=80,
            final_cake_solids_pct=22.5,
            cake_produced_tons=2.8,
            filtrate_turbidity_ntu=18.0,
            energy_kwh=32.0,
            operating_cost_inr=1900.0
        )
        m3 = DisposalManifest(
            manifest_number="MNF-2026-00443",
            batch_id=b3.id,
            dispatch_date=today,
            disposal_route="Composting / Organic Soil Conditioning",
            authorized_facility="Sahyadri Agro Compost & Bio-Fertilizer Unit",
            transporter="AgroLogistics Cooperative",
            vehicle_number="MH-42-T-1188",
            net_weight_tons=2.8,
            form_10_status="Issued",
            safety_officer_approval=True
        )
        db.session.add_all([l3, d3, m3])

        # Batch 4: Primary DAF Float Sludge (Freshly Generated)
        b4 = SludgeBatch(
            batch_code="IND-2026-B082",
            plant_id=primary_plant.id,
            generation_date=today,
            sludge_type="DAF Float Sludge",
            initial_volume_m3=50.0,
            initial_solids_pct=4.0,
            initial_tss_mg_l=40000.0,
            ph=7.4,
            status="Generated",
            hazardous_class="Under Evaluation",
            notes="Collected from DAF scum skimmer. Awaiting lab testing and dewatering cycle."
        )
        db.session.add(b4)

        # 5. Seed Handling Difficulty Operational Logs
        rec1 = get_diagnostic_recommendation("Dewatering", "Filter Cloth Blinding & Poor Cake Release")
        issue1 = HandlingIssue(
            plant_id=primary_plant.id,
            batch_id=b1.id,
            process_stage="Dewatering",
            issue_type="Filter Cloth Blinding & Poor Cake Release",
            severity="High",
            priority="High",
            operational_impact=rec1.get('operational_impact', 'Filtration cycle doubled; manual scraping risk'),
            description="Recessed plate filter press chamber #14-22 experiencing heavy sticky cake adherence. Cloth blinding detected after 18 cycles.",
            possible_causes=rec1['causes'],
            suggested_actions=rec1['actions'],
            status="In-Progress",
            reported_by="Dinesh Verma (Filter Press Operator)",
            reported_at=datetime.utcnow() - timedelta(hours=6)
        )

        rec2 = get_diagnostic_recommendation("Thickening", "Rising / Floating Sludge in Gravity Thickener")
        issue2 = HandlingIssue(
            plant_id=primary_plant.id,
            batch_id=b4.id,
            process_stage="Thickening",
            issue_type="Rising / Floating Sludge in Gravity Thickener",
            severity="Medium",
            priority="High",
            operational_impact=rec2.get('operational_impact', 'Supernatant solids loss'),
            description="Sludge blanket in primary thickener floating to surface near overflow weir. Slight nitrogen bubble gasification observed.",
            possible_causes=rec2['causes'],
            suggested_actions=rec2['actions'],
            status="Open",
            reported_by="Ramesh Patel (Plant Engineer)",
            reported_at=datetime.utcnow() - timedelta(hours=3)
        )

        rec3 = get_diagnostic_recommendation("Thickening", "Odor & H2S Gas Evolution")
        issue3 = HandlingIssue(
            plant_id=pharma_plant.id,
            batch_id=b2.id,
            process_stage="Thickening",
            issue_type="Odor & H2S Gas Evolution",
            severity="Critical",
            priority="Critical",
            operational_impact=rec3.get('operational_impact', 'Severe operator respiratory hazard and corrosion risk'),
            description="Enclosed thickener sumps triggered fixed electrochemical H2S gas detector at 12 ppm during stagnant overnight shutdown.",
            possible_causes=rec3['causes'],
            suggested_actions=rec3['actions'],
            status="Resolved",
            reported_by="Dr. S. Sundaram",
            reported_at=datetime.utcnow() - timedelta(days=2),
            resolved_at=datetime.utcnow() - timedelta(days=1),
            resolution_notes="Dosed 25 kg Ferric Chloride into sump inlet to bind sulfide as FeS precipitate. Forced exhaust blower operated for 45 minutes; H2S dropped to 0.4 ppm."
        )

        db.session.add_all([issue1, issue2, issue3])
        db.session.commit()

        # 6. Seed Treatment Technology Catalog (Phase 3)
        tech_entities = {}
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
            tech_entities[name] = tech

        db.session.commit()
        print("Treatment technology catalog seeded (7 industrial technologies).")

        # 7. Seed Past Recommendations (Demonstration History)
        sample_runs = [
            {
                'plant': primary_plant,
                'batch': b1,
                'sludge_type': "Primary Chemical Sludge",
                'current_moisture_pct': 96.8,
                'daily_sludge_kg': 9500.0,
                'desired_solids_pct': 35.0,
                'available_land': "Moderate (50-200 m²)",
                'electricity_availability': "Standard 3-Phase Grid",
                'budget_category': "Balanced CapEx/OpEx",
                'operational_mode': "Batch / Single Shift",
                'handling_difficulty': "Abrasive / Mineral"
            },
            {
                'plant': pharma_plant,
                'batch': b2,
                'sludge_type': "Combined/Tertiary Sludge",
                'current_moisture_pct': 97.2,
                'daily_sludge_kg': 12000.0,
                'desired_solids_pct': 28.0,
                'available_land': "Very Limited (< 50 m²)",
                'electricity_availability': "Surplus / Captive Power",
                'budget_category': "High Automation CapEx",
                'operational_mode': "Continuous 24/7 Automated",
                'handling_difficulty': "Odor / H2S Sensitive"
            },
            {
                'plant': dairy_plant,
                'batch': b3,
                'sludge_type': "Secondary Biological Sludge",
                'current_moisture_pct': 97.5,
                'daily_sludge_kg': 4500.0,
                'desired_solids_pct': 22.0,
                'available_land': "Moderate (50-200 m²)",
                'electricity_availability': "Limited / Low Power",
                'budget_category': "Balanced CapEx/OpEx",
                'operational_mode': "Continuous 24/7 Automated",
                'handling_difficulty': "Sticky / Oily"
            }
        ]

        for srun in sample_runs:
            mb = calculate_sludge_mass_balance(
                srun['daily_sludge_kg'],
                srun['current_moisture_pct'],
                srun['desired_solids_pct']
            )
            eval_res = evaluate_treatment_technologies({
                'sludge_type': srun['sludge_type'],
                'current_moisture_pct': srun['current_moisture_pct'],
                'daily_sludge_kg': srun['daily_sludge_kg'],
                'desired_solids_pct': srun['desired_solids_pct'],
                'available_land': srun['available_land'],
                'electricity_availability': srun['electricity_availability'],
                'budget_category': srun['budget_category'],
                'operational_mode': srun['operational_mode'],
                'handling_difficulty': srun['handling_difficulty']
            })

            rec = RecommendationRecord(
                plant_id=srun['plant'].id,
                batch_id=srun['batch'].id,
                created_by_id=admin_user.id,
                sludge_type=srun['sludge_type'],
                current_moisture_pct=srun['current_moisture_pct'],
                current_solids_pct=mb['current_solids_pct'],
                daily_sludge_kg=srun['daily_sludge_kg'],
                desired_solids_pct=srun['desired_solids_pct'],
                available_land=srun['available_land'],
                electricity_availability=srun['electricity_availability'],
                budget_category=srun['budget_category'],
                operational_mode=srun['operational_mode'],
                handling_difficulty=srun['handling_difficulty'],
                weights_json=json.dumps(eval_res.get('weights_used', {})),
                dry_solids_kg=mb['dry_solids_kg'],
                initial_water_kg=mb['initial_water_kg'],
                final_sludge_kg=mb['final_sludge_kg'],
                water_removed_kg=mb['water_removed_kg'],
                volume_reduction_pct=mb['volume_reduction_pct'],
                top_technology_name=eval_res['top_technology'],
                top_suitability_score=eval_res['top_score'],
                summary_notes=eval_res['summary'],
                created_at=datetime.now() - timedelta(days=1)
            )
            db.session.add(rec)
            db.session.flush()

            for item in eval_res['ranked_technologies']:
                tech_score = TechnologyScore(
                    recommendation_id=rec.id,
                    technology_id=tech_entities.get(item['name']).id if item['name'] in tech_entities else None,
                    technology_name=item['name'],
                    suitability_score=item['score'],
                    rank=item['rank'],
                    is_recommended=item['is_recommended'],
                    feasibility_status=item['feasibility_status'],
                    criterion_scores_json=json.dumps(item.get('criterion_scores', {})),
                    reasons="\n".join(item['reasons']),
                    limitations="\n".join(item['limitations'])
                )
                db.session.add(tech_score)

        db.session.commit()
        print("Historical recommendation records seeded successfully.")

        # 8. Seed Historical Sludge Volume Reduction Simulations (Phase 4)
        sample_simulations = [
            {
                'name': "Filter Press High Dryness Optimization Run",
                'plant': primary_plant,
                'batch': b1,
                'method': "Filter Press",
                'mass': 10000.0,
                'moisture': 96.5,
                'target_solids': 35.0,
                'notes': "Baseline simulation for recessed chamber plate filter press using CPAM conditioning."
            },
            {
                'name': "Apex CETP Decanter Centrifuge Sizing",
                'plant': pharma_plant,
                'batch': b2,
                'method': "Centrifuge",
                'mass': 12000.0,
                'moisture': 97.2,
                'target_solids': 28.0,
                'notes': "Continuous enclosed decanter centrifuge for toxic VOC & H2S odor containment."
            },
            {
                'name': "Dairy ETP Screw Press Dewatering Trial",
                'plant': dairy_plant,
                'batch': b3,
                'method': "Screw Press",
                'mass': 5000.0,
                'moisture': 97.5,
                'target_solids': 24.0,
                'notes': "Slow RPM multi-disc volute press for oily biological DAF/WAS sludge."
            }
        ]

        for s in sample_simulations:
            res = simulate_volume_reduction(
                initial_wet_mass_kg=s['mass'],
                initial_moisture_pct=s['moisture'],
                target_solids_pct=s['target_solids'],
                treatment_method=s['method']
            )
            sim_rec = SimulationRecord(
                simulation_name=s['name'],
                plant_id=s['plant'].id,
                batch_id=s['batch'].id,
                created_by_id=admin_user.id,
                treatment_method=s['method'],
                initial_wet_mass_kg=s['mass'],
                initial_moisture_pct=s['moisture'],
                initial_solids_pct=res['initial_solids_pct'],
                target_solids_pct=s['target_solids'],
                dry_solids_kg=res['dry_solids_kg'],
                initial_water_kg=res['initial_water_kg'],
                final_wet_mass_kg=res['final_wet_mass_kg'],
                final_water_kg=res['final_water_kg'],
                water_removed_kg=res['water_removed_kg'],
                mass_reduction_pct=res['mass_reduction_pct'],
                notes=s['notes'],
                created_at=datetime.now() - timedelta(days=1)
            )
            db.session.add(sim_rec)

        db.session.commit()
        print("Volume reduction simulation records seeded successfully (Phase 4).")

        # 9. Seed Sludge Treatment Cost Analyses & Technology Comparisons (Phase 5)
        sample_cost_analyses = [
            {
                'title': "Mechanical Dewatering Options (Filter Press vs Centrifuge vs Screw Press)",
                'plant': primary_plant,
                'batch': b1,
                'wet_mass': 10000.0,
                'dry_solids': 350.0,
                'days': 330,
                'techs': ['Filter Press', 'Centrifuge', 'Screw Press'],
                'notes': "Life-cycle cost comparison for Industrial Textile ETP treating 10,000 kg/day raw sludge."
            },
            {
                'title': "Centrifuge vs Thermal Drying Sizing Evaluation",
                'plant': pharma_plant,
                'batch': b2,
                'wet_mass': 12000.0,
                'dry_solids': 336.0,
                'days': 330,
                'techs': ['Centrifuge', 'Thermal Drying'],
                'notes': "Comparison between enclosed mechanical decanter and high-temperature thermal drying for toxic VOC sludge."
            },
            {
                'title': "Dairy ETP Low-Carbon Options (Screw Press vs Solar Drying)",
                'plant': dairy_plant,
                'batch': b3,
                'wet_mass': 4500.0,
                'dry_solids': 112.5,
                'days': 300,
                'techs': ['Screw Press', 'Solar Sludge Drying'],
                'notes': "Evaluating slow RPM volute screw press against greenhouse solar drying for biological dairy sludge."
            }
        ]

        for sc_data in sample_cost_analyses:
            tech_inputs = []
            for t_name in sc_data['techs']:
                bm = TECHNOLOGY_COST_BENCHMARKS[t_name]
                tech_inputs.append({
                    'technology_name': t_name,
                    'equipment_cost': bm['equipment_cost'],
                    'installation_cost': bm['installation_cost'],
                    'civil_cost': bm['civil_cost'],
                    'additional_setup_cost': bm['additional_setup_cost'],
                    'daily_electricity_kwh': bm['daily_electricity_kwh'],
                    'electricity_tariff': bm['electricity_tariff'],
                    'daily_chemical_kg': bm['daily_chemical_kg'],
                    'chemical_cost_per_kg': bm['chemical_cost_per_kg'],
                    'daily_labour_cost': bm['daily_labour_cost'],
                    'daily_maintenance_cost': bm['daily_maintenance_cost'],
                    'daily_transport_cost': bm['daily_transport_cost'],
                    'daily_disposal_mass_kg': bm['default_disposal_mass_kg'],
                    'disposal_cost_per_kg': bm['disposal_cost_per_kg'],
                    'operating_days': sc_data['days']
                })

            comp = compare_treatment_technologies(
                tech_inputs,
                daily_wet_sludge_kg=sc_data['wet_mass'],
                daily_dry_solids_kg=sc_data['dry_solids']
            )

            cost_rec = CostAnalysisRecord(
                title=sc_data['title'],
                plant_id=sc_data['plant'].id,
                batch_id=sc_data['batch'].id,
                created_by_id=admin_user.id,
                daily_wet_sludge_kg=sc_data['wet_mass'],
                daily_dry_solids_kg=sc_data['dry_solids'],
                operating_days_per_year=sc_data['days'],
                notes=sc_data['notes'],
                is_valid_comparison=comp['all_complete'],
                comparison_status=comp['comparison_status'],
                created_at=datetime.now() - timedelta(days=1)
            )

            if comp['lowest_cost_option']:
                cost_rec.lowest_cost_tech_name = comp['lowest_cost_option']['lowest_annual_opex']['technology_name']
                cost_rec.lowest_annual_opex = comp['lowest_cost_option']['lowest_annual_opex']['annual_opex']
                cost_rec.lowest_first_year_cost = comp['lowest_cost_option']['lowest_first_year']['first_year_total_cost']
                cost_rec.lowest_capex = comp['lowest_cost_option']['lowest_capex']['total_capex']

            db.session.add(cost_rec)
            db.session.flush()

            for item_eval in comp['items']:
                t_obj = tech_entities.get(item_eval['technology_name'])
                ci = TechnologyCostItem(
                    analysis_id=cost_rec.id,
                    technology_name=item_eval['technology_name'],
                    technology_id=t_obj.id if t_obj else None,
                    equipment_cost=item_eval['equipment_cost'],
                    installation_cost=item_eval['installation_cost'],
                    civil_cost=item_eval['civil_cost'],
                    additional_setup_cost=item_eval['additional_setup_cost'],
                    total_capex=item_eval['total_capex'],
                    daily_electricity_kwh=item_eval['daily_electricity_kwh'],
                    electricity_tariff=item_eval['electricity_tariff'],
                    daily_chemical_kg=item_eval['daily_chemical_kg'],
                    chemical_cost_per_kg=item_eval['chemical_cost_per_kg'],
                    daily_labour_cost=item_eval['daily_labour_cost'],
                    daily_maintenance_cost=item_eval['daily_maintenance_cost'],
                    daily_transport_cost=item_eval['daily_transport_cost'],
                    daily_disposal_mass_kg=item_eval['daily_disposal_mass_kg'],
                    disposal_cost_per_kg=item_eval['disposal_cost_per_kg'],
                    operating_days=item_eval['operating_days'],
                    daily_electricity_cost=item_eval['daily_electricity_cost'],
                    daily_chemical_cost=item_eval['daily_chemical_cost'],
                    daily_disposal_cost=item_eval['daily_disposal_cost'],
                    daily_opex=item_eval['daily_opex'],
                    annual_opex=item_eval['annual_opex'],
                    first_year_total_cost=item_eval['first_year_total_cost'],
                    cost_per_kg_wet_sludge=item_eval['cost_per_kg_wet_sludge'],
                    cost_per_kg_dry_solids=item_eval['cost_per_kg_dry_solids'],
                    is_complete=item_eval['is_complete']
                )
                db.session.add(ci)

            scenarios = generate_scenario_analysis(tech_inputs)
            for sc_name, sc_info in scenarios.items():
                fs = FinancialScenarioRecord(
                    analysis_id=cost_rec.id,
                    scenario_name=sc_name,
                    description=sc_info['description'],
                    results_json=json.dumps(sc_info['tech_results'])
                )
                db.session.add(fs)

        db.session.commit()
        print("Sludge treatment cost comparisons seeded successfully (Phase 5).")

        # 10. Seed Sludge Storage Areas, Inventory, Inspections, Transportation & Disposal (Phase 6)
        sa1 = StorageArea(
            plant_id=primary_plant.id,
            area_code="SA-IND-BAY01",
            name="Covered Hazardous Sludge Bay 1",
            location="North Perimeter ETP Block",
            storage_type="Covered Hazardous Shed",
            capacity_kg=60000.0,
            current_quantity_kg=10000.0,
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
            current_quantity_kg=0.0,
            storage_condition="Good",
            responsible_operator="Dinesh Rathod",
            warning_threshold_pct=80.0,
            max_storage_days_limit=60
        )
        sa3 = StorageArea(
            plant_id=pharma_plant.id,
            area_code="SA-APX-SHED01",
            name="Enclosed Toxic Sludge Shed A",
            location="Central CETP Waste Storage Yard",
            storage_type="Covered Hazardous Shed",
            capacity_kg=50000.0,
            current_quantity_kg=12000.0,
            storage_condition="Requires Maintenance",
            responsible_operator="Vikas Varma",
            warning_threshold_pct=85.0,
            max_storage_days_limit=90
        )
        sa4 = StorageArea(
            plant_id=dairy_plant.id,
            area_code="SA-GPD-BIO01",
            name="Covered Bio-Solids Composting Yard",
            location="East Agro Block, Baramati MIDC",
            storage_type="Concrete Drying Bed",
            capacity_kg=30000.0,
            current_quantity_kg=8000.0,
            storage_condition="Good",
            responsible_operator="Sanjay Mane",
            warning_threshold_pct=85.0,
            max_storage_days_limit=60
        )
        db.session.add_all([sa1, sa2, sa3, sa4])
        db.session.flush()

        inv1 = SludgeInventory(
            plant_id=primary_plant.id,
            batch_id=b1.id,
            current_storage_area_id=sa1.id,
            wet_mass_kg=8500.0,
            moisture_pct=65.5,
            dry_solids_kg=2932.5,
            storage_status='Disposed',
            disposal_status='Disposed via Cement Kiln Co-processing (AFR)',
            last_updated=datetime.now()
        )
        inv2 = SludgeInventory(
            plant_id=pharma_plant.id,
            batch_id=b2.id,
            current_storage_area_id=sa3.id,
            wet_mass_kg=12000.0,
            moisture_pct=73.2,
            dry_solids_kg=3216.0,
            storage_status='Dispatched',
            disposal_status='In Transit',
            last_updated=datetime.now()
        )
        inv3 = SludgeInventory(
            plant_id=dairy_plant.id,
            batch_id=b3.id,
            current_storage_area_id=sa4.id,
            wet_mass_kg=8000.0,
            moisture_pct=77.5,
            dry_solids_kg=1800.0,
            storage_status='In Storage',
            disposal_status='Stored',
            last_updated=datetime.now()
        )
        inv4 = SludgeInventory(
            plant_id=primary_plant.id,
            batch_id=b4.id,
            current_storage_area_id=sa1.id,
            wet_mass_kg=10000.0,
            moisture_pct=80.0,
            dry_solids_kg=2000.0,
            storage_status='In Storage',
            disposal_status='Stored',
            last_updated=datetime.now()
        )
        db.session.add_all([inv1, inv2, inv3, inv4])
        db.session.flush()

        assign1 = StorageAssignment(
            inventory_id=inv1.id,
            storage_area_id=sa1.id,
            action_type="Initial Storage",
            quantity_kg=8500.0,
            start_date=date.today() - timedelta(days=5),
            operator_name="Mahesh Solanki",
            notes="Initial cake storage post-filter press cycle"
        )
        assign2 = StorageAssignment(
            inventory_id=inv2.id,
            storage_area_id=sa3.id,
            action_type="Initial Storage",
            quantity_kg=12000.0,
            start_date=date.today() - timedelta(days=3),
            operator_name="Vikas Varma",
            notes="Toxic API sludge sealed in containment bay"
        )
        assign3 = StorageAssignment(
            inventory_id=inv3.id,
            storage_area_id=sa4.id,
            action_type="Initial Storage",
            quantity_kg=8000.0,
            start_date=date.today() - timedelta(days=2),
            operator_name="Sanjay Mane",
            notes="Dairy biological biosolids staged at Baramati composting bay"
        )
        assign4 = StorageAssignment(
            inventory_id=inv4.id,
            storage_area_id=sa1.id,
            action_type="Initial Storage",
            quantity_kg=10000.0,
            start_date=date.today(),
            operator_name="Mahesh Solanki",
            notes="DAF float cake staged in Bay 1 pending TCLP clearance"
        )
        db.session.add_all([assign1, assign2, assign3, assign4])

        insp1 = StorageInspection(
            storage_area_id=sa1.id,
            inspection_date=date.today() - timedelta(days=2),
            inspector_name="Rajesh Sharma (Safety Officer)",
            leakage_spillage=False,
            leachate_accumulation=False,
            unusual_odour=False,
            damaged_containers=False,
            improper_labelling=False,
            overflow_risk=False,
            poor_ventilation=False,
            housekeeping_condition="Good",
            severity="Low",
            observations="Containment bund clean, placards clearly visible.",
            status="Pass"
        )
        insp2 = StorageInspection(
            storage_area_id=sa3.id,
            inspection_date=date.today() - timedelta(days=1),
            inspector_name="Rajesh Sharma (Safety Officer)",
            leakage_spillage=False,
            leachate_accumulation=True,
            unusual_odour=True,
            damaged_containers=False,
            improper_labelling=False,
            overflow_risk=False,
            poor_ventilation=True,
            housekeeping_condition="Fair",
            severity="High",
            observations="Mild leachate accumulation in corner sump; ventilation exhaust fan 2 vibration detected.",
            corrective_action="Pump out leachate collection sump into equalization basin; service exhaust fan motor.",
            status="Flagged"
        )
        db.session.add_all([insp1, insp2])

        t1 = TransportRecord(
            tracking_number="TR-202603-001",
            inventory_id=inv1.id,
            batch_id=b1.id,
            transporter_name="GreenWay Clean Logistics Pvt Ltd",
            vehicle_registration="GJ-06-AB-9921",
            driver_name="Ramesh Kumar Patel",
            driver_contact="+91 98251 77301",
            dispatch_date=date.today() - timedelta(days=2),
            dispatch_time="08:30",
            transport_quantity_kg=8500.0,
            destination_facility="UltraTech Cement Co-Processing Unit, Gujarat",
            authorisation_details="SPCB/HAZ-TRANS/AUTH/2026/892",
            current_status="Delivered",
            manifest_filename="SAMPLE_CERT_ANALYTICAL_LAB_01.pdf",
            notes="Form 10 hazardous waste manifest issued. Enclosed steel tipper truck."
        )
        t2 = TransportRecord(
            tracking_number="TR-202603-002",
            inventory_id=inv2.id,
            batch_id=b2.id,
            transporter_name="Gujarat Enviro Trans Logistics",
            vehicle_registration="GJ-12-TX-4410",
            driver_name="Sanjay Bhai Gohil",
            driver_contact="+91 94260 88219",
            dispatch_date=date.today() - timedelta(hours=4),
            dispatch_time="11:15",
            transport_quantity_kg=12000.0,
            destination_facility="Gujarat Enviro Infrastructure TSDF Landfill",
            authorisation_details="SPCB/HAZ-TRANS/AUTH/2026/410",
            current_status="In Transit",
            notes="En-route to TSDF secured landfill. GPS tracking operational."
        )
        db.session.add_all([t1, t2])
        db.session.flush()

        th1 = TransportStatusHistory(
            transport_record_id=t1.id,
            previous_status=None,
            new_status="Dispatched",
            updated_by="Logistics Coordinator",
            location_checkpoint="ETP Gate 1 Weighbridge",
            remarks="Gross mass 28,450 kg verified. Form 10 signed.",
            timestamp=datetime.now() - timedelta(days=2)
        )
        th2 = TransportStatusHistory(
            transport_record_id=t1.id,
            previous_status="Dispatched",
            new_status="In Transit",
            updated_by="Logistics Coordinator",
            location_checkpoint="NH-48 Bharuch Toll Checkpoint",
            remarks="Transit inspection normal. Seal intact.",
            timestamp=datetime.now() - timedelta(days=2, hours=3)
        )
        th3 = TransportStatusHistory(
            transport_record_id=t1.id,
            previous_status="In Transit",
            new_status="Delivered",
            updated_by="UltraTech Receiving Officer",
            location_checkpoint="UltraTech Cement Gate 2 Receiving Bay",
            remarks="Consignment accepted for AFR co-processing.",
            timestamp=datetime.now() - timedelta(days=1)
        )

        th4 = TransportStatusHistory(
            transport_record_id=t2.id,
            previous_status=None,
            new_status="Dispatched",
            updated_by="Logistics Coordinator",
            location_checkpoint="Apex Pharma CETP Gate",
            remarks="Manifest issued and vehicle departed.",
            timestamp=datetime.now() - timedelta(hours=4)
        )
        th5 = TransportStatusHistory(
            transport_record_id=t2.id,
            previous_status="Dispatched",
            new_status="In Transit",
            updated_by="Logistics Coordinator",
            location_checkpoint="Ankleshwar Bypass Checkpoint",
            remarks="In transit under GPS speed monitoring.",
            timestamp=datetime.now() - timedelta(hours=2)
        )
        db.session.add_all([th1, th2, th3, th4, th5])

        disp1 = DisposalRecord(
            disposal_code="DISP-202603-001",
            inventory_id=inv1.id,
            batch_id=b1.id,
            transport_record_id=t1.id,
            facility_name="UltraTech Cement Co-Processing Unit, Gujarat",
            facility_address="Kovaya, Taluka Rajula, Amreli District, Gujarat - 365541",
            facility_authorisation="CPCB/AFR/CO-PROC/2026/09",
            disposal_method="Cement Kiln Co-processing (AFR)",
            quantity_received_kg=8500.0,
            receipt_date=date.today() - timedelta(days=1),
            receiving_officer="Dr. K. M. Joshi (AFR Plant Head)",
            is_confirmed=True,
            weighbridge_slip_filename="SAMPLE_CERT_ANALYTICAL_LAB_01.pdf",
            certificate_filename="SAMPLE_CERT_ANALYTICAL_LAB_01.pdf",
            remarks="Calorific value substituted in precalciner kiln without heavy-metal emission exceedances."
        )
        db.session.add(disp1)
        b1.status = 'Disposed'

        db.session.commit()
        print("Storage areas, inventory, inspections, transport, and disposal records seeded successfully (Phase 6).")

        # 8. Seed Compliance Framework & Baseline Checklists (Phase 7 & 8)
        seed_compliance_framework()
        print("Statutory compliance framework & baseline checklist templates seeded.")

        # Update sample checklist items to show realistic compliance progress
        c_items = ComplianceChecklistItem.query.filter_by(plant_id=primary_plant.id).all()
        if len(c_items) >= 4:
            # Item 1: Sludge Characterisation -> Complete
            update_checklist_item(
                c_items[0].id,
                status='Complete',
                user_name='Ananya Sharma (EHS Officer)',
                remarks='Full TCLP heavy metals panel completed by Central Analytical Laboratory. Report uploaded.',
                evidence_notes='MoEF&CC Recognized Lab Certificate #LAB-2026-0311 attached.'
            )
            # Item 2: Storage Bay -> Requires Review
            update_checklist_item(
                c_items[1].id,
                status='Requires Review',
                user_name='Ramesh Patel (Plant Engineer)',
                remarks='Leachate sump sensor calibration underway. Impermeable lining verified.',
                evidence_notes='Berm bunding depth 300mm inspected.'
            )
            # Item 3: Form 10 Manifest -> Complete
            update_checklist_item(
                c_items[2].id,
                status='Complete',
                user_name='Ananya Sharma (EHS Officer)',
                remarks='Form 10 physical copy 2 submitted to Regional Office. Consignment copy signed by UltraTech.',
                evidence_notes='Manifest record TR-202603-001 archived with GPS route log.'
            )

        # Seed System Settings
        settings_data = [
            ("MAX_STORAGE_DAYS_LIMIT", "90", "Maximum allowable holding duration under HOWM Rule 8."),
            ("STORAGE_CAPACITY_WARNING_PCT", "85", "Threshold percentage to trigger high yard capacity alert."),
            ("KSPCB_CONSENT_REF", "PCB/WPC/2026/8991", "State Pollution Control Board Consent to Operate reference."),
            ("CPCB_ZONE_OFFICE", "West Zone - Vadodara / South Zone - Bengaluru", "Regional CPCB jurisdictional directorate."),
            ("DEFAULT_ELECTRICITY_TARIFF", "8.50", "Baseline commercial industrial electricity tariff in INR per kWh.")
        ]
        for key, val, desc in settings_data:
            existing_s = SystemSetting.query.filter_by(setting_key=key).first()
            if not existing_s:
                db.session.add(SystemSetting(
                    setting_key=key,
                    setting_value=val,
                    description=desc
                ))
        db.session.commit()
        print("System settings seeded (Phase 7 & 8).")

        # Seed Baseline Practice Gap Assessments across 11 standard areas
        create_default_gap_assessment(
            plant_id=primary_plant.id,
            title="Baseline Sludge Management Gap Assessment - Unit 1",
            assessor_name="Ramesh Patel (Head of EHS)"
        )
        create_default_gap_assessment(
            plant_id=pharma_plant.id,
            title="Hazardous Sludge Regulatory Gap Audit - Apex Bio-Pharma CETP",
            assessor_name="Dr. S. Sundaram (EHS Auditor)"
        )
        print("Practice Gap Analysis seeded across 11 practice domains.")

        print("Handling issues, laboratory analyses, batches, and compliance framework successfully populated.")

if __name__ == '__main__':
    seed_database()
