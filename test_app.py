import io
import uuid
import unittest
from datetime import date
from app import create_app
from app.models import (
    db, User, Plant, SludgeBatch, WastewaterLog, LabAnalysis, HandlingIssue,
    TreatmentTechnology, RecommendationRecord, TechnologyScore, SimulationRecord,
    CostAnalysisRecord, TechnologyCostItem, FinancialScenarioRecord,
    StorageArea, SludgeInventory, StorageAssignment, StorageInspection,
    TransportRecord, TransportStatusHistory, DisposalRecord, UploadedDocument,
    ComplianceRule, ComplianceChecklistItem, ComplianceAuditLog, SystemSetting,
    GapAnalysisAssessment, GapAnalysisItem
)
from app.engine.diagnostics import (
    calculate_generation_metrics, get_diagnostic_recommendation,
    analyze_sludge_generation, interpret_characterisation, REGULATORY_LIMITS
)
from app.engine.recommendations import (
    calculate_sludge_mass_balance, evaluate_treatment_technologies,
    DEFAULT_CRITERIA_WEIGHTS, CRITERIA_LABELS
)
from app.engine.simulator import (
    simulate_volume_reduction, generate_scenario_matrix,
    compare_all_volume_reduction, TECHNOLOGY_OPERATIONAL_PROFILES
)
from app.engine.gap_analysis import create_default_gap_assessment, STANDARD_GAP_AREAS
from app.engine.cost_analysis import (
    calculate_technology_cost,
    compare_treatment_technologies,
    generate_scenario_analysis,
    format_inr,
    TECHNOLOGY_COST_BENCHMARKS
)
from app.engine.lifecycle import (
    assign_batch_to_storage,
    transfer_sludge_between_areas,
    record_storage_inspection,
    validate_and_dispatch_transport,
    update_transport_status,
    record_final_disposal_confirmation,
    get_batch_lifecycle_timeline
)
from app.engine.compliance import (
    evaluate_compliance_status,
    update_checklist_item,
    seed_compliance_framework
)
from app.engine.reports import generate_pdf_report, generate_excel_report

