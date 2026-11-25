"""
SludgeWise AI - Sludge Volume Reduction Simulator Engine
Provides verified engineering calculations for solids and water content changes during
thickening, mechanical dewatering, and thermal drying.
"""

TREATMENT_METHOD_BENCHMARKS = {
    'Gravity Thickening': {'min_ds': 4.0, 'max_ds': 9.0, 'default_target': 6.0, 'type': 'Thickening'},
    'Filter Press': {'min_ds': 28.0, 'max_ds': 42.0, 'default_target': 35.0, 'type': 'Mechanical Dewatering'},
    'Belt Filter Press': {'min_ds': 18.0, 'max_ds': 25.0, 'default_target': 22.0, 'type': 'Mechanical Dewatering'},
    'Centrifuge': {'min_ds': 22.0, 'max_ds': 32.0, 'default_target': 28.0, 'type': 'Mechanical Dewatering'},
    'Screw Press': {'min_ds': 18.0, 'max_ds': 26.0, 'default_target': 24.0, 'type': 'Mechanical Dewatering'},
    'Solar Drying': {'min_ds': 60.0, 'max_ds': 85.0, 'default_target': 75.0, 'type': 'Thermal / Solar Drying'},
    'Thermal Drying': {'min_ds': 85.0, 'max_ds': 94.0, 'default_target': 90.0, 'type': 'Thermal Drying'}
}

def simulate_volume_reduction(initial_wet_mass_kg, initial_moisture_pct, target_solids_pct, treatment_method='Filter Press'):
    """
    Executes core theoretical mass balance calculations with validation:
    Dry Solids = Initial Wet Mass * (1 - Initial Moisture / 100)
    Initial Water = Initial Wet Mass - Dry Solids
    Final Wet Mass = Dry Solids / (Target Final Solids / 100)
    Final Water = Final Wet Mass - Dry Solids
    Water Removed = Initial Water - Final Water
    Mass Reduction % = ((Initial Wet Mass - Final Wet Mass) / Initial Wet Mass) * 100
    """
    try:
        initial_wet_mass_kg = float(initial_wet_mass_kg)
        initial_moisture_pct = float(initial_moisture_pct)
        target_solids_pct = float(target_solids_pct)
    except (ValueError, TypeError):
        return {'error': 'Invalid numeric input for mass, moisture, or target solids.'}

    # Strict Validation
    if initial_wet_mass_kg <= 0:
        return {'error': 'Initial wet sludge mass must be strictly positive (> 0 kg).'}

    if not (50.0 <= initial_moisture_pct < 100.0):
        return {'error': 'Initial moisture percentage must be between 50.0% and 99.9% for wastewater sludge.'}

    initial_solids_pct = round(100.0 - initial_moisture_pct, 2)
    if initial_solids_pct <= 0:
        return {'error': 'Initial solids percentage must be greater than zero.'}

    if not (1.0 <= target_solids_pct <= 98.0):
        return {'error': 'Target final solids percentage must be between 1.0% and 98.0%.'}

    if target_solids_pct < initial_solids_pct:
        return {
            'error': f'Target solids ({target_solids_pct}%) cannot be less than initial solids ({initial_solids_pct}%). '
                     'Dewatering increases solids concentration.'
        }

    # Engineering Calculations
    solids_frac = initial_solids_pct / 100.0
    moisture_frac = initial_moisture_pct / 100.0
    target_solids_frac = target_solids_pct / 100.0

    dry_solids_kg = round(initial_wet_mass_kg * solids_frac, 2)
    initial_water_kg = round(initial_wet_mass_kg - dry_solids_kg, 2)

    # Division by zero avoided by target_solids_pct validation >= 1.0
    final_wet_mass_kg = round(dry_solids_kg / target_solids_frac, 2)
    final_wet_mass_kg = min(final_wet_mass_kg, initial_wet_mass_kg)

    final_water_kg = round(max(0.0, final_wet_mass_kg - dry_solids_kg), 2)
    water_removed_kg = round(max(0.0, initial_water_kg - final_water_kg), 2)

    mass_reduction_pct = round(((initial_wet_mass_kg - final_wet_mass_kg) / initial_wet_mass_kg) * 100.0, 2)
    final_moisture_pct = round(max(0.0, 100.0 - target_solids_pct), 2)

    # Equipment operating window check
    alias_map = {
        'Gravity Thickener': 'Gravity Thickening',
        'Solar Sludge Drying': 'Solar Drying'
    }
    lookup_method = alias_map.get(treatment_method, treatment_method)
    benchmark = TREATMENT_METHOD_BENCHMARKS.get(lookup_method, {})
    is_within_benchmark = True
    benchmark_note = "Target solids is within typical equipment operating window."

    if benchmark:
        min_b = benchmark['min_ds']
        max_b = benchmark['max_ds']
        if target_solids_pct < min_b:
            is_within_benchmark = False
            benchmark_note = f"Note: Target {target_solids_pct}% DS is below typical design output for {treatment_method} ({min_b}% - {max_b}% DS)."
        elif target_solids_pct > max_b:
            is_within_benchmark = False
            benchmark_note = f"Warning: Target {target_solids_pct}% DS exceeds typical mechanical limit for {treatment_method} ({min_b}% - {max_b}% DS). Would require secondary thermal/solar drying."

    return {
        'initial_wet_mass_kg': initial_wet_mass_kg,
        'initial_moisture_pct': initial_moisture_pct,
        'initial_solids_pct': initial_solids_pct,
        'target_solids_pct': target_solids_pct,
        'final_moisture_pct': final_moisture_pct,
        'treatment_method': treatment_method,
        'dry_solids_kg': dry_solids_kg,
        'initial_water_kg': initial_water_kg,
        'final_wet_mass_kg': final_wet_mass_kg,
        'final_water_kg': final_water_kg,
        'water_removed_kg': water_removed_kg,
        'mass_reduction_pct': mass_reduction_pct,
        'is_within_benchmark': is_within_benchmark,
        'benchmark_note': benchmark_note,
        'disclaimer': 'Theoretical estimate based on dry solids conservation. Actual plant yield depends on floc conditioning and equipment condition.'
    }


