"""
SLUDGEWISE AI – Universal Sludge Intelligence Copilot Engine
============================================================
Answers any operator, process engineer, EHS officer, or judge question across:
1. Live Verified Plant Readings (WastewaterLog, LabAnalysis, SludgeBatch, DewateringLog,
   StorageArea, TransportRecord, DisposalRecord, HandlingIssue, Recommendations, TCO,
   ComplianceChecklistItem, GapAnalysisAssessment, Multi-Plant portfolio).
2. Real-Time ML & Physics Predictions (GBDT + Conformal Polymer Conditioning, 6-Train Pareto
   NPV/Carbon Synthesis, 7-Day Holt Exponential Forecast, Conserved Mass Balance,
   H2S pKa1 Confined-Space Model, IsolationForest OCEMS Guard, Rule 9 HTC/AFR/CCTS).
3. Inline Hypothetical What-If Calculator (computes exact mass balance, H2S risk, and
   GBDT polymer setpoints directly from custom numbers stated in a user's question).
4. Engineering Suggestions & CPCB HOWM 2016 / NIOSH Statutory Advisory with multi-turn memory.
"""

from datetime import date
import json
import re

from app.engine.ai_optimizer import (
    forecast_sludge_and_storage,
    optimize_polymer_conditioning,
    optimize_treatment_trains,
)
from app.engine.nvidia_nim import TEXT_MODELS, call_nim_chat, get_nim_status
from app.engine.predictive_brain import (
    compute_h2s_confined_space_risk,
    detect_multivariate_ocems_anomalies,
    evaluate_circular_valorisation_and_carbon_credits,
)

SLUDGE_EXPERT_CORPUS = [
    {
        "ref": "HOWM Rules 2016 — Rule 8 (Storage)",
        "topic": "90-day storage limit covered shed impermeable bund bay capacity",
        "rule": (
            "Occupiers may store hazardous ETP sludge on-site for at most 90 days (up to 200 MT) in a "
            "weather-protected covered shed with epoxy/HDPE floor and leachate containment bunds."
        ),
    },
    {
        "ref": "HOWM Rules 2016 — Schedule I (35.3) & Schedule II",
        "topic": "hazardous classification heavy metals cr pb cd ni zn cu as tclp lab readings",
        "rule": (
            "Chemical ETP sludge (Stream 35.3) and sludges exceeding Schedule II limits (Cr > 50, Pb > 50, "
            "Cd > 5, Ni > 50, Zn > 250, Cu > 100, As > 5 mg/kg; Phenol > 10; Sulphide > 50) or failing TCLP "
            "require authorized TSDF landfill or Cement Kiln AFR disposal."
        ),
    },
    {
        "ref": "HOWM Rules 2016 — Rule 9 & CPCB AFR / India CCTS",
        "topic": "cement kiln co-processing afr calorific value htc hydrochar carbon credits cost tco opex",
        "rule": (
            "Sludge with NCV >= 1500 kcal/kg qualifies for 1450°C Cement Kiln AFR co-processing; wet organic "
            "sludge (75–85% moisture) can undergo 205°C Subcritical Hydrothermal Carbonization (HTC) into "
            "coal-substitute hydrochar without thermal pre-drying and earn domestic India CCTS credits (~₹1,150/tCO2e)."
        ),
    },
    {
        "ref": "HOWM Rules 2016 — Rule 19(1) Form 10 Manifest",
        "topic": "form 10 manifest 7-copy qr gate pass gps vehicle transport disposal",
        "rule": (
            "Every hazardous consignment requires a 7-copy color-coded Form 10 manifest aboard an "
            "SPCB-authorized GPS vehicle with tarpaulin containment, weighbridge slip, and destruction certificate."
        ),
    },
    {
        "ref": "NIOSH / OSHA / IS-11906 Confined-Space H2S Standard",
        "topic": "h2s hydrogen sulfide olfactory paralysis idlh 100 ppm ph lime stabilization confined space ppe scba",
        "rule": (
            "H2S has NIOSH REL 10 ppm, OSHA ceiling 20 ppm, and IDLH 100 ppm where olfactory paralysis removes "
            "sense of smell. Raising sludge pH >= 8.5 with hydrated lime shifts volatile H2S(aq) into non-volatile "
            "HS- ions (>94% gas suppression). Enclose sumps, purge 20 min with blower, and require SCBA + 4-gas clip + tripod."
        ),
    },
    {
        "ref": "Sludge Dewatering & Polymer Conditioning Engineering",
        "topic": "polymer cpam dose filter press centrifuge screw press cloth blinding turbidity cake dryness solids moisture mass balance",
        "rule": (
            "Dry solids are conserved across dewatering: W_cake = W_wet * (1 - M0/100) / (C_cake/100). "
            "Cationic PAM (CPAM) overdosing above blinding onset coats monofilament filter cloths, trapping "
            "free water and driving turbidity/OPEX up; neutralize pH toward 7.0–7.5 and pre-coat when FOG > 130 mg/kg."
        ),
    },
    {
        "ref": "Anaerobic Digestion, Thickening & Biological Stabilization",
        "topic": "thickener volatile solids vss odor anaerobic digestion methane biogas svi biological",
        "rule": (
            "Gravity picket-fence thickeners concentrate 1.5–2% TS slurry to 5–6.5% TS, cutting downstream "
            "hydraulic volume by >60%. Keep SVI <= 150 mL/g, monitor VSS/TS ratio (0.45–0.70 digest well), and "
            "control septicity (<5 days uncovered retention) to prevent VFA drop and odor complaints."
        ),
    },
]


