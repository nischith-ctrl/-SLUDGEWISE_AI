"""
SludgeWise AI - Hybrid Engineering & Rule-Based Diagnostics Engine
Industrial ETP domain rules aligned with CPCB Guidelines and Environmental Engineering Standards.
"""

from datetime import datetime, date, timedelta
import math

# Regulatory Thresholds (CPCB Schedule II / Hazardous Waste Management Rules 2016)
REGULATORY_LIMITS = {
    'chromium_cr': {'limit': 50.0, 'unit': 'mg/kg', 'name': 'Total Chromium (Cr)', 'category': 'Heavy Metal'},
    'lead_pb': {'limit': 50.0, 'unit': 'mg/kg', 'name': 'Lead (Pb)', 'category': 'Heavy Metal'},
    'cadmium_cd': {'limit': 5.0, 'unit': 'mg/kg', 'name': 'Cadmium (Cd)', 'category': 'Heavy Metal'},
    'nickel_ni': {'limit': 50.0, 'unit': 'mg/kg', 'name': 'Nickel (Ni)', 'category': 'Heavy Metal'},
    'zinc_zn': {'limit': 250.0, 'unit': 'mg/kg', 'name': 'Zinc (Zn)', 'category': 'Heavy Metal'},
    'copper_cu': {'limit': 100.0, 'unit': 'mg/kg', 'name': 'Copper (Cu)', 'category': 'Heavy Metal'},
    'arsenic_as': {'limit': 5.0, 'unit': 'mg/kg', 'name': 'Arsenic (As)', 'category': 'Toxic Metalloid'},
    'phenol_mg_kg': {'limit': 10.0, 'unit': 'mg/kg', 'name': 'Phenolic Compounds', 'category': 'Organic Toxicant'},
    'sulphide_mg_kg': {'limit': 50.0, 'unit': 'mg/kg', 'name': 'Reactive Sulphide', 'category': 'Corrosive / Odor Precursor'},
    'oil_grease_mg_kg': {'limit': 200.0, 'unit': 'mg/kg', 'name': 'Oil & Grease', 'category': 'Operational Impairment'},
    'cod_mg_kg': {'limit': 80000.0, 'unit': 'mg/kg', 'name': 'Chemical Oxygen Demand (COD)', 'category': 'Organic Loading'}
}

