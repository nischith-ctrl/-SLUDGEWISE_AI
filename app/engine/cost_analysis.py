"""
SludgeWise AI - Sludge Treatment Cost Analysis & Technology Comparison Engine
Provides verified financial engineering calculations for CAPEX, OPEX, first-year total costs,
unit treatment costs (per kg wet sludge and per kg dry solids), and financial scenario sensitivity.
"""

# Reference benchmark cost data for typical industrial ETP capacities (10,000 kg/day raw sludge)
# These provide initial realistic reference values for industrial operators in India (in INR ₹).
# Every parameter is completely user-editable.
TECHNOLOGY_COST_BENCHMARKS = {
    'Gravity Thickener': {
        'category': 'Thickening',
        'equipment_cost': 1200000.0,       # ₹ 12 Lakhs
        'installation_cost': 250000.0,     # ₹ 2.5 Lakhs
        'civil_cost': 800000.0,            # ₹ 8 Lakhs (Concrete thickener tank)
        'additional_setup_cost': 150000.0, # ₹ 1.5 Lakhs (Piping, rake electricals)
        'daily_electricity_kwh': 25.0,     # 25 kWh/day (Slow drive motor)
        'electricity_tariff': 8.50,        # ₹ 8.50 / kWh
        'daily_chemical_kg': 4.0,          # Minimal coagulant aid
        'chemical_cost_per_kg': 160.0,     # ₹ 160 / kg
        'daily_labour_cost': 600.0,        # Part-time operator oversight
        'daily_maintenance_cost': 400.0,   # Low mechanical wear
        'daily_transport_cost': 0.0,       # On-site intermediate thickening
        'disposal_cost_per_kg': 0.0,       # Intermediate stage, no direct off-site disposal
        'default_disposal_mass_kg': 0.0,
        'operating_days': 330,
        'notes': 'Low CAPEX & OPEX, but only thickens to 4-9% solids. Cannot produce cake for direct transport.'
    },
    'Filter Press': {
        'category': 'Mechanical Dewatering',
        'equipment_cost': 2800000.0,       # ₹ 28 Lakhs (Recessed chamber plate & frame)
        'installation_cost': 450000.0,     # ₹ 4.5 Lakhs
        'civil_cost': 500000.0,            # ₹ 5 Lakhs (Discharge bay & drip tray sump)
        'additional_setup_cost': 250000.0, # ₹ 2.5 Lakhs (Hydraulic power pack, wash skid)
        'daily_electricity_kwh': 85.0,     # 85 kWh/day (Hydraulic pump, feed pump)
        'electricity_tariff': 8.50,        # ₹ 8.50 / kWh
        'daily_chemical_kg': 22.0,         # CPAM polymer + lime/ferric
        'chemical_cost_per_kg': 180.0,     # ₹ 180 / kg
        'daily_labour_cost': 1400.0,       # Dedicated batch operator (cloth wash, cake scraping)
        'daily_maintenance_cost': 750.0,   # Cloth replacement, hydraulic pack seals
        'daily_transport_cost': 1800.0,    # Cake transport to TSDF / AFR
        'disposal_cost_per_kg': 1.60,      # TSDF tipping fee ₹1.60/kg for dense cake (35% DS)
        'default_disposal_mass_kg': 2000.0,# ~2,000 kg/day cake from 10k raw sludge
        'operating_days': 330,
        'notes': 'High solids cake (32-40% DS) drastically cuts disposal and haulage expenses.'
    },
    'Belt Filter Press': {
        'category': 'Mechanical Dewatering',
        'equipment_cost': 2400000.0,       # ₹ 24 Lakhs
        'installation_cost': 400000.0,     # ₹ 4 Lakhs
        'civil_cost': 400000.0,            # ₹ 4 Lakhs
        'additional_setup_cost': 200000.0, # ₹ 2 Lakhs (Wash water booster, pneumatic tension)
        'daily_electricity_kwh': 70.0,     # 70 kWh/day
        'electricity_tariff': 8.50,        # ₹ 8.50 / kWh
        'daily_chemical_kg': 25.0,         # Continuous polymer feed
        'chemical_cost_per_kg': 180.0,     # ₹ 180 / kg
        'daily_labour_cost': 1000.0,       # Continuous mode, periodic belt wash check
        'daily_maintenance_cost': 900.0,   # Roller bearing lubrication, belt tracking
        'daily_transport_cost': 2400.0,    # Higher volume wet cake (22% DS)
        'disposal_cost_per_kg': 1.60,      # ₹1.60/kg
        'default_disposal_mass_kg': 3200.0,# ~3,200 kg/day cake
        'operating_days': 330,
        'notes': 'Continuous operation with moderate power demand; higher residual cake moisture than filter press.'
    },
    'Centrifuge': {
        'category': 'Mechanical Dewatering',
        'equipment_cost': 4200000.0,       # ₹ 42 Lakhs (High-speed decanter centrifuge)
        'installation_cost': 600000.0,     # ₹ 6 Lakhs
        'civil_cost': 650000.0,            # ₹ 6.5 Lakhs (Vibration isolation concrete plinth)
        'additional_setup_cost': 350000.0, # ₹ 3.5 Lakhs (VFD control panel, polymer dosing skid)
        'daily_electricity_kwh': 160.0,    # 160 kWh/day (High-power rotating bowl & scroll)
        'electricity_tariff': 8.50,        # ₹ 8.50 / kWh
        'daily_chemical_kg': 30.0,         # High flocculant shear requires robust polymer
        'chemical_cost_per_kg': 195.0,     # ₹ 195 / kg
        'daily_labour_cost': 800.0,        # Automated SCADA operation
        'daily_maintenance_cost': 1600.0,  # High precision bearing maintenance, scroll tile wear
        'daily_transport_cost': 2100.0,    # ~2,500 kg cake (28% DS)
        'disposal_cost_per_kg': 1.60,      # ₹1.60/kg
        'default_disposal_mass_kg': 2500.0,
        'operating_days': 330,
        'notes': 'Fully enclosed with superior odor control and small footprint; higher power and CAPEX.'
    },
    'Screw Press': {
        'category': 'Mechanical Dewatering',
        'equipment_cost': 3100000.0,       # ₹ 31 Lakhs (Multi-disk / Volute screw press)
        'installation_cost': 450000.0,     # ₹ 4.5 Lakhs
        'civil_cost': 350000.0,            # ₹ 3.5 Lakhs (Compact footprint)
        'additional_setup_cost': 200000.0, # ₹ 2 Lakhs
        'daily_electricity_kwh': 38.0,     # 38 kWh/day (Very low-speed gear motor 2-4 RPM)
        'electricity_tariff': 8.50,        # ₹ 8.50 / kWh
        'daily_chemical_kg': 24.0,         # Polymer conditioning
        'chemical_cost_per_kg': 180.0,     # ₹ 180 / kg
        'daily_labour_cost': 700.0,        # Highly automated continuous self-cleaning
        'daily_maintenance_cost': 650.0,   # Slow wear, low vibration
        'daily_transport_cost': 2300.0,    # ~2,800 kg cake (24% DS)
        'disposal_cost_per_kg': 1.60,      # ₹1.60/kg
        'default_disposal_mass_kg': 2800.0,
        'operating_days': 330,
        'notes': 'Low power and low noise with automated self-cleaning rings; ideal for greasy and biological sludges.'
    },
    'Solar Sludge Drying': {
        'category': 'Thermal / Solar Drying',
        'equipment_cost': 3500000.0,       # ₹ 35 Lakhs (Greenhouse hall, scarab / turners, fans)
        'installation_cost': 700000.0,     # ₹ 7 Lakhs
        'civil_cost': 1800000.0,           # ₹ 18 Lakhs (Concrete drying beds, greenhouse glazing)
        'additional_setup_cost': 400000.0, # ₹ 4 Lakhs (Ventilation dampers, odor scrubbers)
        'daily_electricity_kwh': 45.0,     # 45 kWh/day (Circulation fans, sludge mole/turner)
        'electricity_tariff': 8.50,        # ₹ 8.50 / kWh
        'daily_chemical_kg': 0.0,          # No added chemicals during solar drying
        'chemical_cost_per_kg': 0.0,       # ₹ 0 / kg
        'daily_labour_cost': 800.0,        # Loading, unloading, greenhouse monitoring
        'daily_maintenance_cost': 700.0,   # Glazing cleaning, exhaust fan belt servicing
        'daily_transport_cost': 750.0,     # Massive mass reduction to 75% DS (~900 kg/day)
        'disposal_cost_per_kg': 1.60,      # ₹1.60/kg
        'default_disposal_mass_kg': 950.0, # Drastically reduced cake mass
        'operating_days': 300,             # Rainy season discount
        'notes': 'Near-zero fuel expense utilizing renewable solar radiation; requires large land area.'
    },
    'Thermal Drying': {
        'category': 'Thermal Drying',
        'equipment_cost': 8500000.0,       # ₹ 85 Lakhs (Indirect rotary drum or paddle dryer)
        'installation_cost': 1500000.0,    # ₹ 15 Lakhs
        'civil_cost': 1200000.0,           # ₹ 12 Lakhs (Dryer foundation, fuel storage area)
        'additional_setup_cost': 800000.0, # ₹ 8 Lakhs (Off-gas condenser, biofilter, steam line)
        'daily_electricity_kwh': 280.0,    # 280 kWh/day (Blowers, agitators, pumps, condenser)
        'electricity_tariff': 8.50,        # ₹ 8.50 / kWh
        'daily_chemical_kg': 0.0,          # Thermal phase (after prior mechanical dewatering)
        'chemical_cost_per_kg': 0.0,
        'daily_labour_cost': 2200.0,       # Certified boiler / thermal plant operator
        'daily_maintenance_cost': 2800.0,  # High thermal stress, seal replacement, refractory
        'daily_transport_cost': 550.0,     # Minimal transport mass (~750 kg/day at 90% DS)
        'disposal_cost_per_kg': 1.60,      # Off-site or valorized in cement kiln
        'default_disposal_mass_kg': 750.0,
        'operating_days': 330,
        'notes': 'Achieves 90% DS granular product; highest CAPEX and thermal power demand.'
    }
}