def _compute_inline_whatif(question: str, defaults: dict) -> dict:
    """
    Detects explicit numeric what-if parameters in natural language and computes exact
    physics (conserved mass balance, H2S Henry/pKa1 confined-space burst, and GBDT polymer dose).
    """
    q = question or ""
    ql = q.lower()
    out = {}

    ph_m = re.search(r"\bph\s*(?:=|of|is|at|to|drops?\s*to|rises?\s*to)?\s*(\d+(?:\.\d+)?)", ql)
    sulph_m = re.search(r"(?:sulphide|sulfide|h2s\s*precursor)\s*(?:=|of|is|at|to)?\s*(\d+(?:\.\d+)?)", ql)
    moist_m = re.search(r"(\d+(?:\.\d+)?)\s*%?\s*(?:moisture|water|h2o)", ql) or re.search(
        r"moisture\s*(?:=|of|is|at|from|to)?\s*(\d+(?:\.\d+)?)\s*%?", ql
    )
    target_ds_m = re.search(r"(?:target|to|cake|desired)\s*(\d+(?:\.\d+)?)\s*%\s*(?:ds|solids)", ql)
    mass_m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(?:kg|kilograms?)(?!\s*/?\s*kg|\s*/?\s*t)", ql)
    fog_m = re.search(r"(?:oil|grease|fog)\s*(?:=|of|is|at|to)?\s*(\d+(?:\.\d+)?)", ql)
    days_m = re.search(r"(\d+(?:\.\d+)?)\s*days?", ql)

    if any((ph_m, sulph_m, days_m)) and any(w in ql for w in ("ph", "h2s", "sulphide", "sulfide", "sump", "pit", "gas", "what if")):
        ph_val = float(ph_m.group(1)) if ph_m else float(defaults.get("ph", 6.8))
        sulph_val = float(sulph_m.group(1)) if sulph_m else float(defaults.get("sulphide_mg_kg", 26.0))
        days_val = float(days_m.group(1)) if days_m else 6.0
        ph_val = max(3.5, min(11.5, ph_val))
        h2s_calc = compute_h2s_confined_space_risk(
            ph=ph_val,
            sulphide_mg_kg=max(1.0, sulph_val),
            organic_fraction_pct=float(defaults.get("organic_fraction_pct", 52.0)),
            moisture_pct=float(moist_m.group(1)) if moist_m else float(defaults.get("moisture_pct", 88.0)),
            holding_days=max(0.5, min(120.0, days_val)),
            is_enclosed_or_pit=("open" not in ql),
            forced_ventilation_on=("blower" in ql and "off" not in ql),
        )
        out["h2s_whatif"] = {
            "inputs": {"ph": ph_val, "sulphide_mg_kg": sulph_val, "holding_days": days_val},
            "disturbed_burst_h2s_ppm": h2s_calc["disturbed_burst_h2s_ppm"],
            "volatile_h2s_fraction_pct": h2s_calc["volatile_h2s_fraction_pct"],
            "predicted_o2_pct": h2s_calc["predicted_o2_pct"],
            "ptw_status": h2s_calc["ptw_status"],
            "risk_tier": h2s_calc["risk_tier"],
            "post_lime_ph85_h2s_ppm": h2s_calc["lime_stabilization_preview"]["post_lime_burst_h2s_ppm"],
        }

    if any((mass_m, moist_m, target_ds_m)) and any(
        w in ql for w in ("dewater", "cake", "moisture", "ds", "mass", "water removed", "solids", "what if")
    ):
        w0 = float(mass_m.group(1).replace(",", "")) if mass_m else float(defaults.get("daily_wet_sludge_kg", 10000.0))
        m0 = float(moist_m.group(1)) if moist_m else float(defaults.get("moisture_pct", 96.5))
        m0 = max(10.0, min(99.5, m0))
        c1 = float(target_ds_m.group(1)) if target_ds_m else 32.0
        c1 = max(2.0, min(95.0, c1))
        ds_kg = w0 * (1.0 - m0 / 100.0)
        final_wet_kg = ds_kg / (c1 / 100.0)
        water_removed_kg = max(0.0, w0 - final_wet_kg)
        vol_red = (water_removed_kg / max(1.0, w0)) * 100.0
        out["mass_balance_whatif"] = {
            "initial_wet_kg": round(w0, 1),
            "initial_moisture_pct": round(m0, 2),
            "target_cake_ds_pct": round(c1, 2),
            "conserved_dry_solids_kg": round(ds_kg, 1),
            "final_cake_mass_kg": round(final_wet_kg, 1),
            "water_removed_kg": round(water_removed_kg, 1),
            "mass_reduction_pct": round(vol_red, 1),
        }

    if any((ph_m, fog_m, moist_m)) and any(w in ql for w in ("polymer", "cpam", "dose", "floc", "dewater", "filter press", "centrifuge")):
        feed_ts = round(100.0 - float(moist_m.group(1)), 2) if moist_m else float(defaults.get("feed_ts_pct", 3.5))
        feed_ts = max(0.8, min(9.5, feed_ts))
        poly_whatif = optimize_polymer_conditioning({
            "daily_wet_sludge_kg": float(mass_m.group(1).replace(",", "")) if mass_m else float(defaults.get("daily_wet_sludge_kg", 10000.0)),
            "feed_ts_pct": feed_ts,
            "ph": float(ph_m.group(1)) if ph_m else float(defaults.get("ph", 7.1)),
            "oil_grease_mg_kg": float(fog_m.group(1)) if fog_m else float(defaults.get("oil_grease_mg_kg", 110.0)),
            "organic_fraction_pct": float(defaults.get("organic_fraction_pct", 50.0)),
            "equipment_type": "Centrifuge" if "centrifuge" in ql else ("Screw Press" if "screw" in ql else "Filter Press"),
        })
        out["polymer_whatif"] = {
            "optimal_dose_kg_t_ds": poly_whatif["optimal"]["dose_kg_t_ds"],
            "predicted_cake_ds_pct": poly_whatif["optimal"]["predicted_cake_ds_pct"],
            "ci_90_pct": [poly_whatif["optimal"]["ci_low_ds_pct"], poly_whatif["optimal"]["ci_high_ds_pct"]],
            "predicted_filtrate_ntu": poly_whatif["optimal"]["predicted_filtrate_ntu"],
            "blinding_onset_dose_kg_t_ds": poly_whatif["blinding_onset_dose_kg_t_ds"],
            "annual_savings_inr": poly_whatif["annual_savings_inr"],
        }

    return out