# Rule-Based Handling Difficulty Knowledge Base across Thickening, Dewatering, and Drying
HANDLING_KNOWLEDGE_BASE = {
    'Thickening': {
        'Poor Settling Velocity & Slow Settling': {
            'description': "Sludge flocs fail to settle within standard retention period, leaving dilute sludge underflow (< 2.5% DS) and cloudy supernatant.",
            'causes': (
                "1. Low sludge volume index (SVI > 160 mL/g) caused by filamentous bacteria bloom.\n"
                "2. Sub-optimal flash mixing energy and inadequate inorganic coagulant dosing (PAC / FeCl₃).\n"
                "3. Thermal stratification in primary thickener causing density currents and hydraulic short-circuiting."
            ),
            'operational_impact': "Reduces thickening capacity by 40%, increases hydraulic load to downstream dewatering press, and doubles polymer consumption.",
            'actions': (
                "• Conduct microscopic Gram/Neisser staining to check filamentous bacteria.\n"
                "• Dose cationic polymer (0.5 - 1.5 g/kg DS) into the thickener center feed well.\n"
                "• Optimize flash mixer G-value (300-600 s⁻¹) and adjust coagulant dose to reach zeta potential between -5 mV and +5 mV."
            ),
            'default_severity': 'High',
            'default_priority': 'High'
        },
        'Excessive Sludge Volume & Bulking': {
            'description': "Sludge bed expands rapidly, exceeding thickener height and spilling over effluent weirs.",
            'causes': (
                "1. Biological bulking due to dissolved oxygen deficiency (< 1.0 mg/L) in secondary aeration basin.\n"
                "2. Nutrient deficiency (low Nitrogen/Phosphorus ratio) promoting polysaccharide zoogloeal slime.\n"
                "3. Inadequate underflow pumping rate failing to evacuate daily generated sludge solids."
            ),
            'operational_impact': "Suspended solids carryover back to ETP headworks; risk of environmental discharge violation.",
            'actions': (
                "• Increase underflow withdrawal pumping frequency to lower sludge blanket height below 1.0 m.\n"
                "• Dose sodium hypochlorite or chlorine dioxide (2 - 5 kg Cl₂ / 1000 kg MLSS) into RAS stream to selectively kill filamentous sheaths.\n"
                "• Check biological aeration basin DO (> 2.0 mg/L) and BOD:N:P ratio (100:5:1)."
            ),
            'default_severity': 'High',
            'default_priority': 'High'
        },
        'Excessive Chemical & Coagulant Dosage': {
            'description': "Coagulant or polymer consumption is 50-100% higher than baseline design values (> 15 kg/ton DS).",
            'causes': (
                "1. Severe pH deviation (pH < 6.0 or > 8.5) impairing metal hydroxide precipitation.\n"
                "2. High dissolved organics / surfactants binding coagulant trivalent ions.\n"
                "3. Poor polymer aging or excessive mechanical shear from centrifugal feed pumps."
            ),
            'operational_impact': "Sharp increase in chemical OpEx (₹2,500 - ₹5,000/ton extra); excessive inorganic chemical sludge volume.",
            'actions': (
                "• Perform laboratory jar testing across pH 6.5 - 8.0 to re-establish minimum coagulant stoichiometric dosage.\n"
                "• Switch to progressive cavity (positive displacement) pump to avoid floc shear.\n"
                "• Verify polymer hydration aging time is at least 45 to 60 minutes."
            ),
            'default_severity': 'Medium',
            'default_priority': 'Medium'
        },
        'Poor Solid-Liquid Separation & High Overflow Turbidity': {
            'description': "Supernatant effluent from thickener carries high TSS (> 150 mg/L) back into equalisation tank.",
            'causes': (
                "1. Hydraulic surface loading rate exceeding 25 m³/m²·day.\n"
                "2. Floc shear at thickener inlet distribution launder.\n"
                "3. Under-conditioned pin-floc formation."
            ),
            'operational_impact': "Recirculates solids within ETP, increasing aeration tank load and wasting energy.",
            'actions': (
                "• Reduce influent flow rate or install feed well baffling to dissipate kinetic turbulence.\n"
                "• Add secondary polyacrylamide (PAM) flocculant aid (0.2 - 0.5 mg/L).\n"
                "• Level thickener overflow V-notch weirs to eliminate localized channeling."
            ),
            'default_severity': 'Medium',
            'default_priority': 'Medium'
        },
        'Rising / Floating Sludge in Gravity Thickener': {
            'description': "Large patches of dark, gassy sludge float to the liquid surface and discharge with the overflow.",
            'causes': (
                "1. Biological denitrification releasing N₂ microbubbles that adhere to sludge flocs.\n"
                "2. Prolonged sludge retention time (SRT > 20 hours) inducing anaerobic septic gasification (CH₄ + CO₂).\n"
                "3. Rake mechanism failure leaving unraked pockets."
            ),
            'operational_impact': "Severe loss of thickened sludge inventory; foul odours and gross effluent contamination.",
            'actions': (
                "• Increase thickener bottom withdrawal rate to limit solids residence time below 12 hours.\n"
                "• Dose low hydrogen peroxide (10 - 20 mg/L) to suppress denitrifying biological activity in thickener feed.\n"
                "• Inspect thickener scraper arms and ensure sludge cone bottom is not clogged."
            ),
            'default_severity': 'High',
            'default_priority': 'Critical'
        },
        'Odor & H2S Gas Evolution': {
            'description': "Strong rotten egg odour and ambient H₂S levels exceeding 5 ppm around the thickener tank.",
            'causes': (
                "1. Sulfate-reducing bacteria (SRB) activity in stagnant sludge blankets under anaerobic conditions.\n"
                "2. Acidic sludge feed (pH < 6.5) converting aqueous sulfide to volatile H₂S gas.\n"
                "3. Stagnant dead zones in sump or holding hoppers."
            ),
            'operational_impact': "Severe operator respiratory hazard (OSHA/CPCB violation); rapid concrete and metallic infrastructure corrosion.",
            'actions': (
                "• Mandatory EHS alert: Operators must not enter area without portable calibrated H₂S gas detector.\n"
                "• Dose ferric chloride or ferrous sulfate (Fe:S molar ratio 2:1) into thickener feed to precipitate stable FeS.\n"
                "• Dose calcium nitrate to maintain positive oxidation-reduction potential (ORP > -100 mV)."
            ),
            'default_severity': 'Critical',
            'default_priority': 'Critical'
        }
    },
    'Dewatering': {
        'High Residual Moisture & Low Cake Dryness': {
            'description': "Dewatered sludge cake remains soggy, sloppy, and unspadeable (< 18-22% DS in filter press or < 15% DS in centrifuge).",
            'causes': (
                "1. High extracellular polymeric substances (EPS) and bound water in secondary biological sludge.\n"
                "2. Low membrane squeeze pressure (< 10 bar) or premature filtration cycle termination.\n"
                "3. Low feed sludge solids (< 2.5% TS) fed directly to dewatering machine without pre-thickening."
            ),
            'operational_impact': "Truck transport costs increase by 40-70%; TSDF landfill tipping fees soar; rejected by cement kilns due to low CV.",
            'actions': (
                "• Add mineral skeleton builders (hydrated lime @ 8-12% DS or fly ash/kiln dust) to create an incompressible porous matrix.\n"
                "• Extend membrane squeeze pressure cycle to 14 - 16 bar for at least 15-20 minutes.\n"
                "• Improve pre-thickening to ensure feed solids entering press are at least 3.5% to 5.0% DS."
            ),
            'default_severity': 'High',
            'default_priority': 'High'
        },
        'Poor Filterability & Filter Cloth Blinding': {
            'description': "Filter cloth pores become clogged, preventing filtrate drainage and resulting in cake sticking to cloths.",
            'causes': (
                "1. High oil, grease, or sticky synthetic polymers in industrial effluent blinding polypropylene yarn.\n"
                "2. Over-dosing of cationic polymer creating sticky uncoiled polymer film.\n"
                "3. Ineffective automated high-pressure cloth washing (< 50 bar wash pressure)."
            ),
            'operational_impact': "Filtration cycle times double; manual scraping damages cloths; cake release failure causes mechanical plate warpage.",
            'actions': (
                "• Reduce polymer dosage by 15% and perform Capillary Suction Time (CST) optimization test.\n"
                "• Perform automated chemical wash: 2% warm hydrochloric acid (HCl) for scale, or 1% caustic soda + non-ionic surfactant for oily sludge.\n"
                "• Pre-coat clean cloths with diatomaceous earth or wood flour (0.5 kg/m² cloth area)."
            ),
            'default_severity': 'High',
            'default_priority': 'High'
        },
        'Equipment Performance Problems & High Centrifuge Torque': {
            'description': "Centrifuge decanter trips on high scroll torque (> 85%), accompanied by excessive vibration and noise.",
            'causes': (
                "1. Heavy grit, sand, or calcium carbonate scale accumulating between decanter bowl and scroll flights.\n"
                "2. Overfeeding solids mass flow beyond mechanical torque limits.\n"
                "3. Worn tungsten carbide scroll tiles causing poor solids evacuation."
            ),
            'operational_impact': "Emergency dewatering shutdown; potential catastrophic centrifuge gearbox or bearing damage (₹5L+ repair).",
            'actions': (
                "• Immediately throttle feed pump rate and flush centrifuge bowl with clean hot water for 30 minutes.\n"
                "• Inspect degritting hydrocyclone / grit trap ahead of centrifuge feed.\n"
                "• Adjust differential speed (delta-N) upward to increase solids conveying velocity."
            ),
            'default_severity': 'High',
            'default_priority': 'High'
        },
        'High Operating Costs & Excessive Polymer Consumption': {
            'description': "Polymer consumption exceeds 8 - 12 kg active CPAM per dry ton of sludge.",
            'causes': (
                "1. Severe polymer degradation due to over-speed impeller mixing in preparation tank.\n"
                "2. High shear in piping between polymer dosing quill and dewatering equipment.\n"
                "3. Inadequate active charge matching between sludge flocs and polymer ionic charge density."
            ),
            'operational_impact': "Operating expenditure overrun of ₹20,000 - ₹50,000 per month; filtrate foamy with unreacted polymer.",
            'actions': (
                "• Switch polymer injection point to immediately before press inlet manifold via in-line static mixer.\n"
                "• Ensure polymer solution aging is maintained between 0.1% and 0.2% concentration with slow turbine agitator (< 100 RPM).\n"
                "• Conduct laboratory streaming current / zeta potential test to match polymer charge density (30% vs 50% cationic)."
            ),
            'default_severity': 'Medium',
            'default_priority': 'Medium'
        },
        'Pin-Floc in Filtrate & Low Solids Capture': {
            'description': "Filtrate / centrate is turbid with fine suspended solids (solids capture rate < 92%).",
            'causes': (
                "1. Inadequate coagulant-polymer bridging or floc shear.\n"
                "2. Worn filter cloths, broken seams, or damaged plate seal gaskets.\n"
                "3. Initial feeding pressure too high, blowing fine flocs through cloth pores."
            ),
            'operational_impact': "Filtrate TSS exceeds 500 mg/L, creating secondary pollution when returned to head of plant.",
            'actions': (
                "• Implement two-stage chemical conditioning: inorganic coagulant (FeCl₃ 20-40 mg/L) followed by high-MW cationic PAM.\n"
                "• Inspect filter plates for torn cloths and repair defective chamber gaskets.\n"
                "• Regulate feed pump with VFD to start at low pressure (< 2 bar) for initial cake pre-coat formation."
            ),
            'default_severity': 'Medium',
            'default_priority': 'Medium'
        }
    },
    'Drying': {
        'Slow Drying Rate & High Weather Dependence': {
            'description': "Sludge on solar drying beds takes > 18 days to reach target moisture; rate drops drastically during rainy/winter seasons.",
            'causes': (
                "1. High relative humidity (> 80%) and low ambient solar insolation.\n"
                "2. Inadequate sludge turning frequency causing upper crusting while subsurface remains saturated.\n"
                "3. Rainwater intrusion due to damaged greenhouse cladding or lack of transparent cover."
            ),
            'operational_impact': "Severe bottleneck in plant sludge evacuation; storage yard overflows during monsoon.",
            'actions': (
                "• Install automated mechanical sludge turning mole or electric crawler tiller to turn sludge 3-4 times daily.\n"
                "• Ensure UV-stabilized polycarbonate greenhouse covers are clean and rain-tight.\n"
                "• Install auxiliary heated forced-air circulation fans powered by waste boiler flue gas."
            ),
            'default_severity': 'Medium',
            'default_priority': 'Medium'
        },
        'High Energy & Fuel Consumption in Thermal Dryer': {
            'description': "Specific thermal energy consumption exceeds 1.1 kWh (or > 3,800 kJ) per kg of water evaporated.",
            'causes': (
                "1. Low dewatered cake feed solids (< 20% DS) feeding excessive liquid water payload into the thermal dryer.\n"
                "2. Inadequate heat recovery from dryer exhaust vapour.\n"
                "3. Heavy crusting on hollow heat transfer discs / paddles insulating the thermal boundary."
            ),
            'operational_impact': "Extremely high fuel/energy cost (₹4,000 - ₹8,000 per ton of cake treated); unviable operational cost.",
            'actions': (
                "• Optimize upstream mechanical filter press to boost feed cake solids from 18% to at least 30-35% DS.\n"
                "• Install exhaust vapour condenser and heat exchanger to pre-heat boiler feedwater.\n"
                "• Clean dryer paddle surface during scheduled turnaround to restore overall heat transfer coefficient (U-value)."
            ),
            'default_severity': 'High',
            'default_priority': 'High'
        },
        'Odour Generation & VOC Emission During Drying': {
            'description': "Fugitive emission of dimethyl sulfide, amines, ammonia, and VOCs during thermal or solar drying process.",
            'causes': (
                "1. Sludge heated above 80°C undergoing volatile organic decomposition.\n"
                "2. Stagnant anaerobic pockets inside drying greenhouse.\n"
                "3. Malfunctioning off-gas wet scrubber or exhausted biofilter media."
            ),
            'operational_impact': "Neighbourhood odor complaints, regulatory inspections by State Pollution Control Board (KSPCB/CPCB notice).",
            'actions': (
                "• Direct dryer exhaust through a two-stage acid/alkaline wet chemical scrubber followed by activated carbon or woodchip biofilter.\n"
                "• Keep solar drying bed sludge aerobic by continuous mechanical aeration.\n"
                "• Dose bio-stabilising enzymes or masking agents into feed sludge."
            ),
            'default_severity': 'High',
            'default_priority': 'Critical'
        },
        'Space Requirements & Drying Bed Footprint Constraints': {
            'description': "Solar drying beds require 0.5 to 1.2 m² area per ton of annual sludge, exceeding available plant footprint.",
            'causes': (
                "1. High wet sludge generation exceeding available open factory land.\n"
                "2. Lack of compact vertical mechanical or thermal alternative."
            ),
            'operational_impact': "Plant unable to expand production capacity due to lack of dewatering/drying footprint.",
            'actions': (
                "• Transition from open solar drying beds to compact vertical thin-film or paddle thermal dryers (< 60 m² footprint).\n"
                "• Maximize mechanical filter press dewatering to 35% DS to reduce volume sent to drying beds by 65%.\n"
                "• Explore off-site co-processing partnerships with authorized cement kilns."
            ),
            'default_severity': 'Medium',
            'default_priority': 'Medium'
        },
        'Thermal Dryer Crusting & Sticky Phase Clogging': {
            'description': "Sludge forms sticky, viscous rubbery dough in the 45% - 65% moisture range, seizing rotary paddle shafts.",
            'causes': (
                "1. Natural rheological 'sticky phase' of biological sludge where plastic viscosity reaches maximum.\n"
                "2. High grease/oil content (> 150 mg/kg) in industrial wastewater cake.\n"
                "3. Absence of dry-granule recycling loop."
            ),
            'operational_impact': "Drive motor overload trips, shaft mechanical fatigue, high downtime for manual chiseling.",
            'actions': (
                "• Implement dried product back-mixing: blend 2 parts dry granulate (85% DS) with 1 part wet cake (25% DS) to bypass sticky window.\n"
                "• Maintain thermal oil / sweep steam temperature above 140°C.\n"
                "• Install self-cleaning counter-rotating intermeshing twin paddle shafts."
            ),
            'default_severity': 'High',
            'default_priority': 'High'
        },
        'Self-Heating & Smoldering Risk in Sludge Storage Piles': {
            'description': "Internal temperature of stored sludge cake piles rises above 60°C with visible steam and smoldering odor.",
            'causes': (
                "1. Biological respiration of residual organic volatile matter in thick stockpiles (> 2.0 m depth).\n"
                "2. Pile moisture between 30% and 55% providing optimal metabolic medium without evaporative cooling.\n"
                "3. Inadequate ventilation and pile compaction."
            ),
            'operational_impact': "Spontaneous combustion fire hazard; toxic fumes; potential TSDF dispatch refusal.",
            'actions': (
                "• Mandatory safety action: Limit sludge pile storage height strictly to 1.5 - 1.8 meters with 1.2m firebreak aisles.\n"
                "• Insert digital temperature probes; mechanically turn and spread piles if core temperature exceeds 50°C.\n"
                "• Store dry cake under covered shed with spark-proof ventilation."
            ),
            'default_severity': 'Critical',
            'default_priority': 'Critical'
        },
        'Leachate Seepage & Storage Yard Contamination': {
            'description': "Black foul-smelling leachate seeps from sludge storage yard, contaminating storm drains or groundwater.",
            'causes': (
                "1. Uncovered sludge cake holding yard exposed to monsoonal rainfall.\n"
                "2. Cracked concrete floor or damaged HDPE containment geomembrane.\n"
                "3. Storing wet under-dewatered cake (< 18% DS) with free gravity drainage."
            ),
            'operational_impact': "Groundwater pollution, severe CPCB non-compliance penalty, loss of Factory Operating Consent.",
            'actions': (
                "• Ensure storage floor is paved with impermeable epoxy-coated RCC slab graded toward dedicated leachate sumps.\n"
                "• Plumb leachate collection sumps directly back into ETP primary equalization tank.\n"
                "• Enclose storage yard with weatherproof roof shed and storm runoff diversion bunds."
            ),
            'default_severity': 'High',
            'default_priority': 'Critical'
        }
    }
}