def generate_scenario_matrix(initial_wet_mass_kg, initial_moisture_pct, scenario_targets=None):
    """
    Computes comparative mass reduction across multiple target solids scenarios
    (e.g. Thickened 6%, Standard Cake 25%, High Pressure Cake 35%, Dried Granule 85%).
    """
    if scenario_targets is None:
        scenario_targets = [
            {'label': 'Scenario A: Gravity Thickened', 'target_ds': 6.0, 'method': 'Gravity Thickening'},
            {'label': 'Scenario B: Centrifuge / Screw Press', 'target_ds': 24.0, 'method': 'Centrifuge / Screw Press'},
            {'label': 'Scenario C: Filter Press Cake', 'target_ds': 35.0, 'method': 'Filter Press'},
            {'label': 'Scenario D: Solar / Thermal Dried', 'target_ds': 85.0, 'method': 'Thermal Drying'}
        ]

    scenarios = []
    for sc in scenario_targets:
        res = simulate_volume_reduction(
            initial_wet_mass_kg=initial_wet_mass_kg,
            initial_moisture_pct=initial_moisture_pct,
            target_solids_pct=sc['target_ds'],
            treatment_method=sc.get('method', 'Custom')
        )
        if 'error' not in res:
            scenarios.append({
                'label': sc['label'],
                'target_ds': sc['target_ds'],
                'method': sc.get('method', 'Custom'),
                'final_wet_mass_kg': res['final_wet_mass_kg'],
                'water_removed_kg': res['water_removed_kg'],
                'mass_reduction_pct': res['mass_reduction_pct'],
                'benchmark_note': res['benchmark_note']
            })

    return scenarios