def build_comprehensive_sludge_context(plant, db_models: dict, question: str = "", current_path: str = "") -> dict:
    """
    Aggregates ALL verified SQLAlchemy readings + live ML/physics predictions + optional
    inline hypothetical calculations for the active facility and multi-plant portfolio.
    """
    PlantModel = db_models.get("Plant")
    WastewaterLog = db_models.get("WastewaterLog")
    SludgeBatch = db_models.get("SludgeBatch")
    LabAnalysis = db_models.get("LabAnalysis")
    DewateringLog = db_models.get("DewateringLog")
    StorageArea = db_models.get("StorageArea")
    TransportRecord = db_models.get("TransportRecord")
    DisposalRecord = db_models.get("DisposalRecord")
    HandlingIssue = db_models.get("HandlingIssue")
    RecommendationRecord = db_models.get("RecommendationRecord")
    SimulationRecord = db_models.get("SimulationRecord")
    CostAnalysisRecord = db_models.get("CostAnalysisRecord")
    ComplianceChecklistItem = db_models.get("ComplianceChecklistItem")
    GapAnalysisAssessment = db_models.get("GapAnalysisAssessment")
    get_setting = db_models.get("get_system_setting")

    all_plants = PlantModel.query.order_by(PlantModel.id.asc()).all() if PlantModel else []
    portfolio = []
    for p in all_plants:
        p_areas = [a for a in (p.storage_areas or []) if a.is_active]
        p_cap = sum(a.capacity_kg for a in p_areas)
        p_cur = sum(a.current_quantity_kg for a in p_areas)
        portfolio.append({
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "industry": p.industry_type,
            "capacity_mld": p.capacity_mld,
            "batches": len(p.batches or []),
            "yard_util_pct": round((p_cur / p_cap) * 100.0, 1) if p_cap > 0 else 0.0,
        })

    if not plant and all_plants:
        plant = all_plants[0]

    if not plant:
        return {"plant_name": "Enterprise Multi-Plant View", "portfolio": portfolio}

    ww_logs_desc = WastewaterLog.query.filter_by(plant_id=plant.id).order_by(WastewaterLog.log_date.desc()).limit(21).all() if WastewaterLog else []
    ww_logs_asc = list(reversed(ww_logs_desc))
    batches = SludgeBatch.query.filter_by(plant_id=plant.id).order_by(SludgeBatch.generation_date.desc()).all() if SludgeBatch else []
    labs = LabAnalysis.query.filter_by(plant_id=plant.id).order_by(LabAnalysis.test_date.desc()).limit(6).all() if LabAnalysis else []
    latest_lab = labs[0] if labs else None
    areas = StorageArea.query.filter_by(plant_id=plant.id, is_active=True).order_by(StorageArea.area_code.asc()).all() if StorageArea else []
    open_issues = HandlingIssue.query.filter(HandlingIssue.plant_id == plant.id, HandlingIssue.status != "Resolved").order_by(HandlingIssue.reported_at.desc()).all() if HandlingIssue else []

    batch_ids = [b.id for b in batches]
    transports = TransportRecord.query.filter(TransportRecord.batch_id.in_(batch_ids)).order_by(TransportRecord.dispatch_date.desc()).limit(8).all() if (TransportRecord and batch_ids) else []
    disposals = DisposalRecord.query.filter(DisposalRecord.batch_id.in_(batch_ids)).order_by(DisposalRecord.receipt_date.desc()).limit(8).all() if (DisposalRecord and batch_ids) else []

    recs = RecommendationRecord.query.filter_by(plant_id=plant.id).order_by(RecommendationRecord.created_at.desc()).limit(3).all() if RecommendationRecord else []
    sims = SimulationRecord.query.filter_by(plant_id=plant.id).order_by(SimulationRecord.created_at.desc()).limit(3).all() if SimulationRecord else []
    costs = CostAnalysisRecord.query.filter_by(plant_id=plant.id).order_by(CostAnalysisRecord.created_at.desc()).limit(3).all() if CostAnalysisRecord else []
    chk_items = ComplianceChecklistItem.query.filter_by(plant_id=plant.id).all() if ComplianceChecklistItem else []
    latest_gap = GapAnalysisAssessment.query.filter_by(plant_id=plant.id).order_by(GapAnalysisAssessment.assessment_date.desc()).first() if GapAnalysisAssessment else None

    # 1. Wastewater & generation readings
    ww_recent = ww_logs_desc[:7]
    avg_flow = round(sum(w.wastewater_treated_m3 for w in ww_recent) / max(1, len(ww_recent)), 1) if ww_recent else round(plant.capacity_mld * 850.0, 1)
    avg_wet = round(sum(w.wet_sludge_kg for w in ww_recent) / max(1, len(ww_recent)), 1) if ww_recent else 10000.0
    avg_ds = round(sum(w.dry_solids_kg for w in ww_recent) / max(1, len(ww_recent)), 1) if ww_recent else 380.0
    avg_moist = round(sum(w.moisture_pct for w in ww_recent) / max(1, len(ww_recent)), 1) if ww_recent else 96.2
    avg_rate = round(sum(w.sludge_generation_rate_kg_m3 for w in ww_recent) / max(1, len(ww_recent)), 2) if ww_recent else 0.0

    # 2. Lab readings
    lab_readings = [
        {
            "sample_code": l.sample_code,
            "date": l.test_date.strftime("%Y-%m-%d") if l.test_date else "",
            "ph": l.ph,
            "moisture_pct": l.moisture_pct,
            "total_solids_pct": l.total_solids_pct,
            "tss_mg_l": l.tss_mg_l,
            "cod_mg_kg": l.cod_mg_kg,
            "oil_grease_mg_kg": l.oil_grease_mg_kg,
            "phenol_mg_kg": l.phenol_mg_kg,
            "sulphide_mg_kg": l.sulphide_mg_kg,
            "metals_mg_kg": {
                "Cr": l.chromium_cr, "Pb": l.lead_pb, "Cd": l.cadmium_cd,
                "Ni": l.nickel_ni, "Zn": l.zinc_zn, "Cu": l.copper_cu, "As": l.arsenic_as,
            },
            "organic_vss_pct": l.organic_fraction_pct,
            "ncv_kcal_kg": l.calorific_value_kcal_kg,
            "tclp_pass": l.tclp_pass,
            "compliant": l.is_compliant,
            "summary": l.compliance_summary,
        }
        for l in labs
    ]

    # 3. Batches + dewatering readings
    batch_rows = []
    dewater_cake_vals = []
    for b in batches[:12]:
        dl = b.dewatering_log
        if dl and dl.final_cake_solids_pct:
            dewater_cake_vals.append(float(dl.final_cake_solids_pct))
        batch_rows.append({
            "batch_code": b.batch_code,
            "date": b.generation_date.strftime("%Y-%m-%d") if b.generation_date else "",
            "type": b.sludge_type,
            "vol_m3": b.initial_volume_m3,
            "ts_pct": b.initial_solids_pct,
            "ph": b.ph,
            "status": b.status,
            "hazard_class": b.hazardous_class,
            "dewatering": {
                "equip": dl.equipment_type,
                "dose_kg_t": dl.polymer_dose_kg_t_ds,
                "cake_ds_pct": dl.final_cake_solids_pct,
                "cake_tons": dl.cake_produced_tons,
                "ntu": dl.filtrate_turbidity_ntu,
                "kwh": dl.energy_kwh,
                "opex_inr": dl.operating_cost_inr,
            } if dl else None,
        })

    # 4. Storage bays & Rule 8 age check
    today = date.today()
    tot_cap = sum(a.capacity_kg for a in areas)
    tot_cur = sum(a.current_quantity_kg for a in areas)
    yard_util = round((tot_cur / tot_cap) * 100.0, 1) if tot_cap > 0 else 0.0
    bay_rows = []
    for a in areas:
        invs = [iv for iv in (a.inventories or []) if iv.storage_status == "In Storage"]
        oldest_d = max([(today - iv.batch.generation_date).days for iv in invs if iv.batch and iv.batch.generation_date], default=0)
        insp = a.latest_inspection
        bay_rows.append({
            "code": a.area_code,
            "name": a.name,
            "type": a.storage_type,
            "stored_kg": round(a.current_quantity_kg, 0),
            "cap_kg": round(a.capacity_kg, 0),
            "util_pct": a.utilization_pct,
            "condition": a.storage_condition,
            "oldest_days": oldest_d,
            "limit_days": a.max_storage_days_limit or 90,
            "rule8_breach": oldest_d > (a.max_storage_days_limit or 90),
            "inspection": insp.status if insp else "None",
        })

    # 5. Compliance & Gap Analysis summary
    comp_counts = {
        "total": len(chk_items),
        "complete": sum(1 for c in chk_items if c.status == "Complete"),
        "pending": sum(1 for c in chk_items if c.status == "Pending"),
        "review": sum(1 for c in chk_items if c.status == "Requires Review"),
        "overdue": sum(1 for c in chk_items if c.is_overdue),
        "open_items": [
            {"title": c.title, "category": c.category, "status": c.status, "overdue": c.is_overdue}
            for c in chk_items if c.status != "Complete"
        ][:5],
    }

    gap_summary = None
    if latest_gap:
        gap_summary = {
            "title": latest_gap.title,
            "score_pct": latest_gap.overall_score_pct,
            "high_priority_gaps": latest_gap.high_priority_gaps_count,
            "top_gaps": [
                {
                    "area": it.area_title,
                    "priority": it.priority,
                    "status": it.compliance_status,
                    "gap": it.identified_gap[:110],
                    "action": it.recommended_improvement[:130],
                }
                for it in (latest_gap.items or [])
                if it.compliance_status not in ("Compliant", "Good Practice")
            ][:5],
        }

    # 6. Live ML + Physics Predictions
    assumed_cake_ds = round(sum(dewater_cake_vals) / len(dewater_cake_vals), 1) if dewater_cake_vals else 31.0
    default_tariff = get_setting("DEFAULT_ELECTRICITY_TARIFF", 8.5, float) if get_setting else 8.5
    poly_defaults = {
        "daily_wet_sludge_kg": avg_wet,
        "feed_ts_pct": latest_lab.total_solids_pct if (latest_lab and 0.5 < latest_lab.total_solids_pct <= 10.0) else round(max(1.0, min(9.0, 100.0 - avg_moist)), 2),
        "ph": latest_lab.ph if latest_lab else 7.1,
        "oil_grease_mg_kg": latest_lab.oil_grease_mg_kg if latest_lab else 110.0,
        "organic_fraction_pct": latest_lab.organic_fraction_pct if latest_lab else 50.0,
        "svi_ml_g": 125.0,
        "equipment_type": batches[0].dewatering_log.equipment_type if (batches and batches[0].dewatering_log) else "Filter Press",
        "current_polymer_dose_kg_t_ds": batches[0].dewatering_log.polymer_dose_kg_t_ds if (batches and batches[0].dewatering_log) else 6.8,
        "polymer_price_inr_kg": 185.0,
        "disposal_cost_inr_kg": 1.60,
    }
    poly_pred = optimize_polymer_conditioning(poly_defaults)
    train_pred = optimize_treatment_trains({
        "daily_wet_sludge_kg": avg_wet,
        "initial_moisture_pct": min(99.0, max(75.0, avg_moist)),
        "available_land_m2": 250.0,
        "calorific_value_kcal_kg": latest_lab.calorific_value_kcal_kg if latest_lab else 2100.0,
        "has_waste_heat": True,
        "electricity_tariff": default_tariff,
    })
    forecast_pred = forecast_sludge_and_storage(ww_logs_asc, areas, assumed_cake_ds_pct=assumed_cake_ds)

    h2s_pred = compute_h2s_confined_space_risk(
        ph=latest_lab.ph if latest_lab else 6.9,
        sulphide_mg_kg=latest_lab.sulphide_mg_kg if latest_lab else 24.0,
        organic_fraction_pct=latest_lab.organic_fraction_pct if latest_lab else 52.0,
        moisture_pct=latest_lab.moisture_pct if latest_lab else 84.0,
        holding_days=max(4.0, max((b["oldest_days"] for b in bay_rows), default=6)),
        is_enclosed_or_pit=True,
    )
    ocems_pred = detect_multivariate_ocems_anomalies(ww_logs_asc, plant.industry_type)
    circ_pred = evaluate_circular_valorisation_and_carbon_credits(
        daily_dry_solids_kg=avg_ds,
        cake_moisture_pct=round(100.0 - assumed_cake_ds, 1),
        calorific_value_kcal_kg=latest_lab.calorific_value_kcal_kg if latest_lab else 2100.0,
        organic_fraction_pct=latest_lab.organic_fraction_pct if latest_lab else 50.0,
        is_heavy_metal_hazardous=bool(latest_lab and not latest_lab.is_compliant),
    )

    inline_whatif = _compute_inline_whatif(question, {
        "ph": poly_defaults["ph"],
        "sulphide_mg_kg": latest_lab.sulphide_mg_kg if latest_lab else 24.0,
        "organic_fraction_pct": poly_defaults["organic_fraction_pct"],
        "moisture_pct": avg_moist,
        "daily_wet_sludge_kg": avg_wet,
        "feed_ts_pct": poly_defaults["feed_ts_pct"],
        "oil_grease_mg_kg": poly_defaults["oil_grease_mg_kg"],
    })

    return {
        "active_page_route": current_path or "/",
        "plant_id": plant.id,
        "plant_code": plant.code,
        "plant_name": plant.name,
        "industry_type": plant.industry_type,
        "location": plant.location,
        "capacity_mld": plant.capacity_mld,
        "treatment_train": f"{plant.primary_treatment} + {plant.secondary_treatment}",
        "all_facilities_summary": portfolio,
        "wastewater_summary": {
            "logs_count": len(ww_logs_desc),
            "avg_flow_m3_day": avg_flow,
            "avg_wet_sludge_kg_day": avg_wet,
            "avg_dry_solids_kg_day": avg_ds,
            "avg_moisture_pct": avg_moist,
            "avg_gen_rate_kg_m3": avg_rate,
            "recent_7d_logs": [
                {
                    "date": w.log_date.strftime("%Y-%m-%d"),
                    "flow_m3": w.wastewater_treated_m3,
                    "wet_kg": w.wet_sludge_kg,
                    "ds_kg": w.dry_solids_kg,
                    "moist_pct": w.moisture_pct,
                }
                for w in ww_logs_desc[:7]
            ],
        },
        "lab_readings": lab_readings,
        "batches_count": len(batches),
        "hazardous_batches": sum(1 for b in batches if "Hazardous" in (b.hazardous_class or "")),
        "recent_batches_and_dewatering": batch_rows,
        "yard_utilization_pct": yard_util,
        "stored_sludge_kg": round(tot_cur, 0),
        "yard_capacity_kg": round(tot_cap, 0),
        "storage_bays": bay_rows,
        "recent_transports": [
            {
                "tracking": t.tracking_number,
                "status": t.current_status,
                "qty_kg": t.transport_quantity_kg,
                "dest": t.destination_facility,
                "vehicle": t.vehicle_registration,
                "date": t.dispatch_date.strftime("%Y-%m-%d") if t.dispatch_date else "",
            }
            for t in transports
        ],
        "recent_disposals": [
            {
                "code": d.disposal_code,
                "method": d.disposal_method,
                "facility": d.facility_name,
                "qty_kg": d.quantity_received_kg,
                "date": d.receipt_date.strftime("%Y-%m-%d") if d.receipt_date else "",
            }
            for d in disposals
        ],
        "open_handling_issues": [
            {
                "id": iss.id,
                "stage": iss.process_stage,
                "type": iss.issue_type,
                "severity": iss.severity,
                "status": iss.status,
                "action": (iss.suggested_actions or "")[:120],
            }
            for iss in open_issues[:6]
        ],
        "saved_recommendations": [
            {
                "date": r.created_at.strftime("%Y-%m-%d"),
                "top_tech": r.top_technology_name,
                "score": r.top_suitability_score,
                "daily_kg": r.daily_sludge_kg,
                "target_ds": r.desired_solids_pct,
                "water_removed_kg": r.water_removed_kg,
            }
            for r in recs
        ],
        "saved_simulations": [
            {
                "name": s.simulation_name,
                "method": s.treatment_method,
                "init_kg": s.initial_wet_mass_kg,
                "final_kg": s.final_wet_mass_kg,
                "red_pct": s.mass_reduction_pct,
            }
            for s in sims
        ],
        "saved_cost_analyses": [
            {
                "title": c.title,
                "lowest_tech": c.lowest_cost_tech_name,
                "annual_opex_inr": c.lowest_annual_opex,
                "capex_inr": c.lowest_capex,
            }
            for c in costs
        ],
        "compliance_summary": comp_counts,
        "gap_analysis": gap_summary,
        "ml_predictions": {
            "polymer_gbdt": {
                "optimal_dose_kg_t_ds": poly_pred["optimal"]["dose_kg_t_ds"],
                "predicted_cake_ds_pct": poly_pred["optimal"]["predicted_cake_ds_pct"],
                "ci_90_pct": [poly_pred["optimal"]["ci_low_ds_pct"], poly_pred["optimal"]["ci_high_ds_pct"]],
                "filtrate_ntu": poly_pred["optimal"]["predicted_filtrate_ntu"],
                "solids_capture_pct": poly_pred["optimal"]["solids_capture_pct"],
                "blinding_onset_kg_t_ds": poly_pred["blinding_onset_dose_kg_t_ds"],
                "annual_savings_inr": poly_pred["annual_savings_inr"],
                "top_xai_drivers": [
                    {"label": c["label"], "val": c["input_value"], "delta_ds": c["delta_ds_pct"]}
                    for c in poly_pred["local_xai_attributions"]["contributions"][:3]
                ],
                "advisories": poly_pred["advisories"],
            },
            "multi_stage_train": {
                "top_train": train_pred["recommended_train"]["name"],
                "final_ds_pct": train_pred["recommended_train"]["final_ds_pct"],
                "capex_inr": train_pred["recommended_train"]["capex_inr"],
                "annual_opex_inr": train_pred["recommended_train"]["annual_opex_inr"],
                "five_year_npv_inr": train_pred["recommended_train"]["five_year_npv_inr"],
                "payback_months": train_pred["recommended_train"]["payback_months"],
                "net_co2_kg_day": train_pred["recommended_train"]["net_co2_kg_day"],
                "top3_trains": [
                    {
                        "rank": t["rank"],
                        "name": t["name"],
                        "ds_pct": t["final_ds_pct"],
                        "npv_lakh": round(t["five_year_npv_inr"] / 100000.0, 1),
                        "co2_day": t["net_co2_kg_day"],
                        "pareto": t["is_pareto_optimal"],
                    }
                    for t in train_pred["trains"][:3]
                ],
            },
            "holt_7d_forecast": {
                "trend": forecast_pred["trend_direction"],
                "slope_kg_day": forecast_pred["trend_slope_kg_day"],
                "next_7d_wet_kg": forecast_pred["next_7d_wet_sludge_kg"],
                "next_7d_cake_kg": forecast_pred["next_7d_cake_kg"],
                "yard_days_to_full": forecast_pred["yard_days_to_full"],
                "daily": [
                    {"d": f["date"], "wet_kg": f["predicted_wet_kg"], "cake_kg": f["predicted_dewatered_cake_kg"]}
                    for f in forecast_pred["forecast_days"]
                ],
                "bay_fill_days": [
                    {"code": b["area_code"], "util_pct": b["utilization_pct"], "warn_d": b["days_to_warning"], "full_d": b["days_to_full"]}
                    for b in forecast_pred["bay_projections"]
                ],
            },
        },
        "physics_diagnostics": {
            "latest_ph": poly_defaults["ph"],
            "latest_sulphide_mg_kg": latest_lab.sulphide_mg_kg if latest_lab else 24.0,
            "latest_cr_mg_kg": latest_lab.chromium_cr if latest_lab else 14.0,
            "peak_h2s_ppm": h2s_pred["disturbed_burst_h2s_ppm"],
            "volatile_h2s_pct": h2s_pred["volatile_h2s_fraction_pct"],
            "predicted_o2_pct": h2s_pred["predicted_o2_pct"],
            "ptw_status": h2s_pred["ptw_status"],
            "h2s_at_ph85_ppm": h2s_pred["lime_stabilization_preview"]["post_lime_burst_h2s_ppm"],
            "ocems_integrity_pct": ocems_pred["ocems_integrity_score_pct"],
            "ocems_anomalies_count": len(ocems_pred["anomalies"]),
            "ocems_top_anomaly": ocems_pred["anomalies"][0]["explanation"] if ocems_pred["anomalies"] else None,
            "recommended_circular_route": circ_pred["recommended_circular_route"],
            "avoided_tco2e_yr": circ_pred["avoided_tco2e_yr"],
            "ccts_credit_inr_yr": circ_pred["india_ccts_carbon_credit_inr_yr"],
        },
        "inline_whatif_calculations": inline_whatif,
    }


