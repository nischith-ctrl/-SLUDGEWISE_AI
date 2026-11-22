"""
SludgeWise AI - Sludge Management Gap Analysis Engine
Evaluates existing industrial ETP sludge handling practices against standard good practices
across 11 key operational, safety, and environmental domains.
"""

from datetime import date, timedelta
from app.models import db, Plant, GapAnalysisAssessment, GapAnalysisItem

STANDARD_GAP_AREAS = [
    {
        'area_key': 'generation_measurement',
        'area_title': '1. Sludge Generation Measurement & Mass Balancing',
        'expected_practice': (
            "Daily volumetric logging of raw effluent treated (m³/day) and weighbridge/metered mass recording of wet sludge (kg/day). "
            "Continuous automated computation of specific sludge yield (kg/m³) and dry solids mass balance."
        ),
        'default_existing_condition': (
            "Sludge generation is estimated visually based on hopper clearance frequency or dump truck count without daily weighbridge logs. "
            "Moisture percentage is tested sporadically (once per month) without daily dry solids reconciliation."
        ),
        'default_identified_gap': "Absence of real-time daily mass logging; reliance on periodic estimates; lack of dynamic kg/m³ yield tracking.",
        'default_operational_risk': (
            "Inability to detect coagulant over-dosing, secondary clarifier solids washout, or shock organic loads. "
            "High risk of unmonitored sludge inventory accumulation."
        ),
        'default_recommended_improvement': (
            "Install dedicated conveyor belt-scale or load-cell hoppers under dewatering discharge; "
            "log daily effluent flow vs wet sludge mass into SludgeWise AI generation module."
        ),
        'default_priority': 'High',
        'default_compliance_status': 'Partially Compliant',
        'default_estimated_cost_inr': 120000.0
    },
    {
        'area_key': 'characterisation',
        'area_title': '2. Comprehensive Laboratory Sludge Characterisation',
        'expected_practice': (
            "Monthly accredited lab testing of composite sludge samples for pH, Total Solids, COD, Oil & Grease, "
            "Phenols, Reactive Sulphide, and CPCB Schedule II Heavy Metals (Cr, Pb, Cd, Ni, Zn, Cu, As) plus TCLP leachate toxicity."
        ),
        'default_existing_condition': (
            "Only basic moisture and pH are tested internally. Heavy metals and toxic leachability (TCLP) are tested only annually "
            "during consent renewal submissions."
        ),
        'default_identified_gap': "Missing regular heavy metal screening and toxicity profiling; lack of operational trigger limits.",
        'default_operational_risk': (
            "Unidentified toxic heavy metals or high sulfide (> 50 mg/kg) creating sudden regulatory violation, "
            "worker H₂S intoxication, or unexpected rejection at cement kiln AFR."
        ),
        'default_recommended_improvement': (
            "Establish bi-monthly analytical testing protocol with NABL-accredited laboratory for complete CPCB Schedule II parameters; "
            "archive digital certificates in system."
        ),
        'default_priority': 'Critical',
        'default_compliance_status': 'Major Gap',
        'default_estimated_cost_inr': 45000.0
    },
    {
        'area_key': 'thickening',
        'area_title': '3. Sludge Pre-Thickening & Solids Concentration',
        'expected_practice': (
            "Mechanical or gravity thickening unit designed for hydraulic surface loading < 25 m³/m²·day and solids retention < 18 hours. "
            "Produces consistent underflow solids (4% - 8% DS) with clear supernatant (TSS < 50 mg/L)."
        ),
        'default_existing_condition': (
            "Clarifier waste sludge is held in an un-scraped holding pit where anaerobic conditions develop; "
            "solids concentration fluctuates widely between 1.5% and 3.0% DS with frequent septic gas rising."
        ),
        'default_identified_gap': "Ineffective gravity thickening mechanism; septic rising sludge; lack of automated underflow scraper.",
        'default_operational_risk': (
            "Dilute sludge feed overloads downstream mechanical dewatering press, tripling filtration cycle time "
            "and doubling polymer conditioning costs."
        ),
        'default_recommended_improvement': (
            "Retrofit thickener with center-feed well dispersion baffling and automated intermittent timer-controlled underflow pump; "
            "dose low-concentration coagulant aid to stabilize blanket depth < 1.0 m."
        ),
        'default_priority': 'High',
        'default_compliance_status': 'Major Gap',
        'default_estimated_cost_inr': 250000.0
    },
    {
        'area_key': 'dewatering',
        'area_title': '4. Mechanical Sludge Dewatering System',
        'expected_practice': (
            "Automated mechanical dewatering equipment (Filter Press, Centrifuge, or Screw Press) yielding consistent "
            "spadeable cake dryness (> 25% - 35% Total Solids) with > 95% solids capture efficiency and low chemical consumption."
        ),
        'default_existing_condition': (
            "Manual plate-and-frame filter press operated on fixed clock schedule regardless of feed solids. "
            "Cloths suffer from frequent blinding (cake dryness only 18% - 22% DS); operators use manual scrapers."
        ),
        'default_identified_gap': "Cloth blinding due to residual polymer and oil; low cake dryness; high manual labor dependency.",
        'default_operational_risk': (
            "High wet cake hauling mass; excessive tipping fees at TSDF; operator musculoskeletal hazards during manual plate shifting."
        ),
        'default_recommended_improvement': (
            "Install high-pressure automated cloth washing manifold (> 60 bar) and membrane squeeze skid; "
            "condition sludge with dual FeCl₃ + cationic polymer to reach > 32% cake solids."
        ),
        'default_priority': 'High',
        'default_compliance_status': 'Partially Compliant',
        'default_estimated_cost_inr': 380000.0
    },
    {
        'area_key': 'drying',
        'area_title': '5. Sludge Drying & Thermal / Solar Mass Reduction',
        'expected_practice': (
            "Covered solar greenhouse drying bed with automated mechanical turning mole or thermal paddle dryer. "
            "Reduces cake moisture from 70% to < 15% - 25% for volume reduction (> 70%) and co-processing calorific enhancement."
        ),
        'default_existing_condition': (
            "Open un-roofed concrete drying beds with manual shovel turning. Drying takes > 20 days; "
            "during monsoon seasons beds are completely inundated and unusable."
        ),
        'default_identified_gap': "Open beds exposed to rainwater; lack of mechanical turning; monsoon stoppage.",
        'default_operational_risk': (
            "Sludge stockpiles overflow during wet season; leachate seeps into surrounding soil; odor and fly nuisance."
        ),
        'default_recommended_improvement': (
            "Erect transparent UV-resistant polycarbonate greenhouse cover over drying beds with forced ventilation "
            "and motorized mechanical tiller, or evaluate compact thermal dryer utilizing boiler flue gas."
        ),
        'default_priority': 'Medium',
        'default_compliance_status': 'Major Gap',
        'default_estimated_cost_inr': 650000.0
    },
    {
        'area_key': 'storage',
        'area_title': '6. On-Site Sludge Cake Storage Yard & Shed Integrity',
        'expected_practice': (
            "Dedicated covered storage shed with impermeable RCC floor coated with acid-proof epoxy resin. "
            "Dedicated leachate sumps, clear bay segregation, maximum stockpile height < 1.8m, and 90-day storage limit compliance."
        ),
        'default_existing_condition': (
            "Storage shed has cracked concrete floor with minor puddling. Stockpile heights reach 2.8 meters without temperature monitoring. "
            "Some older sludge bags have been stored for > 110 days."
        ),
        'default_identified_gap': "Stockpile height exceeds safety limit; floor cracks; storage duration exceeds 90-day statutory limit.",
        'default_operational_risk': (
            "Self-heating and smoldering risk in core of piles; groundwater contamination from cracked floor; "
            "CPCB/SPCB notice for exceeding 90-day storage limit under Rule 8 of HOWM Rules."
        ),
        'default_recommended_improvement': (
            "Resurface storage floor with 4mm chemical-resistant epoxy coating; install pile temperature probes; "
            "enforce FIFO dispatch register to maintain storage strictly under 90 days."
        ),
        'default_priority': 'Critical',
        'default_compliance_status': 'Major Gap',
        'default_estimated_cost_inr': 180000.0
    },
    {
        'area_key': 'odour_control',
        'area_title': '7. Odour Control & Fugitive Emission Mitigation',
        'expected_practice': (
            "Enclosed dewatering room and storage shed under slight negative pressure with exhaust ducted through "
            "two-stage wet acid/alkaline chemical scrubber and woodchip/activated carbon biofilter. Continuous ambient H₂S monitor."
        ),
        'default_existing_condition': (
            "Dewatering building operates with open windows and standard wall exhaust fans blowing untreated air outside. "
            "No chemical scrubber or biofilter installed. Strong rotten egg odour near thickener."
        ),
        'default_identified_gap': "Absence of exhaust gas scrubbing system; unmonitored fugitive odour emissions.",
        'default_operational_risk': (
            "Public odor complaints from nearby industrial plots; worker exposure to neurotoxic H₂S gas; "
            "regulatory closure notices from pollution control board."
        ),
        'default_recommended_improvement': (
            "Install vapor extraction hooding over thickener and press discharge connected to a packed-bed scrubber (NaOH + NaOCl) "
            "and fix continuous H₂S gas sensors with audible alarm at 5 ppm."
        ),
        'default_priority': 'High',
        'default_compliance_status': 'Not Implemented',
        'default_estimated_cost_inr': 420000.0
    },
    {
        'area_key': 'leachate_management',
        'area_title': '8. Leachate Collection, Containment & Re-treatment',
        'expected_practice': (
            "Perimeter peripheral drains around storage and dewatering yards routed to an impermeable collection sump "
            "with level-activated duty/standby pumps piped directly into the ETP primary equalization tank."
        ),
        'default_existing_condition': (
            "Perimeter drain exists but is clogged with sludge debris; during heavy rains, overflow drains into storm water ditch."
        ),
        'default_identified_gap': "Clogged leachate drains; risk of cross-contamination into stormwater drain during monsoon.",
        'default_operational_risk': (
            "Severe surface water contamination; criminal liability under Section 24 of Water (Prevention and Control of Pollution) Act, 1974."
        ),
        'default_recommended_improvement': (
            "Clean and re-grade perimeter trenches with grated removable trench covers; install automated sump pump "
            "with dedicated pipe directly returning leachate into equalization tank."
        ),
        'default_priority': 'Critical',
        'default_compliance_status': 'Major Gap',
        'default_estimated_cost_inr': 85000.0
    },
    {
        'area_key': 'transportation',
        'area_title': '9. Hazardous Waste Transportation & Manifest Tracking',
        'expected_practice': (
            "All off-site movement executed via GPS-enabled, authorized hazardous waste carriers in leak-proof tarpaulin-covered trucks. "
            "Statutory Form 10 color-coded 7-copy manifest issued and acknowledged with emergency response card (TREMCARD)."
        ),
        'default_existing_condition': (
            "Transporter is authorized, but GPS tracking link is not verified for every shipment. "
            "Manifest Form 10 copies are filed manually and acknowledged copies take up to 45 days to return."
        ),
        'default_identified_gap': "Delayed reconciliation of signed Form 10 copies; manual tracking without digital vehicle verification.",
        'default_operational_risk': (
            "Loss of chain-of-custody verification; potential audit objection during annual SPCB hazardous waste return."
        ),
        'default_recommended_improvement': (
            "Require transporter to provide real-time GPS tracking dispatch link; record Form 10 manifest numbers digitally "
            "in SludgeWise AI transport module with automated return copy reminder after 15 days."
        ),
        'default_priority': 'Medium',
        'default_compliance_status': 'Partially Compliant',
        'default_estimated_cost_inr': 15000.0
    },
    {
        'area_key': 'final_disposal',
        'area_title': '10. Final Disposal / Co-Processing Authorization',
        'expected_practice': (
            "Prioritize waste valorization via authorized cement kiln co-processing (Alternative Fuel & Raw Material - AFR) "
            "over secured landfilling (TSDF). Maintain valid bipartite agreement and certified certificate of destruction."
        ),
        'default_existing_condition': (
            "100% of sludge cake is sent to TSDF Secured Landfill paying high tipping fees (₹1,800/ton + transport). "
            "Cement kiln co-processing has not been explored due to high cake moisture (> 65%)."
        ),
        'default_identified_gap': "Reliance on landfilling; failure to explore circular cement kiln co-processing.",
        'default_operational_risk': (
            "High ongoing disposal expenditure; failure to meet CPCB resource recovery hierarchy and corporate sustainability goals."
        ),
        'default_recommended_improvement': (
            "Improve dewatering dryness to > 35% DS and evaluate solar/thermal drying to lower moisture < 25%; "
            "execute long-term co-processing agreement with authorized cement kiln (e.g. UltraTech / ACC)."
        ),
        'default_priority': 'Medium',
        'default_compliance_status': 'Partially Compliant',
        'default_estimated_cost_inr': 50000.0
    },
    {
        'area_key': 'documentation_compliance',
        'area_title': '11. Documentation, Regulatory Returns & EHS Compliance',
        'expected_practice': (
            "Maintain digital Form 3 daily generation register, submit annual Form 4 returns to SPCB before June 30th, "
            "display hazardous waste emergency response board at factory gate, and conduct periodic EHS safety mock drills."
        ),
        'default_existing_condition': (
            "Form 3 register is maintained in a physical paper logbook with missing entries. "
            "Annual Form 4 was submitted on time last year, but factory gate display board is faded and outdated."
        ),
        'default_identified_gap': "Physical paper logbook records vulnerable to loss; faded factory gate public display board.",
        'default_operational_risk': (
            "Non-compliance with CPCB display directive (Supreme Court order on Hazardous Waste); administrative fine during surprise inspection."
        ),
        'default_recommended_improvement': (
            "Transition completely to digital daily Form 3 tracking using SludgeWise AI; "
            "install weather-proof reflective emergency display board at main factory gate."
        ),
        'default_priority': 'Medium',
        'default_compliance_status': 'Partially Compliant',
        'default_estimated_cost_inr': 25000.0
    }
]