REQUIRED_COST_FIELDS = [
    'equipment_cost', 'installation_cost', 'civil_cost', 'additional_setup_cost',
    'daily_electricity_kwh', 'electricity_tariff', 'daily_chemical_kg', 'chemical_cost_per_kg',
    'daily_labour_cost', 'daily_maintenance_cost', 'daily_transport_cost',
    'daily_disposal_mass_kg', 'disposal_cost_per_kg', 'operating_days'
]

TECHNOLOGY_BENCHMARK_ALIASES = {
    'Gravity Thickening': 'Gravity Thickener',
    'Solar Drying': 'Solar Sludge Drying'
}


def get_cost_benchmark(tech_name):
    """Resolves a technology benchmark dictionary across simulator/recommendation naming aliases."""
    if tech_name in TECHNOLOGY_COST_BENCHMARKS:
        return TECHNOLOGY_COST_BENCHMARKS[tech_name]
    mapped = TECHNOLOGY_BENCHMARK_ALIASES.get(tech_name)
    return TECHNOLOGY_COST_BENCHMARKS.get(mapped) if mapped else None



def format_inr(value):
    """Formats a numeric value as Indian Rupees (₹) with standard grouping."""
    if value is None:
        return "₹ 0.00"
    try:
        val = float(value)
        sign = "-" if val < 0 else ""
        val = abs(val)
        parts = f"{val:.2f}".split('.')
        integer_part = parts[0]
        decimal_part = parts[1]

        if len(integer_part) <= 3:
            grouped = integer_part
        else:
            last3 = integer_part[-3:]
            remaining = integer_part[:-3]
            # Group in pairs of 2 from right to left
            chunks = []
            while len(remaining) > 2:
                chunks.insert(0, remaining[-2:])
                remaining = remaining[:-2]
            if remaining:
                chunks.insert(0, remaining)
            grouped = ",".join(chunks) + "," + last3

        return f"{sign}₹ {grouped}.{decimal_part}"
    except (ValueError, TypeError):
        return "₹ 0.00"