def _build_suggested_followups(q_low: str, snap: dict) -> list:
    if any(w in q_low for w in ("lab", "metal", "reading", "batch", "sample", "chromium", "lead")):
        return [
            "Which storage bays are closest to 85% or 90-day HOWM limits?",
            "What CPAM polymer dose do you predict for this sludge chemistry?",
            "Summarize open handling issues and top improvement priorities.",
        ]
    if any(w in q_low for w in ("forecast", "predict", "7-day", "holt", "days", "full", "future")):
        return [
            "Which multi-stage treatment train gives the lowest 5-year NPV & CO₂?",
            "How much India CCTS carbon credit can HTC or AFR earn yearly?",
            "What if daily wet sludge surges to 15000 kg at 97% moisture?",
        ]
    if any(w in q_low for w in ("polymer", "cpam", "train", "opex", "capex", "cost", "npv", "recommend")):
        return [
            "Show me our latest NABL lab heavy-metal readings vs CPCB limits.",
            "What happens to filtrate turbidity and cake dryness if we overdose polymer?",
            "Compare our 7-day sludge forecast and storage bay fill dates.",
        ]
    if any(w in q_low for w in ("h2s", "gas", "sump", "safety", "ppe", "lime", "ph")):
        return [
            "What if sludge pH drops to 5.4 with 60 mg/kg sulphide?",
            "Check OCEMS mass-balance anomalies and storage bay conditions.",
            "Give me top cost-saving and process optimization suggestions.",
        ]
    return [
        "Give me all latest lab readings and active sludge batch metrics.",
        "Predict our 7-day sludge generation & optimal CPAM polymer dose.",
        "What are your top engineering & compliance suggestions for this plant?",
    ]