def get_diagnostic_recommendation(process_stage, issue_type):
    """Retrieves expert causes, actions, and default severity/priority for an issue."""
    # Normalize process stage if needed
    stage_key = 'Drying' if 'Drying' in process_stage else process_stage
    stage_data = HANDLING_KNOWLEDGE_BASE.get(stage_key, {})
    
    # Try exact match first
    issue_data = stage_data.get(issue_type)
    if not issue_data:
        # Try substring match
        for key, val in stage_data.items():
            if issue_type.lower() in key.lower() or key.lower() in issue_type.lower():
                issue_data = val
                break

    if issue_data:
        return {
            'description': issue_data.get('description', ''),
            'causes': issue_data['causes'],
            'operational_impact': issue_data.get('operational_impact', 'Operational throughput and compliance impacted.'),
            'actions': issue_data['actions'],
            'severity': issue_data.get('default_severity', 'Medium'),
            'priority': issue_data.get('default_priority', 'Medium')
        }

    # Generic fallback
    return {
        'description': f"Reported operational issue during {process_stage}: {issue_type}",
        'causes': "1. Flow or load fluctuations upstream.\n2. Chemical dosing deviation.\n3. Mechanical wear or fouling.",
        'operational_impact': "May reduce dewatering efficiency and elevate operational costs.",
        'actions': "• Inspect feed flow rate and chemical dosing.\n• Sample sludge for solids percentage and jar test.\n• Consult EHS standard operating procedure.",
        'severity': 'Medium',
        'priority': 'Medium'
    }