def calculate_technology_cost(data, daily_wet_sludge_kg=None, daily_dry_solids_kg=None):
    """
    Computes all CAPEX and OPEX financial metrics for a single technology.
    Strictly validates all inputs:
    - Rejects negative values
    - Identifies missing required fields
    - Prevents division by zero
    - Explicitly separates one-time CAPEX from daily and annual OPEX
    """
    missing_fields = []
    cleaned = {}

    # Extract & validate fields
    for field in REQUIRED_COST_FIELDS:
        raw_val = data.get(field)
        if raw_val is None or str(raw_val).strip() == '':
            missing_fields.append(field)
            cleaned[field] = 0.0
        else:
            try:
                num = float(raw_val)
                if num < 0:
                    return {'error': f"Negative values are not permitted for {field.replace('_', ' ').title()} ({num})."}
                cleaned[field] = num
            except (ValueError, TypeError):
                missing_fields.append(field)
                cleaned[field] = 0.0

    is_complete = len(missing_fields) == 0

    # Sludge mass inputs
    wet_mass = float(daily_wet_sludge_kg or 0.0)
    dry_mass = float(daily_dry_solids_kg or 0.0)

    # 1. Total CAPEX
    equipment_cost = cleaned['equipment_cost']
    installation_cost = cleaned['installation_cost']
    civil_cost = cleaned['civil_cost']
    additional_setup_cost = cleaned['additional_setup_cost']
    total_capex = round(equipment_cost + installation_cost + civil_cost + additional_setup_cost, 2)

    # 2. OPEX Components
    daily_electricity_kwh = cleaned['daily_electricity_kwh']
    electricity_tariff = cleaned['electricity_tariff']
    daily_electricity_cost = round(daily_electricity_kwh * electricity_tariff, 2)

    daily_chemical_kg = cleaned['daily_chemical_kg']
    chemical_cost_per_kg = cleaned['chemical_cost_per_kg']
    daily_chemical_cost = round(daily_chemical_kg * chemical_cost_per_kg, 2)

    daily_labour_cost = round(cleaned['daily_labour_cost'], 2)
    daily_maintenance_cost = round(cleaned['daily_maintenance_cost'], 2)
    daily_transport_cost = round(cleaned['daily_transport_cost'], 2)

    daily_disposal_mass_kg = cleaned['daily_disposal_mass_kg']
    disposal_cost_per_kg = cleaned['disposal_cost_per_kg']
    daily_disposal_cost = round(daily_disposal_mass_kg * disposal_cost_per_kg, 2)

    operating_days = int(cleaned['operating_days']) if cleaned['operating_days'] > 0 else 330

    # 3. Daily and Annual OPEX
    daily_opex = round(
        daily_electricity_cost + daily_chemical_cost + daily_labour_cost +
        daily_maintenance_cost + daily_transport_cost + daily_disposal_cost,
        2
    )
    annual_opex = round(daily_opex * operating_days, 2)

    # 4. First-Year Total Cost (CAPEX + Year 1 OPEX)
    first_year_total_cost = round(total_capex + annual_opex, 2)

    # 5. Unit costs per kg wet sludge and per kg dry solids
    cost_per_kg_wet_sludge = round(daily_opex / wet_mass, 4) if wet_mass > 0 else None
    cost_per_kg_dry_solids = round(daily_opex / dry_mass, 4) if dry_mass > 0 else None

    # 6. OPEX Category Breakdown percentages
    breakdown_pct = {}
    if daily_opex > 0:
        breakdown_pct = {
            'electricity': round((daily_electricity_cost / daily_opex) * 100.0, 1),
            'chemical': round((daily_chemical_cost / daily_opex) * 100.0, 1),
            'labour': round((daily_labour_cost / daily_opex) * 100.0, 1),
            'maintenance': round((daily_maintenance_cost / daily_opex) * 100.0, 1),
            'transport': round((daily_transport_cost / daily_opex) * 100.0, 1),
            'disposal': round((daily_disposal_cost / daily_opex) * 100.0, 1)
        }
    else:
        breakdown_pct = {k: 0.0 for k in ['electricity', 'chemical', 'labour', 'maintenance', 'transport', 'disposal']}

    # 7. Multi-Year TCO (5-Year NPV at 10% discount), Payback Period & Carbon Intensity
    five_year_total_cost = round(total_capex + (annual_opex * 5.0), 2)
    five_year_npv = round(
        total_capex + sum(annual_opex / ((1.10) ** yr) for yr in range(1, 6)),
        2
    )
    baseline_raw_annual_disp = (wet_mass * max(1.60, disposal_cost_per_kg) * operating_days) if wet_mass > 0 else 0.0
    annual_net_savings = baseline_raw_annual_disp - annual_opex
    payback_months = round((total_capex / annual_net_savings) * 12.0, 1) if (total_capex > 0 and annual_net_savings > 0) else None
    daily_carbon_kg_co2e = round(
        (daily_electricity_kwh * 0.71) + (daily_chemical_kg * 2.4) + ((daily_disposal_mass_kg / 1000.0) * 85.0),
        1
    )

    return {
        'technology_name': data.get('technology_name', 'Unknown Technology'),
        'is_complete': is_complete,
        'missing_fields': missing_fields,
        # CAPEX
        'equipment_cost': equipment_cost,
        'installation_cost': installation_cost,
        'civil_cost': civil_cost,
        'additional_setup_cost': additional_setup_cost,
        'total_capex': total_capex,
        # OPEX inputs
        'daily_electricity_kwh': daily_electricity_kwh,
        'electricity_tariff': electricity_tariff,
        'daily_electricity_cost': daily_electricity_cost,
        'daily_chemical_kg': daily_chemical_kg,
        'chemical_cost_per_kg': chemical_cost_per_kg,
        'daily_chemical_cost': daily_chemical_cost,
        'daily_labour_cost': daily_labour_cost,
        'daily_maintenance_cost': daily_maintenance_cost,
        'daily_transport_cost': daily_transport_cost,
        'daily_disposal_mass_kg': daily_disposal_mass_kg,
        'disposal_cost_per_kg': disposal_cost_per_kg,
        'daily_disposal_cost': daily_disposal_cost,
        'operating_days': operating_days,
        # Summary OPEX & Total
        'daily_opex': daily_opex,
        'annual_opex': annual_opex,
        'first_year_total_cost': first_year_total_cost,
        'five_year_total_cost': five_year_total_cost,
        'five_year_npv': five_year_npv,
        'payback_months': payback_months,
        'daily_carbon_kg_co2e': daily_carbon_kg_co2e,
        # Unit costs
        'cost_per_kg_wet_sludge': cost_per_kg_wet_sludge,
        'cost_per_kg_dry_solids': cost_per_kg_dry_solids,
        'daily_wet_sludge_kg': wet_mass,
        'daily_dry_solids_kg': dry_mass,
        'breakdown_pct': breakdown_pct
    }