TECHNOLOGY_OPERATIONAL_PROFILES = {
    'Gravity Thickening': {
        'default_target_ds': 6.0,
        'min_ds': 4.0,
        'max_ds': 9.0,
        'power_kwh_per_kg_ds': 0.03,
        'polymer_kg_per_ton_ds': 0.8,
        'fixed_daily_maint_inr': 350.0,
        'category': 'Thickening'
    },
    'Belt Filter Press': {
        'default_target_ds': 22.0,
        'min_ds': 18.0,
        'max_ds': 26.0,
        'power_kwh_per_kg_ds': 0.06,
        'polymer_kg_per_ton_ds': 4.5,
        'fixed_daily_maint_inr': 650.0,
        'category': 'Mechanical Dewatering'
    },
    'Screw Press': {
        'default_target_ds': 24.0,
        'min_ds': 18.0,
        'max_ds': 26.0,
        'power_kwh_per_kg_ds': 0.04,
        'polymer_kg_per_ton_ds': 3.8,
        'fixed_daily_maint_inr': 450.0,
        'category': 'Mechanical Dewatering'
    },
    'Centrifuge': {
        'default_target_ds': 28.0,
        'min_ds': 22.0,
        'max_ds': 32.0,
        'power_kwh_per_kg_ds': 0.14,
        'polymer_kg_per_ton_ds': 5.5,
        'fixed_daily_maint_inr': 1100.0,
        'category': 'Mechanical Dewatering'
    },
    'Filter Press': {
        'default_target_ds': 35.0,
        'min_ds': 28.0,
        'max_ds': 42.0,
        'power_kwh_per_kg_ds': 0.08,
        'polymer_kg_per_ton_ds': 3.2,
        'fixed_daily_maint_inr': 750.0,
        'category': 'Mechanical Dewatering'
    },
    'Solar Drying': {
        'default_target_ds': 75.0,
        'min_ds': 60.0,
        'max_ds': 85.0,
        'power_kwh_per_kg_ds': 0.02,
        'polymer_kg_per_ton_ds': 0.0,
        'fixed_daily_maint_inr': 400.0,
        'category': 'Solar Drying'
    },
    'Thermal Drying': {
        'default_target_ds': 90.0,
        'min_ds': 85.0,
        'max_ds': 94.0,
        'power_kwh_per_kg_ds': 0.82,  # Thermal kWh equivalent per kg H2O evaporated
        'polymer_kg_per_ton_ds': 0.0,
        'fixed_daily_maint_inr': 2200.0,
        'category': 'Thermal Drying'
    }
}


