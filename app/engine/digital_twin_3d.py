"""
SLUDGEWISE AI – Verified-Infrastructure 3D Digital Twin & Predictive Time-Machine Compiler
==========================================================================================
Compiles real SQLAlchemy plant infrastructure (`Plant`, `WastewaterLog`, `SludgeBatch`,
`DewateringLog`, `StorageArea`, `SludgeInventory`, `TransportRecord`, `HandlingIssue`)
into a complete 10-stage industrial ETP + Sludge Dewatering 3D scene graph and 6-step
predictive state trajectory (`LIVE NOW` -> `+6h` -> `+24h` -> `+72h` -> `+7d` -> `+30d`).
"""

import re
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
        "mixer_failed": False,
        "clarifier_failed": False,
        "thickener_failed": False,
        "press_failed": False,
        "polymer_failed": False,
        "ph_override": None,
        "press_ds_delta": 0.0,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Verified SQLAlchemy plant topology running at current hydraulic load, conditioning pH, and storage bay inventory."
    },
    "surge_300": {
        "key": "surge_300",
        "label": "300% Sludge Intake Surge (Design Capacity Exceeded)",
        "badge": "300% Surge",
        "flow_mult": 3.0,
        "rain_intensity": 0.0,
        "flood_level_m": 0.0,
        "power_outage": False,
        "pipe_burst": False,
        "thermal_fire": False,
        "mixer_failed": False,
        "clarifier_failed": False,
        "thickener_failed": False,
        "press_failed": False,
        "polymer_failed": False,
        "ph_override": 6.5,
        "press_ds_delta": -9.0,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "300% intake surge exceeds clarifier & equalization hydraulic retention capacity — causing tank rim overflow, short-circuiting solids washout, and wet cake."
    },
    "mixer_fault": {
        "key": "mixer_fault",
        "label": "Flash Mixer & Flocculator Breakdown (0 RPM)",
        "badge": "Mixer Fault",
        "flow_mult": 1.0,
        "rain_intensity": 0.0,
        "flood_level_m": 0.0,
        "power_outage": False,
        "pipe_burst": False,
        "thermal_fire": False,
        "mixer_failed": True,
        "clarifier_failed": False,
        "thickener_failed": False,
        "press_failed": False,
        "polymer_failed": False,
        "ph_override": 6.9,
        "press_ds_delta": -5.5,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Flash mixer and flocculator paddles trip to 0 RPM — pin-flocs fail to aggregate, spiking clarifier effluent turbidity and dropping press cake dryness."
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
        "mixer_failed": False,
        "clarifier_failed": False,
        "thickener_failed": False,
        "press_failed": False,
        "polymer_failed": False,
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
        "mixer_failed": False,
        "clarifier_failed": False,
        "thickener_failed": False,
        "press_failed": False,
        "polymer_failed": False,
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
        "mixer_failed": True,
        "clarifier_failed": True,
        "thickener_failed": True,
        "press_failed": True,
        "polymer_failed": True,
        "ph_override": 6.7,
        "press_ds_delta": -8.0,
        "blower_on": False,
        "auto_dispatch_afr": False,
        "narrative": "Total MCC power loss trips EQ aeration blowers, mixers, scrapers, filter press hydraulics, and sump purge fans — causing rapid anaerobic septicity and H2S rise."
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
        "mixer_failed": False,
        "clarifier_failed": False,
        "thickener_failed": False,
        "press_failed": False,
        "polymer_failed": False,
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
        "mixer_failed": False,
        "clarifier_failed": False,
        "thickener_failed": False,
        "press_failed": False,
        "polymer_failed": False,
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

    power_outage = bool(scen.get("power_outage", False))
    pipe_burst = bool(scen.get("pipe_burst", False))
    thermal_fire = bool(scen.get("thermal_fire", False))
    mixer_failed = bool(scen.get("mixer_failed", False)) or power_outage
    clarifier_failed = bool(scen.get("clarifier_failed", False)) or power_outage
    thickener_failed = bool(scen.get("thickener_failed", False)) or power_outage
    press_failed = bool(scen.get("press_failed", False)) or power_outage
    polymer_failed = bool(scen.get("polymer_failed", False)) or power_outage

    fault_ds_penalty = 0.0
    if mixer_failed:
        fault_ds_penalty -= 5.5
    if polymer_failed and not power_outage:
        fault_ds_penalty -= 8.0
    if clarifier_failed and not power_outage:
        fault_ds_penalty -= 3.5

    eff_cake_ds = float(max(11.0, min(44.0, base_cake_ds_pct + float(scen.get("press_ds_delta", 0.0)) + fault_ds_penalty)))
    flow_m = float(scen.get("flow_mult", 1.0))
    eff_flow_m3 = round(avg_flow_m3 * flow_m, 1)
    eff_wet_slurry_kg = round(avg_wet_slurry_kg * flow_m, 1)
    eff_daily_ds_kg = round(avg_ds_kg * flow_m, 1)
    thickened_mass_kg = round(eff_daily_ds_kg / (0.032 if thickener_failed else 0.055), 1)
    eff_daily_cake_kg = 0.0 if press_failed else round(eff_daily_ds_kg / (eff_cake_ds / 100.0), 1)
    eff_filtrate_m3_day = 0.0 if (press_failed or pipe_burst) else round(max(0.5, (thickened_mass_kg - eff_daily_cake_kg) / 1000.0), 2)

    design_flow_m3_day = round(max(avg_flow_m3 * 1.25, float(plant.capacity_mld or 1.0) * 1000.0), 1)
    design_wet_sludge_kg_day = round(max(avg_wet_slurry_kg * 1.25, 12000.0), 1)
    hydraulic_load_pct = round((eff_flow_m3 / max(1.0, design_flow_m3_day)) * 100.0, 1)
    sludge_load_pct = round((eff_wet_slurry_kg / max(1.0, design_wet_sludge_kg_day)) * 100.0, 1)
    is_overloaded = (hydraulic_load_pct > 100.0) or (sludge_load_pct > 100.0)
    overload_excess_m3_day = max(0.0, round(eff_flow_m3 - design_flow_m3_day, 1))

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
    auto_disp = bool(scen.get("auto_dispatch_afr", False)) and (not power_outage) and (flood_target_m < 1.0) and (not press_failed)
    blower_effective = bool(scen.get("blower_on", False)) and (not power_outage)

    keyframes = []
    for hrs, label in horizons_hours:
        days_elapsed = hrs / 24.0
        added_cake_total_kg = (eff_daily_cake_kg * days_elapsed) if not press_failed else (eff_wet_slurry_kg * 0.15 * days_elapsed)
        kf_flood_m = round(
            flood_target_m * (0.45 if hrs == 0 else min(1.0, 0.72 + 0.28 * min(1.0, hrs / 72.0))),
            2
        ) if flood_target_m > 0.0 else 0.0

        h2s_step = compute_h2s_confined_space_risk(
            ph=eff_ph,
            sulphide_mg_kg=eff_sulphide * (1.35 if power_outage else (1.18 if is_overloaded else 1.0)),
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
            elif (eff_cake_ds < 19.0 or is_overloaded) and util_pct > 75.0:
                bay_leachate = min(0.85, (20.0 - eff_cake_ds) * 0.08 + (0.25 if is_overloaded else 0.0))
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

        hazard_penalty = (
            (18500.0 if kf_flood_m >= 0.8 else 0.0)
            + (12000.0 if pipe_burst else 0.0)
            + (9500.0 if power_outage else 0.0)
            + (11000.0 if is_overloaded else 0.0)
        )
        daily_cost_inr = round(eff_daily_cake_kg * (0.95 if auto_disp else 2.15) + eff_daily_ds_kg * 0.85 + hazard_penalty, 0)
        cum_cost_inr = round(daily_cost_inr * max(1.0, days_elapsed), 0)
        any_unit_fault = mixer_failed or clarifier_failed or thickener_failed or press_failed or polymer_failed

        keyframes.append({
            "hours": hrs,
            "label": label,
            "cake_ds_pct": round(max(11.0, eff_cake_ds - (rain_int * 4.5 + kf_flood_m * 2.5 if hrs > 0 else 0.0)), 1),
            "daily_cake_kg": eff_daily_cake_kg,
            "filtrate_return_m3_day": eff_filtrate_m3_day,
            "disturbed_h2s_ppm": h2s_step["disturbed_burst_h2s_ppm"],
            "static_h2s_ppm": h2s_step["static_headspace_h2s_ppm"],
            "o2_pct": h2s_step["predicted_o2_pct"],
            "ptw_status": h2s_step["ptw_status"],
            "risk_tier": "CRITICAL" if (
                h2s_step["risk_tier"] == "CRITICAL" or kf_flood_m >= 0.8 or pipe_burst or thermal_fire or power_outage or is_overloaded or any_unit_fault
            ) else h2s_step["risk_tier"],
            "flow_mult": round(flow_m, 2),
            "hydraulic_load_pct": hydraulic_load_pct,
            "sludge_load_pct": sludge_load_pct,
            "is_overloaded": is_overloaded,
            "rain_intensity": rain_int if hrs > 0 or scenario_key in ("monsoon_breach", "river_flood") else 0.0,
            "flood_level_m": kf_flood_m,
            "power_outage": power_outage,
            "pipe_burst": pipe_burst,
            "thermal_fire": thermal_fire,
            "mixer_failed": mixer_failed,
            "clarifier_failed": clarifier_failed,
            "thickener_failed": thickener_failed,
            "press_failed": press_failed,
            "polymer_failed": polymer_failed,
            "leachate_breach_risk": round(leachate_breach_risk, 2),
            "overflow_bays_count": overflow_bays,
            "yard_utilization_pct": round((total_qty_t / max(1.0, total_cap_t)) * 100.0, 1),
            "cumulative_cost_inr": cum_cost_inr,
            "truck_active": False if (power_outage or kf_flood_m >= 0.9 or press_failed) else (auto_disp or any(t.current_status in ("Dispatched", "In Transit") for t in transports)),
            "bays": bay_states
        })

    # Compute exact dynamic capacities, held liters, intake/outtake L/hr & unit states for hover & faceplate inspection
    inflow_l_hr = round((eff_flow_m3 * 1000.0) / 24.0, 0)
    filtrate_l_hr = round((eff_filtrate_m3_day * 1000.0) / 24.0, 0)
    slurry_l_hr = round(eff_wet_slurry_kg / 24.0, 0)
    thickened_l_hr = round(thickened_mass_kg / 24.0, 0)
    cake_l_hr = round(eff_daily_cake_kg / 24.0, 0)

    sump_cap_l = round(max(60000.0, design_flow_m3_day * 1000.0 * 0.08), 0)
    sump_held_l = round(min(sump_cap_l * 1.18, sump_cap_l * 0.55 * flow_m), 0)
    eq_cap_l = round(max(180000.0, design_flow_m3_day * 1000.0 * 0.35), 0)
    eq_held_l = round(min(eq_cap_l * 1.12, eq_cap_l * 0.68 * flow_m), 0)
    fm_cap_l = round(max(35000.0, design_flow_m3_day * 1000.0 * 0.05), 0)
    fm_held_l = round(min(fm_cap_l * 1.12, fm_cap_l * 0.72 * flow_m), 0)
    clar_cap_l = round(max(240000.0, design_flow_m3_day * 1000.0 * 0.42), 0)
    clar_held_l = round(min(clar_cap_l * 1.12, clar_cap_l * 0.74 * flow_m), 0)
    thick_cap_l = round(max(45000.0, design_wet_sludge_kg_day * 2.2), 0)
    thick_held_l = round(min(thick_cap_l * 1.15, thick_cap_l * (0.85 if (press_failed or pipe_burst) else 0.58) * flow_m), 0)
    poly_cap_l = 4500.0
    poly_held_l = round(0.0 if polymer_failed else min(poly_cap_l, 2900.0 * max(0.7, min(1.5, flow_m))), 0)
    poly_dose_l_hr = 0.0 if polymer_failed else round((eff_daily_ds_kg * 5.2 / 1000.0) / 0.005 / 24.0, 1)
    press_cap_l = round(max(8000.0, design_wet_sludge_kg_day * 0.65), 0)
    press_held_l = round(0.0 if (press_failed or pipe_burst) else min(press_cap_l, thickened_l_hr * 2.2), 0)
    htc_cap_l = 18000.0
    htc_held_l = round(min(htc_cap_l, max(2500.0, eff_daily_cake_kg * 0.45)), 0)

    # Complete 8-Unit Process Chain Metadata (with live Hover Telemetry & dynamic NIM rates)
    equipment_nodes = [
        {
            "node_id": "inlet_sump",
            "tag": "INLET-01",
            "title": "Raw Effluent Channel, Bar Screen & Confined Sump",
            "stage": "Stage 1 • Preliminary Screening & Wet Well",
            "status": "CRITICAL" if (keyframes[0]["disturbed_h2s_ppm"] >= 100 or flood_target_m >= 0.8 or is_overloaded or power_outage) else ("WARNING" if keyframes[0]["disturbed_h2s_ppm"] >= 15 else "HEALTHY"),
            "metrics": {
                "Hydraulic Inflow": f"{eff_flow_m3:,.0f} m³/day ({hydraulic_load_pct}% design)",
                "Intake / Outtake": f"{inflow_l_hr:,.0f} L/hr in → {0 if power_outage else inflow_l_hr:,.0f} L/hr out",
                "Sump Disturbed H₂S": f"{keyframes[0]['disturbed_h2s_ppm']} ppm (IDLH 100)",
                "Purge Ventilation": "TRIPPED (NO POWER)" if power_outage else ("FORCED BLOWER ON" if scen.get("blower_on") else "STANDBY")
            },
            "hover_telemetry": {
                "volume_held_l": sump_held_l,
                "design_capacity_l": sump_cap_l,
                "fill_pct": round((sump_held_l / max(1.0, sump_cap_l)) * 100.0, 1),
                "intake_l_hr": inflow_l_hr,
                "outtake_l_hr": 0 if power_outage else round(min(inflow_l_hr, sump_cap_l / 1.5), 0),
                "solids_pct": round(0.18 * min(2.0, flow_m), 2),
                "equipment_state": "POWER OUTAGE — PUMPS TRIPPED" if power_outage else ("OVERFLOWING WET WELL" if is_overloaded else ("FLOOD SUBMERGED" if flood_target_m >= 0.6 else "AUTO-RAKE RUNNING")),
                "is_faulted": power_outage or flood_target_m >= 0.8,
                "is_overloaded": is_overloaded,
                "alert_note": f"Wet well exceeds design ({hydraulic_load_pct}% load); risk of raw sewage backup!" if is_overloaded else (f"Disturbed H₂S = {keyframes[0]['disturbed_h2s_ppm']} ppm" if keyframes[0]['disturbed_h2s_ppm'] >= 15 else "Normal screening headloss")
            },
            "sop_hint": "Confined-space wet well: verify 4-gas clip (<10 ppm H2S, >=19.5% O2) and run forced draft blower 20 mins before entry."
        },
        {
            "node_id": "equalization_tank",
            "tag": "EQ-TANK",
            "title": "Air-Agitated Equalization & Homogenization Basin",
            "stage": "Stage 2 • Hydraulic & Load Buffering",
            "status": "CRITICAL" if (power_outage or is_overloaded or flood_target_m >= 1.2) else ("WARNING" if hydraulic_load_pct > 90 else "HEALTHY"),
            "metrics": {
                "Buffered Sludge": f"{eq_held_l:,.0f} L ({round((eq_held_l/max(1,eq_cap_l))*100,1)}% cap)",
                "Intake / Outtake": f"{inflow_l_hr + filtrate_l_hr:,.0f} L/hr in → {0 if power_outage else inflow_l_hr:,.0f} L/hr out",
                "Coarse Air Diffusers": "BLOWERS TRIPPED" if power_outage else "Roots Blower Duty Active",
                "Equalized pH": f"{eff_ph:.1f}"
            },
            "hover_telemetry": {
                "volume_held_l": eq_held_l,
                "design_capacity_l": eq_cap_l,
                "fill_pct": round((eq_held_l / max(1.0, eq_cap_l)) * 100.0, 1),
                "intake_l_hr": inflow_l_hr + filtrate_l_hr,
                "outtake_l_hr": 0 if power_outage else round(min(inflow_l_hr, eq_cap_l / 4.0), 0),
                "solids_pct": round(0.24 * min(2.2, flow_m), 2),
                "equipment_state": "BLOWERS OFFLINE (SEPTIC RISK)" if power_outage else ("RIM OVERFLOW — >100% HRT" if is_overloaded else "COARSE AIR MIXING ACTIVE"),
                "is_faulted": power_outage,
                "is_overloaded": is_overloaded,
                "alert_note": f"Surge +{overload_excess_m3_day:,.0f} m³/day overruns EQ basin capacity" if is_overloaded else "Homogenizing raw inflow + filtrate return"
            },
            "sop_hint": "Continuous coarse-bubble air agitation prevents premature solids settling and keeps effluent aerobic to suppress sulfide odor."
        },
        {
            "node_id": "flash_floc_unit",
            "tag": "FM-FLOC",
            "title": "Flash Mixer & Slow-Paddle Flocculator",
            "stage": "Stage 3 • Coagulation & Floc Growth",
            "status": "CRITICAL" if (mixer_failed or is_overloaded) else ("WARNING" if not (6.5 <= eff_ph <= 8.6) else "HEALTHY"),
            "metrics": {
                "Flash Mixer Speed": "0 RPM — FAULT TRIPPED" if mixer_failed else "180 RPM Rapid Coagulation",
                "Flocculator Paddle": "0 RPM — STOPPED" if mixer_failed else "24 RPM Gentle Macro-Floc",
                "Intake / Outtake": f"{inflow_l_hr:,.0f} L/hr in → {inflow_l_hr:,.0f} L/hr out",
                "Reaction pH": f"{eff_ph:.1f}"
            },
            "hover_telemetry": {
                "volume_held_l": fm_held_l,
                "design_capacity_l": fm_cap_l,
                "fill_pct": round((fm_held_l / max(1.0, fm_cap_l)) * 100.0, 1),
                "intake_l_hr": inflow_l_hr,
                "outtake_l_hr": 0 if power_outage else inflow_l_hr,
                "solids_pct": round(0.35 * min(2.0, flow_m), 2),
                "equipment_state": "MIXER STOPPED (0 RPM — NO FLOC)" if mixer_failed else ("SHORT-CIRCUIT SURGE" if is_overloaded else "180 RPM + 24 RPM PADDLES"),
                "is_faulted": mixer_failed,
                "is_overloaded": is_overloaded,
                "alert_note": "Zero shear mixing causes coagulant short-circuit & fine pin-floc washout!" if mixer_failed else ("HRT too short under surge; flocs shearing" if is_overloaded else "Optimal G-value gradient forming macro-flocs")
            },
            "sop_hint": "Gravity launder transfers flash-mixed effluent into the flocculator without pump shear so delicate flocs stay intact."
        },
        {
            "node_id": "clarifier_unit",
            "tag": "CLAR-01",
            "title": f"Primary Radial Clarifier & OCEMS ({plant.primary_treatment[:28]})",
            "stage": "Stage 4 • Solid-Liquid Gravity Separation",
            "status": "CRITICAL" if (clarifier_failed or is_overloaded) else ("WARNING" if (ocems_eval["anomalies"] or mixer_failed) else "HEALTHY"),
            "metrics": {
                "Clarified Overflow": f"{eff_flow_m3:,.0f} m³/day ({hydraulic_load_pct}% design)",
                "Underflow Intake → Out": f"{inflow_l_hr:,.0f} L/hr in → {0 if clarifier_failed else slurry_l_hr:,.0f} L/hr sludge",
                "OCEMS Integrity": f"{ocems_eval['ocems_integrity_score_pct']}% Mass-Balance",
                "Bridge Scraper": "0 RPM — TORQUE/POWER TRIP" if clarifier_failed else "0.06 RPM Bottom V-Plow"
            },
            "hover_telemetry": {
                "volume_held_l": clar_held_l,
                "design_capacity_l": clar_cap_l,
                "fill_pct": round((clar_held_l / max(1.0, clar_cap_l)) * 100.0, 1),
                "intake_l_hr": inflow_l_hr,
                "outtake_l_hr": 0 if clarifier_failed else round(inflow_l_hr, 0),
                "solids_pct": 1.8 if not clarifier_failed else 0.9,
                "equipment_state": "SCRAPER STOPPED (BLANKET RISE)" if clarifier_failed else ("WEIR WASH-OUT (>100% SOR)" if is_overloaded else ("PIN-FLOC TURBIDITY" if mixer_failed else "SCRAPER 0.06 RPM ACTIVE")),
                "is_faulted": clarifier_failed or mixer_failed,
                "is_overloaded": is_overloaded,
                "alert_note": "Surface overflow rate exceeded — sludge blanket escaping over V-notch weir!" if is_overloaded else ("Scraper halted; blanket turning septic" if clarifier_failed else "Clean supernatant settling")
            },
            "sop_hint": "Toggle X-Ray Cutaway in top bar to inspect submerged scraper blades sweeping settled sludge into the central underflow cone."
        },
        {
            "node_id": "thickener_pumps",
            "tag": "THICK-01",
            "title": "Gravity Sludge Thickener & Progressive Cavity Pumps",
            "stage": "Stage 5 • Pre-Dewatering Concentration",
            "status": "CRITICAL" if (thickener_failed or pipe_burst or press_failed) else ("WARNING" if is_overloaded else "HEALTHY"),
            "metrics": {
                "Feed → Thickened TS": "3.2% TS (Dilute)" if thickener_failed else "1.8% TS → 5.5% TS",
                "Intake / Outtake": f"{slurry_l_hr:,.0f} L/hr in → {0 if (thickener_failed or pipe_burst or press_failed) else thickened_l_hr:,.0f} L/hr out",
                "Transfer Pumps": "HALTED (PIPE RUPTURE)" if pipe_burst else ("OFFLINE" if thickener_failed else "Duty + Standby Screw Pumps"),
                "Conserved Solids": f"{eff_daily_ds_kg:,.0f} kg DS/day"
            },
            "hover_telemetry": {
                "volume_held_l": thick_held_l,
                "design_capacity_l": thick_cap_l,
                "fill_pct": round((thick_held_l / max(1.0, thick_cap_l)) * 100.0, 1),
                "intake_l_hr": slurry_l_hr,
                "outtake_l_hr": 0 if (thickener_failed or pipe_burst or press_failed) else thickened_l_hr,
                "solids_pct": 3.2 if thickener_failed else 5.5,
                "equipment_state": "HEADER RUPTURED — PUMP SHUTDOWN" if pipe_burst else ("RAKE TRIPPED" if thickener_failed else ("BACKING UP" if press_failed else "PICKET RAKE + SCREW PUMPS")),
                "is_faulted": thickener_failed or pipe_burst or press_failed,
                "is_overloaded": is_overloaded,
                "alert_note": "Sludge trapped in thickener because downstream line/press is halted!" if (pipe_burst or press_failed) else "Concentrating sludge 3x before press"
            },
            "sop_hint": "Picket-fence thickener cuts hydraulic volume by >60% before high-pressure mechanical dewatering."
        },
        {
            "node_id": "polymer_skid",
            "tag": "POLY-LIME",
            "title": "3-Chamber Polymer Make-Down & Hydrated Lime Silo",
            "stage": "Stage 6 • Conditioning & H₂S Stabilization",
            "status": "CRITICAL" if (polymer_failed or eff_ph < 6.5) else ("WARNING" if is_overloaded else "HEALTHY"),
            "metrics": {
                "Conditioning pH": f"{eff_ph:.1f}",
                "CPAM Dosing Rate": "0.0 L/hr — SKID FAULT" if polymer_failed else f"{poly_dose_l_hr:.1f} L/hr (5.2 kg/t DS)",
                "Sulfide Volatility": f"{keyframes[0]['disturbed_h2s_ppm']} ppm burst risk",
                "Alkali Silo": "POWER LOSS" if power_outage else "Hydrated Ca(OH)₂ Active"
            },
            "hover_telemetry": {
                "volume_held_l": poly_held_l,
                "design_capacity_l": poly_cap_l,
                "fill_pct": round((poly_held_l / max(1.0, poly_cap_l)) * 100.0, 1),
                "intake_l_hr": 0 if polymer_failed else poly_dose_l_hr,
                "outtake_l_hr": 0 if polymer_failed else poly_dose_l_hr,
                "solids_pct": 0.5,
                "equipment_state": "DOSING PUMPS TRIPPED (UNFLOCCULATED)" if polymer_failed else "3-CHAMBER AGING & DOSING ACTIVE",
                "is_faulted": polymer_failed or eff_ph < 6.5,
                "is_overloaded": is_overloaded,
                "alert_note": "No CPAM conditioning — filter cloths will blind within 20 minutes!" if polymer_failed else ("Dose lime to pH >= 8.5 to suppress H2S" if eff_ph < 6.8 else "Stoichiometric polymer aging stable")
            },
            "sop_hint": "Raising sludge pH >= 8.5 with hydrated lime converts >94% of volatile H2S(aq) into safe non-volatile HS- ions."
        },
        {
            "node_id": "dewatering_press",
            "tag": "PRESS-MEZZ",
            "title": f"Elevated Dewatering Mezzanine ({dominant_equip})",
            "stage": "Stage 7 • High-Pressure Cake Dewatering",
            "mesh_subtype": dewater_mesh_type,
            "status": "CRITICAL" if (press_failed or pipe_burst) else ("WARNING" if (eff_cake_ds < 26.0 or polymer_failed or mixer_failed or is_overloaded) else "HEALTHY"),
            "metrics": {
                "Achieved Cake Dryness": f"OFLLINE ({eff_cake_ds:.1f}%)" if press_failed else f"{eff_cake_ds:.1f}% DS",
                "Sludge In → Cake Out": f"{0 if (press_failed or pipe_burst) else thickened_l_hr:,.0f} L/hr in → {cake_l_hr:,.0f} kg/hr cake",
                "Filtrate Receiver": f"{eff_filtrate_m3_day:,.1f} m³/day to EQ-TANK",
                "Overhead Hoist": "3.0 Ton Maintenance Crane"
            },
            "hover_telemetry": {
                "volume_held_l": press_held_l,
                "design_capacity_l": press_cap_l,
                "fill_pct": round((press_held_l / max(1.0, press_cap_l)) * 100.0, 1),
                "intake_l_hr": 0 if (press_failed or pipe_burst) else thickened_l_hr,
                "outtake_l_hr": round(cake_l_hr + filtrate_l_hr, 0) if not press_failed else 0,
                "solids_pct": round(eff_cake_ds, 1),
                "equipment_state": "PRESS HYDRAULICS HALTED (0 KG/HR)" if press_failed else ("FEED STARVED (PIPE BURST)" if pipe_burst else ("SLOPPY WET CAKE" if eff_cake_ds < 22 else f"ACTIVE ({eff_cake_ds:.1f}% DS CAKE)")),
                "is_faulted": press_failed or pipe_burst,
                "is_overloaded": is_overloaded,
                "alert_note": "Press offline — thickener will spill if feed not diverted!" if press_failed else (f"Elevated deck safe above +{kf_flood_m if 'kf_flood_m' in locals() else flood_target_m:.2f}m flood" if flood_target_m >= 0.8 else "Belt conveyor discharging cake to sheds")
            },
            "sop_hint": "Elevated mezzanine lets pressed cakes drop by gravity through hoppers onto the troughed belt conveyor while filtrate drains below."
        },
        {
            "node_id": "valorisation_unit",
            "tag": "HTC-205C",
            "title": "Subcritical HTC Hydrochar & Rule 9 Valorisation",
            "stage": "Stage 8 • Circular Fuel & Carbon Credits",
            "status": "CRITICAL" if thermal_fire else ("WARNING" if press_failed else "HEALTHY"),
            "metrics": {
                "Pathway": circ_eval["recommended_circular_route"][:34],
                "Hydrochar Output": f"{circ_eval['htc_hydrochar_tons_yr']} t/yr (205°C)",
                "Avoided GHG": f"{circ_eval['avoided_tco2e_yr']} tCO₂e/yr",
                "India CCTS Value": f"₹{circ_eval['india_ccts_carbon_credit_inr_yr']:,.0f}/yr"
            },
            "hover_telemetry": {
                "volume_held_l": htc_held_l,
                "design_capacity_l": htc_cap_l,
                "fill_pct": round((htc_held_l / max(1.0, htc_cap_l)) * 100.0, 1),
                "intake_l_hr": cake_l_hr,
                "outtake_l_hr": round(cake_l_hr * 0.68, 0),
                "solids_pct": round(eff_cake_ds, 1),
                "equipment_state": "THERMAL RUNAWAY ALARM!" if thermal_fire else ("IDLE (NO CAKE FEED)" if press_failed else "205°C SUBCRITICAL CARBONIZATION"),
                "is_faulted": thermal_fire,
                "is_overloaded": False,
                "alert_note": "Isolate feed & activate deluge cooling immediately!" if thermal_fire else f"Generating ₹{circ_eval['india_ccts_carbon_credit_inr_yr']:,.0f}/yr India CCTS credits"
            },
            "sop_hint": "205°C Subcritical Hydrothermal Carbonization converts wet cake directly into coal-substitute hydrochar without thermal pre-drying."
        }
    ]

    # Build Structured Consequence Prediction ("What Will Happen") & Remediation ("How to Fix It")
    what_will_happen = list(scen.get("what_will_happen") or [])
    how_to_fix = list(scen.get("how_to_fix") or [])
    affected_units = [n["tag"] for n in equipment_nodes if n["status"] in ("CRITICAL", "WARNING")]

    if not what_will_happen:
        if is_overloaded:
            what_will_happen.append(
                f"Hydraulic inflow ({eff_flow_m3:,.0f} m³/day, {inflow_l_hr:,.0f} L/hr) exceeds plant design capacity "
                f"({design_flow_m3_day:,.0f} m³/day) by +{overload_excess_m3_day:,.0f} m³/day ({hydraulic_load_pct}% load), spilling rims on EQ-TANK & CLAR-01."
            )
            what_will_happen.append(
                f"Reduced clarifier hydraulic retention washes unsettled flocs over the V-notch weir while wet cake drops to {eff_cake_ds:.1f}% DS ({eff_daily_cake_kg:,.0f} kg/day)."
            )
        if flood_target_m >= 0.6:
            what_will_happen.append(
                f"Flood crest (+{flood_target_m:.2f} m) submerges INLET-01, pump skids, and weighbridge haulage; uncovered storage bays absorb rainwater causing {round(keyframes[3]['leachate_breach_risk']*100)}% leachate seepage risk."
            )
        if mixer_failed and not power_outage:
            what_will_happen.append(
                f"FM-FLOC flash mixer and flocculator stall at 0 RPM, preventing macro-floc bridging and raising solids carryover while press cake drops to {eff_cake_ds:.1f}% DS."
            )
        if polymer_failed and not power_outage:
            what_will_happen.append(
                f"Without CPAM conditioning ({poly_dose_l_hr:.1f} L/hr lost), fine colloidal sludge blinds filter cloths rapidly and cuts cake dryness to {eff_cake_ds:.1f}% DS."
            )
        if pipe_burst:
            what_will_happen.append(
                f"Thickener-to-mezzanine header rupture spills 5.5% TS slurry (~{thickened_l_hr:,.0f} L/hr) onto the apron and starves PRESS-MEZZ."
            )
        if power_outage:
            what_will_happen.append(
                f"Total MCC blackout stops all blowers, mixers, scrapers, and press hydraulics simultaneously; sump H₂S rises to {keyframes[3]['disturbed_h2s_ppm']} ppm at 72h."
            )
        if thermal_fire:
            what_will_happen.append("HTC reactor thermal excursion creates high-temperature gas plume risk around Stage 8 & adjacent sheds.")
        if not what_will_happen:
            what_will_happen.append(
                f"Steady-state mass balance holds at {hydraulic_load_pct}% hydraulic load ({inflow_l_hr:,.0f} L/hr), yielding {eff_cake_ds:.1f}% DS cake ({eff_daily_cake_kg:,.0f} kg/day)."
            )
            what_will_happen.append(
                f"Yard inventory projects {keyframes[3]['yard_utilization_pct']}% fill by +72h with peak sump H₂S at {keyframes[3]['disturbed_h2s_ppm']} ppm."
            )

    if not how_to_fix:
        if is_overloaded:
            how_to_fix.append(f"Open emergency storm/equalization bypass lagoon or throttle upstream production effluent by {round(max(10.0, 100.0 - 100.0/max(0.1, flow_m)*100.0), 0):.0f}% to stay <= {design_flow_m3_day:,.0f} m³/day.")
            how_to_fix.append(f"Bring standby decanter/screw press trains online, increase CPAM dose (+20%) via POLY-LIME skid, and pre-coat filter cloths with hydrated lime.")
        if mixer_failed and not power_outage:
            how_to_fix.append("Switch flow to standby paddle/recirculation pump, check VFD overload relay on FM-FLOC gearbox, and inject temporary inline static-mixer polymer downstream.")
        if polymer_failed and not power_outage:
            how_to_fix.append("Switch POLY-LIME skid to standby dosing pump, verify CPAM aging chamber level, and pause Filter Press feed until floc formation recovers.")
        if flood_target_m >= 0.6:
            how_to_fix.append("Engage storm sandbag bunds around CCR & THICK-01, isolate flooded ground electrical starters, and evacuate operators to elevated PRESS-MEZZ walkways.")
        if pipe_burst:
            how_to_fix.append("Close isolation valve at THICK-01 discharge immediately, stop screw pumps, flush spilled slurry into sump, and switch to standby header.")
        if power_outage:
            how_to_fix.append("Transfer essential sump ventilation blowers & clarifier scraper drive onto DG backup feeder within 10 minutes and enforce IDLH SCBA Lockout until purged.")
        if thermal_fire:
            how_to_fix.append("Trigger HTC feed isolation, engage chilled water deluge quench, and clear yard perimeter within 25 m.")
        if not how_to_fix:
            how_to_fix.append("Maintain Polymer Lab GBDT CPAM setpoint and monitor clarifier V-notch weir turbidity & HOWM Rule 8 bay holding age.")
            how_to_fix.append("Schedule Form 10 AFR dispatch when covered bay fill approaches 75% to protect monsoon headroom.")

    crit_cnt = sum(1 for n in equipment_nodes if n["status"] == "CRITICAL")
    warn_cnt = sum(1 for n in equipment_nodes if n["status"] == "WARNING")
    impact_severity = "CRITICAL" if crit_cnt > 0 or is_overloaded else ("WARNING" if warn_cnt > 0 else "HEALTHY")
    impact_headline = (
        f"CAPACITY EXCEEDED ({hydraulic_load_pct}% design load)" if is_overloaded
        else (f"{crit_cnt} Critical Unit Alert(s) Active" if crit_cnt > 0 else "Plant Operating Within Design Envelope")
    )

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
        "design_limits": {
            "design_flow_m3_day": design_flow_m3_day,
            "design_wet_sludge_kg_day": design_wet_sludge_kg_day,
            "effective_flow_m3_day": eff_flow_m3,
            "hydraulic_load_pct": hydraulic_load_pct,
            "sludge_load_pct": sludge_load_pct,
            "is_overloaded": is_overloaded,
            "overload_excess_m3_day": overload_excess_m3_day,
        },
        "impact_report": {
            "severity": impact_severity,
            "headline": impact_headline,
            "affected_units": affected_units,
            "what_will_happen": what_will_happen,
            "how_to_fix": how_to_fix,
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


def _parse_flow_multiplier(ql: str) -> float | None:
    """Extracts explicit flow/sludge scaling expressions such as '20% more sludge' or '300% intake'."""
    if not ql:
        return None
    if any(w in ql for w in ("triple", "3x", "three times")):
        return 3.0
    if any(w in ql for w in ("double", "2x", "twice")):
        return 2.0
    if "half" in ql or "50% less" in ql:
        return 0.5
    m_more = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:more|extra|increase|higher|overload|surge)", ql)
    if m_more:
        return round(max(0.3, min(5.0, 1.0 + float(m_more.group(1)) / 100.0)), 2)
    m_less = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:less|drop|lower|decrease|reduction)", ql)
    if m_less:
        return round(max(0.3, min(5.0, 1.0 - float(m_less.group(1)) / 100.0)), 2)
    m_of = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:of\s+(?:the\s+)?)?(?:sludge|intake|flow|load|capacity)", ql)
    if m_of:
        pct = float(m_of.group(1))
        if pct >= 115.0:
            return round(max(0.3, min(5.0, pct / 100.0)), 2)
    return None