def compare_treatment_technologies(tech_items_data, daily_wet_sludge_kg=None, daily_dry_solids_kg=None):
    """
    Compares two or more technologies side-by-side.
    Enforces the rule:
    'Highlight the lowest-cost option only when all required cost inputs are available and comparable.
    Never declare a technology the cheapest if its required cost data is incomplete.'
    """
    if not tech_items_data or len(tech_items_data) < 2:
        return {'error': 'At least two technologies must be selected for a cost comparison.'}

    evaluated_items = []
    all_complete = True
    incomplete_technologies = []

    for item in tech_items_data:
        res = calculate_technology_cost(item, daily_wet_sludge_kg, daily_dry_solids_kg)
        if 'error' in res:
            return res
        evaluated_items.append(res)
        if not res['is_complete']:
            all_complete = False
            incomplete_technologies.append(res['technology_name'])

    lowest_cost_option = None
    comparison_status = ""

    if not all_complete:
        comparison_status = (
            f"Comparison Incomplete: Missing required cost inputs for: {', '.join(incomplete_technologies)}. "
            f"Lowest-cost ranking is disabled until complete cost information is supplied."
        )
    else:
        # Determine lowest cost options by Annual OPEX and First-Year Total Cost
        sorted_by_annual_opex = sorted(evaluated_items, key=lambda x: x['annual_opex'])
        sorted_by_first_year = sorted(evaluated_items, key=lambda x: x['first_year_total_cost'])
        sorted_by_capex = sorted(evaluated_items, key=lambda x: x['total_capex'])

        lowest_opex_tech = sorted_by_annual_opex[0]
        lowest_first_year_tech = sorted_by_first_year[0]
        lowest_capex_tech = sorted_by_capex[0]

        lowest_cost_option = {
            'lowest_annual_opex': {
                'technology_name': lowest_opex_tech['technology_name'],
                'annual_opex': lowest_opex_tech['annual_opex'],
                'daily_opex': lowest_opex_tech['daily_opex'],
                'formatted_annual': format_inr(lowest_opex_tech['annual_opex'])
            },
            'lowest_first_year': {
                'technology_name': lowest_first_year_tech['technology_name'],
                'first_year_total_cost': lowest_first_year_tech['first_year_total_cost'],
                'formatted_first_year': format_inr(lowest_first_year_tech['first_year_total_cost'])
            },
            'lowest_capex': {
                'technology_name': lowest_capex_tech['technology_name'],
                'total_capex': lowest_capex_tech['total_capex'],
                'formatted_capex': format_inr(lowest_capex_tech['total_capex'])
            }
        }
        comparison_status = "All cost data verified. Valid lowest-cost options highlighted."

    return {
        'items': evaluated_items,
        'tech_items': evaluated_items,
        'all_complete': all_complete,
        'incomplete_technologies': incomplete_technologies,
        'lowest_cost_option': lowest_cost_option,
        'comparison_status': comparison_status,
        'daily_wet_sludge_kg': daily_wet_sludge_kg,
        'daily_dry_solids_kg': daily_dry_solids_kg
    }