def compare_all_volume_reduction(initial_wet_mass_kg, initial_moisture_pct, custom_targets=None, cost_assumptions=None):
    """
    Compares all 7 technologies side-by-side:
    - Gravity Thickening, Belt Filter Press, Screw Press, Centrifuge, Filter Press, Solar Drying, Thermal Drying.
    - Strictly preserves dry solids: Dry Solids (DS) In = Dry Solids (DS) Out.
    - Calculates expected final moisture, final wet mass, water removed, % mass reduction, and estimated operating cost.
    - Explicitly separates verified calculated engineering outputs from assumed equipment performance parameters.
    - Allows user modifications of assumptions.
    """
    try:
        initial_wet_mass_kg = float(initial_wet_mass_kg)
        initial_moisture_pct = float(initial_moisture_pct)
    except (ValueError, TypeError):
        return {'error': 'Invalid numeric input for mass or moisture.'}

    if initial_wet_mass_kg <= 0:
        return {'error': 'Initial wet sludge mass must be strictly positive.'}
    if not (50.0 <= initial_moisture_pct < 100.0):
        return {'error': 'Initial moisture percentage must be between 50.0% and 99.9%.'}

    custom_targets = custom_targets or {}
    cost_assumptions = cost_assumptions or {}

    # Unit Cost Benchmarks (INR)
    elec_tariff = float(cost_assumptions.get('electricity_tariff', 8.50))     # ₹/kWh
    chem_cost_kg = float(cost_assumptions.get('chemical_cost_per_kg', 180.0)) # ₹/kg polymer
    disposal_cost_kg = float(cost_assumptions.get('disposal_cost_per_kg', 1.60)) # ₹/kg cake disposal

    initial_solids_pct = round(100.0 - initial_moisture_pct, 2)
    dry_solids_kg = round(initial_wet_mass_kg * (initial_solids_pct / 100.0), 2)
    initial_water_kg = round(initial_wet_mass_kg - dry_solids_kg, 2)

    comparisons = []

    for tech_name, prof in TECHNOLOGY_OPERATIONAL_PROFILES.items():
        # Determine target solids (custom override or default)
        user_override = tech_name in custom_targets
        target_ds = float(custom_targets.get(tech_name, prof['default_target_ds']))

        # Division by zero avoided by target_ds >= 1.0
        target_ds = max(1.0, min(98.0, target_ds))
        
        # Physical boundary: target solids cannot be lower than initial solids (unless thickening raw liquid)
        if target_ds < initial_solids_pct:
            target_ds = initial_solids_pct

        final_moisture_pct = round(100.0 - target_ds, 2)

        # STRICT CONSERVATION OF MASS: DS_final = DS_initial
        final_wet_mass_kg = round(dry_solids_kg / (target_ds / 100.0), 2)
        final_wet_mass_kg = min(final_wet_mass_kg, initial_wet_mass_kg)

        final_water_kg = round(max(0.0, final_wet_mass_kg - dry_solids_kg), 2)
        water_removed_kg = round(max(0.0, initial_water_kg - final_water_kg), 2)
        mass_reduction_pct = round(((initial_wet_mass_kg - final_wet_mass_kg) / initial_wet_mass_kg) * 100.0, 2)

        # Operating Cost Estimation
        dry_solids_tons = dry_solids_kg / 1000.0
        
        if tech_name == 'Thermal Drying':
            # Specific thermal energy on evaporated water
            daily_kwh = water_removed_kg * prof['power_kwh_per_kg_ds']
        else:
            daily_kwh = dry_solids_kg * prof['power_kwh_per_kg_ds']
            
        daily_power_cost = round(daily_kwh * elec_tariff, 2)

        daily_chem_kg = round(dry_solids_tons * prof['polymer_kg_per_ton_ds'], 2)
        daily_chem_cost = round(daily_chem_kg * chem_cost_kg, 2)

        daily_disposal_cost = round(final_wet_mass_kg * disposal_cost_kg, 2)
        initial_disposal_cost = round(initial_wet_mass_kg * disposal_cost_kg, 2)
        disposal_savings_inr = round(max(0.0, initial_disposal_cost - daily_disposal_cost), 2)

        daily_opex = round(daily_power_cost + daily_chem_cost + daily_disposal_cost + prof['fixed_daily_maint_inr'], 2)
        feed_tons = initial_wet_mass_kg / 1000.0
        opex_per_ton_feed = round(daily_opex / feed_tons, 2) if feed_tons > 0 else 0.0

        is_in_range = prof['min_ds'] <= target_ds <= prof['max_ds']

        comparisons.append({
            'technology': tech_name,
            'category': prof['category'],
            'final_dry_solids_kg': dry_solids_kg,
            'final_wet_mass_kg': final_wet_mass_kg,
            'final_moisture_pct': final_moisture_pct,
            'water_removed_kg': water_removed_kg,
            'mass_reduction_pct': mass_reduction_pct,
            
            # --- VERIFIED CALCULATED METRICS (Mass Balance DS_in = DS_out) ---
            'calculated': {
                'dry_solids_kg': dry_solids_kg,
                'initial_water_kg': initial_water_kg,
                'final_wet_mass_kg': final_wet_mass_kg,
                'final_water_kg': final_water_kg,
                'water_removed_kg': water_removed_kg,
                'final_moisture_pct': final_moisture_pct,
                'mass_reduction_pct': mass_reduction_pct,
                'disposal_savings_inr': disposal_savings_inr,
                'daily_power_cost_inr': daily_power_cost,
                'daily_chem_cost_inr': daily_chem_cost,
                'daily_disposal_cost_inr': daily_disposal_cost,
                'daily_opex_inr': daily_opex,
                'opex_per_ton_feed_inr': opex_per_ton_feed
            },

            # --- ASSUMED EQUIPMENT & BENCHMARK PARAMETERS ---
            'assumed': {
                'target_solids_pct': target_ds,
                'is_user_modified': user_override,
                'benchmark_range': f"{prof['min_ds']}% - {prof['max_ds']}% DS",
                'is_within_benchmark': is_in_range,
                'power_consumption_rate': f"{prof['power_kwh_per_kg_ds']} kWh/kg",
                'polymer_dose_rate': f"{prof['polymer_kg_per_ton_ds']} kg/ton DS",
                'daily_kwh': round(daily_kwh, 1),
                'daily_chem_kg': daily_chem_kg
            }
        })

    # Sort descending by mass reduction percentage
    comparisons.sort(key=lambda x: x['calculated']['mass_reduction_pct'], reverse=True)

    return {
        'initial_wet_mass_kg': initial_wet_mass_kg,
        'initial_moisture_pct': initial_moisture_pct,
        'initial_solids_pct': initial_solids_pct,
        'dry_solids_kg': dry_solids_kg,
        'initial_water_kg': initial_water_kg,
        'assumptions_used': {
            'electricity_tariff_inr_kwh': elec_tariff,
            'chemical_cost_inr_kg': chem_cost_kg,
            'disposal_cost_inr_kg': disposal_cost_kg
        },
        'technologies': comparisons,
        'summary': (
            f"From initial feed of {initial_wet_mass_kg:,.0f} kg at {initial_moisture_pct}% moisture "
            f"({dry_solids_kg:,.1f} kg DS), mass reduction ranges from "
            f"{comparisons[-1]['calculated']['mass_reduction_pct']}% ({comparisons[-1]['technology']}) to "
            f"{comparisons[0]['calculated']['mass_reduction_pct']}% ({comparisons[0]['technology']}) "
            f"with strictly conserved dry solids."
        )
    }