def compile_nim_whatif_scenario(prompt_text: str, plant, db_models: dict) -> dict:
    q = (prompt_text or "").strip()
    sys_msg = (
        "You are the Physics Compiler for SLUDGEWISE 3D Industrial Digital Twin.\n"
        "Convert the user's wastewater/sludge scenario into realistic physical simulation modifiers and failure-mode predictions.\n"
        "ONLY set power_outage, pipe_burst, thermal_fire, mixer_failed, clarifier_failed, thickener_failed, press_failed, or polymer_failed to true if the user explicitly implies that failure; otherwise set them to false.\n"
        "Respond ONLY with valid JSON matching this schema:\n"
        '{"label": "short scenario title", '
        '"flow_mult": 0.3_to_5.0, '
        '"rain_intensity": 0.0_to_1.0, '
        '"flood_level_m": 0.0_to_2.2, '
        '"power_outage": true_or_false, '
        '"pipe_burst": true_or_false, '
        '"thermal_fire": true_or_false, '
        '"mixer_failed": true_or_false, '
        '"clarifier_failed": true_or_false, '
        '"thickener_failed": true_or_false, '
        '"press_failed": true_or_false, '
        '"polymer_failed": true_or_false, '
        '"ph_override": 4.8_to_9.5, '
        '"press_ds_delta": -12.0_to_12.0, '
        '"blower_on": true_or_false, '
        '"auto_dispatch_afr": true_or_false, '
        '"narrative": "2 concise sentences explaining physical chain reaction across the 10-stage ETP", '
        '"what_will_happen": ["consequence 1", "consequence 2", "consequence 3"], '
        '"how_to_fix": ["actionable engineering fix 1", "fix 2", "fix 3"]}'
    )
    nim_res = call_nim_chat(
        messages=[
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": q or "Simulate heavy textile dyeing shock load during monsoon rain"}
        ],
        models=TEXT_MODELS,
        max_tokens=560,
        temperature=0.2,
        timeout_s=13.0
    )

    parsed = extract_json_object(nim_res.get("text", "")) if nim_res.get("ok") else {}
    ql = q.lower()

    explicit_mult = _parse_flow_multiplier(ql)
    is_flood = any(w in ql for w in ("flood", "inundat", "submerg", "waterlog", "cyclone", "tsunami"))
    is_rain = is_flood or any(w in ql for w in ("rain", "monsoon", "storm", "downpour", "cloudburst", "leachate"))
    is_blackout = any(w in ql for w in ("blackout", "power cut", "power outage", "grid fail", "no power", "electricity fail"))
    is_burst = any(w in ql for w in ("burst", "rupture", "pipe leak", "broken pipe", "header fail", "pipe fail", "pipeline"))
    is_fire = any(w in ql for w in ("fire", "burn", "explosion", "thermal runaway", "overheat", "smoke", "catch fire"))
    is_mixer_fail = any(w in ql for w in ("mixer", "agitator", "flocculat", "paddle")) and any(w in ql for w in ("stop", "fail", "broke", "off", "trip", "not work", "jam"))
    is_clarifier_fail = any(w in ql for w in ("clarifier", "scraper", "rake")) and any(w in ql for w in ("stop", "fail", "broke", "off", "trip", "not work", "jam"))
    is_thickener_fail = "thickener" in ql and any(w in ql for w in ("stop", "fail", "broke", "off", "trip", "not work"))
    is_press_fail = any(w in ql for w in ("press", "centrifuge", "dewater")) and any(w in ql for w in ("stop", "fail", "broke", "off", "trip", "not work", "blind"))
    is_polymer_fail = any(w in ql for w in ("polymer", "cpam", "coagulant", "dosing")) and any(w in ql for w in ("stop", "fail", "empty", "broke", "off", "out"))
    is_acid = any(w in ql for w in ("acid", "h2s", "gas", "septic", "sump", "smell", "odour"))
    is_cure = any(w in ql for w in ("fix", "cure", "optim", "lime", "afr", "save", "clean"))
    is_surge = any(w in ql for w in ("double", "triple", "surge", "shock", "spike", "overload", "more sludge", "intake"))

    if not parsed:
        narr_parts = []
        if explicit_mult and explicit_mult >= 2.0:
            narr_parts.append(f"Massive {round(explicit_mult*100):.0f}% sludge intake overwhelms hydraulic retention across EQ-TANK, CLAR-01, and THICK-01.")
        elif explicit_mult and explicit_mult > 1.0:
            narr_parts.append(f"Sludge load increases to {round(explicit_mult*100):.0f}% baseline, elevating pump rates and compressed air demand across all stages.")
        if is_flood:
            narr_parts.append("Flash floodwater rises +1.65m across the plant apron, submerging ground pumps and weighbridge while elevated mezzanine remains dry.")
        if is_mixer_fail:
            narr_parts.append("FM-FLOC agitators trip to 0 RPM, preventing macro-floc bridging and increasing clarifier suspended solids carryover.")
        if is_blackout:
            narr_parts.append("MCC power blackout stops all blowers, mixers, scrapers, and press hydraulics simultaneously.")
        if is_burst:
            narr_parts.append("Overhead IS-2379 sludge header ruptures, spraying 5.5% TS slurry onto the yard apron.")
        if is_fire:
            narr_parts.append("HTC reactor thermal excursion triggers smoke plume; isolate feed immediately.")
        if not narr_parts:
            narr_parts.append(
                "Dynamic hydraulic & conditioning perturbation propagated from headworks clarifier to dewatering mezzanine and storage yard bunds."
            )
        parsed = {
            "label": f"Simulated: {q[:44] or 'Custom Plant Perturbation'}",
            "flow_mult": explicit_mult or (1.85 if is_flood else (1.65 if is_surge else 1.0)),
            "rain_intensity": 0.92 if is_rain else 0.0,
            "flood_level_m": 1.65 if is_flood else 0.0,
            "power_outage": is_blackout,
            "pipe_burst": is_burst,
            "thermal_fire": is_fire,
            "mixer_failed": is_mixer_fail,
            "clarifier_failed": is_clarifier_fail,
            "thickener_failed": is_thickener_fail,
            "press_failed": is_press_fail,
            "polymer_failed": is_polymer_fail,
            "ph_override": 8.5 if is_cure else (5.6 if is_acid else 6.8),
            "press_ds_delta": 8.0 if is_cure else (-8.0 if (is_flood or is_blackout or is_burst or (explicit_mult or 1.0) >= 2.0) else (-3.0 if is_surge else 0.0)),
            "blower_on": bool(is_cure) and (not is_blackout),
            "auto_dispatch_afr": bool(is_cure) and (not is_flood) and (not is_blackout),
            "narrative": " ".join(narr_parts)
        }

    # Physics Consistency Guard
    flow_val = explicit_mult if explicit_mult is not None else float(parsed.get("flow_mult") or 1.0)
    flow_val = float(max(0.3, min(5.0, flow_val)))

    flood_val = float(parsed.get("flood_level_m") or 0.0)
    if is_flood and flood_val < 1.2:
        flood_val = 1.65
    elif not is_flood:
        flood_val = 0.0

    rain_val = float(parsed.get("rain_intensity") or 0.0)
    if is_flood and rain_val < 0.75:
        rain_val = 0.90
    elif not is_rain:
        rain_val = 0.0

    blackout_val = is_blackout or (
        bool(parsed.get("power_outage", False))
        and any(w in ql for w in ("power", "grid", "electric", "blackout", "outage"))
    )
    burst_val = is_burst or (
        bool(parsed.get("pipe_burst", False))
        and any(w in ql for w in ("pipe", "burst", "rupture", "leak", "line", "header", "hose"))
    )
    fire_val = is_fire or (
        bool(parsed.get("thermal_fire", False))
        and any(w in ql for w in ("fire", "burn", "smoke", "flame", "explod", "heat", "htc"))
    )
    mixer_val = is_mixer_fail or (bool(parsed.get("mixer_failed", False)) and any(w in ql for w in ("mixer", "agitator", "floc")))
    clar_val = is_clarifier_fail or (bool(parsed.get("clarifier_failed", False)) and any(w in ql for w in ("clarifier", "scraper")))
    thick_val = is_thickener_fail or (bool(parsed.get("thickener_failed", False)) and "thickener" in ql)
    press_val = is_press_fail or (bool(parsed.get("press_failed", False)) and any(w in ql for w in ("press", "centrifuge", "dewater")))
    poly_val = is_polymer_fail or (bool(parsed.get("polymer_failed", False)) and any(w in ql for w in ("polymer", "cpam", "coagulant", "dosing")))

    raw_what = parsed.get("what_will_happen")
    raw_fix = parsed.get("how_to_fix")

    mods = {
        "key": "custom_nim",
        "label": str(parsed.get("label") or f"NIM Simulation: {q[:38]}"),
        "badge": "NIM Simulation",
        "flow_mult": flow_val,
        "rain_intensity": float(max(0.0, min(1.0, rain_val))),
        "flood_level_m": float(max(0.0, min(2.4, flood_val))),
        "power_outage": blackout_val,
        "pipe_burst": burst_val,
        "thermal_fire": fire_val,
        "mixer_failed": mixer_val,
        "clarifier_failed": clar_val,
        "thickener_failed": thick_val,
        "press_failed": press_val,
        "polymer_failed": poly_val,
        "ph_override": float(max(4.8, min(9.5, float(parsed.get("ph_override", 6.9))))),
        "press_ds_delta": float(max(-12.0, min(12.0, float(parsed.get("press_ds_delta", 0.0))))),
        "blower_on": bool(parsed.get("blower_on", False)) and (not blackout_val),
        "auto_dispatch_afr": bool(parsed.get("auto_dispatch_afr", False)) and (not blackout_val) and (flood_val < 1.0),
        "narrative": str(parsed.get("narrative") or "Custom NVIDIA NIM physical simulation active."),
        "what_will_happen": [str(x) for x in raw_what[:4]] if isinstance(raw_what, list) and raw_what else None,
        "how_to_fix": [str(x) for x in raw_fix[:4]] if isinstance(raw_fix, list) and raw_fix else None,
        "nim_model": nim_res.get("model") or "physics-compiler-fallback",
        "nim_latency_ms": nim_res.get("latency_ms", 15),
        "nim_live": bool(nim_res.get("ok"))
    }

    return build_verified_3d_twin_state(plant, db_models, scenario_key="live_bau", custom_mods=mods)
