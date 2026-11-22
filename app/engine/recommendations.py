"""
SludgeWise AI - Hybrid Sludge Treatment Recommendation Engine
Combines verified chemical/wastewater engineering mass balance calculations, 
explainable rule-based decision trees, and weighted multi-criteria scoring.
ML-ready architecture for future neural/Bayesian optimization.
"""

# Technology Metadata & Engineering Baseline Specs (Metcalf & Eddy / CPCB ETP Guidelines)
TREATMENT_TECHNOLOGIES_CATALOG = {
    'Gravity Thickener': {
        'category': 'Thickening',
        'feed_solids_min_pct': 0.5,
        'feed_solids_max_pct': 3.5,
        'output_solids_min_pct': 4.0,
        'output_solids_max_pct': 9.0,
        'land_footprint': 'Large (> 200 m²)',
        'power_demand': 'Very Low (< 0.05 kWh/kg DS)',
        'capex_level': 'Low',
        'opex_level': 'Low',
        'odor_containment': 'Poor / Open Vessel',
        'is_continuous': True,
        'advantages': (
            "• Minimal energy consumption (relies predominantly on gravity sedimentation).\n"
            "• Simple mechanical operation without complex high-speed rotating parts.\n"
            "• Low chemical conditioning required compared to mechanical dewatering."
        ),
        'disadvantages': (
            "• Maximum cake dryness limited to 4 - 9% DS (cannot achieve dewatered spadeable cake).\n"
            "• Large ground footprint requiring substantial tankage.\n"
            "• Septic gasification / rising sludge risk if sludge retention time exceeds 18 hours.\n"
            "• Poor odor containment when handling anaerobic or high-sulfate wastewater."
        ),
        'technical_requirements': (
            "• Feed solids concentration: 0.5% - 3.0% TS.\n"
            "• Continuous underflow sludge withdrawal pump.\n"
            "• Slow-speed scraper rake mechanism (0.02 - 0.05 RPM).\n"
            "• Surface overflow weir loading rate: 15 - 25 m³/m²·day."
        ),
        'safety_considerations': (
            "• Open tank fall hazard; perimeter railings and gas monitoring (H₂S / CH₄) required.\n"
            "• Confined space entry protocols for hopper cleanout."
        )
    },
    'Filter Press': {
        'category': 'Mechanical Dewatering',
        'feed_solids_min_pct': 2.0,
        'feed_solids_max_pct': 8.0,
        'output_solids_min_pct': 28.0,
        'output_solids_max_pct': 42.0,
        'land_footprint': 'Moderate (50-200 m²)',
        'power_demand': 'Moderate (0.06 - 0.12 kWh/kg DS)',
        'capex_level': 'Medium',
        'opex_level': 'Low to Medium',
        'odor_containment': 'Moderate (Enclosed during cycle, open during discharge)',
        'is_continuous': False,
        'advantages': (
            "• Produces highest cake dryness (28% - 42% Total Solids) among mechanical options.\n"
            "• Lowest hauling volume and minimum tipping fees for TSDF / Landfill disposal.\n"
            "• High filtrate clarity (> 98% solids capture efficiency).\n"
            "• Robust against mineral, inorganic, and heavy-metal coagulated chemical flocs."
        ),
        'disadvantages': (
            "• Batch operational cycle requiring automated plate shifting or operator supervision.\n"
            "• Susceptible to cloth blinding when processing oily, greasy, or fine biological sludges.\n"
            "• High-pressure hydraulic feed pump maintenance (operating up to 12 - 16 bar).\n"
            "• Regular acid / high-pressure water cloth washing cycles required."
        ),
        'technical_requirements': (
            "• High-pressure positive displacement feed pump (progressive cavity or air diaphragm).\n"
            "• Chemical conditioning skid with polymer (CPAM) and optional skeleton builder (lime/FeCl₃).\n"
            "• High-pressure cloth washing manifold (> 60 bar).\n"
            "• Structural cake discharge bay or automated conveyor beneath filter plates."
        ),
        'safety_considerations': (
            "• High hydraulic clamping pressure (350 - 400 bar); safety light curtains mandatory.\n"
            "• High-pressure sludge spray hazard if plate gaskets are fouled or worn."
        )
    },
    'Belt Filter Press': {
        'category': 'Mechanical Dewatering',
        'feed_solids_min_pct': 1.5,
        'feed_solids_max_pct': 6.0,
        'output_solids_min_pct': 18.0,
        'output_solids_max_pct': 26.0,
        'land_footprint': 'Moderate (50-200 m²)',
        'power_demand': 'Low to Moderate (0.04 - 0.08 kWh/kg DS)',
        'capex_level': 'Medium',
        'opex_level': 'Medium',
        'odor_containment': 'Fair (Open belt architecture)',
        'is_continuous': True,
        'advantages': (
            "• Continuous, steady-state dewatering operation with predictable feed rates.\n"
            "• Moderate capital investment and straightforward mechanical access.\n"
            "• Gentle progressive roll pressure suitable for municipal and biological flocs."
        ),
        'disadvantages': (
            "• Moderate cake dryness (18% - 25% DS); higher residual moisture than filter press.\n"
            "• Open belt design allows aerosol and odor emission unless fully hooded.\n"
            "• Continuous high-pressure belt washing consumes significant recycled wash water.\n"
            "• Belts vulnerable to puncturing by abrasive grit or foreign debris."
        ),
        'technical_requirements': (
            "• Gravity drainage zone with plows followed by progressive wedge & high-pressure rollers.\n"
            "• Flocculation mixing reactor with precision cationic polymer dosing.\n"
            "• Continuous wash water supply (at least 5 - 7 bar pressure) with booster pump.\n"
            "• Pneumatic or hydraulic belt tracking and auto-tensioning sensors."
        ),
        'safety_considerations': (
            "• Rotating roller nip points: safety trip wires along the entire machine perimeter.\n"
            "• Wet environment slipping hazards and aerosol mist containment."
        )
    },
    'Centrifuge': {
        'category': 'Mechanical Dewatering',
        'feed_solids_min_pct': 1.0,
        'feed_solids_max_pct': 7.0,
        'output_solids_min_pct': 22.0,
        'output_solids_max_pct': 32.0,
        'land_footprint': 'Compact (< 50 m²)',
        'power_demand': 'High (0.18 - 0.35 kWh/kg DS)',
        'capex_level': 'High',
        'opex_level': 'Medium to High',
        'odor_containment': 'Excellent (Totally enclosed vapor-tight bowl)',
        'is_continuous': True,
        'advantages': (
            "• Extremely compact footprint; fits into constrained indoor ETP spaces.\n"
            "• Fully vapor-tight and enclosed: gold standard for hazardous, toxic, or H₂S-rich sludges.\n"
            "• Fully continuous, automated operation with minimal operator intervention.\n"
            "• Clean operation with no filter cloths to wash or blind."
        ),
        'disadvantages': (
            "• High electrical power demand due to high-speed rotational acceleration (2500 - 4000 RPM).\n"
            "• High initial capital expenditure and specialized balance/bearing maintenance.\n"
            "• Accelerated scroll flight erosion if sludge contains abrasive sand or silica grit.\n"
            "• Higher polymer consumption compared to low-shear presses."
        ),
        'technical_requirements': (
            "• Heavy-duty reinforced concrete inertia base with vibration isolators.\n"
            "• Variable frequency drive (VFD) controlling main drive and back-drive differential speed.\n"
            "• Upstream fine screening (< 3 mm) or macerator / sludge grinder to protect rotating bowl.\n"
            "• Precision dynamic balancing maintenance every 8,000 - 12,000 operating hours."
        ),
        'safety_considerations': (
            "• High-speed rotating assembly; vibration interlocks and overspeed protection sensors.\n"
            "• Acoustic attenuation enclosure required if noise levels exceed 85 dBA."
        )
    },
    'Screw Press': {
        'category': 'Mechanical Dewatering',
        'feed_solids_min_pct': 1.0,
        'feed_solids_max_pct': 6.0,
        'output_solids_min_pct': 18.0,
        'output_solids_max_pct': 27.0,
        'land_footprint': 'Compact (< 50 m²)',
        'power_demand': 'Very Low (< 0.05 kWh/kg DS)',
        'capex_level': 'Medium',
        'opex_level': 'Very Low',
        'odor_containment': 'Good (Slow enclosed cylinder)',
        'is_continuous': True,
        'advantages': (
            "• Ultra-low power consumption (runs at very slow 2 - 6 RPM, consuming ~5% energy of a centrifuge).\n"
            "• Self-cleaning multi-disc mechanism effectively handles oily, greasy, and biological sludges without clogging.\n"
            "• Extremely quiet (< 65 dBA) and automated for unmonitored 24/7 continuous operation.\n"
            "• Low wash water consumption (intermittent 1-minute cleaning cycles)."
        ),
        'disadvantages': (
            "• Moderate cake dryness (18% - 26% DS); lower than a high-pressure plate filter press.\n"
            "• Lower unit volumetric throughput capacity compared to large decanter centrifuges.\n"
            "• Requires consistent floc size; sensitive to wide polymer under-dosing fluctuations."
        ),
        'technical_requirements': (
            "• Integrated flocculation tank with low-shear paddle mixer.\n"
            "• Multi-disc filtration cylinder with moving & fixed ring arrangement.\n"
            "• Variable speed screw drive motor with end-plate backpressure regulator.\n"
            "• Intermittent wash water solenoid valve (3 - 5 bar pressure)."
        ),
        'safety_considerations': (
            "• Low mechanical hazard due to slow rotation, but interlocked covers must prevent hopper reach-in.\n"
            "• Electrical grounding of drive skid and flocculation tank."
        )
    },
    'Solar Sludge Drying': {
        'category': 'Thermal Drying',
        'feed_solids_min_pct': 15.0,
        'feed_solids_max_pct': 30.0,
        'output_solids_min_pct': 60.0,
        'output_solids_max_pct': 85.0,
        'land_footprint': 'Very Large (> 400 m²)',
        'power_demand': 'Low (< 0.04 kWh/kg H₂O removed - fans/turner only)',
        'capex_level': 'Medium',
        'opex_level': 'Very Low (Zero fossil fuel energy)',
        'odor_containment': 'Moderate (Enclosed glass greenhouse with ventilation biofilter)',
        'is_continuous': True,
        'advantages': (
            "• Uses renewable solar radiation as primary energy source; zero fossil fuel consumption.\n"
            "• Massive weight and volume reduction (converting 20% wet cake to 75%+ dry granulate).\n"
            "• Extremely low operating cost; electricity needed only for aeration fans and turning mole/tiller.\n"
            "• Solar dried sludge produces high calorific value solid fuel suitable for cement kiln AFR."
        ),
        'disadvantages': (
            "• Requires very large land footprint (0.5 - 1.2 m² greenhouse area per ton of sludge/year).\n"
            "• Strictly weather and season-dependent: drying rate drops significantly during monsoon/winter.\n"
            "• Requires pre-dewatered cake feed (> 15% DS); cannot process raw liquid sludge directly.\n"
            "• Potential odor and moisture condensation inside greenhouse without biofilter ventilation."
        ),
        'technical_requirements': (
            "• Transparent UV-resistant polycarbonate or glass greenhouse structure with sealed concrete floor.\n"
            "• Automated mechanical sludge turning mole or electric crawler tiller.\n"
            "• Forced roof ventilation fans and air circulation ducting.\n"
            "• Odor mitigation exhaust ducting connected to a woodchip/bark biofilter bed."
        ),
        'safety_considerations': (
            "• Confined greenhouse heat stress: temperatures can exceed 50°C during peak summer.\n"
            "• Dust mask / particulate respirator required when handling dried sludge granulate.\n"
            "• Stockpile smoldering prevention: monitor core moisture and pile height (< 1.5 m)."
        )
    },
    'Thermal Drying': {
        'category': 'Thermal Drying',
        'feed_solids_min_pct': 18.0,
        'feed_solids_max_pct': 35.0,
        'output_solids_min_pct': 85.0,
        'output_solids_max_pct': 94.0,
        'land_footprint': 'Compact (< 60 m²)',
        'power_demand': 'Very High (0.75 - 0.95 kWh thermal eq / kg H₂O evaporated)',
        'capex_level': 'High',
        'opex_level': 'High (Natural gas / Steam / Thermal oil / Flue gas required)',
        'odor_containment': 'Excellent (Closed loop inert gas with thermal oxidizer / condenser)',
        'is_continuous': True,
        'advantages': (
            "• Maximum volume reduction (> 85% mass reduction from dewatered cake).\n"
            "• Completely weather-independent 24/7 continuous process with compact footprint.\n"
            "• Produces pasteurized, pathogen-free dried granules (85% - 92% DS) ideal for cement kilns or co-firing.\n"
            "• Greatly reduces transport and hazardous waste tipping fees by eliminating water payload."
        ),
        'disadvantages': (
            "• High CapEx and OpEx due to substantial thermal energy and fuel requirements.\n"
            "• High technological complexity requiring explosion-proof instrumentation and inert gas blanket (N₂/CO₂).\n"
            "• Must manage the 'sticky phase' (45% - 65% moisture) to prevent hollow paddle crusting and jamming.\n"
            "• Requires pre-dewatered cake feed (> 18% DS); cannot treat liquid sludge directly."
        ),
        'technical_requirements': (
            "• Steam boiler, natural gas burner, or industrial waste heat / flue gas heat exchanger.\n"
            "• Hollow paddle dryer, rotary drum, or thin-film disk dryer with condensate collection.\n"
            "• Dried product back-mixing loop (blending dry product with wet cake to bypass sticky zone).\n"
            "• Off-gas wet scrubber, condenser, and VOC adsorption or thermal oxidizer unit."
        ),
        'safety_considerations': (
            "• Dust explosion hazard: dry organic sludge dust has high Kst; ATEX/NFPA-68 burst panels mandatory.\n"
            "• Inert atmosphere monitoring: oxygen analyzer interlock to maintain O₂ < 8% vol inside dryer.\n"
            "• Thermal burn protection: insulated hot piping and emergency deluge spray system."
        )
    }
}