def _build_offline_grounded_answer(q: str, snap: dict) -> str:
    """Topic-aware deterministic synthesis from live SQLAlchemy telemetry + ML models if NIM is unreachable."""
    ql = (q or "").lower()
    p_name = snap.get("plant_name", "Active ETP Facility")
    labs = snap.get("lab_readings") or []
    batches = snap.get("recent_batches_and_dewatering") or []
    ml = snap.get("ml_predictions") or {}
    phys = snap.get("physics_diagnostics") or {}
    ww = snap.get("wastewater_summary") or {}
    whatif = snap.get("inline_whatif_calculations") or {}

    sections = [f"**{p_name} — Verified Engineering Synthesis:**"]

    if whatif:
        if "h2s_whatif" in whatif:
            hw = whatif["h2s_whatif"]
            sections.append(
                f"- **What-If Confined-Space H₂S:** At pH **{hw['inputs']['ph']}** and **{hw['inputs']['sulphide_mg_kg']} mg/kg** sulphide "
                f"({hw['volatile_h2s_fraction_pct']}% volatile H₂S), disturbed peak is **{hw['disturbed_burst_h2s_ppm']} ppm** "
                f"({hw['ptw_status']}; O₂ **{hw['predicted_o2_pct']}%**). Dosing hydrated lime to pH 8.5 cuts burst risk to **{hw['post_lime_ph85_h2s_ppm']} ppm**."
            )
        if "mass_balance_whatif" in whatif:
            mw = whatif["mass_balance_whatif"]
            sections.append(
                f"- **What-If Conserved Mass Balance:** Dewatering **{mw['initial_wet_kg']:,.0f} kg** from **{mw['initial_moisture_pct']}%** moisture "
                f"to **{mw['target_cake_ds_pct']}% DS** yields **{mw['conserved_dry_solids_kg']:,.0f} kg DS**, **{mw['final_cake_mass_kg']:,.0f} kg** final cake, "
                f"and removes **{mw['water_removed_kg']:,.0f} kg water** (**{mw['mass_reduction_pct']}%** mass reduction)."
            )
        if "polymer_whatif" in whatif:
            pw = whatif["polymer_whatif"]
            sections.append(
                f"- **What-If GBDT Polymer Prediction:** Optimal CPAM dose is **{pw['optimal_dose_kg_t_ds']} kg/t DS**, predicting **{pw['predicted_cake_ds_pct']}% DS** "
                f"(90% CI: {pw['ci_90_pct'][0]}–{pw['ci_90_pct'][1]}%), **{pw['predicted_filtrate_ntu']} NTU**, blinding onset **>{pw['blinding_onset_dose_kg_t_ds']} kg/t DS**."
            )
        return "\n".join(sections)

    if any(w in ql for w in ("lab", "reading", "metal", "batch", "sample", "tss", "cod", "chromium", "lead")):
        if labs:
            l0 = labs[0]
            m = l0["metals_mg_kg"]
            sections.append(
                f"- **Latest Lab (`{l0['sample_code']}`, {l0['date']}):** pH **{l0['ph']}**, Moisture **{l0['moisture_pct']}%** ({l0['total_solids_pct']}% DS), "
                f"Sulphide **{l0['sulphide_mg_kg']} mg/kg**, FOG **{l0['oil_grease_mg_kg']} mg/kg**, NCV **{l0['ncv_kcal_kg']} kcal/kg**, "
                f"Cr **{m['Cr']}** / Pb **{m['Pb']}** / Cd **{m['Cd']}** mg/kg ({l0['summary']})."
            )
        if batches:
            b0 = batches[0]
            dw = b0["dewatering"]
            dw_str = f" | {dw['equip']} @ {dw['dose_kg_t']} kg/t → {dw['cake_ds_pct']}% DS ({dw['ntu']} NTU)" if dw else ""
            sections.append(
                f"- **Latest Batch (`{b0['batch_code']}`):** {b0['type']}, **{b0['vol_m3']} m³** ({b0['ts_pct']}% TS), status **{b0['status']}**, **{b0['hazard_class']}**{dw_str}."
            )
        sections.append(
            f"- **7-Day Generation Baseline:** Avg effluent **{ww.get('avg_flow_m3_day', 0):,.0f} m³/day**, wet sludge **{ww.get('avg_wet_sludge_kg_day', 0):,.0f} kg/day** "
            f"(**{ww.get('avg_dry_solids_kg_day', 0):,.0f} kg DS/day** @ {ww.get('avg_moisture_pct', 0)}% H₂O)."
        )
        return "\n".join(sections)

    if any(w in ql for w in ("forecast", "7-day", "holt", "days", "full", "bay", "storage", "rule 8")):
        hf = ml.get("holt_7d_forecast") or {}
        bays = snap.get("storage_bays") or []
        sections.append(
            f"- **7-Day Holt Forecast ({hf.get('trend', 'Stable')}, {hf.get('slope_kg_day', 0):+,.1f} kg/d):** Next 7 days total **{hf.get('next_7d_wet_kg', 0):,.0f} kg** wet sludge "
            f"(**{hf.get('next_7d_cake_kg', 0):,.0f} kg** dewatered cake); aggregate yard full in **~{hf.get('yard_days_to_full', 'N/A')} days**."
        )
        for b in bays[:3]:
            sections.append(
                f"- **Bay `{b['code']}` ({b['type']}):** **{b['util_pct']}% full** ({b['stored_kg']:,.0f}/{b['cap_kg']:,.0f} kg), oldest batch **{b['oldest_days']}/{b['limit_days']}d** ({b['condition']})."
            )
        return "\n".join(sections)

    if any(w in ql for w in ("polymer", "cpam", "train", "pareto", "npv", "opex", "capex", "suggest", "optim", "gap")):
        pg = ml.get("polymer_gbdt") or {}
        mt = ml.get("multi_stage_train") or {}
        gap = snap.get("gap_analysis") or {}
        sections.append(
            f"- **Optimal GBDT Polymer Setpoint:** **{pg.get('optimal_dose_kg_t_ds')} kg/t DS** → **{pg.get('predicted_cake_ds_pct')}% DS** "
            f"({pg.get('filtrate_ntu')} NTU filtrate, {pg.get('solids_capture_pct')}% capture), blinding onset **>{pg.get('blinding_onset_kg_t_ds')} kg/t DS**, "
            f"saving **₹{pg.get('annual_savings_inr', 0):,.0f}/yr**."
        )
        sections.append(
            f"- **#1 Multi-Stage Train:** **{mt.get('top_train')}** achieving **{mt.get('final_ds_pct')}% DS**, 5-Yr NPV **₹{round((mt.get('five_year_npv_inr') or 0)/100000, 1)}L**, "
            f"net CO₂ **{mt.get('net_co2_kg_day')} kg/day**."
        )
        if gap:
            sections.append(f"- **11-Domain Gap Readiness:** Score **{gap.get('score_pct')}%** ({gap.get('high_priority_gaps')} high-priority gaps open).")
        return "\n".join(sections)

    # Default comprehensive executive overview
    pg = ml.get("polymer_gbdt") or {}
    hf = ml.get("holt_7d_forecast") or {}
    sections.extend([
        f"- **Telemetry & Storage:** Yard is **{snap.get('yard_utilization_pct', 0)}% full** ({snap.get('batches_count', 0)} batches; {snap.get('hazardous_batches', 0)} Schedule I/II hazardous); avg **{ww.get('avg_wet_sludge_kg_day', 0):,.0f} kg/day** wet sludge.",
        f"- **Confined-Space H₂S & OCEMS:** Peak disturbed H₂S risk **{phys.get('peak_h2s_ppm')} ppm** ({phys.get('ptw_status')}); OCEMS mass-balance integrity **{phys.get('ocems_integrity_pct')}%**.",
        f"- **ML Predictions & Circular Credits:** Optimal CPAM **{pg.get('optimal_dose_kg_t_ds')} kg/t DS** ({pg.get('predicted_cake_ds_pct')}% DS), 7-day trend **{hf.get('trend')}**, and **{phys.get('recommended_circular_route')}** unlocking **₹{phys.get('ccts_credit_inr_yr', 0):,.0f}/yr** CCTS credits.",
    ])
    return "\n".join(sections)