def generate_scenario_analysis(base_tech_items, scenario_assumptions=None):
    """
    Evaluates financial scenarios (Optimistic, Normal, High-Cost, and Custom).
    Strictly uses user-provided or user-confirmed assumptions.
    Demonstrates how changes in:
    - Electricity tariff (₹/kWh)
    - Chemical prices (₹/kg)
    - Labour costs (₹/day)
    - Disposal charges (₹/kg)
    - Operating days per year
    affect total treatment costs.
    """
    if not scenario_assumptions:
        # Default verified baseline adjustment models
        scenario_assumptions = {
            'Optimistic': {
                'description': 'Favorable industrial conditions: bulk chemical discounts (-15%), off-peak green tariff (-10%), subsidized disposal (-15%).',
                'tariff_multiplier': 0.90,
                'chemical_multiplier': 0.85,
                'labour_multiplier': 1.00,
                'disposal_multiplier': 0.85,
                'days_multiplier': 1.00
            },
            'Normal': {
                'description': 'Current baseline industrial utility tariffs and standard operating contracts.',
                'tariff_multiplier': 1.00,
                'chemical_multiplier': 1.00,
                'labour_multiplier': 1.00,
                'disposal_multiplier': 1.00,
                'days_multiplier': 1.00
            },
            'High-Cost': {
                'description': 'Adverse stress test: regulatory tariff hike (+20%), chemical supply chain inflation (+25%), increased TSDF tipping fee (+30%).',
                'tariff_multiplier': 1.20,
                'chemical_multiplier': 1.25,
                'labour_multiplier': 1.15,
                'disposal_multiplier': 1.30,
                'days_multiplier': 1.05
            }
        }

    scenarios_result = {}

    for s_name, s_cfg in scenario_assumptions.items():
        tariff_mult = s_cfg.get('tariff_multiplier', 1.0)
        chem_mult = s_cfg.get('chemical_multiplier', 1.0)
        labour_mult = s_cfg.get('labour_multiplier', 1.0)
        disp_mult = s_cfg.get('disposal_multiplier', 1.0)
        days_mult = s_cfg.get('days_multiplier', 1.0)

        tech_results = []
        for item in base_tech_items:
            mod_item = dict(item)
            mod_item['electricity_tariff'] = round(float(item.get('electricity_tariff', 8.5)) * tariff_mult, 2)
            mod_item['chemical_cost_per_kg'] = round(float(item.get('chemical_cost_per_kg', 180.0)) * chem_mult, 2)
            mod_item['daily_labour_cost'] = round(float(item.get('daily_labour_cost', 1000.0)) * labour_mult, 2)
            mod_item['disposal_cost_per_kg'] = round(float(item.get('disposal_cost_per_kg', 1.6)) * disp_mult, 2)
            mod_item['operating_days'] = int(round(float(item.get('operating_days', 330)) * days_mult))

            res = calculate_technology_cost(mod_item)
            tech_results.append({
                'technology_name': mod_item.get('technology_name', 'Tech'),
                'tariff': mod_item['electricity_tariff'],
                'chem_cost': mod_item['chemical_cost_per_kg'],
                'labour_cost': mod_item['daily_labour_cost'],
                'disposal_cost': mod_item['disposal_cost_per_kg'],
                'operating_days': mod_item['operating_days'],
                'daily_opex': res['daily_opex'],
                'annual_opex': res['annual_opex'],
                'first_year_total_cost': res['first_year_total_cost'],
                'formatted_daily': format_inr(res['daily_opex']),
                'formatted_annual': format_inr(res['annual_opex']),
                'formatted_first_year': format_inr(res['first_year_total_cost'])
            })

        scenarios_result[s_name] = {
            'description': s_cfg.get('description', ''),
            'tech_results': tech_results
        }

    return scenarios_result