def create_default_gap_assessment(plant_id, title=None, assessor_name=None):
    """Initializes and seeds a complete 11-practice gap assessment for an industrial plant."""
    plant = db.session.get(Plant, plant_id)
    if not plant:
        return None

    if not title:
        title = f"Baseline Sludge Management Gap Assessment - {plant.name} ({date.today().strftime('%B %Y')})"
    if not assessor_name:
        assessor_name = "Lead ETP Process Engineer & EHS Auditor"

    assessment = GapAnalysisAssessment(
        plant_id=plant.id,
        title=title,
        assessment_date=date.today(),
        assessor_name=assessor_name,
        summary_notes="Initial baseline gap analysis evaluating plant existing practices across all 11 critical sludge management domains against CPCB/SPCB standards."
    )
    db.session.add(assessment)
    db.session.flush()

    for item_data in STANDARD_GAP_AREAS:
        item = GapAnalysisItem(
            assessment_id=assessment.id,
            area_key=item_data['area_key'],
            area_title=item_data['area_title'],
            existing_condition=item_data['default_existing_condition'],
            expected_practice=item_data['expected_practice'],
            identified_gap=item_data['default_identified_gap'],
            operational_risk=item_data['default_operational_risk'],
            recommended_improvement=item_data['default_recommended_improvement'],
            priority=item_data['default_priority'],
            compliance_status=item_data['default_compliance_status'],
            target_completion_date=date.today() + timedelta(days=90),
            responsible_person="ETP In-Charge & Process Engineer",
            estimated_cost_inr=item_data['default_estimated_cost_inr']
        )
        db.session.add(item)

    assessment.calculate_summary()
    db.session.commit()
    return assessment