def calculate_sludge_mass_balance(wet_sludge_kg, current_moisture_pct, desired_solids_pct):
    """
    Computes verified engineering mass balance:
    Wet Mass = Dry Solids Mass + Water Mass
    Final Mass = Dry Solids / (Desired Solids Fraction)
    Water Removed = Wet Mass - Final Mass
    """
    try:
        wet_sludge_kg = float(wet_sludge_kg or 0.0)
        current_moisture_pct = float(current_moisture_pct or 0.0)
        desired_solids_pct = float(desired_solids_pct or 0.0)
    except (ValueError, TypeError):
        return None

    if wet_sludge_kg <= 0 or current_moisture_pct <= 0 or current_moisture_pct >= 100 or desired_solids_pct <= 0:
        return None

    current_solids_pct = max(0.1, round(100.0 - current_moisture_pct, 2))
    
    # Check if desired solids is less than current solids (already drier than requested)
    if desired_solids_pct < current_solids_pct:
        desired_solids_pct = current_solids_pct

    # Physical limit of sludge dryness (pure dry cake is 100%, realistic max thermal granulate is 95%)
    desired_solids_pct = min(desired_solids_pct, 95.0)

    moisture_frac = current_moisture_pct / 100.0
    solids_frac = current_solids_pct / 100.0
    desired_solids_frac = desired_solids_pct / 100.0

    dry_solids_kg = round(wet_sludge_kg * solids_frac, 2)
    initial_water_kg = round(wet_sludge_kg * moisture_frac, 2)

    # Final sludge mass at target solids percentage
    final_sludge_kg = round(dry_solids_kg / desired_solids_frac, 2)
    final_sludge_kg = min(final_sludge_kg, wet_sludge_kg)  # Cannot be larger than initial wet sludge

    water_removed_kg = round(wet_sludge_kg - final_sludge_kg, 2)
    water_removed_kg = max(0.0, water_removed_kg)

    final_water_kg = round(final_sludge_kg - dry_solids_kg, 2)
    final_water_kg = max(0.0, final_water_kg)

    volume_reduction_pct = round(((wet_sludge_kg - final_sludge_kg) / wet_sludge_kg) * 100.0, 1)

    return {
        'wet_sludge_kg': wet_sludge_kg,
        'current_moisture_pct': current_moisture_pct,
        'current_solids_pct': current_solids_pct,
        'desired_solids_pct': desired_solids_pct,
        'dry_solids_kg': dry_solids_kg,
        'initial_water_kg': initial_water_kg,
        'final_sludge_kg': final_sludge_kg,
        'final_water_kg': final_water_kg,
        'water_removed_kg': water_removed_kg,
        'volume_reduction_pct': volume_reduction_pct
    }


