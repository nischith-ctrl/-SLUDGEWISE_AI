"""
SLUDGEWISE AI – Verified-Infrastructure 3D Digital Twin & Predictive Time-Machine Compiler
==========================================================================================
Compiles real SQLAlchemy plant infrastructure (`Plant`, `WastewaterLog`, `SludgeBatch`,
`DewateringLog`, `StorageArea`, `SludgeInventory`, `TransportRecord`, `HandlingIssue`)
into a complete 10-stage industrial ETP + Sludge Dewatering 3D scene graph and 6-step
predictive state trajectory (`LIVE NOW` -> `+6h` -> `+24h` -> `+72h` -> `+7d` -> `+30d`).
"""

from datetime import date
from app.engine.predictive_brain import (
    compute_h2s_confined_space_risk,
    detect_multivariate_ocems_anomalies,
    evaluate_circular_valorisation_and_carbon_credits,
)
from app.engine.nvidia_nim import call_nim_chat, extract_json_object, TEXT_MODELS, get_nim_status


SCENARIO_PRESETS = {
    "live_bau": {
        "key": "live_bau",
        "label": "Verified Live Plant → Business-As-Usual",
        "badge": "Live Verified",
        "flow_mult": 1.0,
        "rain_intensity": 0.0,
        "flood_level_m": 0.0,
        "power_outage": False,
        "pipe_burst": False,
        "thermal_fire": False,
        "ph_override": None,
        "press_ds_delta": 0.0,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Verified SQLAlchemy plant topology running at current hydraulic load, conditioning pH, and storage bay inventory."
    },
    "monsoon_breach": {
        "key": "monsoon_breach",
        "label": "Monsoon Cloudburst (+48h Uncovered Bay Leachate)",
        "badge": "Monsoon Rain",
        "flow_mult": 1.32,
        "rain_intensity": 0.92,
        "flood_level_m": 0.35,
        "power_outage": False,
        "pipe_burst": False,
        "thermal_fire": False,
        "ph_override": 6.6,
        "press_ds_delta": -7.5,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Heavy monsoon downpour hits open/uncovered drying bays — re-wetting dewatered cake, raising surface runoff, and overflowing bund leachate channels."
    },
    "river_flood": {
        "key": "river_flood",
        "label": "Flash River Flood (+1.6m Yard Submergence)",
        "badge": "River Flood",
        "flow_mult": 1.95,
        "rain_intensity": 0.95,
        "flood_level_m": 1.65,
        "power_outage": False,
        "pipe_burst": False,
        "thermal_fire": False,
        "ph_override": 6.3,
        "press_ds_delta": -9.5,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Floodwater (+1.65m) breaches perimeter drains, submerging ground pump aprons, sump rims, and truck weighbridge while elevated press mezzanine remains above water."
    },
    "septic_h2s_surge": {
        "key": "septic_h2s_surge",
        "label": "Acidic Shock (pH 5.5) + Sump H₂S Gas Flashing",
        "badge": "Acidic H₂S",
        "flow_mult": 1.15,
        "rain_intensity": 0.0,
        "flood_level_m": 0.0,
        "power_outage": False,
        "pipe_burst": False,
        "thermal_fire": False,
        "ph_override": 5.5,
        "press_ds_delta": -4.0,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Acidic effluent drop shifts pKa1 sulfide equilibrium to >96% volatile H2S(g), releasing >120 ppm IDLH gas clouds in the inlet sump and thickener."
    },
    "power_blackout": {
        "key": "power_blackout",
        "label": "MCC Grid Blackout (Motors & Blowers Offline)",
        "badge": "Grid Blackout",
        "flow_mult": 1.0,
        "rain_intensity": 0.0,
        "flood_level_m": 0.0,
        "power_outage": True,
        "pipe_burst": False,
        "thermal_fire": False,
        "ph_override": 6.7,
        "press_ds_delta": -8.0,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Total MCC power loss trips EQ aeration blowers, scrapers, filter press hydraulics, and sump purge fans — causing rapid anaerobic septicity and H2S rise."
    },
    "pipe_burst": {
        "key": "pipe_burst",
        "label": "High-Pressure Sludge Transfer Header Rupture",
        "badge": "Pipe Burst",
        "flow_mult": 1.25,
        "rain_intensity": 0.0,
        "flood_level_m": 0.0,
        "power_outage": False,
        "pipe_burst": True,
        "thermal_fire": False,
        "ph_override": 6.9,
        "press_ds_delta": -6.5,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Thickener-to-mezzanine sludge header ruptures along the overhead IS-2379 pipe rack, spraying 5.5% TS slurry onto the apron and starving dewatering press feed."
    },
    "ai_optimized_cure": {
        "key": "ai_optimized_cure",
        "label": "AI Optimal Cure (CPAM + Lime pH 8.5 + AFR Dispatch)",
        "badge": "AI Cure",
        "flow_mult": 1.0,
        "rain_intensity": 0.0,
        "flood_level_m": 0.0,
        "power_outage": False,
        "pipe_burst": False,
        "thermal_fire": False,
        "ph_override": 8.5,
        "press_ds_delta": 8.5,
        "blower_on": True,
        "auto_dispatch_afr": True,
        "narrative": "Applies Conformal-XAI optimal polymer dose, doses hydrated lime to pH 8.5 (>94% H2S suppression), activates forced sump purge, and dispatches AFR trucks."
    }
}