class SludgeWiseMasterTestSuite(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.client = self.app.test_client()

    def login(self, username="admin@sludgewise.ai", password="Admin@123"):
        return self.client.post('/login', data={
            'identifier': username,
            'password': password
        }, follow_redirects=True)

    # ---------------- Phase 1, 2, 3 Regressions ----------------
    def test_unauthenticated_redirect(self):
        response = self.client.get('/', follow_redirects=False)
        self.assertEqual(response.status_code, 302)

    def test_dashboard_integration_all_phases(self):
        res = self.login()
        self.assertEqual(res.status_code, 200)
        # Phase 1 & 2 items
        self.assertIn(b'Wastewater Treated', res.data)
        self.assertIn(b'Wet Sludge Generated', res.data)
        self.assertIn(b'Latest Sludge Laboratory Characterisations', res.data)
        self.assertIn(b'Active Handling Difficulties', res.data)
        # Phase 3 items
        self.assertIn(b'Hybrid Sludge Treatment Recommendation Intelligence', res.data)
        self.assertIn(b'Latest Recommended Technology', res.data)
        # Phase 4 simulator items
        self.assertIn(b'Theoretical Volume Reduction', res.data)
        self.assertIn(b'Dewatering Simulator', res.data)
        self.assertIn(b'Total Simulations Run', res.data)
        self.assertIn(b'Avg Theoretical Reduction', res.data)
        self.assertIn(b'Est. Water Removed', res.data)

    def test_generation_tracker_workflow(self):
        self.login()
        with self.app.app_context():
            plant = Plant.query.first()
            plant_id = plant.id

        res = self.client.post('/generation/add', data={
            'plant_id': plant_id,
            'log_date': date.today().strftime('%Y-%m-%d'),
            'wastewater_treated_m3': '2500.0',
            'wet_sludge_kg': '7500.0',
            'moisture_pct': '96.0',
            'treatment_line': 'Unit Test Train',
            'operator_notes': 'Phase 4 Regression Check'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)

        with self.app.app_context():
            log = WastewaterLog.query.filter_by(operator_notes='Phase 4 Regression Check').first()
            self.assertIsNotNone(log)
            self.assertEqual(log.sludge_generation_rate_kg_m3, 3.0)

    def test_characterisation_workflow(self):
        self.login()
        with self.app.app_context():
            plant = Plant.query.first()
            plant_id = plant.id

        res = self.client.post('/characterisation/new', data={
            'plant_id': plant_id,
            'sample_code': 'LAB-REGRESSION-P4',
            'test_date': date.today().strftime('%Y-%m-%d'),
            'ph': '7.2',
            'moisture_pct': '95.5',
            'total_solids_pct': '4.5',
            'tss_mg_l': '30000',
            'cod_mg_kg': '40000',
            'oil_grease_mg_kg': '70',
            'phenol_mg_kg': '1.0',
            'sulphide_mg_kg': '8.0',
            'chromium_cr': '10.0',
            'lead_pb': '8.0',
            'cadmium_cd': '0.5',
            'nickel_ni': '12.0',
            'zinc_zn': '110.0',
            'copper_cu': '35.0',
            'arsenic_as': '0.3',
            'tclp_pass': 'yes',
            'lab_name': 'Central Lab',
            'remarks': 'Phase 4 Verification'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)

    def test_recommendation_engine_rule_logic(self):
        eval_res = evaluate_treatment_technologies({
            'sludge_type': 'Primary Chemical Sludge',
            'current_moisture_pct': 96.5,
            'daily_sludge_kg': 8000.0,
            'desired_solids_pct': 35.0,
            'available_land': 'Moderate (50-200 m²)',
            'electricity_availability': 'Standard 3-Phase Grid',
            'budget_category': 'Balanced CapEx/OpEx',
            'operational_mode': 'Batch / Single Shift',
            'handling_difficulty': 'Abrasive / Mineral'
        })
        self.assertEqual(eval_res['top_technology'], 'Filter Press')

    # ---------------- Phase 4: Simulator Engine Formulas ----------------
    def test_simulator_formula_known_example(self):
        # Initial Wet Mass = 10,000 kg
        # Initial Moisture = 96.0% (4.0% solids = 400 kg dry solids)
        # Target Final Solids = 32.0%
        # Expected Final Wet Mass = 400 / 0.32 = 1,250 kg
        # Expected Final Water = 1,250 - 400 = 850 kg
        # Expected Water Removed = 9,600 - 850 = 8,750 kg
        # Expected Mass Reduction = ((10,000 - 1,250) / 10,000) * 100 = 87.5%
        res = simulate_volume_reduction(
            initial_wet_mass_kg=10000.0,
            initial_moisture_pct=96.0,
            target_solids_pct=32.0,
            treatment_method='Filter Press'
        )
        self.assertNotIn('error', res)
        self.assertEqual(res['dry_solids_kg'], 400.0)
        self.assertEqual(res['initial_water_kg'], 9600.0)
        self.assertEqual(res['final_wet_mass_kg'], 1250.0)
        self.assertEqual(res['final_water_kg'], 850.0)
        self.assertEqual(res['water_removed_kg'], 8750.0)
        self.assertEqual(res['mass_reduction_pct'], 87.5)
        self.assertTrue(res['is_within_benchmark'])

    def test_simulator_validation_errors(self):
        # Zero mass
        res1 = simulate_volume_reduction(0, 96, 30)
        self.assertIn('error', res1)

        # Moisture out of bounds
        res2 = simulate_volume_reduction(1000, 105, 30)
        self.assertIn('error', res2)

        # Target solids less than initial solids
        res3 = simulate_volume_reduction(1000, 95.0, 3.0)  # Initial solids = 5%, target = 3%
        self.assertIn('error', res3)

    def test_scenario_matrix_generation(self):
        scenarios = generate_scenario_matrix(
            initial_wet_mass_kg=8000.0,
            initial_moisture_pct=96.5
        )
        self.assertEqual(len(scenarios), 4)
        for sc in scenarios:
            self.assertTrue(sc['mass_reduction_pct'] > 0)
            self.assertTrue(sc['final_wet_mass_kg'] < 8000.0)

    # ---------------- Phase 4: Web Routes, Persistence & Exports ----------------
    def test_simulator_web_routes(self):
        self.login()

        # 1. Index page
        res = self.client.get('/simulator/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Sludge Volume Reduction', res.data)
        self.assertIn(b'Dewatering Simulator', res.data)
        self.assertIn(b'Configure Simulator Parameters', res.data)
        self.assertIn(b'Saved Simulation History', res.data)

        # 2. Batch data API
        with self.app.app_context():
            batch = SludgeBatch.query.first()
            batch_id = batch.id
        res_api = self.client.get(f'/simulator/api/batch-data/{batch_id}')
        self.assertEqual(res_api.status_code, 200)
        bdata = res_api.get_json()
        self.assertIn('batch_code', bdata)
        self.assertIn('initial_mass_kg', bdata)

        # 3. Run simulation with persistence
        with self.app.app_context():
            plant = Plant.query.first()
            plant_id = plant.id

        res_sim = self.client.post('/simulator/simulate', data={
            'plant_id': plant_id,
            'simulation_name': 'Test Filter Press Dewatering Run',
            'treatment_method': 'Filter Press',
            'initial_wet_mass_kg': '15000.0',
            'initial_moisture_pct': '96.5',
            'target_solids_pct': '35.0',
            'notes': 'Unit test persistence verification',
            'save_record': 'yes'
        }, follow_redirects=True)
        self.assertEqual(res_sim.status_code, 200)
        self.assertIn(b'Theoretical Mass Reduction', res_sim.data)
        self.assertIn(b'Initial Feed vs. Final Sludge Mass', res_sim.data)

        with self.app.app_context():
            saved_sim = SimulationRecord.query.filter_by(simulation_name='Test Filter Press Dewatering Run').first()
            self.assertIsNotNone(saved_sim)
            self.assertEqual(saved_sim.initial_wet_mass_kg, 15000.0)
            self.assertEqual(saved_sim.target_solids_pct, 35.0)
            sim_id = saved_sim.id

        # 4. Detail view
        res_detail = self.client.get(f'/simulator/{sim_id}')
        self.assertEqual(res_detail.status_code, 200)
        self.assertIn(b'Simulation Report: Test Filter Press Dewatering Run', res_detail.data)

        # 5. Export Printable PDF view
        res_pdf = self.client.get(f'/simulator/export/pdf/{sim_id}')
        self.assertEqual(res_pdf.status_code, 200)
        self.assertIn(b'Theoretical Engineering Mass Balance (Dry Solids Conserved)', res_pdf.data)

        # 6. Export Excel (.xlsx) file
        res_excel = self.client.get(f'/simulator/export/excel/{sim_id}')
        self.assertEqual(res_excel.status_code, 200)
        self.assertEqual(res_excel.mimetype, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertTrue(len(res_excel.data) > 1000)

        # 7. Export CSV file
        res_csv = self.client.get(f'/simulator/export/csv/{sim_id}')
        self.assertEqual(res_csv.status_code, 200)
        self.assertIn(b'SLUDGEWISE AI', res_csv.data)
        self.assertIn(b'Initial Wet Mass', res_csv.data)

        # 8. Delete simulation record
        res_del = self.client.post(f'/simulator/delete/{sim_id}', follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(db.session.get(SimulationRecord, sim_id))

    # ---------------- Phase 5 Cost Analysis Tests ----------------
    def test_phase5_cost_calculations_math(self):
        """Verifies verified mathematical formulas for CAPEX, OPEX, unit costs, and zero division."""
        sample_data = {
            'technology_name': 'Filter Press',
            'equipment_cost': 2000000.0,
            'installation_cost': 300000.0,
            'civil_cost': 500000.0,
            'additional_setup_cost': 200000.0,
            'daily_electricity_kwh': 100.0,
            'electricity_tariff': 8.0,
            'daily_chemical_kg': 20.0,
            'chemical_cost_per_kg': 150.0,
            'daily_labour_cost': 1000.0,
            'daily_maintenance_cost': 600.0,
            'daily_transport_cost': 1200.0,
            'daily_disposal_mass_kg': 2000.0,
            'disposal_cost_per_kg': 1.5,
            'operating_days': 300
        }
        res = calculate_technology_cost(sample_data, daily_wet_sludge_kg=10000.0, daily_dry_solids_kg=400.0)
        
        self.assertTrue(res['is_complete'])
        # CAPEX = 2M + 300k + 500k + 200k = 3,000,000
        self.assertEqual(res['total_capex'], 3000000.0)
        # Daily Electricity = 100 * 8 = 800
        self.assertEqual(res['daily_electricity_cost'], 800.0)
        # Daily Chemical = 20 * 150 = 3000
        self.assertEqual(res['daily_chemical_cost'], 3000.0)
        # Daily Disposal = 2000 * 1.5 = 3000
        self.assertEqual(res['daily_disposal_cost'], 3000.0)
        # Daily OPEX = 800 + 3000 + 1000 + 600 + 1200 + 3000 = 9600
        self.assertEqual(res['daily_opex'], 9600.0)
        # Annual OPEX = 9600 * 300 = 2,880,000
        self.assertEqual(res['annual_opex'], 2880000.0)
        # First-Year Total Cost = 3,000,000 + 2,880,000 = 5,880,000
        self.assertEqual(res['first_year_total_cost'], 5880000.0)
        # Unit Cost per kg wet sludge = 9600 / 10000 = 0.96
        self.assertEqual(res['cost_per_kg_wet_sludge'], 0.96)
        # Unit Cost per kg dry solids = 9600 / 400 = 24.0
        self.assertEqual(res['cost_per_kg_dry_solids'], 24.0)

        # Zero mass edge case (prevents division by zero)
        res_zero = calculate_technology_cost(sample_data, daily_wet_sludge_kg=0.0, daily_dry_solids_kg=0.0)
        self.assertIsNone(res_zero['cost_per_kg_wet_sludge'])
        self.assertIsNone(res_zero['cost_per_kg_dry_solids'])

    def test_phase5_cost_validation_rules(self):
        """Verifies rejection of negative values and enforcement of no lowest-cost claim for incomplete data."""
        # 1. Negative input rejection
        neg_data = {
            'technology_name': 'Filter Press',
            'equipment_cost': -50000.0,
            'installation_cost': 10000.0
        }
        res_neg = calculate_technology_cost(neg_data)
        self.assertIn('error', res_neg)
        self.assertIn('Negative values are not permitted', res_neg['error'])

        # 2. Incomplete data flags
        partial_data = {
            'technology_name': 'Centrifuge',
            'equipment_cost': 4000000.0
            # missing rest
        }
        res_partial = calculate_technology_cost(partial_data)
        self.assertFalse(res_partial['is_complete'])
        self.assertTrue(len(res_partial['missing_fields']) > 0)

        # 3. Rule enforcement: Cannot declare lowest cost if one tech is incomplete
        comp_incomplete = compare_treatment_technologies([
            {
                'technology_name': 'Filter Press',
                'equipment_cost': 2800000.0, 'installation_cost': 400000.0, 'civil_cost': 500000.0,
                'additional_setup_cost': 200000.0, 'daily_electricity_kwh': 80.0, 'electricity_tariff': 8.5,
                'daily_chemical_kg': 20.0, 'chemical_cost_per_kg': 180.0, 'daily_labour_cost': 1200.0,
                'daily_maintenance_cost': 700.0, 'daily_transport_cost': 1500.0, 'daily_disposal_mass_kg': 2000.0,
                'disposal_cost_per_kg': 1.6, 'operating_days': 330
            },
            {
                'technology_name': 'Screw Press',
                'equipment_cost': 3000000.0
                # Incomplete OPEX
            }
        ])
        self.assertFalse(comp_incomplete['all_complete'])
        self.assertIsNone(comp_incomplete['lowest_cost_option'])
        self.assertIn('Comparison Incomplete', comp_incomplete['comparison_status'])

    def test_phase5_cost_analysis_workflow_and_export(self):
        """Tests full end-to-end integration: form, compute, save, detail, Excel export, print view, edit, delete."""
        self.login()

        # 1. Access console
        res_idx = self.client.get('/cost-analysis/')
        self.assertEqual(res_idx.status_code, 200)
        self.assertIn(b'Sludge Treatment Cost Analysis', res_idx.data)

        # 2. Execute comparison and save
        with self.app.app_context():
            plant = Plant.query.first()
            plant_id = plant.id

        res_post = self.client.post('/cost-analysis/compare', data={
            'plant_id': plant_id,
            'title': 'Test Mechanical Dewatering Comparison Unit Test',
            'daily_wet_sludge_kg': '10000',
            'daily_dry_solids_kg': '400',
            'operating_days_per_year': '330',
            'notes': 'Automated unit test execution',
            'save_record': 'yes',
            'selected_technologies': ['Filter Press', 'Screw Press'],
            # Filter Press parameters
            'tech_Filter Press_equipment_cost': '2800000',
            'tech_Filter Press_installation_cost': '450000',
            'tech_Filter Press_civil_cost': '500000',
            'tech_Filter Press_additional_setup_cost': '250000',
            'tech_Filter Press_daily_electricity_kwh': '85',
            'tech_Filter Press_electricity_tariff': '8.5',
            'tech_Filter Press_daily_chemical_kg': '22',
            'tech_Filter Press_chemical_cost_per_kg': '180',
            'tech_Filter Press_daily_labour_cost': '1400',
            'tech_Filter Press_daily_maintenance_cost': '750',
            'tech_Filter Press_daily_transport_cost': '1800',
            'tech_Filter Press_daily_disposal_mass_kg': '2000',
            'tech_Filter Press_disposal_cost_per_kg': '1.6',
            'tech_Filter Press_operating_days': '330',
            # Screw Press parameters
            'tech_Screw Press_equipment_cost': '3100000',
            'tech_Screw Press_installation_cost': '450000',
            'tech_Screw Press_civil_cost': '350000',
            'tech_Screw Press_additional_setup_cost': '200000',
            'tech_Screw Press_daily_electricity_kwh': '38',
            'tech_Screw Press_electricity_tariff': '8.5',
            'tech_Screw Press_daily_chemical_kg': '24',
            'tech_Screw Press_chemical_cost_per_kg': '180',
            'tech_Screw Press_daily_labour_cost': '700',
            'tech_Screw Press_daily_maintenance_cost': '650',
            'tech_Screw Press_daily_transport_cost': '2300',
            'tech_Screw Press_daily_disposal_mass_kg': '2800',
            'tech_Screw Press_disposal_cost_per_kg': '1.6',
            'tech_Screw Press_operating_days': '330'
        }, follow_redirects=True)
        self.assertEqual(res_post.status_code, 200)

        # 3. Verify database persistence
        with self.app.app_context():
            saved_analysis = CostAnalysisRecord.query.filter_by(title='Test Mechanical Dewatering Comparison Unit Test').first()
            self.assertIsNotNone(saved_analysis)
            self.assertTrue(saved_analysis.is_valid_comparison)
            self.assertIsNotNone(saved_analysis.lowest_cost_tech_name)
            self.assertEqual(len(saved_analysis.cost_items), 2)
            self.assertEqual(len(saved_analysis.scenarios), 3) # Optimistic, Normal, High-Cost
            analysis_id = saved_analysis.id

        # 4. Detail View
        res_detail = self.client.get(f'/cost-analysis/{analysis_id}')
        self.assertEqual(res_detail.status_code, 200)
        self.assertIn(b'Comprehensive Side-by-Side Cost Matrix', res_detail.data)
        self.assertIn(b'Financial Scenario Sensitivity Analysis', res_detail.data)

        # 5. Excel Export
        res_excel = self.client.get(f'/cost-analysis/{analysis_id}/export-excel')
        self.assertEqual(res_excel.status_code, 200)
        self.assertEqual(res_excel.mimetype, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertTrue(len(res_excel.data) > 2000)

        # 6. Print Report View
        res_print = self.client.get(f'/cost-analysis/{analysis_id}/print')
        self.assertEqual(res_print.status_code, 200)
        self.assertIn(b'Certified Financial Audit', res_print.data)

        # 7. Edit View
        res_edit = self.client.post(f'/cost-analysis/{analysis_id}/edit', data={
            'title': 'Test Mechanical Dewatering Comparison Unit Test - Edited',
            'operating_days_per_year': '300',
            'notes': 'Updated in unit test'
        }, follow_redirects=True)
        self.assertEqual(res_edit.status_code, 200)

        with self.app.app_context():
            updated = db.session.get(CostAnalysisRecord, analysis_id)
            self.assertEqual(updated.operating_days_per_year, 300)

        # 8. Delete View
        res_del = self.client.post(f'/cost-analysis/{analysis_id}/delete', follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(db.session.get(CostAnalysisRecord, analysis_id))

    def test_dashboard_phase5_integration(self):
        """Verifies dashboard reflects Phase 5 cost metrics."""
        self.login()
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Sludge Treatment Cost Analysis', res.data)
        self.assertIn(b'Lowest-Cost Option', res.data)
        self.assertIn(b'Est. Annual OPEX', res.data)

    # ---------------- Phase 6: Lifecycle, Storage, Inventory, Transport, Disposal ----------------
    def test_phase6_storage_capacity_and_overflow_prevention(self):
        """Tests storage capacity tracking, overflow blocking, and area-to-area transfers."""
        import uuid
        u = uuid.uuid4().hex[:6]
        with self.app.app_context():
            plant = Plant.query.first()
            # 1. Create test storage areas
            area_a = StorageArea(
                plant_id=plant.id,
                area_code=f"BAY-A-{u}",
                name="Test Storage Bay A",
                location="North Yard Yard-1",
                capacity_kg=5000.0,
                current_quantity_kg=0.0,
                storage_type="Covered Hazardous Shed"
            )
            area_b = StorageArea(
                plant_id=plant.id,
                area_code=f"BAY-B-{u}",
                name="Test Storage Bay B",
                location="North Yard Yard-2",
                capacity_kg=3000.0,
                current_quantity_kg=0.0,
                storage_type="Covered Hazardous Shed"
            )
            batch1 = SludgeBatch(
                plant_id=plant.id,
                batch_code=f"BATCH-CAP-1-{u}",
                sludge_type="Chemical Precipitation",
                initial_volume_m3=15.0,
                initial_solids_pct=20.0,
                hazardous_class="Class A Hazardous"
            )
            batch2 = SludgeBatch(
                plant_id=plant.id,
                batch_code=f"BATCH-CAP-2-{u}",
                sludge_type="Biological Secondary",
                initial_volume_m3=8.0,
                initial_solids_pct=15.0,
                hazardous_class="Class B Non-Hazardous"
            )
            db.session.add_all([area_a, area_b, batch1, batch2])
            db.session.commit()

            # Create an inventory item
            inv = SludgeInventory(
                plant_id=plant.id,
                batch_id=batch1.id,
                wet_mass_kg=4000.0,
                moisture_pct=80.0,
                dry_solids_kg=800.0,
                storage_status="Unassigned"
            )
            db.session.add(inv)
            db.session.commit()

            # Attempt 1: Assign 4000 kg to Bay A (capacity 5000) -> Should succeed
            res_assign = assign_batch_to_storage(
                inventory_id=inv.id,
                storage_area_id=area_a.id,
                quantity_kg=4000.0,
                operator_name="Test Operator"
            )
            self.assertTrue(res_assign['success'])
            self.assertEqual(area_a.current_quantity_kg, 4000.0)
            self.assertEqual(area_a.available_capacity_kg, 1000.0)
            self.assertEqual(inv.storage_status, 'In Storage')

            # Attempt 2: Try to assign another 2000 kg to Bay A -> Should be REJECTED (overflow prevention)
            inv2 = SludgeInventory(
                plant_id=plant.id,
                batch_id=batch2.id,
                wet_mass_kg=2000.0,
                moisture_pct=85.0,
                dry_solids_kg=300.0,
                storage_status="Unassigned"
            )
            db.session.add(inv2)
            db.session.commit()

            res_overflow = assign_batch_to_storage(
                inventory_id=inv2.id,
                storage_area_id=area_a.id,
                quantity_kg=2000.0,
                operator_name="Test Operator"
            )
            self.assertIn('error', res_overflow)
            self.assertIn('Capacity Exceeded', res_overflow['error'])
            # Verify area_a quantity remained 4000 kg
            self.assertEqual(area_a.current_quantity_kg, 4000.0)

            # Attempt 3: Transfer 1500 kg from Bay A to Bay B (capacity 3000) -> Should succeed
            res_transfer = transfer_sludge_between_areas(
                inventory_id=inv.id,
                target_area_id=area_b.id,
                quantity_kg=1500.0,
                operator_name="Logistics Officer",
                notes="Load balancing"
            )
            self.assertTrue(res_transfer['success'])
            self.assertEqual(area_a.current_quantity_kg, 2500.0)
            self.assertEqual(area_b.current_quantity_kg, 1500.0)

            # Attempt 4: Transfer 3000 kg from Bay B back to Bay A (Bay A available is 2500 kg) -> Should be REJECTED
            res_transfer_overflow = transfer_sludge_between_areas(
                inventory_id=inv.id,
                target_area_id=area_a.id,
                quantity_kg=3000.0,
                operator_name="Logistics Officer"
            )
            self.assertIn('error', res_transfer_overflow)
            self.assertIn('available capacity', res_transfer_overflow['error'])

    def test_phase6_storage_inspection_safety_alerts(self):
        """Tests environmental safety inspection recording, condition escalation, and resolution."""
        import uuid
        u = uuid.uuid4().hex[:6]
        with self.app.app_context():
            plant = Plant.query.first()
            area = StorageArea(
                plant_id=plant.id,
                area_code=f"INSPECT-{u}",
                name="Inspection Test Bay",
                location="South Hazardous Containment",
                capacity_kg=10000.0,
                current_quantity_kg=2000.0,
                storage_type="Covered Hazardous Shed"
            )
            db.session.add(area)
            db.session.commit()

            # Record inspection with critical safety hazard (leakage & overflow risk)
            res_insp = record_storage_inspection(
                storage_area_id=area.id,
                inspector_name="HSE Safety Auditor",
                checklist={'leakage_spillage': True, 'overflow_risk': True},
                severity="Critical",
                observations="Severe leachate pooling and crack in bund wall",
                corrective_action="Evacuate bay immediately and seal containment bund."
            )
            self.assertTrue(res_insp['success'])
            self.assertTrue(res_insp['has_safety_flags'])
            self.assertEqual(res_insp['status'], 'Flagged')

            # Storage condition should be automatically updated to Critical
            self.assertEqual(area.storage_condition, 'Critical')

            # Verify inspection is stored
            insp_id = res_insp['inspection_id']
            insp_record = db.session.get(StorageInspection, insp_id)
            self.assertEqual(insp_record.status, 'Flagged')

            # Mark inspection resolved
            insp_record.status = 'Resolved'
            insp_record.resolved_by = "EHS Manager"
            area.storage_condition = "Good"
            db.session.commit()
            self.assertEqual(area.storage_condition, 'Good')

    def test_phase6_transport_validation_and_status_transitions(self):
        """Tests transport dispatch validation against available inventory mass and status lifecycle state machine."""
        import uuid
        u = uuid.uuid4().hex[:6]
        with self.app.app_context():
            plant = Plant.query.first()
            batch_tr = SludgeBatch(
                plant_id=plant.id,
                batch_code=f"TR-BATCH-{u}",
                sludge_type="Chemical Sludge",
                initial_volume_m3=12.0,
                initial_solids_pct=25.0,
                hazardous_class="Class A Hazardous"
            )
            area = StorageArea(
                plant_id=plant.id,
                area_code=f"TR-BAY-{u}",
                name="Transport Source Bay",
                location="Logistics Yard",
                capacity_kg=20000.0,
                current_quantity_kg=5000.0,
                storage_type="Covered Hazardous Shed"
            )
            db.session.add_all([batch_tr, area])
            db.session.commit()

            inv = SludgeInventory(
                plant_id=plant.id,
                batch_id=batch_tr.id,
                current_storage_area_id=area.id,
                wet_mass_kg=5000.0,
                moisture_pct=75.0,
                dry_solids_kg=1250.0,
                storage_status="In Storage"
            )
            db.session.add(inv)
            db.session.commit()

            # Attempt dispatch with quantity exceeding inventory (6000 kg > 5000 kg) -> Must fail
            res_invalid = validate_and_dispatch_transport(
                inventory_id=inv.id,
                form_data={
                    'transport_quantity_kg': '6000.0',
                    'transporter_name': 'SafeHaul Logistics',
                    'vehicle_registration': 'MH-12-AB-1234',
                    'driver_name': 'Ramesh Kumar',
                    'driver_contact': '+91 98765 43210',
                    'destination_facility': 'CETP Authorized TSDF',
                    'authorisation_details': 'PCB/HAZ/AUTH/2026/01'
                }
            )
            self.assertIn('error', res_invalid)
            self.assertIn('Insufficient Inventory', res_invalid['error'])

            # Dispatch valid quantity (4000 kg) -> Must succeed, deduct storage, and transition to Dispatched
            res_valid = validate_and_dispatch_transport(
                inventory_id=inv.id,
                form_data={
                    'transport_quantity_kg': '4000.0',
                    'transporter_name': 'SafeHaul Logistics',
                    'vehicle_registration': 'MH-12-AB-1234',
                    'driver_name': 'Ramesh Kumar',
                    'driver_contact': '+91 98765 43210',
                    'destination_facility': 'CETP Authorized TSDF',
                    'authorisation_details': 'PCB/HAZ/AUTH/2026/01'
                }
            )
            self.assertTrue(res_valid['success'])
            tr_id = res_valid['transport_id']
            tr = db.session.get(TransportRecord, tr_id)
            self.assertEqual(tr.current_status, 'Dispatched')
            self.assertEqual(area.current_quantity_kg, 1000.0) # 5000 - 4000
            self.assertEqual(inv.storage_status, 'Dispatched')

            # State Transition 1: Dispatched -> In Transit -> Valid
            res_trans1 = update_transport_status(tr_id, 'In Transit', 'Security Checkpoint', 'Departed factory gate')
            self.assertTrue(res_trans1['success'])
            self.assertEqual(tr.current_status, 'In Transit')

            # State Transition 2: In Transit -> Delivered -> Valid
            res_trans2 = update_transport_status(tr_id, 'Delivered', 'Facility Inward Weighbridge', 'Arrived at TSDF facility')
            self.assertTrue(res_trans2['success'])
            self.assertEqual(tr.current_status, 'Delivered')
            self.assertEqual(inv.disposal_status, 'Delivered to Facility')

            # State Transition 3: Delivered -> Dispatched -> Invalid state regression!
            res_invalid_transition = update_transport_status(tr_id, 'Dispatched', 'Security Gate', 'Illegal reverse jump')
            self.assertIn('error', res_invalid_transition)
            self.assertIn('Invalid status transition', res_invalid_transition['error'])

    def test_phase6_disposal_confirmation_and_duplicate_prevention(self):
        """Tests receiving facility authorization verification, duplicate prevention, and final disposal confirmation."""
        import uuid
        u = uuid.uuid4().hex[:6]
        with self.app.app_context():
            plant = Plant.query.first()
            batch_disp = SludgeBatch(
                plant_id=plant.id,
                batch_code=f"DISP-BATCH-{u}",
                sludge_type="ETP Primary Sludge",
                initial_volume_m3=10.0,
                initial_solids_pct=30.0,
                hazardous_class="Class A Hazardous"
            )
            db.session.add(batch_disp)
            db.session.commit()

            inv = SludgeInventory(
                plant_id=plant.id,
                batch_id=batch_disp.id,
                wet_mass_kg=3500.0,
                moisture_pct=70.0,
                dry_solids_kg=1050.0,
                storage_status="Dispatched",
                disposal_status="Delivered to Facility"
            )
            db.session.add(inv)
            db.session.commit()

            tr = TransportRecord(
                tracking_number=f"TR-DISP-{u}",
                inventory_id=inv.id,
                batch_id=batch_disp.id,
                transport_quantity_kg=3500.0,
                transporter_name="Gujarat Hazardous Logistics",
                vehicle_registration="GJ-06-XX-9999",
                driver_name="Sanjay Patel",
                dispatch_date=date.today(),
                destination_facility="Gujarat Enviro Protection Infrastructure Ltd (GEPIL)",
                authorisation_details="PCB/HAZ/AUTH/2024/7789",
                current_status="Delivered"
            )
            db.session.add(tr)
            db.session.commit()

            # Record final disposal confirmation
            res_disp = record_final_disposal_confirmation(
                inventory_id=inv.id,
                form_data={
                    'transport_record_id': str(tr.id),
                    'facility_name': 'Gujarat Enviro Protection Infrastructure Ltd (GEPIL)',
                    'facility_address': 'Plot 45, GIDC Industrial Area, Surat, Gujarat',
                    'facility_authorisation': 'PCB/HAZ/AUTH/2024/7789',
                    'disposal_method': 'Authorised TSDF Secured Landfill',
                    'quantity_received_kg': '3480.0',
                    'receiving_officer': 'EHS TSDF Officer',
                    'remarks': 'Consignment safely entombed in hazardous cell 4B'
                }
            )
            self.assertTrue(res_disp['success'])
            disp_id = res_disp['disposal_id']
            disp = db.session.get(DisposalRecord, disp_id)
            self.assertIsNotNone(disp)
            self.assertTrue(inv.disposal_status.startswith('Disposed'))
            self.assertEqual(inv.storage_status, 'Disposed')

            # Duplicate prevention: Try to record disposal AGAIN for the same inventory
            res_duplicate = record_final_disposal_confirmation(
                inventory_id=inv.id,
                form_data={
                    'transport_record_id': str(tr.id),
                    'facility_name': 'Another Facility',
                    'facility_address': 'Plot 100',
                    'facility_authorisation': 'PCB/AUTH/000',
                    'disposal_method': 'Co-Processing in Cement Kiln',
                    'quantity_received_kg': '3480.0',
                    'receiving_officer': 'Auditor'
                }
            )
            self.assertIn('error', res_duplicate)
            self.assertIn('already issued', res_duplicate['error'])

    def test_phase6_lifecycle_timeline_and_routes(self):
        """Verifies full 6-stage lifecycle timeline retrieval, routes, and Excel inventory export."""
        self.login()

        # 1. Lifecycle Dashboard
        res_dash = self.client.get('/lifecycle/')
        self.assertEqual(res_dash.status_code, 200)
        self.assertIn(b'Sludge Storage, Inventory', res_dash.data)

        # 2. Storage Bay Register
        res_stor = self.client.get('/lifecycle/storage')
        self.assertEqual(res_stor.status_code, 200)
        self.assertIn(b'Sludge Storage Facilities', res_stor.data)

        # 3. Inventory Register
        res_inv = self.client.get('/lifecycle/inventory')
        self.assertEqual(res_inv.status_code, 200)
        self.assertIn(b'Batch-Wise Sludge Inventory Management', res_inv.data)

        # 4. Transport Logistics Register
        res_tr = self.client.get('/lifecycle/transport')
        self.assertEqual(res_tr.status_code, 200)
        self.assertIn(b'Sludge Transportation &amp; Manifest Tracking', res_tr.data)

        # 5. Disposal Register
        res_disp = self.client.get('/lifecycle/disposal')
        self.assertEqual(res_disp.status_code, 200)
        self.assertIn(b'Final Disposal, Landfill &amp; Co-Processing', res_disp.data)

        # 6. Single Batch Visual Timeline View
        with self.app.app_context():
            inv = SludgeInventory.query.first()
            self.assertIsNotNone(inv)
            batch_id = inv.batch_id

            # Test timeline engine calculation
            timeline = get_batch_lifecycle_timeline(batch_id)
            self.assertIsNotNone(timeline)
            self.assertEqual(len(timeline['stages']), 5)

        res_batch = self.client.get(f'/lifecycle/batch/{batch_id}')
        self.assertEqual(res_batch.status_code, 200)
        self.assertIn(b'Sludge Batch Custody &amp; Lifecycle Timeline', res_batch.data)

        # 7. Batch Printable Audit Report View
        res_batch_print = self.client.get(f'/lifecycle/batch/{batch_id}/print')
        self.assertEqual(res_batch_print.status_code, 200)
        self.assertIn(b'Industrial Sludge Custody, Transportation &amp; Disposal Audit', res_batch_print.data)

        # 8. Excel Inventory Export
        res_excel = self.client.get('/lifecycle/export/inventory-excel')
        self.assertEqual(res_excel.status_code, 200)
        self.assertEqual(res_excel.mimetype, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertTrue(len(res_excel.data) > 1000)

        # 9. Dashboard Integration check for Phase 6 metrics
        res_home = self.client.get('/')
        self.assertEqual(res_home.status_code, 200)
        self.assertIn(b'Sludge Storage, Inventory &amp; Logistics Management', res_home.data)
        self.assertIn(b'Sludge in Storage', res_home.data)
        self.assertIn(b'Yard Capacity Utilization', res_home.data)
        self.assertIn(b'Logistics Pipeline', res_home.data)

    # ---------------- Phase 7 & 8: Compliance, Reports & Integration ----------------
    def test_phase7_compliance_dashboard_and_checklist(self):
        """Verifies compliance dashboard, checklist management, and atomic audit logging."""
        self.login()

        # 1. Compliance Dashboard
        res_dash = self.client.get('/compliance/')
        self.assertEqual(res_dash.status_code, 200)
        self.assertIn(b'Regulatory Compliance &amp; SPCB / CPCB Audit Console', res_dash.data)
        self.assertIn(b'Compliance Checklist Status', res_dash.data)
        self.assertIn(b'Four Statutory Compliance Pillars', res_dash.data)

        # 2. Checklist Register
        res_check = self.client.get('/compliance/checklist')
        self.assertEqual(res_check.status_code, 200)
        self.assertIn(b'SPCB / CPCB Statutory Compliance Checklist', res_check.data)

        # 3. Add Custom Checklist Item
        with self.app.app_context():
            plant = Plant.query.first()
            p_id = plant.id

        res_add = self.client.post('/compliance/checklist/new', data={
            'plant_id': p_id,
            'category': 'Storage and Handling',
            'title': 'Test Spill Response Drill',
            'description': 'Conduct mock secondary containment drill',
            'assigned_user': 'EHS Officer',
            'due_date': '2026-04-15'
        }, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)

        # 4. Update Checklist Item Status & Verify Audit Log
        with self.app.app_context():
            item = ComplianceChecklistItem.query.filter_by(title='Test Spill Response Drill').first()
            self.assertIsNotNone(item)
            item_id = item.id

        res_update = self.client.post(f'/compliance/checklist/{item_id}/update', data={
            'status': 'Complete',
            'evidence_notes': 'Mock drill conducted with neutralising agent. Time: 14 mins.',
            'remarks': 'All response equipment operational and certified.',
            'review_date': '2026-07-15'
        }, follow_redirects=True)
        self.assertEqual(res_update.status_code, 200)

        with self.app.app_context():
            updated_item = db.session.get(ComplianceChecklistItem, item_id)
            self.assertEqual(updated_item.status, 'Complete')
            self.assertIsNotNone(updated_item.completed_at)
            
            # Verify Audit Log
            audit = ComplianceAuditLog.query.filter_by(item_id=item_id).order_by(ComplianceAuditLog.id.desc()).first()
            self.assertIsNotNone(audit)
            self.assertEqual(audit.new_status, 'Complete')

        # 5. Automated Compliance Alerts Scanner
        res_alerts = self.client.get('/compliance/alerts')
        self.assertEqual(res_alerts.status_code, 200)
        self.assertIn(b'Active Regulatory &amp; Environmental Safety Alerts', res_alerts.data)

    def test_phase7_statutory_framework_and_verification(self):
        """Verifies statutory framework views and toggling 'Verification Required' -> 'Verified'."""
        self.login()

        res_fw = self.client.get('/compliance/framework')
        self.assertEqual(res_fw.status_code, 200)
        self.assertIn(b'Industrial Sludge Regulatory Framework Reference', res_fw.data)
        self.assertIn(b'RULE-HOWM-08', res_fw.data)

        with self.app.app_context():
            rule = ComplianceRule.query.filter_by(rule_code='RULE-SITE-SPECIFIC-PENDING').first()
            if not rule:
                rule = ComplianceRule.query.first()
            rule_id = rule.id

        # Edit Rule (e.g. Set Verified with official document reference)
        res_edit = self.client.post(f'/compliance/framework/{rule_id}/edit', data={
            'title': rule.title,
            'category': rule.category,
            'legal_reference': rule.legal_reference,
            'user_configured_requirement': 'Verified against SPCB Consent Order No. PCB/WPC/2026/8991',
            'official_reference_document': 'Gazette Notification 2026 & Site CTO',
            'verification_status': 'Verified',
            'description': rule.description
        }, follow_redirects=True)
        self.assertEqual(res_edit.status_code, 200)

        with self.app.app_context():
            saved_rule = db.session.get(ComplianceRule, rule_id)
            self.assertEqual(saved_rule.verification_status, 'Verified')
            self.assertEqual(saved_rule.user_configured_requirement, 'Verified against SPCB Consent Order No. PCB/WPC/2026/8991')

    def test_phase8_pdf_and_excel_exports(self):
        """Verifies PDF report generation and Excel generation across modules."""
        self.login()

        # 1. Reports Hub
        res_rep = self.client.get('/reports/')
        self.assertEqual(res_rep.status_code, 200)
        self.assertIn(b'Industrial Sludge Comprehensive Reporting Center', res_rep.data)

        # 2. Test PDF Exports (Check magic bytes %PDF-)
        pdf_types = ['generation', 'characterisation', 'handling', 'recommendations', 'simulator', 'cost_analysis', 'inventory', 'compliance', 'lifecycle_master']
        for r_type in pdf_types:
            res_pdf = self.client.get(f'/reports/export/pdf/{r_type}')
            self.assertEqual(res_pdf.status_code, 200, f"PDF export failed for {r_type}")
            self.assertEqual(res_pdf.mimetype, 'application/pdf')
            self.assertTrue(res_pdf.data.startswith(b'%PDF-'), f"Output for {r_type} is not a valid PDF")
            self.assertTrue(len(res_pdf.data) > 500)

        # 3. Test Excel Exports (Check application/vnd.openxmlformats-officedocument...)
        excel_types = ['generation', 'characterisation', 'cost_analysis', 'inventory', 'transport', 'compliance']
        for e_type in excel_types:
            res_excel = self.client.get(f'/reports/export/excel/{e_type}')
            self.assertEqual(res_excel.status_code, 200, f"Excel export failed for {e_type}")
            self.assertEqual(res_excel.mimetype, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            self.assertTrue(len(res_excel.data) > 1000)

    def test_phase8_settings_and_user_management(self):
        """Verifies system settings and user management with RBAC."""
        self.login("admin@sludgewise.ai", "Admin@123")

        # 1. Settings View
        res_set = self.client.get('/settings/')
        self.assertEqual(res_set.status_code, 200)
        self.assertIn(b'System Settings &amp; Statutory Parameters', res_set.data)

        # 2. Update Settings
        res_set_up = self.client.post('/settings/', data={
            'MAX_STORAGE_DAYS_LIMIT': '120',
            'STORAGE_CAPACITY_WARNING_PCT': '90',
            'KSPCB_CONSENT_REF': 'PCB/TEST/2026/01',
            'CPCB_ZONE_OFFICE': 'West Zone Directorate',
            'DEFAULT_ELECTRICITY_TARIFF': '9.00'
        }, follow_redirects=True)
        self.assertEqual(res_set_up.status_code, 200)

        with self.app.app_context():
            s = SystemSetting.query.filter_by(setting_key='MAX_STORAGE_DAYS_LIMIT').first()
            self.assertIsNotNone(s)
            self.assertEqual(s.setting_value, '120')

        # 3. User Management View
        res_users = self.client.get('/settings/users')
        self.assertEqual(res_users.status_code, 200)
        self.assertIn(b'User Accounts &amp; Role-Based Access Control', res_users.data)

        # 4. Create New User
        unique_user = f"auditor_{uuid.uuid4().hex[:4]}"
        with self.app.app_context():
            plant = Plant.query.first()
            p_id = plant.id

        res_new_user = self.client.post('/settings/users/new', data={
            'username': unique_user,
            'email': f'{unique_user}@test.com',
            'full_name': 'Third Party Auditor',
            'role': 'EHS Officer',
            'plant_id': p_id,
            'password': 'Password@123'
        }, follow_redirects=True)
        self.assertEqual(res_new_user.status_code, 200)

        with self.app.app_context():
            u = User.query.filter_by(username=unique_user).first()
            self.assertIsNotNone(u)
            self.assertEqual(u.role, 'EHS Officer')

        # 5. Verify RBAC Security (Operator cannot access settings/users)
        self.client.get('/logout')
        self.login("operator@sludgewise.ai", "Operator@123")
        res_op_users = self.client.get('/settings/users', follow_redirects=False)
        self.assertEqual(res_op_users.status_code, 302)

    def test_phase8_end_to_end_integrated_workflow(self):
        """Verifies full 12-step end-to-end industrial sludge lifecycle workflow."""
        self.login("admin@sludgewise.ai", "Admin@123")

        # Step 1: Query active plant
        with self.app.app_context():
            plant = Plant.query.first()
            plant_id = plant.id

        # Step 2: Generation Tracker - Record daily treated wastewater & wet sludge
        unique_key = uuid.uuid4().hex[:6]
        res_gen = self.client.post('/generation/add', data={
            'plant_id': plant_id,
            'log_date': date.today().strftime('%Y-%m-%d'),
            'wastewater_treated_m3': '4000.0',
            'wet_sludge_kg': '12000.0',
            'moisture_pct': '97.0',
            'treatment_line': f'E2E-Line-{unique_key}',
            'operator_notes': '12-Step Integrated Workflow Verification'
        }, follow_redirects=True)
        self.assertEqual(res_gen.status_code, 200)

        # Step 3: Sludge Characterisation - Record complete lab analysis
        sample_code = f"E2E-LAB-{unique_key}"
        res_lab = self.client.post('/characterisation/new', data={
            'plant_id': plant_id,
            'sample_code': sample_code,
            'test_date': date.today().strftime('%Y-%m-%d'),
            'ph': '7.4',
            'moisture_pct': '97.0',
            'total_solids_pct': '3.0',
            'tss_mg_l': '30000.0',
            'cod_mg_l': '15000.0',
            'oil_and_grease_mg_l': '120.0',
            'phenol_mg_l': '0.5',
            'sulphide_mg_l': '2.0',
            'heavy_metals_mg_l': '8.5',
            'laboratory_name': 'Central Analytical Lab',
            'remarks': 'Primary coagulation + MBBR biological sludge'
        }, follow_redirects=True)
        self.assertEqual(res_lab.status_code, 200)

        # Step 4: Handling Difficulty Analysis - Log operational challenge
        res_diff = self.client.post('/handling/add', data={
            'plant_id': plant_id,
            'stage': 'Dewatering',
            'severity': 'Moderate',
            'problem_description': f'Cloth blinding during high-dye influx {unique_key}',
            'suggested_causes': 'Excess polymer dosage or fine colloidal dyes',
            'corrective_actions': 'Reduce cationic polymer dosage by 10% and backwash belt'
        }, follow_redirects=True)
        self.assertEqual(res_diff.status_code, 200)

        # Step 5: Treatment Recommendations - Run hybrid intelligence engine
        res_rec = self.client.post('/recommendations/generate', data={
            'plant_id': plant_id,
            'sludge_type': 'Biological Sludge (Secondary)',
            'initial_moisture_pct': '97.0',
            'total_solids_pct': '3.0',
            'daily_sludge_kg': '12000.0',
            'desired_solids_pct': '30.0',
            'land_availability': 'Moderate',
            'electricity_availability': 'High',
            'budget_category': 'Moderate'
        }, follow_redirects=True)
        self.assertEqual(res_rec.status_code, 200)

        # Step 6: Volume Reduction Simulator - Estimate mass & water balance
        res_sim = self.client.post('/simulator/simulate', data={
            'plant_id': plant_id,
            'simulation_name': 'E2E Validation Simulation',
            'treatment_method': 'Belt Filter Press',
            'initial_wet_mass_kg': '12000.0',
            'initial_moisture_pct': '97.0',
            'target_solids_pct': '25.0',
            'notes': 'E2E Simulation Validation',
            'save_record': 'yes'
        }, follow_redirects=True)
        self.assertEqual(res_sim.status_code, 200)

        # Step 7: Cost Analysis - Run financial evaluation
        res_cost = self.client.post('/cost-analysis/compare', data={
            'plant_id': plant_id,
            'title': f'E2E Cost Evaluation {unique_key}',
            'daily_wet_sludge_kg': '12000.0',
            'daily_dry_solids_kg': '360.0',
            'operating_days_per_year': '330',
            'selected_technologies': ['Filter Press', 'Centrifuge'],
            'save_record': 'yes'
        }, follow_redirects=True)
        self.assertEqual(res_cost.status_code, 200)

        # Step 8: Storage Management - Create new batch & assign to bay
        batch_code = f"BATCH-E2E-{unique_key}"
        with self.app.app_context():
            batch = SludgeBatch(
                plant_id=plant_id,
                batch_code=batch_code,
                generation_date=date.today(),
                initial_volume_m3=3.5,
                initial_solids_pct=25.0,
                sludge_type='Dewatered Cake',
                status='Generated'
            )
            db.session.add(batch)
            db.session.flush()

            inv = SludgeInventory(
                plant_id=plant_id,
                batch_id=batch.id,
                wet_mass_kg=3500.0,
                moisture_pct=75.0,
                dry_solids_kg=875.0,
                storage_status='In Storage',
                disposal_status='Stored'
            )
            db.session.add(inv)
            db.session.flush()

            area = StorageArea.query.filter_by(plant_id=plant_id, is_active=True).first()
            self.assertIsNotNone(area)

            # Assign to storage using lifecycle engine
            assign_res = assign_batch_to_storage(
                inventory_id=inv.id,
                storage_area_id=area.id,
                quantity_kg=3500.0,
                operator_name='E2E Lead Engineer',
                notes='Assigned via 12-step validation suite'
            )
            self.assertTrue(assign_res.get('success', False), f"Storage assign failed: {assign_res}")
            batch_id = batch.id
            inv_id = inv.id

        # Step 9: Conduct Safety & Housekeeping Inspection
        with self.app.app_context():
            insp_res = record_storage_inspection(
                storage_area_id=area.id,
                inspector_name='Ananya Sharma (EHS Officer)',
                checklist={
                    'leakage_spillage': False,
                    'leachate_accumulation': False,
                    'unusual_odour': False,
                    'damaged_containers': False,
                    'improper_labelling': False,
                    'overflow_risk': False,
                    'poor_ventilation': False,
                    'housekeeping_condition': 'Good'
                },
                severity='Low',
                observations='Storage bund intact, leachate drain clear.',
                corrective_action='None required.'
            )
            self.assertTrue(insp_res['success'])

        # Step 10: Dispatch Transport Consignment with Form 10 Manifest
        with self.app.app_context():
            manifest_no = f"MAN-E2E-{unique_key}"
            vehicle_no = f"GJ-16-E2E-{unique_key[:4].upper()}"
            disp_res = validate_and_dispatch_transport(
                inventory_id=inv_id,
                form_data={
                    'manifest_number': manifest_no,
                    'transporter_name': 'CleanEarth Environmental Logistics Ltd.',
                    'authorisation_details': 'CPCB/TRANS/HW/2026/889',
                    'vehicle_registration': vehicle_no,
                    'driver_name': 'Suresh Kumar',
                    'driver_contact': '+91 98765 43210',
                    'destination_facility': 'UltraTech AFR Co-Processing Hub',
                    'transport_quantity_kg': '3500.0'
                },
                user_name='EHS Officer Ananya Sharma'
            )
            self.assertTrue(disp_res.get('success', False), f"Transport dispatch failed: {disp_res}")
            transport_id = disp_res['transport_id']

            # Step 11: Confirm Final Disposal Receipt
            disp_confirm = record_final_disposal_confirmation(
                inventory_id=inv_id,
                form_data={
                    'transport_record_id': transport_id,
                    'facility_name': 'UltraTech AFR Co-Processing Hub',
                    'facility_address': 'Amreli District, Gujarat',
                    'facility_authorisation': 'CPCB/AFR/CO-PROC/2026/09',
                    'disposal_method': 'Cement Kiln Co-processing (AFR)',
                    'quantity_received_kg': '3500.0',
                    'receiving_officer': 'Dr. K. M. Joshi (AFR Plant Head)'
                },
                user_name='Dr. K. M. Joshi'
            )
            self.assertTrue(disp_confirm.get('success', False), f"Disposal confirm failed: {disp_confirm}")

        # Step 12: Verify Compliance Checklist & Download Master Dossier PDF
        res_master_pdf = self.client.get('/reports/export/pdf/lifecycle_master')
        self.assertEqual(res_master_pdf.status_code, 200)
        self.assertEqual(res_master_pdf.mimetype, 'application/pdf')
        self.assertTrue(res_master_pdf.data.startswith(b'%PDF-'))
        self.assertTrue(len(res_master_pdf.data) > 1000)

    # =========================================================================
    # CORE TESTS: PHASES 1 THROUGH 7 REQUIREMENTS
    # =========================================================================

    def test_core_phase1_sludge_generation_analytics(self):
        """Phase 1: Sludge generation calculations, periodic analysis, and anomaly detection."""
        self.login()
        with self.app.app_context():
            plant = Plant.query.first()
            # Test direct metrics calculation: Sludge Generation Rate = Wet Sludge (kg) / Wastewater Treated (m³)
            m = calculate_generation_metrics(wastewater_m3=2000.0, wet_sludge_kg=6000.0, moisture_pct=95.0)
            self.assertEqual(m['sludge_generation_rate_kg_m3'], 3.0)
            self.assertEqual(m['water_mass_kg'], 5700.0)
            self.assertEqual(m['dry_solids_kg'], 300.0)

            # Query existing logs and run engine analytics
            logs = WastewaterLog.query.filter_by(plant_id=plant.id).all()
            analysis = analyze_sludge_generation(logs, custom_threshold=8.0)
            self.assertIn('overall_stats', analysis)
            self.assertIn('daily_records', analysis)
            self.assertIn('weekly_records', analysis)
            self.assertIn('monthly_records', analysis)
            self.assertIn('period_comparisons', analysis)
            self.assertIn('anomalies', analysis)

            # Check period comparison keys
            self.assertIn('pct_change_7d', analysis['period_comparisons'])
            self.assertIn('pct_change_30d', analysis['period_comparisons'])

        # Verify HTTP view for Generation Analytics & Anomaly Detection
        res_view = self.client.get('/generation/analysis')
        self.assertEqual(res_view.status_code, 200)
        self.assertIn(b'Sludge Generation Analytics & Anomaly Detection', res_view.data)
        self.assertIn(b'Period Comparison', res_view.data)

    def test_core_phase2_sludge_characterisation_interpretation(self):
        """Phase 2: Sludge characterisation interpretation, parameter limits, and contamination concerns."""
        self.login()
        with self.app.app_context():
            plant = Plant.query.first()
            analysis = LabAnalysis.query.filter_by(plant_id=plant.id).first()
            self.assertIsNotNone(analysis)

            # Test interpretation engine
            interp = interpret_characterisation(analysis)
            self.assertIn('compliance_classification', interp)
            self.assertIn('evaluated_parameters', interp)
            self.assertIn('physical_phase', interp)
            self.assertIn('dewatering_behavior', interp)
            self.assertIn('co_processing_suitability', interp)

            # Test specific contamination detection rule (acidic pH + high sulphide -> H2S hazard)
            class MockHazardousLab:
                ph = 5.8
                moisture_pct = 96.0
                total_solids_pct = 4.0
                tss_mg_l = 30000.0
                cod_mg_kg = 60000.0
                oil_grease_mg_kg = 180.0
                phenol_mg_kg = 8.0
                sulphide_mg_kg = 45.0
                chromium_cr = 65.0
                lead_pb = 60.0
                cadmium_cd = 6.0
                nickel_ni = 55.0
                zinc_zn = 300.0
                copper_cu = 120.0
                arsenic_as = 6.0
                organic_fraction_pct = 60.0
                calorific_value_kcal_kg = 2200.0
                tclp_pass = False

            mock_interp = interpret_characterisation(MockHazardousLab)
            self.assertTrue(mock_interp['is_hazardous'])
            concerns = [c['concern'] for c in mock_interp['contamination_concerns']]
            self.assertTrue(any('H₂S' in c for c in concerns))
            self.assertTrue(any('Cloth Blinding' in c for c in concerns))
            self.assertTrue(any('Heavy Metal' in c for c in concerns))

        # Check detail page renders the interpretation and contamination concerns
        res = self.client.get(f'/characterisation/{analysis.id}')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Certified Analytical Parameters', res.data)
        self.assertIn(b'Contamination & Environmental Safety Concerns', res.data)

    def test_core_phase3_handling_difficulty_assessment(self):
        """Phase 3: Handling difficulty assessment across thickening, dewatering, drying with priority."""
        self.login()
        with self.app.app_context():
            plant = Plant.query.first()
            
            # Verify knowledge base contains required stages
            rec_thick = get_diagnostic_recommendation("Thickening", "Poor Settling Velocity & Slow Settling")
            self.assertIn("causes", rec_thick)
            self.assertIn("actions", rec_thick)
            self.assertIn("operational_impact", rec_thick)
            self.assertEqual(rec_thick['severity'], 'High')
            self.assertEqual(rec_thick['priority'], 'High')

            rec_dew = get_diagnostic_recommendation("Dewatering", "High Residual Moisture & Low Cake Dryness")
            self.assertIn("causes", rec_dew)
            self.assertIn("operational_impact", rec_dew)

            rec_dry = get_diagnostic_recommendation("Drying", "Self-Heating & Smoldering Risk in Sludge Storage Piles")
            self.assertEqual(rec_dry['severity'], 'Critical')

        # Test logging an issue with priority and operational impact
        res_post = self.client.post('/handling/add', data={
            'plant_id': plant.id,
            'process_stage': 'Dewatering',
            'issue_type': 'High Residual Moisture & Low Cake Dryness',
            'severity': 'High',
            'priority': 'Critical',
            'operational_impact': 'Cake dryness dropped to 17% DS causing hauling cost surge',
            'description': 'Filter press cake is too wet to spade onto dump truck.'
        }, follow_redirects=True)
        self.assertEqual(res_post.status_code, 200)

        with self.app.app_context():
            saved_iss = HandlingIssue.query.filter_by(issue_type='High Residual Moisture & Low Cake Dryness').order_by(HandlingIssue.reported_at.desc()).first()
            self.assertIsNotNone(saved_iss)
            self.assertEqual(saved_iss.priority, 'Critical')
            self.assertIn('Cake dryness dropped', saved_iss.operational_impact)

    def test_core_phase4_volume_reduction_multi_technology(self):
        """Phase 4: Sludge volume reduction simulator comparing all 7 technologies with dry solids strictly conserved."""
        self.login()
        # Test mass balance math: DS In = DS Out
        res_compare = compare_all_volume_reduction(
            initial_wet_mass_kg=10000.0,
            initial_moisture_pct=96.0,
            custom_targets={'Filter Press': 35.0, 'Centrifuge': 28.0}
        )
        self.assertEqual(res_compare['dry_solids_kg'], 400.0)
        self.assertEqual(res_compare['initial_water_kg'], 9600.0)
        self.assertEqual(len(res_compare['technologies']), 7)

        # Check each technology satisfies exact mass balance
        for item in res_compare['technologies']:
            calc = item['calculated']
            target_ds = item['assumed']['target_solids_pct']
            expected_final_mass = round(400.0 / (target_ds / 100.0), 2)
            self.assertAlmostEqual(calc['final_wet_mass_kg'], expected_final_mass, places=1)
            self.assertAlmostEqual(calc['dry_solids_kg'], 400.0, places=1)
            self.assertAlmostEqual(calc['water_removed_kg'], 10000.0 - calc['final_wet_mass_kg'], places=1)

        # Check HTTP comparison view
        res = self.client.get('/simulator/compare')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Multi-Technology Volume Reduction & Cost Comparison', res.data)
        self.assertIn(b'DS In = DS Out', res.data)

    def test_core_phase5_intelligent_handling_selection_10_criteria(self):
        """Phase 5: Decision support recommendation engine comparing technologies across 10 criteria with custom weights."""
        self.login()
        params = {
            'sludge_type': 'Biological Sludge',
            'current_moisture_pct': 96.5,
            'daily_sludge_kg': 6000.0,
            'desired_solids_pct': 28.0,
            'available_land': 'Very Limited (< 50 m²)',
            'electricity_availability': 'Standard 3-Phase Grid',
            'budget_category': 'High Automation CapEx',
            'operational_mode': 'Continuous 24/7 Automated',
            'handling_difficulty': 'Standard',
            'weights': {
                'technical_feasibility': 20.0,
                'sludge_characteristics': 20.0,
                'moisture_reduction': 10.0,
                'capex': 5.0,
                'opex': 10.0,
                'energy_consumption': 10.0,
                'space_requirements': 15.0,
                'operational_complexity': 5.0,
                'environmental_impact': 2.5,
                'regulatory_suitability': 2.5
            }
        }
        eval_result = evaluate_treatment_technologies(params)
        self.assertIn('top_technology', eval_result)
        self.assertIn('top_score', eval_result)
        self.assertEqual(len(eval_result['ranked_technologies']), 7)

        # Verify all 10 criteria scores exist for every technology
        for tech in eval_result['ranked_technologies']:
            scores = tech['criterion_scores']
            self.assertEqual(len(scores), 10)
            for c_key in DEFAULT_CRITERIA_WEIGHTS.keys():
                self.assertIn(c_key, scores)
                self.assertTrue(0.0 <= scores[c_key] <= 100.0)

        # Check Rank 1 has why_recommended, and lower ranks have why_not_top
        top_tech = eval_result['ranked_technologies'][0]
        self.assertTrue(len(top_tech['why_recommended']) > 0)
        for lower_tech in eval_result['ranked_technologies'][1:]:
            self.assertTrue(len(lower_tech['why_not_top']) > 0)

        # Check recommendations detail page renders the 10 criteria breakdown
        with self.app.app_context():
            rec_record = RecommendationRecord.query.first()
            if rec_record:
                res_rec = self.client.get(f'/recommendations/{rec_record.id}')
                self.assertEqual(res_rec.status_code, 200)
                self.assertIn(b'10 Decision Criteria Weighted Scoring Breakdown', res_rec.data)

    def test_core_phase6_gap_analysis_11_domains(self):
        """Phase 6: Existing practice gap analysis across all 11 standard operational domains."""
        self.login()
        with self.app.app_context():
            plant = Plant.query.first()
            # Test default gap assessment creation
            ass = create_default_gap_assessment(plant.id, title="Test 11 Domain Gap Assessment")
            self.assertIsNotNone(ass)
            self.assertEqual(len(ass.items), 11)
            self.assertTrue(0.0 <= ass.overall_score_pct <= 100.0)
            first_item_id = ass.items[0].id

        # Test index page
        res_idx = self.client.get('/gap-analysis/')
        self.assertEqual(res_idx.status_code, 200)
        self.assertIn(b'Sludge Management Existing Practice Gap Analysis', res_idx.data)

        # Test detail page
        res_det = self.client.get(f'/gap-analysis/{ass.id}')
        self.assertEqual(res_det.status_code, 200)
        self.assertIn(b'Overall Practice Readiness', res_det.data)
        self.assertIn(b'1. Sludge Generation Measurement', res_det.data)

        # Test updating an individual practice area gap item
        res_update = self.client.post(f'/gap-analysis/item/{first_item_id}/update', data={
            'existing_condition': 'Daily weighbridge installed and calibrated',
            'identified_gap': 'Minor lag in evening shift data sync',
            'operational_risk': 'Negligible',
            'recommended_improvement': 'Deploy direct automated API bridge',
            'priority': 'Low',
            'compliance_status': 'Compliant',
            'estimated_cost_inr': '15000'
        }, follow_redirects=True)
        self.assertEqual(res_update.status_code, 200)

        with self.app.app_context():
            updated_item = db.session.get(GapAnalysisItem, first_item_id)
            self.assertEqual(updated_item.compliance_status, 'Compliant')
            self.assertEqual(updated_item.priority, 'Low')

    def test_core_phase7_comprehensive_assessment_report(self):
        """Phase 7: Comprehensive 16-section master report online view, PDF export, and Excel export."""
        self.login()
        # 1. Interactive Web View with 16 Sections
        res_view = self.client.get('/reports/assessment')
        self.assertEqual(res_view.status_code, 200)
        self.assertIn(b'Master Industrial Sludge Management &amp; Decision Support Assessment', res_view.data)
        self.assertIn(b'1</span>Plant Details', res_view.data)
        self.assertIn(b'2</span>Sludge Generation Summary', res_view.data)
        self.assertIn(b'8</span>Sludge Volume Reduction Analysis', res_view.data)
        self.assertIn(b'12</span>Existing Practice Gap Analysis', res_view.data)
        self.assertIn(b'16</span>Priority Engineering Action Plan', res_view.data)

        # 2. PDF Export (ReportLab with NumberedCanvas covering 16 sections)
        res_pdf = self.client.get('/reports/export/pdf/assessment')
        self.assertEqual(res_pdf.status_code, 200)
        self.assertEqual(res_pdf.mimetype, 'application/pdf')
        self.assertTrue(res_pdf.data.startswith(b'%PDF-'))
        self.assertTrue(len(res_pdf.data) > 5000, "PDF should contain substantial 16-section multi-page content")

        # 3. Excel Export (OpenPyXL multi-sheet workbook covering 16 sections)
        res_excel = self.client.get('/reports/export/excel/assessment')
        self.assertEqual(res_excel.status_code, 200)
        self.assertEqual(res_excel.mimetype, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        self.assertTrue(len(res_excel.data) > 4000, "Excel export should contain structured multi-tab workbook")

    def test_production_authentication_and_security_hardening(self):
        """
        Comprehensive audit of production authentication:
        1. Public login page does not expose credentials or default passwords.
        2. All 4 roles (Admin, Plant Engineer, EHS Officer, Operator) authenticate independently.
        3. RBAC protections prevent unauthorized access.
        4. Self-service password change with validation and cryptographic hashing works.
        """
        # 1. Login page cleanliness
        res_login_page = self.client.get('/login')
        self.assertEqual(res_login_page.status_code, 200)
        # Verify no hardcoded credentials or demo boxes in HTML
        self.assertNotIn(b'System Default Credentials', res_login_page.data)
        self.assertNotIn(b'fillCreds', res_login_page.data)
        self.assertNotIn(b'Admin@123', res_login_page.data)
        self.assertNotIn(b'Engineer@123', res_login_page.data)

        # 2. Verify all 4 roles authenticate with independent credentials
        roles_to_test = [
            ("admin@sludgewise.ai", "Admin@123", "Admin"),
            ("engineer@sludgewise.ai", "Engineer@123", "Plant Engineer"),
            ("ehs@sludgewise.ai", "Ehs@123", "EHS Officer"),
            ("operator@sludgewise.ai", "Operator@123", "Operator"),
        ]
        for email, pwd, role_name in roles_to_test:
            self.client.get('/logout')
            res = self.login(email, pwd)
            self.assertEqual(res.status_code, 200)
            self.assertIn(role_name.encode(), res.data)

        # 3. Unauthenticated access enforcement
        self.client.get('/logout')
        protected_routes = ['/', '/generation/', '/settings/', '/settings/users', '/reports/']
        for route in protected_routes:
            res_protected = self.client.get(route, follow_redirects=False)
            self.assertEqual(res_protected.status_code, 302, f"Route {route} should require login")
            self.assertIn('/login', res_protected.headers.get('Location', ''))

        # 4. Operator RBAC enforcement (cannot access user administration)
        self.login("operator@sludgewise.ai", "Operator@123")
        res_op = self.client.get('/settings/users', follow_redirects=False)
        self.assertEqual(res_op.status_code, 302)

        # 5. Password change functionality
        # Case A: Incorrect current password
        res_bad_curr = self.client.post('/settings/change-password', data={
            'current_password': 'WrongPassword123',
            'new_password': 'NewPassword@2026',
            'confirm_password': 'NewPassword@2026'
        }, follow_redirects=True)
        self.assertIn(b'current password you entered is incorrect', res_bad_curr.data)

        # Case B: Password too short (< 8 chars)
        res_short = self.client.post('/settings/change-password', data={
            'current_password': 'Operator@123',
            'new_password': 'short',
            'confirm_password': 'short'
        }, follow_redirects=True)
        self.assertIn(b'must be at least 8 characters long', res_short.data)

        # Case C: Passwords do not match
        res_mismatch = self.client.post('/settings/change-password', data={
            'current_password': 'Operator@123',
            'new_password': 'ValidNewPassword1',
            'confirm_password': 'ValidNewPassword2'
        }, follow_redirects=True)
        self.assertIn(b'do not match', res_mismatch.data)

        # Case D: Successful password change
        res_ok = self.client.post('/settings/change-password', data={
            'current_password': 'Operator@123',
            'new_password': 'UpdatedOperator@2026',
            'confirm_password': 'UpdatedOperator@2026'
        }, follow_redirects=True)
        self.assertIn(b'Password successfully updated', res_ok.data)

        # Verify old password fails and new password works
        self.client.get('/logout')
        res_fail_old = self.login("operator@sludgewise.ai", "Operator@123")
        self.assertIn(b'Invalid credentials', res_fail_old.data)

        res_ok_new = self.login("operator@sludgewise.ai", "UpdatedOperator@2026")
        self.assertEqual(res_ok_new.status_code, 200)

        # Revert operator password back to original so test state stays clean
        res_revert = self.client.post('/settings/change-password', data={
            'current_password': 'UpdatedOperator@2026',
            'new_password': 'Operator@123',
            'confirm_password': 'Operator@123'
        }, follow_redirects=True)
        self.assertIn(b'Password successfully updated', res_revert.data)

    # ---------------- Phase 9: AI Optimizer, Workflow Spine, Exports & HOWM 3-Gate Upgrades ----------------
    def test_inspection_resolve_route_no_crash(self):
        """Verifies /lifecycle/inspection/<id>/resolve works cleanly without TypeError."""
        self.login()
        with self.app.app_context():
            area = StorageArea.query.first()
            insp = record_storage_inspection(
                storage_area_id=area.id,
                inspector_name="Unit Test Safety Officer",
                checklist={'leakage_spillage': True},
                severity='High',
                observations='Test bund seep'
            )
            insp_id = insp['inspection_id']

        res = self.client.post(f'/lifecycle/inspection/{insp_id}/resolve', data={
            'resolution_notes': 'Epoxy sealant applied and verified.'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        with self.app.app_context():
            resolved = db.session.get(StorageInspection, insp_id)
            self.assertEqual(resolved.status, 'Resolved')

    def test_all_12_excel_exports_have_distinct_module_headers(self):
        """Verifies all 12 Excel report types export module-specific columns rather than falling back to inventory."""
        import openpyxl
        expected_first_col = {
            'generation': 'Log Date',
            'characterisation': 'Sample Code',
            'handling': 'Reported Date',
            'recommendations': 'Evaluation Date',
            'simulator': 'Simulation Name',
            'cost_analysis': 'Analysis Title',
            'inventory': 'Batch Code',
            'inspections': 'Inspection Date',
            'transport': 'Tracking Number',
            'disposal': 'Disposal Certificate Code',
            'compliance': 'Category',
            'lifecycle_master': 'Batch Custody Code'
        }
        with self.app.app_context():
            for mod_key, expected_h1 in expected_first_col.items():
                buf = generate_excel_report(mod_key)
                wb = openpyxl.load_workbook(buf)
                ws = wb.active
                actual_h1 = ws.cell(row=4, column=1).value
                self.assertEqual(actual_h1, expected_h1, f"Excel module '{mod_key}' had wrong header '{actual_h1}'")

    def test_batch_creation_and_generation_promotion_spine(self):
        """Verifies direct batch registration and 1-click WastewaterLog -> SludgeBatch + SludgeInventory promotion."""
        self.login()
        with self.app.app_context():
            plant = Plant.query.first()
            pid = plant.id
            wlog = WastewaterLog.query.filter_by(plant_id=pid).first()
            wlog_id = wlog.id

        # 1. Direct batch creation via /lifecycle/batch/create
        unique_code = f"SPINE-{uuid.uuid4().hex[:5].upper()}"
        res_create = self.client.post('/lifecycle/batch/create', data={
            'plant_id': pid,
            'batch_code': unique_code,
            'sludge_type': 'Primary Chemical Sludge',
            'initial_volume_m3': '20.0',
            'initial_solids_pct': '3.5',
            'cake_solids_pct': '32.0',
            'ph': '7.3',
            'hazardous_class': 'Non-Hazardous (Bio-solids)'
        }, follow_redirects=True)
        self.assertEqual(res_create.status_code, 200)
        with self.app.app_context():
            created_b = SludgeBatch.query.filter_by(batch_code=unique_code).first()
            self.assertIsNotNone(created_b)
            self.assertIsNotNone(created_b.inventory_item)
            self.assertGreater(created_b.inventory_item.wet_mass_kg, 0)

        # 2. Promote daily generation log via /generation/promote-batch/<id>
        before_count = 0
        with self.app.app_context():
            before_count = SludgeInventory.query.count()
        res_prom = self.client.post(f'/generation/promote-batch/{wlog_id}', data={
            'cake_solids_pct': '34.0',
            'sludge_type': 'Combined Sludge'
        }, follow_redirects=True)
        self.assertEqual(res_prom.status_code, 200)
        with self.app.app_context():
            self.assertEqual(SludgeInventory.query.count(), before_count + 1)

    def test_ml_polymer_optimizer_and_multistage_trains_and_lab_parser(self):
        """Verifies scikit-learn GBDT polymer soft-sensor, multi-stage Pareto train optimizer, and NABL parser."""
        from app.engine.ai_optimizer import (
            optimize_polymer_conditioning,
            optimize_treatment_trains,
            parse_lab_certificate_text,
            SAMPLE_NABL_CERTIFICATES
        )
        # 1. ML Polymer Soft-Sensor
        poly = optimize_polymer_conditioning({
            'daily_wet_sludge_kg': 10000.0,
            'feed_ts_pct': 3.5,
            'ph': 7.2,
            'oil_grease_mg_kg': 120.0,
            'organic_fraction_pct': 50.0,
            'svi_ml_g': 130.0,
            'equipment_type': 'Filter Press',
            'current_polymer_dose_kg_t_ds': 11.5
        })
        self.assertGreater(poly['model_metrics']['r2_cake_ds'], 0.85)
        self.assertLess(poly['optimal']['dose_kg_t_ds'], 11.5)
        self.assertGreater(poly['annual_savings_inr'], 0.0)
        self.assertEqual(len(poly['dose_response_curve']['doses']), 27)

        # 2. Multi-Stage Treatment Train Pareto Optimizer
        trains = optimize_treatment_trains({
            'daily_wet_sludge_kg': 10000.0,
            'initial_moisture_pct': 96.5,
            'available_land_m2': 250.0,
            'calorific_value_kcal_kg': 2200.0,
            'has_waste_heat': True
        })
        self.assertEqual(len(trains['trains']), 6)
        self.assertTrue(any(t['is_pareto_optimal'] for t in trains['trains']))
        for t in trains['trains']:
            self.assertGreater(t['five_year_npv_inr'], 0)

        # 3. NABL Lab Certificate Parser
        parsed = parse_lab_certificate_text(SAMPLE_NABL_CERTIFICATES['pharma_hazardous']['raw_text'])
        self.assertTrue(parsed['success'])
        self.assertGreaterEqual(parsed['fields_extracted_count'], 16)
        self.assertEqual(parsed['extracted']['tclp_pass'], 'no')
        self.assertAlmostEqual(parsed['extracted']['chromium_cr'], 142.0)

        # 4. Web routes & JSON APIs
        self.login()
        r_page = self.client.get('/ai-optimizer/')
        self.assertEqual(r_page.status_code, 200)
        self.assertIn(b'AI Polymer Conditioning', r_page.data)

        r_api = self.client.post('/ai-optimizer/api/polymer-optimize', json={'daily_wet_sludge_kg': 8000, 'equipment_type': 'Screw Press'})
        self.assertEqual(r_api.status_code, 200)
        self.assertIn('optimal', r_api.get_json())

    def test_howm_rule8_90_day_storage_alert_and_three_gate_classification(self):
        """Verifies HOWM Rule 8 (>90 day) critical holding alert and 3-Gate Schedule I/II/Rule 9 evaluation."""
        from datetime import timedelta
        with self.app.app_context():
            plant = Plant.query.first()
            area = StorageArea.query.filter_by(plant_id=plant.id).first()
            old_batch = SludgeBatch(
                batch_code=f"OLD95-{uuid.uuid4().hex[:4].upper()}",
                plant_id=plant.id,
                generation_date=date.today() - timedelta(days=96),
                sludge_type="Primary Chemical Sludge",
                initial_volume_m3=10.0,
                initial_solids_pct=3.5,
                status="Stored"
            )
            db.session.add(old_batch)
            db.session.flush()
            old_inv = SludgeInventory(
                plant_id=plant.id,
                batch_id=old_batch.id,
                current_storage_area_id=area.id,
                wet_mass_kg=1200.0,
                moisture_pct=70.0,
                dry_solids_kg=360.0,
                storage_status="In Storage",
                disposal_status="Stored"
            )
            db.session.add(old_inv)
            db.session.commit()

            comp = evaluate_compliance_status(plant_id=plant.id)
            rule8_alerts = [a for a in comp['active_alerts'] if a['id'] == f"ALERT-STOR-HOLD-EXP-{old_inv.id}"]
            self.assertEqual(len(rule8_alerts), 1)
            self.assertEqual(rule8_alerts[0]['severity'], 'Critical')

            lab = LabAnalysis.query.first()
            interp = interpret_characterisation(lab)
            self.assertIn('three_gate_howm', interp)
            self.assertIn('gate1_schedule_i', interp['three_gate_howm'])
            self.assertIn('gate3_rule9_pathway', interp['three_gate_howm'])

    def test_v2_physical_ai_worker_guardian_3d_twin_qr_and_ui_purification(self):
        """
        Verifies Plan V2 upgrades:
        1. Pure-Python ISO-18004 QR SVG + HOWM Rule 19 7-Copy digital manifest on transport view.
        2. H2S pH-dissociation flashing thermodynamics (acidic pH 5.5 vs lime-dosed pH 8.5).
        3. Multivariate IsolationForest OCEMS mass-balance guard & HTC/AFR CCTS carbon credits.
        4. Split Conformal Quantile CI + additive Local Shapley XAI attributions + recalibration API.
        5. Field Worker Vision & Voice Guardian (/worker-assist/) + Copilot API + Hazard Pinning.
        6. Verified-Infrastructure 3D Digital Twin (/digital-twin/) + Time-Machine keyframes + What-If API.
        7. Multi-facility session scoping & removal of legacy 'Phase X' UI badges.
        """
        from app.engine.qr_manifest import generate_qr_svg, build_form10_digital_pass
        from app.engine.predictive_brain import (
            compute_h2s_confined_space_risk,
            detect_multivariate_ocems_anomalies,
            evaluate_circular_valorisation_and_carbon_credits,
        )
        from app.engine.ai_optimizer import optimize_polymer_conditioning

        # 1. QR SVG & 7-Copy Form 10
        svg = generate_qr_svg("CPCB-F10|TRK-2026-001|KG:8500")
        self.assertIn('<svg', svg)
        self.assertIn('<rect', svg)

        # 2. H2S pKa1 pH-Dissociation Physics
        acidic_h2s = compute_h2s_confined_space_risk(ph=5.5, sulphide_mg_kg=48.0, holding_days=8.0, is_enclosed_or_pit=True)
        alkaline_h2s = compute_h2s_confined_space_risk(ph=8.6, sulphide_mg_kg=48.0, holding_days=8.0, is_enclosed_or_pit=True)
        self.assertGreater(acidic_h2s['volatile_h2s_fraction_pct'], 90.0)
        self.assertLess(alkaline_h2s['volatile_h2s_fraction_pct'], 8.0)
        self.assertGreater(acidic_h2s['disturbed_burst_h2s_ppm'], alkaline_h2s['disturbed_burst_h2s_ppm'] * 10.0)

        # 3. Conformal XAI Additivity
        poly = optimize_polymer_conditioning({'daily_wet_sludge_kg': 10000.0, 'oil_grease_mg_kg': 290.0, 'ph': 6.1})
        xai = poly['local_xai_attributions']
        contrib_sum = sum(c['delta_ds_pct'] for c in xai['contributions'])
        self.assertAlmostEqual(
            xai['baseline_median_ds_pct'] + contrib_sum,
            xai['final_predicted_ds_pct'],
            delta=0.25
        )

        # 4. Circular Economy & OCEMS Guard
        with self.app.app_context():
            plant = Plant.query.first()
            ww = WastewaterLog.query.filter_by(plant_id=plant.id).all()
            ocems = detect_multivariate_ocems_anomalies(ww, plant.industry_type)
            self.assertIn('ocems_integrity_score_pct', ocems)
            circ = evaluate_circular_valorisation_and_carbon_credits(420.0, 75.0, 2100.0, 55.0, False)
            self.assertGreater(circ['india_ccts_carbon_credit_inr_yr'], 0)
            tr = TransportRecord.query.first()
            if tr:
                dpass = build_form10_digital_pass(tr)
                self.assertEqual(len(dpass['seven_copies']), 7)

        # 5. HTTP Routes: 3D Twin, Worker Guardian, Copilot, Recalibrate, Facility Scope & No Phase Badges
        self.login()

        r_twin = self.client.get('/digital-twin/')
        self.assertEqual(r_twin.status_code, 200)
        self.assertIn(b'Interactive 3D Sludge Management Infrastructure', r_twin.data)

        r_twin_api = self.client.get('/digital-twin/api/state?scenario=monsoon_breach')
        self.assertEqual(r_twin_api.status_code, 200)
        twin_json = r_twin_api.get_json()
        self.assertEqual(len(twin_json['keyframes']), 6)
        self.assertGreaterEqual(len(twin_json['storage_bays']), 1)

        r_whatif = self.client.post('/digital-twin/api/whatif', json={'prompt': 'Simulate monsoon rain and acidic H2S surge'})
        self.assertEqual(r_whatif.status_code, 200)
        self.assertEqual(len(r_whatif.get_json()['keyframes']), 6)

        r_worker = self.client.get('/worker-assist/')
        self.assertEqual(r_worker.status_code, 200)
        self.assertIn(b'FIELD WORKER GUARDIAN', r_worker.data)

        r_insp = self.client.post('/worker-assist/api/inspect', json={'preset_key': 'sump_septic_h2s', 'ph': 5.7})
        self.assertEqual(r_insp.status_code, 200)
        insp_json = r_insp.get_json()
        self.assertTrue(insp_json['success'])
        self.assertIn('optical_biomarkers', insp_json)
        self.assertIn('worker_voice_hindi', insp_json['ai_vision_guidance'])

        r_pin = self.client.post('/worker-assist/api/pin-hazard', json={'issue_type': 'Test 3D Sump H2S Beacon', 'severity': 'Critical'})
        self.assertEqual(r_pin.status_code, 200)
        self.assertTrue(r_pin.get_json()['success'])

        r_cop = self.client.post('/worker-guardian/api/copilot' if False else '/worker-assist/api/copilot', json={'question': 'What is our HOWM Rule 8 storage status?'})
        self.assertEqual(r_cop.status_code, 200)
        self.assertTrue(len(r_cop.get_json()['answer']) > 20)

        r_recal = self.client.post('/ai-optimizer/api/recalibrate')
        self.assertEqual(r_recal.status_code, 200)
        self.assertTrue(r_recal.get_json()['success'])

        # Verify no leftover 'Phase 4 Engineering Analysis' / 'Phase 6 Lifecycle Tracking' / 'Phase 7 Master Dossier' prompt badges
        for url in ['/lifecycle/', '/gap-analysis/', '/simulator/compare', '/reports/assessment', '/generation/analysis']:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            for forbidden in [b'Phase 6 Lifecycle', b'Phase 6 Gap', b'Phase 4 Engineering', b'Phase 7 Master', b'Phase 1 Analysis']:
                self.assertNotIn(forbidden, resp.data, f"Found prompt badge {forbidden} on {url}")


if __name__ == '__main__':
    unittest.main()