DEFAULT_CRITERIA_WEIGHTS = {
    'technical_feasibility': 15.0,
    'sludge_characteristics': 15.0,
    'moisture_reduction': 15.0,
    'capex': 10.0,
    'opex': 10.0,
    'energy_consumption': 10.0,
    'space_requirements': 10.0,
    'operational_complexity': 5.0,
    'environmental_impact': 5.0,
    'regulatory_suitability': 5.0
}

CRITERIA_LABELS = {
    'technical_feasibility': 'Technical Feasibility',
    'sludge_characteristics': 'Sludge Characteristics Fit',
    'moisture_reduction': 'Moisture Reduction Efficiency',
    'capex': 'Capital Expenditure (CAPEX)',
    'opex': 'Operating Expenditure (OPEX)',
    'energy_consumption': 'Energy Consumption',
    'space_requirements': 'Space Requirements',
    'operational_complexity': 'Operational Simplicity & Automation',
    'environmental_impact': 'Environmental Impact & Odour Control',
    'regulatory_suitability': 'Regulatory & Safety Suitability'
}


def evaluate_treatment_technologies(params):
    """
    Transparent Hybrid Multi-Criteria Decision Support Engine:
    Evaluates all 7 technologies across 10 distinct engineering, financial, and environmental criteria.
    Supports engineer-configurable weights (normalized to 100%).
    Provides individual criterion scores (0-100), overall weighted scores,
    and explainable 'WHY' reasons for recommendation or disqualification.
    """
    sludge_type = params.get('sludge_type', 'Combined Sludge')
    current_moisture_pct = float(params.get('current_moisture_pct', 96.0))
    current_solids_pct = max(0.1, 100.0 - current_moisture_pct)
    daily_sludge_kg = float(params.get('daily_sludge_kg', 5000.0))
    desired_solids_pct = float(params.get('desired_solids_pct', 30.0))

    available_land = params.get('available_land', 'Moderate (50-200 m²)')
    electricity_availability = params.get('electricity_availability', 'Standard 3-Phase Grid')
    budget_category = params.get('budget_category', 'Balanced CapEx/OpEx')
    operational_mode = params.get('operational_mode', 'Continuous 24/7 Automated')
    handling_difficulty = params.get('handling_difficulty', 'Standard')

    # Configurable weights normalization
    input_weights = params.get('weights') or {}
    raw_weights = {}
    for k, default_w in DEFAULT_CRITERIA_WEIGHTS.items():
        val = input_weights.get(k, default_w)
        try:
            val = float(val)
            raw_weights[k] = max(0.0, val)
        except (ValueError, TypeError):
            raw_weights[k] = default_w

    weight_sum = sum(raw_weights.values())
    if weight_sum > 0:
        norm_weights = {k: round((v / weight_sum) * 100.0, 2) for k, v in raw_weights.items()}
    else:
        norm_weights = dict(DEFAULT_CRITERIA_WEIGHTS)

    scored_technologies = []

    for tech_name, tech_data in TREATMENT_TECHNOLOGIES_CATALOG.items():
        reasons = []
        limitations = []
        criterion_scores = {}
        feasibility_status = 'Feasible'

        tech_min_out = tech_data['output_solids_min_pct']
        tech_max_out = tech_data['output_solids_max_pct']
        tech_cat = tech_data['category']

        # -------------------------------------------------------------
        # 1. Technical Feasibility (0 - 100)
        # -------------------------------------------------------------
        # Feed solids compatibility & mechanical operability
        if tech_cat == 'Thermal Drying':
            if current_solids_pct < 15.0:
                c1_score = 30.0
                limitations.append(f"Feed solids ({current_solids_pct}% DS) is too wet for direct thermal dryers. Requires mechanical dewatering upstream.")
                feasibility_status = 'Conditionally Feasible'
            else:
                c1_score = 90.0
                reasons.append("Feed cake solids is suitable for thermal rotary/paddle drying.")
        elif tech_name == 'Solar Sludge Drying':
            if current_solids_pct < 12.0:
                c1_score = 35.0
                limitations.append("Liquid sludge cannot be spread on solar beds without prior pre-thickening or dewatering.")
                feasibility_status = 'Conditionally Feasible'
            else:
                c1_score = 85.0
                reasons.append("Pre-dewatered cake can be effectively spread and turned in solar greenhouses.")
        elif tech_name == 'Gravity Thickener':
            if current_solids_pct > 6.0:
                c1_score = 40.0
                limitations.append("Feed sludge is already thickened; gravity thickening provides no added value.")
            else:
                c1_score = 92.0
                reasons.append("Optimal feed solids concentration for gravity settling and thickening.")
        else:
            # Mechanical dewatering options
            if current_solids_pct < 2.0:
                c1_score = 65.0
                reasons.append("Can process dilute feed but benefits significantly from chemical conditioning.")
            else:
                c1_score = 92.0
                reasons.append("Feed solids is within ideal mechanical dewatering operating range.")

        criterion_scores['technical_feasibility'] = round(c1_score, 1)

        # -------------------------------------------------------------
        # 2. Sludge Characteristics Fit (0 - 100)
        # -------------------------------------------------------------
        c2_score = 70.0
        if 'Biological' in sludge_type:
            if tech_name == 'Centrifuge':
                c2_score = 92.0
                reasons.append("High centrifugal force effectively sediments low-density biological flocs.")
            elif tech_name == 'Screw Press':
                c2_score = 90.0
                reasons.append("Slow-speed self-cleaning discs prevent clogging from biological polysaccharide slime.")
            elif tech_name == 'Filter Press':
                c2_score = 65.0
                limitations.append("Biological activated sludge is compressible; requires heavy polymer conditioning to avoid cloth blinding.")
            elif tech_name == 'Gravity Thickener':
                c2_score = 55.0
                limitations.append("Secondary biological sludge has poor settling velocity and risks denitrification rising.")
        elif 'Chemical' in sludge_type or 'Precipitate' in sludge_type:
            if tech_name == 'Filter Press':
                c2_score = 95.0
                reasons.append("Primary chemical precipitates form incompressible, rigid cakes ideally suited for high-pressure filter presses.")
            elif tech_name == 'Centrifuge':
                c2_score = 80.0
                reasons.append("Chemical flocs dewater readily under centrifugal acceleration.")
            elif tech_name == 'Gravity Thickener':
                c2_score = 88.0
                reasons.append("High settling velocity of chemical precipitates facilitates rapid gravity thickening.")
        elif 'DAF' in sludge_type or 'Oily' in handling_difficulty:
            if tech_name == 'Screw Press':
                c2_score = 95.0
                reasons.append("Volute moving-ring screw press handles oily DAF float without cloth blinding.")
            elif tech_name == 'Filter Press':
                c2_score = 45.0
                limitations.append("Fats, oils, and greases (FOG) blind filter press cloth pores rapidly.")
            elif tech_name == 'Centrifuge':
                c2_score = 80.0
                reasons.append("Can separate oily sludge if three-phase decanter or hot water flush is used.")
        else:
            c2_score = 75.0

        criterion_scores['sludge_characteristics'] = round(c2_score, 1)

        # -------------------------------------------------------------
        # 3. Moisture Reduction Efficiency (0 - 100)
        # -------------------------------------------------------------
        # How well does the tech achieve or exceed target dryness?
        if desired_solids_pct > tech_max_out:
            deficit = desired_solids_pct - tech_max_out
            c3_score = max(10.0, 75.0 - deficit * 2.8)
            limitations.append(f"Physical output limit is {tech_max_out}% DS (target is {desired_solids_pct}% DS).")
            if deficit > 15.0 and feasibility_status == 'Feasible':
                feasibility_status = 'Conditionally Feasible'
        elif desired_solids_pct >= tech_min_out:
            c3_score = 92.0
            reasons.append(f"Target {desired_solids_pct}% DS matches the standard design output range ({tech_min_out}% - {tech_max_out}% DS).")
        else:
            # Overqualified
            if tech_cat == 'Thermal Drying':
                c3_score = 50.0
            else:
                c3_score = 80.0

        criterion_scores['moisture_reduction'] = round(c3_score, 1)

        # -------------------------------------------------------------
        # 4. Capital Expenditure (CAPEX) (0 - 100)
        # -------------------------------------------------------------
        base_capex = {
            'Gravity Thickener': 90.0,
            'Belt Filter Press': 75.0,
            'Screw Press': 72.0,
            'Filter Press': 68.0,
            'Centrifuge': 45.0,
            'Solar Sludge Drying': 50.0,
            'Thermal Drying': 25.0
        }.get(tech_name, 60.0)

        if 'Low CapEx' in budget_category:
            c4_score = min(100.0, base_capex * 1.15) if base_capex > 60 else max(10.0, base_capex * 0.75)
        else:
            c4_score = base_capex

        criterion_scores['capex'] = round(c4_score, 1)

        # -------------------------------------------------------------
        # 5. Operating Expenditure (OPEX) (0 - 100)
        # -------------------------------------------------------------
        base_opex = {
            'Solar Sludge Drying': 94.0,
            'Gravity Thickener': 90.0,
            'Screw Press': 82.0,
            'Filter Press': 76.0,
            'Belt Filter Press': 68.0,
            'Centrifuge': 55.0,
            'Thermal Drying': 28.0
        }.get(tech_name, 65.0)

        criterion_scores['opex'] = round(base_opex, 1)

        # -------------------------------------------------------------
        # 6. Energy Consumption (0 - 100)
        # -------------------------------------------------------------
        base_energy = {
            'Solar Sludge Drying': 98.0,
            'Gravity Thickener': 95.0,
            'Screw Press': 88.0,
            'Belt Filter Press': 78.0,
            'Filter Press': 74.0,
            'Centrifuge': 42.0,
            'Thermal Drying': 18.0
        }.get(tech_name, 60.0)

        if 'Limited' in electricity_availability:
            c6_score = base_energy * 0.5 if base_energy < 50 else min(100.0, base_energy * 1.1)
            if tech_name == 'Thermal Drying':
                limitations.append("Prohibitive thermal/electrical energy demand exceeds plant electrical allocation.")
        else:
            c6_score = base_energy

        criterion_scores['energy_consumption'] = round(c6_score, 1)

        # -------------------------------------------------------------
        # 7. Space Requirements (0 - 100)
        # -------------------------------------------------------------
        base_space = {
            'Centrifuge': 94.0,
            'Screw Press': 90.0,
            'Thermal Drying': 75.0,
            'Filter Press': 72.0,
            'Belt Filter Press': 68.0,
            'Gravity Thickener': 45.0,
            'Solar Sludge Drying': 15.0
        }.get(tech_name, 60.0)

        if 'Limited' in available_land or '< 50' in available_land:
            c7_score = min(100.0, base_space * 1.1) if base_space > 70 else max(5.0, base_space * 0.4)
            if tech_name == 'Solar Sludge Drying':
                limitations.append("Infeasible on land-constrained site: Solar drying beds require extensive footprint (> 500 m²).")
                feasibility_status = 'Not Recommended'
        elif 'Large' in available_land:
            c7_score = min(100.0, base_space * 1.25) if tech_name in ['Solar Sludge Drying', 'Gravity Thickener'] else base_space
        else:
            c7_score = base_space

        criterion_scores['space_requirements'] = round(c7_score, 1)

        # -------------------------------------------------------------
        # 8. Operational Simplicity & Automation (0 - 100)
        # -------------------------------------------------------------
        base_ops = {
            'Screw Press': 92.0,
            'Centrifuge': 88.0,
            'Belt Filter Press': 75.0,
            'Gravity Thickener': 82.0,
            'Filter Press': 66.0,
            'Solar Sludge Drying': 65.0,
            'Thermal Drying': 42.0
        }.get(tech_name, 70.0)

        if 'Continuous 24/7' in operational_mode:
            c8_score = min(98.0, base_ops * 1.1) if tech_name in ['Screw Press', 'Centrifuge', 'Belt Filter Press'] else max(40.0, base_ops * 0.85)
        else:
            c8_score = min(98.0, base_ops * 1.15) if tech_name == 'Filter Press' else base_ops

        criterion_scores['operational_complexity'] = round(c8_score, 1)

        # -------------------------------------------------------------
        # 9. Environmental Impact & Odour Control (0 - 100)
        # -------------------------------------------------------------
        base_env = {
            'Centrifuge': 92.0,
            'Screw Press': 88.0,
            'Thermal Drying': 82.0,
            'Filter Press': 70.0,
            'Solar Sludge Drying': 64.0,
            'Belt Filter Press': 52.0,
            'Gravity Thickener': 42.0
        }.get(tech_name, 65.0)

        if 'Odor' in handling_difficulty or 'H2S' in handling_difficulty:
            c9_score = min(98.0, base_env * 1.1) if base_env > 80 else max(10.0, base_env * 0.5)
            if tech_name in ['Belt Filter Press', 'Gravity Thickener']:
                limitations.append("Open surface architecture causes fugitive odour and H₂S emissions into the workspace.")
        else:
            c9_score = base_env

        criterion_scores['environmental_impact'] = round(c9_score, 1)

        # -------------------------------------------------------------
        # 10. Regulatory & Safety Suitability (0 - 100)
        # -------------------------------------------------------------
        base_reg = {
            'Centrifuge': 90.0,
            'Screw Press': 90.0,
            'Filter Press': 86.0,
            'Thermal Drying': 84.0,
            'Solar Sludge Drying': 76.0,
            'Belt Filter Press': 75.0,
            'Gravity Thickener': 70.0
        }.get(tech_name, 80.0)

        criterion_scores['regulatory_suitability'] = round(base_reg, 1)

        # -------------------------------------------------------------
        # Overall Weighted Score Calculation
        # -------------------------------------------------------------
        for k in criterion_scores:
            criterion_scores[k] = round(max(0.0, min(100.0, criterion_scores[k])), 1)

        overall_score = sum(criterion_scores[k] * (norm_weights[k] / 100.0) for k in norm_weights)
        overall_score = round(max(5.0, min(98.0, overall_score)), 1)

        scored_technologies.append({
            'name': tech_name,
            'category': tech_cat,
            'score': overall_score,
            'feasibility_status': feasibility_status,
            'criterion_scores': criterion_scores,
            'reasons': reasons,
            'limitations': limitations,
            'advantages': tech_data['advantages'],
            'disadvantages': tech_data['disadvantages'],
            'technical_requirements': tech_data['technical_requirements'],
            'safety_considerations': tech_data['safety_considerations'],
            'output_range': f"{tech_min_out}% - {tech_max_out}% DS",
            'land_footprint': tech_data['land_footprint'],
            'power_demand': tech_data['power_demand'],
            'capex_level': tech_data['capex_level'],
            'opex_level': tech_data['opex_level'],
            'odor_containment': tech_data['odor_containment']
        })

    # Sort descending by weighted suitability score
    scored_technologies.sort(key=lambda x: x['score'], reverse=True)

    top_tech = scored_technologies[0]

    # Assign ranks and explainable WHY / WHY NOT reasons
    for idx, item in enumerate(scored_technologies):
        item['rank'] = idx + 1
        item['is_recommended'] = (idx == 0)

        if idx == 0:
            item['why_recommended'] = (
                f"Ranked #1 with the highest composite suitability score of {item['score']}/100. "
                f"Achieves optimal balance across technical fit for {sludge_type}, reliable moisture reduction "
                f"({item['output_range']}), economical OPEX ({item['opex_level']}), and strong environmental containment."
            )
            item['why_not_top'] = ""
        else:
            score_diff = round(top_tech['score'] - item['score'], 1)
            primary_limitation = item['limitations'][0] if item['limitations'] else f"Lower weighted score across CAPEX, footprint, or operational complexity."
            item['why_not_top'] = (
                f"Ranked #{item['rank']} (-{score_diff} points behind {top_tech['name']}). "
                f"Key drawback: {primary_limitation}"
            )
            item['why_recommended'] = ""

    return {
        'top_technology': top_tech['name'],
        'top_score': top_tech['score'],
        'top_category': top_tech['category'],
        'ranked_technologies': scored_technologies,
        'weights_used': norm_weights,
        'criteria_labels': CRITERIA_LABELS,
        'summary': (
            f"Evaluated 7 treatment technologies across 10 engineering criteria for {sludge_type} "
            f"({current_moisture_pct}% moisture, {daily_sludge_kg:,.0f} kg/day, target {desired_solids_pct}% DS). "
            f"'{top_tech['name']}' is recommended as the top option (Score: {top_tech['score']}/100)."
        )
    }