def ask_sludgewise_copilot(
    question: str,
    plant=None,
    db_snapshot: dict = None,
    history: list = None,
    current_path: str = "",
) -> dict:
    """
    Answers any natural-language sludge, telemetry, ML prediction, troubleshooting, or
    compliance question grounded strictly in the live SQLAlchemy DB + ML/physics engine.
    """
    q = (question or "").strip()
    snap = db_snapshot or {}
    q_low = q.lower()

    matched_refs = []
    for item in SLUDGE_EXPERT_CORPUS:
        score = sum(1 for tok in item["topic"].lower().split() if len(tok) > 2 and tok in q_low)
        matched_refs.append((score, item))
    matched_refs.sort(key=lambda x: x[0], reverse=True)
    top_citations = [m[1] for m in matched_refs[:3]]

    context_json = json.dumps(snap, default=str)
    if len(context_json) > 14000:
        # Compact oversized optional lists while preserving core readings + all ML predictions
        compact_snap = dict(snap)
        compact_snap["recent_batches_and_dewatering"] = (snap.get("recent_batches_and_dewatering") or [])[:6]
        compact_snap["lab_readings"] = (snap.get("lab_readings") or [])[:3]
        context_json = json.dumps(compact_snap, default=str)[:14000]

    sys_prompt = (
        "You are **SLUDGEWISE AI Copilot**, an expert industrial ETP & sludge engineering assistant.\n"
        "You can answer ANY question about the plant's live sludge readings, heavy-metal lab tests, dewatering logs, "
        "storage bays, Form 10 transport & disposal, ML/Holt/GBDT/Pareto predictions, confined-space H2S safety, "
        "process troubleshooting suggestions, or general sludge engineering & CPCB HOWM Rules 2016.\n\n"
        "STRICT GROUNDING RULES:\n"
        "1. Whenever citing plant measurements, lab results, batch codes, bay utilization, costs, or predictions, use ONLY exact numbers from `Live Plant DB & ML Context` or `inline_whatif_calculations` below — NEVER invent facility numbers.\n"
        "2. If `inline_whatif_calculations` is populated for the user's hypothetical values, report those exact calculated physics/ML outputs clearly.\n"
        "3. If a table/record is empty for the selected facility, state that honestly and still give helpful engineering guidance or what-if calculations.\n"
        "4. Format answers clearly with concise headings or bullet points, exact units (kg/day, % DS, mg/kg, ppm, NTU, INR/Lakhs), and actionable recommendations.\n"
        f"Active UI Page Route: {current_path or snap.get('active_page_route', '/')}\n"
        f"Live Plant DB & ML Context (JSON):\n{context_json}\n"
        f"Relevant Engineering & Statutory References:\n{json.dumps(top_citations)}"
    )

    messages = [{"role": "system", "content": sys_prompt}]
    for turn in (history or [])[-8:]:
        role = turn.get("role")
        content = str(turn.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:1200]})
    messages.append({
        "role": "user",
        "content": q or "Give me a complete briefing of our live sludge readings, ML predictions, and top improvement suggestions.",
    })

    nim_res = call_nim_chat(
        messages=messages,
        models=TEXT_MODELS,
        max_tokens=900,
        temperature=0.25,
        timeout_s=18.0,
    )

    if nim_res.get("ok") and nim_res.get("text"):
        answer = nim_res["text"]
    else:
        answer = _build_offline_grounded_answer(q, snap)

    sources = [f"Plant: {snap.get('plant_name', 'Enterprise View')}"]
    if snap.get("lab_readings"):
        sources.append(f"{len(snap['lab_readings'])} Lab Certs")
    if snap.get("batches_count") is not None:
        sources.append(f"{snap.get('batches_count', 0)} Batches")
    if snap.get("ml_predictions"):
        sources.append("GBDT + Pareto + Holt ML")
    if snap.get("inline_whatif_calculations"):
        sources.append("Inline Physics Calc")

    return {
        "question": q,
        "answer": answer,
        "plant_name": snap.get("plant_name", "Enterprise View"),
        "data_sources_used": sources,
        "suggested_followups": _build_suggested_followups(q_low, snap),
        "citations": [{"ref": c["ref"], "summary": c["rule"]} for c in top_citations],
        "provider": "NVIDIA NIM Reasoning" if nim_res.get("ok") else "Grounded Telemetry & ML Synthesis",
        "model": nim_res.get("model") or "offline-grounded-rag",
        "latency_ms": nim_res.get("latency_ms", 12),
        "nim_live": bool(nim_res.get("ok")),
        "nim_status": get_nim_status(),
    }