def calculate_generation_metrics(wastewater_m3, wet_sludge_kg, moisture_pct):
    """Computes mass balance and generation rate."""
    wastewater_m3 = float(wastewater_m3 or 0.0)
    wet_sludge_kg = float(wet_sludge_kg or 0.0)
    moisture_pct = float(moisture_pct or 0.0)

    rate_kg_m3 = round(wet_sludge_kg / wastewater_m3, 3) if wastewater_m3 > 0 else 0.0
    moisture_frac = moisture_pct / 100.0
    solids_frac = max(0.0, 1.0 - moisture_frac)

    water_kg = round(wet_sludge_kg * moisture_frac, 2)
    dry_solids_kg = round(wet_sludge_kg * solids_frac, 2)

    return {
        'generation_rate': rate_kg_m3,
        'sludge_generation_rate_kg_m3': rate_kg_m3,
        'dry_solids_kg': dry_solids_kg,
        'water_mass_kg': water_kg
    }

def analyze_sludge_generation(logs, custom_threshold=None):
    """
    Performs comprehensive sludge generation analytics:
    - Daily, Weekly, and Monthly aggregations
    - Wet sludge and Dry solids calculations
    - Moisture percentage analysis
    - Period-over-period comparisons (7-day and 30-day)
    - Identification of unusually high sludge generation (anomalies) with root causes.
    """
    if not logs:
        return {
            'overall_stats': {
                'count': 0, 'total_wastewater_m3': 0.0, 'total_wet_sludge_kg': 0.0,
                'total_dry_solids_kg': 0.0, 'total_water_kg': 0.0, 'avg_gen_rate': 0.0,
                'min_gen_rate': 0.0, 'max_gen_rate': 0.0, 'avg_moisture': 0.0
            },
            'daily_records': [],
            'weekly_records': [],
            'monthly_records': [],
            'period_comparisons': {
                'last_7_days': {}, 'prior_7_days': {}, 'pct_change_7d': {},
                'last_30_days': {}, 'prior_30_days': {}, 'pct_change_30d': {}
            },
            'anomalies': []
        }

    # Sort logs ascending by date for chronological processing
    sorted_logs = sorted(logs, key=lambda x: x.log_date)

    total_ww = sum(l.wastewater_treated_m3 for l in sorted_logs)
    total_wet = sum(l.wet_sludge_kg for l in sorted_logs)
    total_ds = sum(l.dry_solids_kg for l in sorted_logs)
    total_water = sum(l.water_mass_kg for l in sorted_logs)
    rates = [l.sludge_generation_rate_kg_m3 for l in sorted_logs]
    moistures = [l.moisture_pct for l in sorted_logs]

    mean_rate = sum(rates) / len(rates) if rates else 0.0
    variance = sum((r - mean_rate) ** 2 for r in rates) / len(rates) if len(rates) > 1 else 0.0
    std_dev_rate = math.sqrt(variance)

    # Anomaly threshold: user configured, or mean + 1.5*std_dev, or 1.35 * mean, min 10.0 kg/m3
    if custom_threshold and custom_threshold > 0:
        anomaly_threshold = float(custom_threshold)
    else:
        anomaly_threshold = round(max(mean_rate + 1.5 * std_dev_rate, mean_rate * 1.35, 8.0), 3)

    daily_records = []
    anomalies = []

    for l in sorted_logs:
        rate = l.sludge_generation_rate_kg_m3
        is_anomaly = rate > anomaly_threshold
        anomaly_info = None

        if is_anomaly:
            excess_pct = round(((rate - mean_rate) / mean_rate * 100), 1) if mean_rate > 0 else 0.0
            
            # Root causes tailored to industrial effluent type
            probable_causes = [
                "Surge in raw effluent Total Suspended Solids (TSS) from upstream production batch dump",
                "Over-dosing of inorganic coagulant (Alum / PAC / Lime) in primary chemical reaction tank",
                "Excessive biological sludge wasting (WAS) from secondary aeration clarifier",
                "Sludge bulking causing high-volume, low-density solids carryover"
            ]
            suggested_investigation = [
                "Verify raw effluent equalisation tank composite TSS and turbidity",
                "Calibrate primary coagulant metering dosing pumps against jar test optimum",
                "Check secondary clarifier Sludge Volume Index (SVI) and mixed liquor suspended solids (MLSS)"
            ]
            
            anomaly_info = {
                'log_id': l.id,
                'log_date': l.log_date.strftime('%Y-%m-%d'),
                'plant_name': l.plant.name if l.plant else 'ETP',
                'generation_rate': rate,
                'baseline_mean': round(mean_rate, 3),
                'excess_pct': excess_pct,
                'wastewater_m3': l.wastewater_treated_m3,
                'wet_sludge_kg': l.wet_sludge_kg,
                'moisture_pct': l.moisture_pct,
                'probable_causes': probable_causes,
                'suggested_investigation': suggested_investigation
            }
            anomalies.append(anomaly_info)

        daily_records.append({
            'id': l.id,
            'date': l.log_date.strftime('%Y-%m-%d'),
            'date_formatted': l.log_date.strftime('%d-%b-%Y'),
            'wastewater_m3': l.wastewater_treated_m3,
            'wet_sludge_kg': l.wet_sludge_kg,
            'dry_solids_kg': l.dry_solids_kg,
            'water_mass_kg': l.water_mass_kg,
            'generation_rate': rate,
            'moisture_pct': l.moisture_pct,
            'is_anomaly': is_anomaly,
            'excess_pct': round(((rate - mean_rate) / mean_rate * 100), 1) if (is_anomaly and mean_rate > 0) else 0.0
        })

    # Weekly Aggregations (ISO Calendar Week)
    weekly_dict = {}
    for l in sorted_logs:
        year, week, _ = l.log_date.isocalendar()
        w_key = f"{year}-W{week:02d}"
        if w_key not in weekly_dict:
            weekly_dict[w_key] = {
                'week_key': w_key,
                'wastewater_m3': 0.0,
                'wet_sludge_kg': 0.0,
                'dry_solids_kg': 0.0,
                'water_mass_kg': 0.0,
                'moisture_sum': 0.0,
                'count': 0
            }
        item = weekly_dict[w_key]
        item['wastewater_m3'] += l.wastewater_treated_m3
        item['wet_sludge_kg'] += l.wet_sludge_kg
        item['dry_solids_kg'] += l.dry_solids_kg
        item['water_mass_kg'] += l.water_mass_kg
        item['moisture_sum'] += l.moisture_pct
        item['count'] += 1

    weekly_records = []
    for k in sorted(weekly_dict.keys()):
        d = weekly_dict[k]
        gen_rate = round(d['wet_sludge_kg'] / d['wastewater_m3'], 3) if d['wastewater_m3'] > 0 else 0.0
        avg_moist = round(d['moisture_sum'] / d['count'], 1) if d['count'] > 0 else 0.0
        weekly_records.append({
            'period': k,
            'wastewater_m3': round(d['wastewater_m3'], 1),
            'wet_sludge_kg': round(d['wet_sludge_kg'], 1),
            'dry_solids_kg': round(d['dry_solids_kg'], 1),
            'generation_rate': gen_rate,
            'avg_moisture_pct': avg_moist,
            'log_count': d['count']
        })

    # Monthly Aggregations
    monthly_dict = {}
    for l in sorted_logs:
        m_key = l.log_date.strftime('%Y-%m')
        if m_key not in monthly_dict:
            monthly_dict[m_key] = {
                'month_key': m_key,
                'month_name': l.log_date.strftime('%B %Y'),
                'wastewater_m3': 0.0,
                'wet_sludge_kg': 0.0,
                'dry_solids_kg': 0.0,
                'moisture_sum': 0.0,
                'count': 0
            }
        item = monthly_dict[m_key]
        item['wastewater_m3'] += l.wastewater_treated_m3
        item['wet_sludge_kg'] += l.wet_sludge_kg
        item['dry_solids_kg'] += l.dry_solids_kg
        item['moisture_sum'] += l.moisture_pct
        item['count'] += 1

    monthly_records = []
    for k in sorted(monthly_dict.keys()):
        d = monthly_dict[k]
        gen_rate = round(d['wet_sludge_kg'] / d['wastewater_m3'], 3) if d['wastewater_m3'] > 0 else 0.0
        avg_moist = round(d['moisture_sum'] / d['count'], 1) if d['count'] > 0 else 0.0
        monthly_records.append({
            'period': k,
            'month_name': d['month_name'],
            'wastewater_m3': round(d['wastewater_m3'], 1),
            'wet_sludge_kg': round(d['wet_sludge_kg'], 1),
            'dry_solids_kg': round(d['dry_solids_kg'], 1),
            'generation_rate': gen_rate,
            'avg_moisture_pct': avg_moist,
            'log_count': d['count']
        })

    # Period-over-period comparisons: Last 7 days vs Prior 7 days, Last 30 days vs Prior 30 days
    today = date.today()
    if sorted_logs:
        max_log_date = sorted_logs[-1].log_date
    else:
        max_log_date = today

    def get_period_stats(start_d, end_d):
        p_logs = [l for l in sorted_logs if start_d <= l.log_date <= end_d]
        ww = sum(l.wastewater_treated_m3 for l in p_logs)
        wet = sum(l.wet_sludge_kg for l in p_logs)
        ds = sum(l.dry_solids_kg for l in p_logs)
        rate = round(wet / ww, 3) if ww > 0 else 0.0
        moist = round(sum(l.moisture_pct for l in p_logs) / len(p_logs), 1) if p_logs else 0.0
        return {
            'count': len(p_logs),
            'wastewater_m3': round(ww, 1),
            'wet_sludge_kg': round(wet, 1),
            'dry_solids_kg': round(ds, 1),
            'avg_gen_rate': rate,
            'avg_moisture_pct': moist
        }

    # 7-day windows
    curr_7_start = max_log_date - timedelta(days=6)
    prior_7_start = max_log_date - timedelta(days=13)
    prior_7_end = max_log_date - timedelta(days=7)

    curr_7 = get_period_stats(curr_7_start, max_log_date)
    prior_7 = get_period_stats(prior_7_start, prior_7_end)

    def calc_delta(curr_val, prev_val):
        if prev_val == 0:
            return 0.0 if curr_val == 0 else 100.0
        return round(((curr_val - prev_val) / prev_val) * 100.0, 1)

    pct_change_7d = {
        'wastewater_pct': calc_delta(curr_7['wastewater_m3'], prior_7['wastewater_m3']),
        'wet_sludge_pct': calc_delta(curr_7['wet_sludge_kg'], prior_7['wet_sludge_kg']),
        'generation_rate_pct': calc_delta(curr_7['avg_gen_rate'], prior_7['avg_gen_rate'])
    }

    # 30-day windows
    curr_30_start = max_log_date - timedelta(days=29)
    prior_30_start = max_log_date - timedelta(days=59)
    prior_30_end = max_log_date - timedelta(days=30)

    curr_30 = get_period_stats(curr_30_start, max_log_date)
    prior_30 = get_period_stats(prior_30_start, prior_30_end)

    pct_change_30d = {
        'wastewater_pct': calc_delta(curr_30['wastewater_m3'], prior_30['wastewater_m3']),
        'wet_sludge_pct': calc_delta(curr_30['wet_sludge_kg'], prior_30['wet_sludge_kg']),
        'generation_rate_pct': calc_delta(curr_30['avg_gen_rate'], prior_30['avg_gen_rate'])
    }

    overall_stats = {
        'count': len(sorted_logs),
        'total_wastewater_m3': round(total_ww, 1),
        'total_wet_sludge_kg': round(total_wet, 1),
        'total_dry_solids_kg': round(total_ds, 1),
        'total_water_kg': round(total_water, 1),
        'avg_gen_rate': round(total_wet / total_ww, 3) if total_ww > 0 else 0.0,
        'min_gen_rate': round(min(rates), 3) if rates else 0.0,
        'max_gen_rate': round(max(rates), 3) if rates else 0.0,
        'avg_moisture': round(sum(moistures) / len(moistures), 1) if moistures else 0.0,
        'anomaly_threshold': anomaly_threshold,
        'anomaly_count': len(anomalies)
    }

    return {
        'overall_stats': overall_stats,
        'daily_records': daily_records,
        'weekly_records': weekly_records,
        'monthly_records': monthly_records,
        'period_comparison': {
            'last_7_days': curr_7,
            'prior_7_days': prior_7,
            'pct_change_7d': pct_change_7d,
            'last_30_days': curr_30,
            'prior_30_days': prior_30,
            'pct_change_30d': pct_change_30d
        },
        'period_comparisons': {
            'last_7_days': curr_7,
            'prior_7_days': prior_7,
            'pct_change_7d': pct_change_7d,
            'last_30_days': curr_30,
            'prior_30_days': prior_30,
            'pct_change_30d': pct_change_30d
        },
        'anomalies': anomalies,
        'outliers': anomalies
    }