def build_verified_3d_twin_state(plant, db_models: dict, scenario_key: str = "live_bau", custom_mods: dict = None) -> dict:
    WastewaterLog = db_models["WastewaterLog"]
    SludgeBatch = db_models["SludgeBatch"]
    LabAnalysis = db_models["LabAnalysis"]
    DewateringLog = db_models["DewateringLog"]
    StorageArea = db_models["StorageArea"]
    TransportRecord = db_models["TransportRecord"]
    HandlingIssue = db_models["HandlingIssue"]

    scen = dict(SCENARIO_PRESETS.get(scenario_key, SCENARIO_PRESETS["live_bau"]))
    if custom_mods:
        scen.update({k: v for k, v in custom_mods.items() if v is not None})

    ww_logs = WastewaterLog.query.filter_by(plant_id=plant.id).order_by(WastewaterLog.log_date.desc()).limit(14).all()
    batches = SludgeBatch.query.filter_by(plant_id=plant.id).order_by(SludgeBatch.generation_date.desc()).all()
    latest_lab = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).first()
    areas = StorageArea.query.filter_by(plant_id=plant.id, is_active=True).order_by(StorageArea.area_code.asc()).all()
    open_issues = HandlingIssue.query.filter(
        HandlingIssue.plant_id == plant.id,
        HandlingIssue.status != "Resolved"
    ).order_by(HandlingIssue.reported_at.desc()).all()

    batch_ids = [b.id for b in batches]
    dewater_logs = DewateringLog.query.filter(DewateringLog.batch_id.in_(batch_ids)).all() if batch_ids else []
    transports = TransportRecord.query.filter(TransportRecord.batch_id.in_(batch_ids)).order_by(TransportRecord.dispatch_date.desc()).limit(6).all() if batch_ids else []

    avg_flow_m3 = round(sum(w.wastewater_treated_m3 for w in ww_logs[:7]) / max(1, len(ww_logs[:7])), 1) if ww_logs else round(plant.capacity_mld * 850.0, 1)
    avg_wet_slurry_kg = round(sum(w.wet_sludge_kg for w in ww_logs[:7]) / max(1, len(ww_logs[:7])), 1) if ww_logs else 9500.0
    avg_ds_kg = round(sum(w.dry_solids_kg for w in ww_logs[:7]) / max(1, len(ww_logs[:7])), 1) if ww_logs else 380.0
    base_cake_ds_pct = round(sum(d.final_cake_solids_pct for d in dewater_logs) / len(dewater_logs), 1) if dewater_logs else 29.5

    dominant_equip = dewater_logs[0].equipment_type if dewater_logs else "Plate & Frame Filter Press"
    if "centrifuge" in dominant_equip.lower():
        dewater_mesh_type = "centrifuge"
    elif "screw" in dominant_equip.lower():
        dewater_mesh_type = "screw_press"
    elif "belt" in dominant_equip.lower():
        dewater_mesh_type = "belt_press"
    else:
        dewater_mesh_type = "filter_press"

    ind_low = (plant.industry_type or "").lower()
    if "textile" in ind_low:
        influent_hex = "#1e3a5f"
    elif "chemical" in ind_low or "electro" in ind_low:
        influent_hex = "#5c3a21"
    elif "pharma" in ind_low:
        influent_hex = "#2d4a3e"
    else:
        influent_hex = "#334155"

    eff_ph = float(scen["ph_override"]) if scen.get("ph_override") is not None else float(latest_lab.ph if latest_lab else 7.1)
    eff_sulphide = float(latest_lab.sulphide_mg_kg if latest_lab else 26.0)
    eff_vss = float(latest_lab.organic_fraction_pct if latest_lab else 52.0)
    eff_cake_ds = float(max(13.0, min(44.0, base_cake_ds_pct + float(scen.get("press_ds_delta", 0.0)))))
    flow_m = float(scen.get("flow_mult", 1.0))
    eff_flow_m3 = round(avg_flow_m3 * flow_m, 1)
    eff_wet_slurry_kg = round(avg_wet_slurry_kg * flow_m, 1)
    eff_daily_ds_kg = round(avg_ds_kg * flow_m, 1)
    thickened_mass_kg = round(eff_daily_ds_kg / 0.055, 1)  # 5.5% TS gravity thickener underflow
    eff_daily_cake_kg = round(eff_daily_ds_kg / (eff_cake_ds / 100.0), 1)
    eff_filtrate_m3_day = round(max(0.5, (thickened_mass_kg - eff_daily_cake_kg) / 1000.0), 2)

    ocems_eval = detect_multivariate_ocems_anomalies(ww_logs, plant.industry_type)
    circ_eval = evaluate_circular_valorisation_and_carbon_credits(
        daily_dry_solids_kg=eff_daily_ds_kg,
        cake_moisture_pct=round(100.0 - eff_cake_ds, 1),
        calorific_value_kcal_kg=latest_lab.calorific_value_kcal_kg if latest_lab else 2100.0,
        organic_fraction_pct=eff_vss,
        is_heavy_metal_hazardous=bool(latest_lab and not latest_lab.is_compliant)
    )

    bays_3d = []
    today = date.today()
    for idx, area in enumerate(areas):
        s_type = area.storage_type or "Covered Hazardous Shed"
        is_covered = any(tok in s_type.lower() for tok in ("covered", "shed", "silo", "enclosed"))
        invs = [inv for inv in area.inventories if inv.storage_status == "In Storage"]
        oldest_days = max([(today - inv.batch.generation_date).days for inv in invs if inv.batch and inv.batch.generation_date], default=12)
        has_haz = any(inv.batch and "Hazardous" in (inv.batch.hazardous_class or "") for inv in invs)
        flagged = bool(area.latest_inspection and (area.latest_inspection.status == "Flagged" or area.latest_inspection.has_safety_flags))

        bays_3d.append({
            "id": area.id,
            "index": idx,
            "area_code": area.area_code,
            "name": area.name,
            "storage_type": s_type,
            "is_covered": is_covered,
            "capacity_kg": round(area.capacity_kg, 1),
            "base_quantity_kg": round(area.current_quantity_kg, 1),
            "base_utilization_pct": area.utilization_pct,
            "warning_threshold_pct": area.warning_threshold_pct,
            "max_days_limit": area.max_storage_days_limit or 90,
            "base_oldest_days": oldest_days,
            "is_hazardous": has_haz,
            "has_safety_flag": flagged,
            "operator": area.responsible_operator
        })

    if not bays_3d:
        bays_3d = [{
            "id": 0, "index": 0, "area_code": f"{plant.code}-BAY-01",
            "name": "Primary Hazardous Cake Shed", "storage_type": "Covered Hazardous Shed",
            "is_covered": True, "capacity_kg": 40000.0, "base_quantity_kg": 18500.0,
            "base_utilization_pct": 46.2, "warning_threshold_pct": 85.0,
            "max_days_limit": 90, "base_oldest_days": 18, "is_hazardous": True,
            "has_safety_flag": False, "operator": "Yard Officer"
        }]

    horizons_hours = [
        (0, "LIVE NOW (Verified DB)"),
        (6, "+6 Hours (Shift End)"),
        (24, "+24 Hours (+1 Day)"),
        (72, "+72 Hours (+3 Days)"),
        (168, "+7 Days (Weekly)"),
        (720, "+30 Days (Monthly)"),
    ]
    n_bays = max(1, len(bays_3d))
    rain_int = float(scen.get("rain_intensity", 0.0))
    flood_target_m = float(scen.get("flood_level_m", 0.0))
    power_outage = bool(scen.get("power_outage", False))
    pipe_burst = bool(scen.get("pipe_burst", False))
    thermal_fire = bool(scen.get("thermal_fire", False))
    auto_disp = bool(scen.get("auto_dispatch_afr", False)) and (not power_outage) and (flood_target_m < 1.0)
    blower_effective = bool(scen.get("blower_on", False)) and (not power_outage)

    keyframes = []
    for hrs, label in horizons_hours:
        days_elapsed = hrs / 24.0
        added_cake_total_kg = eff_daily_cake_kg * days_elapsed
        kf_flood_m = round(
            flood_target_m * (0.45 if hrs == 0 else min(1.0, 0.72 + 0.28 * min(1.0, hrs / 72.0))),
            2
        ) if flood_target_m > 0.0 else 0.0

        h2s_step = compute_h2s_confined_space_risk(
            ph=eff_ph,
            sulphide_mg_kg=eff_sulphide * (1.35 if power_outage else 1.0),
            organic_fraction_pct=eff_vss,
            moisture_pct=round(min(98.0, 100.0 - eff_cake_ds + rain_int * 10.0 + kf_flood_m * 6.0), 1),
            holding_days=4.0 + days_elapsed + (2.5 if power_outage else 0.0),
            ambient_temp_c=38.0 if thermal_fire else 32.0,
            is_enclosed_or_pit=True,
            forced_ventilation_on=blower_effective
        )

        bay_states = []
        overflow_bays = 0
        leachate_breach_risk = 0.0
        total_qty_t = 0.0
        total_cap_t = 0.0

        for b in bays_3d:
            share_kg = added_cake_total_kg / n_bays
            rain_water_gain_kg = (rain_int * 420.0 * min(days_elapsed, 4.0)) if not b["is_covered"] else 0.0
            flood_water_gain_kg = (max(0.0, kf_flood_m - 0.35) * 950.0) if (kf_flood_m > 0.35 and (not b["is_covered"] or kf_flood_m > 0.9)) else 0.0
            proj_kg = b["base_quantity_kg"] + share_kg + rain_water_gain_kg + flood_water_gain_kg

            dispatched_trucks_step = 0
            if auto_disp and hrs >= 6:
                while (proj_kg / max(1.0, b["capacity_kg"])) > 0.68 and proj_kg > 9000.0:
                    proj_kg -= 8500.0
                    dispatched_trucks_step += 1

            util_pct = round((proj_kg / max(1.0, b["capacity_kg"])) * 100.0, 1)
            if util_pct >= 100.0:
                overflow_bays += 1

            bay_leachate = 0.0
            if kf_flood_m > 0.45:
                bay_leachate = min(1.0, kf_flood_m * 0.65)
            elif not b["is_covered"] and rain_int > 0.2:
                bay_leachate = min(1.0, rain_int * (0.45 + 0.55 * (util_pct / 100.0)))
            elif eff_cake_ds < 19.0 and util_pct > 75.0:
                bay_leachate = min(0.85, (20.0 - eff_cake_ds) * 0.08)
            leachate_breach_risk = max(leachate_breach_risk, bay_leachate)

            oldest_d = round(b["base_oldest_days"] + days_elapsed, 1) if not auto_disp else min(35.0, b["base_oldest_days"])
            total_qty_t += proj_kg
            total_cap_t += b["capacity_kg"]

            bay_states.append({
                "area_code": b["area_code"],
                "projected_kg": round(proj_kg, 0),
                "utilization_pct": util_pct,
                "is_overflowing": util_pct >= 100.0,
                "leachate_level": round(bay_leachate, 2),
                "oldest_batch_days": oldest_d,
                "rule8_90d_breach": oldest_d > b["max_days_limit"],
                "auto_trucks_dispatched": dispatched_trucks_step
            })

        hazard_penalty = (18500.0 if kf_flood_m >= 0.8 else 0.0) + (12000.0 if pipe_burst else 0.0) + (9500.0 if power_outage else 0.0)
        daily_cost_inr = round(eff_daily_cake_kg * (0.95 if auto_disp else 2.15) + eff_daily_ds_kg * 0.85 + hazard_penalty, 0)
        cum_cost_inr = round(daily_cost_inr * max(1.0, days_elapsed), 0)

        keyframes.append({
            "hours": hrs,
            "label": label,
            "cake_ds_pct": round(max(11.0, eff_cake_ds - (rain_int * 4.5 + kf_flood_m * 2.5 if hrs > 0 else 0.0)), 1),
            "daily_cake_kg": eff_daily_cake_kg,
            "filtrate_return_m3_day": 0.0 if (power_outage or pipe_burst) else eff_filtrate_m3_day,
            "disturbed_h2s_ppm": h2s_step["disturbed_burst_h2s_ppm"],
            "static_h2s_ppm": h2s_step["static_headspace_h2s_ppm"],
            "o2_pct": h2s_step["predicted_o2_pct"],
            "ptw_status": h2s_step["ptw_status"],
            "risk_tier": "CRITICAL" if (h2s_step["risk_tier"] == "CRITICAL" or kf_flood_m >= 0.8 or pipe_burst or thermal_fire or power_outage) else h2s_step["risk_tier"],
            "rain_intensity": rain_int if hrs > 0 or scenario_key in ("monsoon_breach", "river_flood") else 0.0,
            "flood_level_m": kf_flood_m,
            "power_outage": power_outage,
            "pipe_burst": pipe_burst,
            "thermal_fire": thermal_fire,
            "leachate_breach_risk": round(leachate_breach_risk, 2),
            "overflow_bays_count": overflow_bays,
            "yard_utilization_pct": round((total_qty_t / max(1.0, total_cap_t)) * 100.0, 1),
            "cumulative_cost_inr": cum_cost_inr,
            "truck_active": False if (power_outage or kf_flood_m >= 0.9) else (auto_disp or any(t.current_status in ("Dispatched", "In Transit") for t in transports)),
            "bays": bay_states
        })

    # Complete 8-Unit Process Chain Metadata for 3D Raycast Faceplates
    equipment_nodes = [
        {
            "node_id": "inlet_sump",
            "tag": "INLET-01",
            "title": "Raw Effluent Channel, Bar Screen & Confined Sump",
            "stage": "Stage 1 • Preliminary Screening & Wet Well",
            "status": "CRITICAL" if keyframes[0]["disturbed_h2s_ppm"] >= 100 else ("WARNING" if keyframes[0]["disturbed_h2s_ppm"] >= 15 else "HEALTHY"),
            "metrics": {
                "Hydraulic Inflow": f"{eff_flow_m3:,.0f} m³/day",
                "Bar Screen Spacing": "12 mm SS-304 Auto-Rake",
                "Sump Disturbed H₂S": f"{keyframes[0]['disturbed_h2s_ppm']} ppm (IDLH 100)",
                "Purge Ventilation": "FORCED BLOWER ON" if scen.get("blower_on") else "STANDBY"
            },
            "sop_hint": "Confined-space wet well: verify 4-gas clip (<10 ppm H2S, >=19.5% O2) and run forced draft blower 20 mins before entry."
        },
        {
            "node_id": "equalization_tank",
            "tag": "EQ-TANK",
            "title": "Air-Agitated Equalization & Homogenization Basin",
            "stage": "Stage 2 • Hydraulic & Load Buffering",
            "status": "HEALTHY",
            "metrics": {
                "Buffered Volume": f"{round(eff_flow_m3 * 0.35, 0):,.0f} m³ (8.4 hr HRT)",
                "Coarse Air Diffusers": "Roots Blower Duty Active",
                "Equalized pH": f"{eff_ph:.1f}",
                "Filtrate Return": f"+{eff_filtrate_m3_day:,.1f} m³/day recycled"
            },
            "sop_hint": "Continuous coarse-bubble air agitation prevents premature solids settling and keeps effluent aerobic to suppress sulfide odor."
        },
        {
            "node_id": "flash_floc_unit",
            "tag": "FM-FLOC",
            "title": "Flash Mixer & Slow-Paddle Flocculator",
            "stage": "Stage 3 • Coagulation & Floc Growth",
            "status": "HEALTHY" if 6.5 <= eff_ph <= 8.6 else "WARNING",
            "metrics": {
                "Flash Mixer Speed": "180 RPM Rapid Coagulation",
                "Flocculator Paddle": "24 RPM Gentle Macro-Floc",
                "Reaction pH": f"{eff_ph:.1f}",
                "Suspended Solids": f"{latest_lab.tss_mg_l if latest_lab else 32000:,.0f} mg/L underflow"
            },
            "sop_hint": "Gravity launder transfers flash-mixed effluent into the flocculator without pump shear so delicate flocs stay intact."
        },
        {
            "node_id": "clarifier_unit",
            "tag": "CLAR-01",
            "title": f"Primary Radial Clarifier & OCEMS ({plant.primary_treatment[:28]})",
            "stage": "Stage 4 • Solid-Liquid Gravity Separation",
            "status": "WARNING" if ocems_eval["anomalies"] else "HEALTHY",
            "metrics": {
                "Clarified Overflow": f"{eff_flow_m3:,.0f} m³/day via V-Notch Weir",
                "Dilute Underflow": f"{eff_wet_slurry_kg:,.0f} kg/day",
                "OCEMS Integrity": f"{ocems_eval['ocems_integrity_score_pct']}% Mass-Balance",
                "Bridge Scraper": "0.06 RPM Bottom V-Plow"
            },
            "sop_hint": "Toggle X-Ray Cutaway in top bar to inspect submerged scraper blades sweeping settled sludge into the central underflow cone."
        },
        {
            "node_id": "thickener_pumps",
            "tag": "THICK-01",
            "title": "Gravity Sludge Thickener & Progressive Cavity Pumps",
            "stage": "Stage 5 • Pre-Dewatering Concentration",
            "status": "HEALTHY",
            "metrics": {
                "Feed → Thickened TS": "1.8% TS → 5.5% TS",
                "Thickened Slurry": f"{thickened_mass_kg:,.0f} kg/day",
                "Transfer Pumps": "Duty + Standby Screw Pumps",
                "Conserved Solids": f"{eff_daily_ds_kg:,.0f} kg DS/day"
            },
            "sop_hint": "Picket-fence thickener cuts hydraulic volume by >60% before high-pressure mechanical dewatering."
        },
        {
            "node_id": "polymer_skid",
            "tag": "POLY-LIME",
            "title": "3-Chamber Polymer Make-Down & Hydrated Lime Silo",
            "stage": "Stage 6 • Conditioning & H₂S Stabilization",
            "status": "HEALTHY" if eff_ph >= 6.8 else "CRITICAL",
            "metrics": {
                "Conditioning pH": f"{eff_ph:.1f}",
                "Sulfide Volatility": f"{keyframes[0]['disturbed_h2s_ppm']} ppm burst risk",
                "Make-Down Skid": "Wetting → Aging → Dosing",
                "Alkali Silo": "Hydrated Ca(OH)₂ Active"
            },
            "sop_hint": "Raising sludge pH >= 8.5 with hydrated lime converts >94% of volatile H2S(aq) into safe non-volatile HS- ions."
        },
        {
            "node_id": "dewatering_press",
            "tag": "PRESS-MEZZ",
            "title": f"Elevated Dewatering Mezzanine ({dominant_equip})",
            "stage": "Stage 7 • High-Pressure Cake Dewatering",
            "mesh_subtype": dewater_mesh_type,
            "status": "HEALTHY" if eff_cake_ds >= 26.0 else "WARNING",
            "metrics": {
                "Achieved Cake Dryness": f"{eff_cake_ds:.1f}% DS",
                "Cake Discharge": f"{eff_daily_cake_kg:,.0f} kg/day via Chutes",
                "Filtrate Receiver": f"{eff_filtrate_m3_day:,.1f} m³/day to EQ-TANK",
                "Overhead Hoist": "3.0 Ton Maintenance Crane"
            },
            "sop_hint": "Elevated mezzanine lets pressed cakes drop by gravity through hoppers onto the troughed belt conveyor while filtrate drains below."
        },
        {
            "node_id": "valorisation_unit",
            "tag": "HTC-205C",
            "title": "Subcritical HTC Hydrochar & Rule 9 Valorisation",
            "stage": "Stage 8 • Circular Fuel & Carbon Credits",
            "status": "HEALTHY",
            "metrics": {
                "Pathway": circ_eval["recommended_circular_route"][:34],
                "Hydrochar Output": f"{circ_eval['htc_hydrochar_tons_yr']} t/yr (205°C)",
                "Avoided GHG": f"{circ_eval['avoided_tco2e_yr']} tCO₂e/yr",
                "India CCTS Value": f"₹{circ_eval['india_ccts_carbon_credit_inr_yr']:,.0f}/yr"
            },
            "sop_hint": "205°C Subcritical Hydrothermal Carbonization converts wet cake directly into coal-substitute hydrochar without thermal pre-drying."
        }
    ]

    return {
        "facility": {
            "id": plant.id,
            "name": plant.name,
            "code": plant.code,
            "industry_type": plant.industry_type,
            "location": plant.location,
            "capacity_mld": plant.capacity_mld,
            "influent_hex": influent_hex,
            "dewater_mesh_type": dewater_mesh_type,
            "dominant_equipment": dominant_equip
        },
        "scenario": scen,
        "equipment_nodes": equipment_nodes,
        "storage_bays": bays_3d,
        "active_issues": [
            {
                "id": iss.id,
                "stage": iss.process_stage,
                "issue_type": iss.issue_type,
                "severity": iss.severity,
                "description": iss.description[:140]
            }
            for iss in open_issues[:5]
        ],
        "transports": [
            {
                "id": tr.id,
                "tracking_number": tr.tracking_number,
                "vehicle": tr.vehicle_registration,
                "status": tr.current_status,
                "destination": tr.destination_facility,
                "qty_kg": tr.transport_quantity_kg
            }
            for tr in transports
        ],
        "ocems_guard": ocems_eval,
        "circular_economy": circ_eval,
        "keyframes": keyframes,
        "nim_status": get_nim_status()
    }


def compile_nim_whatif_scenario(prompt_text: str, plant, db_models: dict) -> dict:
    q = (prompt_text or "").strip()
    sys_msg = (
        "You are the Physics Compiler for SLUDGEWISE 3D Industrial Digital Twin.\n"
        "Convert the user's wastewater/sludge scenario into realistic physical simulation modifiers.\n"
        "ONLY set power_outage, pipe_burst, or thermal_fire to true if the user explicitly mentions power/grid outage, pipe burst/leak, or fire/overheat; otherwise set them to false.\n"
        "Respond ONLY with valid JSON matching this schema:\n"
        '{"label": "short scenario title", '
        '"flow_mult": 0.5_to_2.5, '
        '"rain_intensity": 0.0_to_1.0, '
        '"flood_level_m": 0.0_to_2.2, '
        '"power_outage": true_or_false, '
        '"pipe_burst": true_or_false, '
        '"thermal_fire": true_or_false, '
        '"ph_override": 4.8_to_9.5, '
        '"press_ds_delta": -12.0_to_12.0, '
        '"blower_on": true_or_false, '
        '"auto_dispatch_afr": true_or_false, '
        '"narrative": "2 concise sentences explaining physical chain reaction across the 10-stage ETP and recommended engineering action"}'
    )
    nim_res = call_nim_chat(
        messages=[
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": q or "Simulate heavy textile dyeing shock load during monsoon rain"}
        ],
        models=TEXT_MODELS,
        max_tokens=420,
        temperature=0.2,
        timeout_s=12.0
    )

    parsed = extract_json_object(nim_res.get("text", "")) if nim_res.get("ok") else {}
    ql = q.lower()

    is_flood = any(w in ql for w in ("flood", "inundat", "submerg", "waterlog", "cyclone", "tsunami", "overflow"))
    is_rain = is_flood or any(w in ql for w in ("rain", "monsoon", "storm", "downpour", "cloudburst", "leachate"))
    is_blackout = any(w in ql for w in ("blackout", "power cut", "power outage", "grid fail", "no power", "electricity fail", "trip"))
    is_burst = any(w in ql for w in ("burst", "rupture", "pipe leak", "broken pipe", "header fail", "pipe fail", "pipeline"))
    is_fire = any(w in ql for w in ("fire", "burn", "explosion", "thermal runaway", "overheat", "smoke", "catch fire"))
    is_acid = any(w in ql for w in ("acid", "h2s", "gas", "septic", "sump", "smell", "odour"))
    is_cure = any(w in ql for w in ("fix", "cure", "optim", "lime", "afr", "save", "clean"))
    is_surge = any(w in ql for w in ("double", "surge", "shock", "spike", "fail", "blind", "breakdown"))

    if not parsed:
        narr_parts = []
        if is_flood:
            narr_parts.append("Flash floodwater rises +1.65m across the plant apron, submerging lower pump foundations, wet well rims, and transport weighbridge while the elevated filter press deck stays above crest.")
        if is_blackout:
            narr_parts.append("MCC power blackout stops clarifier scrapers, blowers, and filter press hydraulics simultaneously, triggering rapid anaerobic H2S buildup.")
        if is_burst:
            narr_parts.append("Overhead IS-2379 sludge header ruptures mid-rack, spraying 5.5% TS slurry across the central corridor and cutting press throughput.")
        if is_fire:
            narr_parts.append("HTC thermal reactor excursion generates high-temperature smoke plume; isolate feed and trigger deluge cooling.")
        if not narr_parts:
            narr_parts.append(
                "Dynamic hydraulic & conditioning perturbation propagated from headworks clarifier to dewatering mezzanine "
                "and storage yard bunds; adjust CPAM & lime dosing to restore safe operating margin."
            )
        parsed = {
            "label": f"Simulated: {q[:44] or 'Custom Plant Perturbation'}",
            "flow_mult": 1.85 if is_flood else (1.65 if is_surge else 1.15),
            "rain_intensity": 0.92 if is_rain else 0.0,
            "flood_level_m": 1.65 if is_flood else 0.0,
            "power_outage": is_blackout,
            "pipe_burst": is_burst,
            "thermal_fire": is_fire,
            "ph_override": 8.5 if is_cure else (5.6 if is_acid else 6.6),
            "press_ds_delta": 8.0 if is_cure else (-9.0 if (is_flood or is_blackout or is_burst) else (-7.0 if (is_surge or is_rain) else -2.0)),
            "blower_on": bool(is_cure) and (not is_blackout),
            "auto_dispatch_afr": bool(is_cure) and (not is_flood) and (not is_blackout),
            "narrative": " ".join(narr_parts)
        }

    # Physics Consistency Guard: ensure explicit disaster keywords manifest accurately without spurious unrelated flags
    flood_val = float(parsed.get("flood_level_m") or 0.0)
    if is_flood and flood_val < 1.2:
        flood_val = 1.65
    rain_val = float(parsed.get("rain_intensity") or 0.0)
    if is_flood and rain_val < 0.75:
        rain_val = 0.90

    blackout_val = is_blackout or (
        bool(parsed.get("power_outage", False))
        and any(w in ql for w in ("power", "grid", "electric", "blackout", "outage", "motor", "trip"))
    )
    burst_val = is_burst or (
        bool(parsed.get("pipe_burst", False))
        and any(w in ql for w in ("pipe", "burst", "rupture", "leak", "line", "header", "hose"))
    )
    fire_val = is_fire or (
        bool(parsed.get("thermal_fire", False))
        and any(w in ql for w in ("fire", "burn", "smoke", "flame", "explod", "heat", "htc"))
    )

    mods = {
        "key": "custom_nim",
        "label": str(parsed.get("label") or f"NIM Simulation: {q[:38]}"),
        "badge": "NIM Simulation",
        "flow_mult": float(max(0.4, min(2.6, float(parsed.get("flow_mult", 1.2))))),
        "rain_intensity": float(max(0.0, min(1.0, rain_val))),
        "flood_level_m": float(max(0.0, min(2.4, flood_val))),
        "power_outage": blackout_val,
        "pipe_burst": burst_val,
        "thermal_fire": fire_val,
        "ph_override": float(max(4.8, min(9.5, float(parsed.get("ph_override", 6.9))))),
        "press_ds_delta": float(max(-12.0, min(12.0, float(parsed.get("press_ds_delta", 0.0))))),
        "blower_on": bool(parsed.get("blower_on", False)) and (not blackout_val),
        "auto_dispatch_afr": bool(parsed.get("auto_dispatch_afr", False)) and (not blackout_val) and (flood_val < 1.0),
        "narrative": str(parsed.get("narrative") or "Custom NVIDIA NIM physical simulation active."),
        "nim_model": nim_res.get("model") or "physics-compiler-fallback",
        "nim_latency_ms": nim_res.get("latency_ms", 15),
        "nim_live": bool(nim_res.get("ok"))
    }

    return build_verified_3d_twin_state(plant, db_models, scenario_key="live_bau", custom_mods=mods)