def interpret_characterisation(analysis, custom_limits=None):
    """
    Expert rule-based laboratory characterisation interpretation engine:
    - Evaluates physical/chemical parameters against configurable reference limits
    - Identifies abnormal values and contamination concerns (heavy metals toxicity, H₂S gas, cloth blinding)
    - Generates explainable technical narrative for downstream dewatering and disposal routes.
    """
    limits = dict(REGULATORY_LIMITS)
    if custom_limits and isinstance(custom_limits, dict):
        for k, v in custom_limits.items():
            if k in limits and isinstance(v, (int, float)):
                limits[k]['limit'] = float(v)

    # Extract test parameters
    ph = getattr(analysis, 'ph', 7.2) or 7.2
    moisture_pct = getattr(analysis, 'moisture_pct', 96.5) or 96.5
    total_solids_pct = getattr(analysis, 'total_solids_pct', round(100.0 - moisture_pct, 2)) or 3.5
    tss_mg_l = getattr(analysis, 'tss_mg_l', 35000.0) or 35000.0
    cod_mg_kg = getattr(analysis, 'cod_mg_kg', 45000.0) or 45000.0
    oil_grease_mg_kg = getattr(analysis, 'oil_grease_mg_kg', 120.0) or 120.0
    phenol_mg_kg = getattr(analysis, 'phenol_mg_kg', 2.5) or 2.5
    sulphide_mg_kg = getattr(analysis, 'sulphide_mg_kg', 15.0) or 15.0
    cr = getattr(analysis, 'chromium_cr', 12.0) or 12.0
    pb = getattr(analysis, 'lead_pb', 8.0) or 8.0
    cd = getattr(analysis, 'cadmium_cd', 1.5) or 1.5
    ni = getattr(analysis, 'nickel_ni', 14.0) or 14.0
    zn = getattr(analysis, 'zinc_zn', 180.0) or 180.0
    cu = getattr(analysis, 'copper_cu', 65.0) or 65.0
    as_val = getattr(analysis, 'arsenic_as', 0.8) or 0.8
    organic_fraction_pct = getattr(analysis, 'organic_fraction_pct', 45.0) or 45.0
    calorific_value_kcal_kg = getattr(analysis, 'calorific_value_kcal_kg', 1800.0) or 1800.0
    tclp_pass = getattr(analysis, 'tclp_pass', True)

    param_values = {
        'chromium_cr': cr,
        'lead_pb': pb,
        'cadmium_cd': cd,
        'nickel_ni': ni,
        'zinc_zn': zn,
        'copper_cu': cu,
        'arsenic_as': as_val,
        'phenol_mg_kg': phenol_mg_kg,
        'sulphide_mg_kg': sulphide_mg_kg,
        'oil_grease_mg_kg': oil_grease_mg_kg,
        'cod_mg_kg': cod_mg_kg
    }

    evaluated_params = []
    exceeded_params = []
    elevated_params = []

    for key, spec in limits.items():
        val = param_values.get(key, 0.0)
        lim = spec['limit']
        unit = spec['unit']
        name = spec['name']
        ratio = val / lim if lim > 0 else 0.0

        if ratio > 1.0:
            status = 'EXCEEDED'
            note = f"Exceeds regulatory limit ({val} > {lim} {unit})"
            exceeded_params.append({'name': name, 'value': val, 'limit': lim, 'unit': unit, 'ratio': round(ratio, 2)})
        elif ratio > 0.70:
            status = 'ELEVATED'
            note = f"Elevated concentration ({round(ratio * 100)}% of threshold)"
            elevated_params.append({'name': name, 'value': val, 'limit': lim, 'unit': unit, 'ratio': round(ratio, 2)})
        else:
            status = 'NORMAL'
            note = f"Within acceptable baseline limits"

        evaluated_params.append({
            'key': key,
            'name': name,
            'value': val,
            'limit': lim,
            'unit': unit,
            'status': status,
            'ratio_pct': round(ratio * 100, 1),
            'note': note
        })

    # Specific Contamination & Safety Concerns
    contamination_concerns = []

    # 1. Acidic pH + Sulphide -> H2S Gas hazard
    if ph < 6.5 and sulphide_mg_kg > 10.0:
        contamination_concerns.append({
            'concern': 'High H₂S Toxic Gas Generation Hazard',
            'severity': 'Critical',
            'explanation': (
                f"Sludge pH is acidic ({ph}) with reactive sulphide at {sulphide_mg_kg} mg/kg. "
                "At pH < 7.0, aqueous bisulfide shifts rapidly into volatile hydrogen sulphide (H₂S) gas. "
                "High risk of fatal respiratory toxicity in enclosed sumps and severe corrosion."
            ),
            'mitigation': "Immediately neutralize with hydrated lime slurry to pH 7.5 - 8.2 and dose ferric chloride to precipitate insoluble FeS."
        })
    elif sulphide_mg_kg > 30.0:
        contamination_concerns.append({
            'concern': 'Elevated Reactive Sulphide Odour Risk',
            'severity': 'High',
            'explanation': f"Sulphide concentration ({sulphide_mg_kg} mg/kg) is elevated, posing odour and septicity concerns during storage.",
            'mitigation': "Maintain positive ORP with aeration or nitrate addition."
        })

    # 2. Oil & Grease -> Dewatering Cloth Blinding
    if oil_grease_mg_kg > 100.0:
        contamination_concerns.append({
            'concern': 'Filter Cloth Blinding & Dewatering Impairment',
            'severity': 'High',
            'explanation': (
                f"Oil & Grease concentration ({oil_grease_mg_kg} mg/kg) exceeds the 100 mg/kg mechanical dewatering threshold. "
                "Hydrocarbons coat filter cloth monofilaments, causing severe blinding, loss of filtrate drainage, and cake adhesion."
            ),
            'mitigation': "Pre-condition with mineral skeleton builders (lime/fly ash) or route primary DAF oily scum to separate recovery."
        })

    # 3. Heavy Metals Toxicity
    heavy_metal_exceedances = [p for p in exceeded_params if p['name'] in ['Total Chromium (Cr)', 'Lead (Pb)', 'Cadmium (Cd)', 'Nickel (Ni)', 'Zinc (Zn)', 'Copper (Cu)', 'Arsenic (As)']]
    if heavy_metal_exceedances:
        names = ", ".join(f"{p['name']} ({p['value']} mg/kg)" for p in heavy_metal_exceedances)
        contamination_concerns.append({
            'concern': 'Heavy Metal Regulatory Threshold Exceedance (CPCB Schedule II)',
            'severity': 'Critical',
            'explanation': (
                f"Sludge contains concentrations above statutory limits for: {names}. "
                "Classified as Hazardous Industrial Sludge under Hazardous and Other Wastes (Management & Transboundary Movement) Rules, 2016."
            ),
            'mitigation': "Mandatory disposal at authorized TSDF Secured Landfill (SLF) or pre-processing for cement kiln AFR co-processing. Prohibited from composting or land application."
        })

    # 4. Phenolic Toxicity
    if phenol_mg_kg > 5.0:
        contamination_concerns.append({
            'concern': 'Phenolic Compound Bio-Inhibition Hazard',
            'severity': 'High',
            'explanation': f"Phenol content ({phenol_mg_kg} mg/kg) poses toxicity to agricultural soils and microbial flora.",
            'mitigation': "Requires containment and thermal oxidation or co-processing."
        })

    # Physical State & Phase Characterisation
    if moisture_pct >= 95.0:
        physical_phase = "Liquid Dilute Slurry (< 5% DS)"
        thickening_requirement = "Pre-thickening is mandatory before feeding mechanical dewatering presses to avoid hydraulic blinding."
    elif moisture_pct >= 85.0:
        physical_phase = "Thickened Sludge (5% - 15% DS)"
        thickening_requirement = "Suitable for direct mechanical dewatering feed (Centrifuge, Screw Press, or Belt Filter Press)."
    else:
        physical_phase = "Dewatered Spadeable Cake (> 15% DS)"
        thickening_requirement = "Already dewatered; suitable for solar or thermal drying, or direct off-site dispatch."

    # Volatile Organic Solids (Organic Fraction) Analysis
    if organic_fraction_pct >= 55.0:
        organic_classification = "Predominantly Biological Organic Biomass"
        dewatering_behavior = "High bound water content; requires higher cationic polymer conditioning (4-8 kg/ton DS); compressible cake."
    elif organic_fraction_pct <= 30.0:
        organic_classification = "Predominantly Inorganic / Mineral Chemical Precipitate"
        dewatering_behavior = "Low bound water; high filtration rate; forms rigid incompressible filter cake with excellent dryness (35-42% DS in filter press)."
    else:
        organic_classification = "Mixed Physicochemical & Secondary Sludge"
        dewatering_behavior = "Balanced filtration characteristics; responds well to dual inorganic/polymeric conditioning."

    # Calorific Value & Co-processing Suitability
    if calorific_value_kcal_kg >= 2500.0:
        fuel_potential = "High Alternative Fuel Resource (AFR)"
        co_processing_suitability = "Excellent candidate for cement kiln co-processing as alternative fuel (reduces coal consumption)."
    elif calorific_value_kcal_kg >= 1500.0:
        fuel_potential = "Moderate Energy Content"
        co_processing_suitability = "Conditionally acceptable for cement kiln co-processing if dried to > 80% DS."
    else:
        fuel_potential = "Low Energy Content (< 1,500 kcal/kg)"
        co_processing_suitability = "Unsuitable as autonomous fuel; requires supplementary fuel if incinerated or thermal dried."

    is_hazardous = len(heavy_metal_exceedances) > 0 or not tclp_pass or phenol_mg_kg > limits['phenol_mg_kg']['limit']
    
    compliance_classification = "Hazardous Waste (CPCB Schedule II / HOWM Rules 2016)" if is_hazardous else "Non-Hazardous Industrial Bio-Solids"

    # 3-Gate Statutory Evaluation under CPCB / HOWM Rules 2016
    batch_obj = getattr(analysis, 'batch', None)
    plant_obj = getattr(analysis, 'plant', None)
    sludge_stream_name = getattr(batch_obj, 'sludge_type', '') or ''
    primary_treat_name = getattr(plant_obj, 'primary_treatment', '') or ''
    industry_name = getattr(plant_obj, 'industry_type', '') or ''

    is_sched1_chemical_origin = any(
        kw in (sludge_stream_name + ' ' + primary_treat_name).lower()
        for kw in ('chemical', 'coagulation', 'alum', 'ferric', 'fecl', 'pac', 'fenton', 'lime', 'precipitat')
    ) and not any(kw in industry_name.lower() for kw in ('dairy', 'food', 'agro', 'municipal'))

    # Schedule II Class B Total Threshold Limit Concentration (TTLC, mg/kg dry weight)
    sched2_class_b_breaches = []
    for label, val, ttlc in [
        ('Chromium (Cr)', cr, 5000.0),
        ('Lead (Pb)', pb, 5000.0),
        ('Cadmium (Cd)', cd, 50.0),
        ('Nickel (Ni)', ni, 5000.0),
        ('Arsenic (As)', as_val, 50.0),
        ('Zinc (Zn)', zn, 20000.0),
        ('Copper (Cu)', cu, 5000.0),
    ]:
        if val >= ttlc:
            sched2_class_b_breaches.append(f"{label}: {val} >= {ttlc:g} mg/kg")

    if calorific_value_kcal_kg >= 1500.0:
        gate3_pathway = "Rule 9 Utilization: Cement Kiln AFR Co-Processing (Preferred over Landfill)"
        gate3_badge = "success"
    elif not is_hazardous and not is_sched1_chemical_origin and organic_fraction_pct >= 45.0:
        gate3_pathway = "SWM / FCO Bio-SolidsValorization: Composting or Anaerobic Biomethanation"
        gate3_badge = "info"
    else:
        gate3_pathway = "Authorised TSDF Secured Landfill (SLF) with Form 10 Manifest"
        gate3_badge = "warning" if not is_hazardous else "danger"

    three_gate_howm = {
        'gate1_schedule_i': {
            'title': 'Gate 1: Schedule I Process Origin (Entry 35.3)',
            'triggered': is_sched1_chemical_origin,
            'status': 'Schedule I Stream 35.3 (Chemical ETP Sludge)' if is_sched1_chemical_origin else 'Biological / Non-Listed Origin Stream',
            'detail': (
                'Generated from physicochemical coagulation/flocculation of industrial effluent (Schedule I, S.No. 35.3). '
                'Requires SPCB authorization unless explicitly de-listed via certified NABL TCLP dossier.'
                if is_sched1_chemical_origin else
                'Biological / food-agro treatment sludge; governed by Schedule II concentration & TCLP leachate thresholds.'
            )
        },
        'gate2_schedule_ii': {
            'title': 'Gate 2: Schedule II Class A (TCLP) & Class B (TTLC) + Eco-Screening',
            'tclp_pass': bool(tclp_pass),
            'eco_screening_exceeded': len(heavy_metal_exceedances) > 0,
            'class_b_ttlc_exceeded': len(sched2_class_b_breaches) > 0,
            'status': (
                'Failed TCLP / Toxic Thresholds (Hazardous)'
                if is_hazardous else 'Passes TCLP & CPCB Eco-Safe Bio-Solids Screening'
            ),
            'detail': (
                f"TCLP Leachate: {'PASS' if tclp_pass else 'FAIL'}. "
                f"Eco-Safe Bio-Solids Screening: {len(heavy_metal_exceedances)} exceedance(s). "
                f"Schedule II Class B TTLC Ceiling: {'BREACHED (' + ', '.join(sched2_class_b_breaches) + ')' if sched2_class_b_breaches else 'Within statutory ceiling'}."
            )
        },
        'gate3_rule9_pathway': {
            'title': 'Gate 3: HOWM Rule 9 Hierarchy & Approved Pathway',
            'pathway': gate3_pathway,
            'badge': gate3_badge,
            'afr_eligible': calorific_value_kcal_kg >= 1500.0,
            'detail': (
                f"Net Calorific Value = {calorific_value_kcal_kg:,.0f} kcal/kg (Rule 9 AFR threshold: 1,500 kcal/kg). "
                f"Current Dry Solids = {total_solids_pct:.1f}% DS."
            )
        }
    }

    return {
        'is_hazardous': is_hazardous,
        'compliance_classification': compliance_classification,
        'three_gate_howm': three_gate_howm,
        'evaluated_parameters': evaluated_params,
        'exceeded_parameters': exceeded_params,
        'elevated_parameters': elevated_params,
        'contamination_concerns': contamination_concerns,
        'physical_phase': physical_phase,
        'physical_state': physical_phase,
        'violations': exceeded_params,
        'safety_concerns': contamination_concerns,
        'thickening_requirement': thickening_requirement,
        'organic_classification': organic_classification,
        'dewatering_behavior': dewatering_behavior,
        'dewatering_recommendation': dewatering_behavior,
        'disposal_route': co_processing_suitability,
        'calorific_value_kcal_kg': calorific_value_kcal_kg,
        'fuel_potential': fuel_potential,
        'co_processing_suitability': co_processing_suitability,
        'ph_status': 'Optimal (Neutral)' if (6.8 <= ph <= 8.2) else ('Acidic - Corrosion & H2S Risk' if ph < 6.8 else 'Alkaline')
    }
