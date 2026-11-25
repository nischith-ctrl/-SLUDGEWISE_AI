"""
SLUDGEWISE AI – Physical AI Predictive Brain, H2S Flashing Kinetics & OCEMS Guard
=================================================================================
Solves three real-world engineering & safety challenges in ETP/CETP sludge plants:
1. Confined-Space Hydrogen Sulfide (H2S) pH-Dissociation & Henry's Law Stripping Kinetics:
   Models anaerobic sulfate-reducing bacteria (SRB) sulfide buildup, aqueous acid-base
   equilibrium (H2S(aq) <-> HS- + H+, pKa1 ~ 7.04), undisturbed vs. raked sludge blanket
   gas flashing (ppm), oxygen depletion (< 19.5% O2), and NIOSH IDLH (100 ppm) Permit-to-Work
   (PTW) safety interlocks.
2. Multivariate IsolationForest + CPCB OCEMS Mass-Balance Anomaly Reconciliation:
   Cross-verifies daily effluent treatment loads against logged sludge solids to distinguish
   upstream shock loads, coagulant pump runaway, press moisture breakthrough, and unreported
   sludge bypass discrepancies.
3. Circular Economy Valorisation (HTC Hydrochar vs. Cement Kiln AFR) & India CCTS Carbon Credits.
"""

import math
from datetime import date
import numpy as np
from sklearn.ensemble import IsolationForest


def compute_h2s_confined_space_risk(
    ph: float = 7.1,
    sulphide_mg_kg: float = 22.0,
    organic_fraction_pct: float = 52.0,
    moisture_pct: float = 82.0,
    holding_days: float = 4.0,
    ambient_temp_c: float = 31.0,
    is_enclosed_or_pit: bool = True,
    forced_ventilation_on: bool = False
) -> dict:
    """
    Calculates equilibrium and disturbed/raked H2S headspace gas concentration (ppm)
    and O2% inside a sludge sump, press pit, or storage bay using aqueous dissociation
    thermodynamics (pKa1(T)) and Henry's Law gas-liquid partitioning.
    """
    ph = float(np.clip(ph, 4.0, 11.5))
    sulphide_mg_kg = max(1.0, float(sulphide_mg_kg))
    vss_pct = float(np.clip(organic_fraction_pct, 5.0, 95.0))
    moisture_pct = float(np.clip(moisture_pct, 10.0, 99.5))
    holding_days = max(0.1, float(holding_days))
    temp_c = float(np.clip(ambient_temp_c, 10.0, 50.0))

    # 1. Temperature-corrected pKa1 of H2S(aq) <-> HS- + H+ (7.04 at 25C, decreases ~0.014/C)
    pka1 = 7.04 - 0.014 * (temp_c - 25.0)
    # Fraction of total dissolved sulfide present as volatile molecular H2S(aq)
    volatile_h2s_fraction = 1.0 / (1.0 + (10.0 ** (ph - pka1)))

    # 2. Anaerobic SRB biological amplification over holding time & warm Indian ambient temp
    arrhenius = 1.07 ** (temp_c - 20.0)
    moisture_activity = max(0.08, min(1.0, (moisture_pct - 35.0) / 55.0))
    srb_growth_factor = 1.0 + 0.24 * math.log1p(holding_days) * (vss_pct / 45.0) * arrhenius * moisture_activity

    effective_total_sulfide_mg_l = sulphide_mg_kg * max(0.03, (100.0 - moisture_pct) / 100.0) * srb_growth_factor * 0.85
    dissolved_h2s_mg_l = effective_total_sulfide_mg_l * volatile_h2s_fraction

    # 3. Headspace partitioning (enclosed pit vs open yard, blower dilution)
    enclosure_factor = 1.85 if is_enclosed_or_pit else 0.38
    vent_dilution = 0.18 if forced_ventilation_on else 1.0

    # Static headspace ppm vs. Mechanical Disturbance / Sludge Crust Raking burst (4.2x stripping)
    static_h2s_ppm = round(max(0.2, dissolved_h2s_mg_l * 14.5 * enclosure_factor * vent_dilution), 1)
    disturbed_burst_h2s_ppm = round(min(950.0, static_h2s_ppm * (4.2 if moisture_pct > 55.0 else 2.1)), 1)

    # 4. Oxygen depletion & Methane %LEL estimation
    o2_drop = (0.28 * math.log1p(holding_days) * (vss_pct / 50.0) * arrhenius * (1.5 if is_enclosed_or_pit else 0.25))
    if forced_ventilation_on:
        o2_drop *= 0.22
    predicted_o2_pct = round(float(np.clip(20.9 - o2_drop, 14.2, 20.9)), 1)
    ch4_lel_pct = round(float(np.clip((vss_pct / 60.0) * math.log1p(holding_days) * 4.2 * enclosure_factor * vent_dilution, 0.0, 48.0)), 1)

    # 5. NIOSH / OSHA / IS-11906 Permit-to-Work (PTW) Classification
    peak_ppm = disturbed_burst_h2s_ppm
    if peak_ppm >= 100.0 or predicted_o2_pct < 19.5 or ch4_lel_pct >= 10.0:
        ptw_status = "LOCKOUT — IDLH CONFINED SPACE"
        risk_tier = "CRITICAL"
        olfactory_warning = (
            "CRITICAL OLFACTORY PARALYSIS RISK: Above 100 ppm H2S, the human sense of smell shuts down "
            "within seconds — workers CANNOT smell lethal gas! Unprotected entry or rescue is fatal."
        )
        mandatory_controls = [
            "STOP ENTRY: Issue Red Lockout Tagout (LOTO) until forced-air blower purges pit for >= 20 mins.",
            "Positive-pressure SCBA (Self-Contained Breathing Apparatus) + full-body harness & tripod lifeline mandatory.",
            "Dose hydrated lime / NaOH to raise sludge pH >= 8.5 (locks >94% of volatile H2S into non-volatile HS- ions).",
            "Station dedicated outside safety watch — NEVER enter without SCBA to attempt a rescue."
        ]
        hindi_voice_callout = (
            f"सावधान! गड्ढे में ज़हरीली हाइड्रोजन सल्फाइड गैस {peak_ppm:.0f} पीपीएम तक पहुँच सकती है। "
            "बिना ब्लोअर वेंटिलेशन और ऑक्सीजन मास्क (SCBA) के अंदर जाना सख्त मना है!"
        )
    elif peak_ppm >= 10.0:
        ptw_status = "CONDITIONAL PTW — VENTILATION & GAS DETECTOR REQUIRED"
        risk_tier = "HIGH" if peak_ppm >= 20.0 else "WARNING"
        olfactory_warning = (
            "Exceeds NIOSH 10-min REL (10 ppm)" + (" and OSHA Ceiling (20 ppm)." if peak_ppm >= 20.0 else "; eye/respiratory irritation risk upon disturbing sludge crust.")
        )
        mandatory_controls = [
            "Switch ON portable forced-draft blower 10 minutes before desludging or raking cake.",
            "Clip calibrated 4-gas detector (H2S, O2, CO, LEL) to worker breathing zone.",
            "Wear half-face acid-gas cartridge respirator, splash goggles, and nitrile chemical gauntlets."
        ]
        hindi_voice_callout = (
            f"चेतावनी! स्लज हिलाने पर गैस {peak_ppm:.0f} पीपीएम हो सकती है। काम शुरू करने से पहले एग्जॉस्ट ब्लोअर चालू करें और गैस डिटेक्टर पहनें।"
        )
    else:
        ptw_status = "PERMIT CLEARED — STANDARD ETP PPE"
        risk_tier = "SAFE"
        olfactory_warning = "Headspace H2S and oxygen levels are within safe NIOSH/OSHA occupational thresholds."
        mandatory_controls = [
            "Wear standard nitrile gloves, safety goggles, anti-slip gumboots, and high-visibility vest.",
            "Keep bay louvers open and avoid mixing acidic wash-water with sulfide-bearing sludge."
        ]
        hindi_voice_callout = "सुरक्षा जांच पूरी हुई। गैस का स्तर सुरक्षित है — मानक सुरक्षा दस्ताने और चश्मा पहनकर कार्य करें।"

    # Calculate what raising pH to 8.5 achieves (chemical neutralization preview)
    safe_frac_85 = 1.0 / (1.0 + (10.0 ** (8.5 - pka1)))
    mitigated_ppm_at_ph85 = round(peak_ppm * (safe_frac_85 / max(1e-6, volatile_h2s_fraction)), 1)

    return {
        "ph": ph,
        "pka1_temp_adjusted": round(pka1, 2),
        "volatile_h2s_fraction_pct": round(volatile_h2s_fraction * 100.0, 1),
        "static_headspace_h2s_ppm": static_h2s_ppm,
        "disturbed_burst_h2s_ppm": disturbed_burst_h2s_ppm,
        "predicted_o2_pct": predicted_o2_pct,
        "predicted_ch4_lel_pct": ch4_lel_pct,
        "niosh_rel_ppm": 10.0,
        "osha_ceiling_ppm": 20.0,
        "niosh_idlh_ppm": 100.0,
        "ptw_status": ptw_status,
        "risk_tier": risk_tier,
        "olfactory_warning": olfactory_warning,
        "mandatory_controls": mandatory_controls,
        "hindi_voice_callout": hindi_voice_callout,
        "lime_stabilization_preview": {
            "target_ph": 8.5,
            "post_lime_burst_h2s_ppm": mitigated_ppm_at_ph85,
            "gas_reduction_pct": round(max(0.0, (1.0 - mitigated_ppm_at_ph85 / max(0.1, peak_ppm)) * 100.0), 1)
        }
    }


def detect_multivariate_ocems_anomalies(ww_logs, industry_type: str = "Textile") -> dict:
    """
    Runs multivariate IsolationForest + stoichiometric OCEMS mass-balance reconciliation
    across WastewaterLog records to detect hidden operational & compliance anomalies.
    """
    if not ww_logs:
        return {
            "model": "IsolationForest + Stoichiometric OCEMS Mass-Balance",
            "total_logs_analyzed": 0,
            "anomalies": [],
            "ocems_integrity_score_pct": 100.0,
            "summary": "No wastewater telemetry records available yet."
        }

    # Typical stoichiometric dry solids yield (kg DS per m3 effluent treated) by industry
    industry_yield_map = {
        "Textile": 0.22,
        "Chemical": 0.28,
        "Pharma": 0.25,
        "Dairy": 0.19,
        "CETP": 0.26,
    }
    base_ds_yield = 0.23
    for k, v in industry_yield_map.items():
        if k.lower() in (industry_type or "").lower():
            base_ds_yield = v
            break

    ordered = sorted(ww_logs, key=lambda r: r.log_date)
    # Calibrate plant-specific median DS/m3 baseline when enough history exists
    observed_ds_rates = [
        (r.dry_solids_kg / r.wastewater_treated_m3)
        for r in ordered if (r.wastewater_treated_m3 or 0) > 0 and (r.dry_solids_kg or 0) > 0
    ]
    expected_ds_per_m3 = float(np.median(observed_ds_rates)) if len(observed_ds_rates) >= 4 else base_ds_yield

    rows = []
    meta = []
    for r in ordered:
        flow = max(1.0, float(r.wastewater_treated_m3 or 1.0))
        wet = max(0.0, float(r.wet_sludge_kg or 0.0))
        moist = float(r.moisture_pct or 96.0)
        ds = max(0.0, float(r.dry_solids_kg or (wet * (1.0 - moist / 100.0))))
        rate = wet / flow
        theo_ds = flow * expected_ds_per_m3
        recon_ratio = ds / max(1.0, theo_ds)
        rows.append([flow, wet, ds, moist, rate, recon_ratio])
        meta.append((r, theo_ds, recon_ratio))

    X = np.array(rows, dtype=float)
    if len(X) >= 6:
        iso = IsolationForest(
            n_estimators=140,
            contamination=min(0.22, max(0.08, 2.5 / len(X))),
            random_state=42
        )
        preds = iso.fit_predict(X)
        scores = -iso.score_samples(X)
    else:
        preds = np.where((X[:, 5] > 1.45) | (X[:, 5] < 0.58), -1, 1)
        scores = np.abs(X[:, 5] - 1.0)

    anomalies = []
    for idx, (r, theo_ds, recon_ratio) in enumerate(meta):
        is_iso_flag = (preds[idx] == -1)
        severe_ratio = (recon_ratio < 0.58 or recon_ratio > 1.50)
        if not (is_iso_flag or severe_ratio):
            continue

        if recon_ratio < 0.62:
            category = "OCEMS Mass-Balance Deficit (Potential Unreported Bypass)"
            severity = "Critical"
            explanation = (
                f"Effluent flow ({r.wastewater_treated_m3:,.0f} m³) implies ~{theo_ds:,.0f} kg conserved dry solids, "
                f"but only {r.dry_solids_kg:,.0f} kg DS ({recon_ratio*100:.0f}%) was logged — check clarifier underflow "
                f"pump blockage or unreported sludge discharge."
            )
        elif recon_ratio > 1.55:
            category = "Coagulant Overdose / Upstream Batch Shock Surge"
            severity = "High"
            explanation = (
                f"Dry solids yield ({r.dry_solids_kg:,.0f} kg DS) is {recon_ratio:.2f}x stoichiometric baseline "
                f"({theo_ds:,.0f} kg DS) — indicates coagulant dosing runaway or high-TSS dye/chemical dump."
            )
        elif (r.moisture_pct or 0) > 97.6:
            category = "Thickener / Dewatering Moisture Breakthrough"
            severity = "Warning"
            explanation = (
                f"Slurry moisture spiked to {r.moisture_pct:.1f}% (thin underflow), inflating wet volume "
                f"to {r.wet_sludge_kg:,.0f} kg and overloading downstream dewatering."
            )
        else:
            category = "Multivariate Process Drift"
            severity = "Warning"
            explanation = (
                f"Joint flow-moisture-yield signature deviated from normal ETP operating manifold "
                f"(reconciliation ratio {recon_ratio:.2f}x)."
            )

        anomalies.append({
            "log_id": r.id,
            "date": r.log_date.strftime("%d-%b-%Y"),
            "category": category,
            "severity": severity,
            "wet_sludge_kg": round(r.wet_sludge_kg, 1),
            "logged_ds_kg": round(r.dry_solids_kg, 1),
            "expected_ocems_ds_kg": round(theo_ds, 1),
            "reconciliation_ratio": round(recon_ratio, 2),
            "anomaly_score": round(float(scores[idx]), 3),
            "explanation": explanation
        })

    anomalies.sort(key=lambda a: a["anomaly_score"], reverse=True)
    integrity = round(max(45.0, 100.0 - (len(anomalies) / max(1, len(X))) * 48.0), 1)

    return {
        "model": "scikit-learn IsolationForest + CPCB OCEMS Stoichiometric Guard",
        "total_logs_analyzed": len(X),
        "expected_ds_kg_per_m3": round(expected_ds_per_m3, 3),
        "ocems_integrity_score_pct": integrity,
        "anomalies": anomalies[:8],
        "summary": (
            f"Analyzed {len(X)} daily telemetry records; {len(anomalies)} multivariate process/OCEMS anomalies detected."
        )
    }


def evaluate_circular_valorisation_and_carbon_credits(
    daily_dry_solids_kg: float = 420.0,
    cake_moisture_pct: float = 72.0,
    calorific_value_kcal_kg: float = 2150.0,
    organic_fraction_pct: float = 52.0,
    is_heavy_metal_hazardous: bool = False
) -> dict:
    """
    Evaluates next-gen Indian circular-economy pathways (Hydrothermal Carbonization HTC Hydrochar,
    Cement Kiln AFR Co-processing under CPCB Rule 9, and India CCTS Carbon Credit monetization).
    """
    ds_tons_yr = (max(10.0, float(daily_dry_solids_kg)) * 330.0) / 1000.0
    wet_tons_yr = ds_tons_yr / max(0.05, (100.0 - float(cake_moisture_pct)) / 100.0)
    gcv = float(calorific_value_kcal_kg)
    vss = float(organic_fraction_pct)

    # Baseline TSDF landfill methane + diesel haulage emissions (~0.92 tCO2e per ton DS + haulage)
    baseline_tco2e_yr = round(ds_tons_yr * (0.92 * (vss / 50.0)) + wet_tons_yr * 0.045, 1)

    # Pathway 1: Hydrothermal Carbonization (HTC) at 205C subcritical water (no pre-drying needed!)
    htc_hydrochar_tons_yr = round(ds_tons_yr * 0.68, 1)
    htc_coal_offset_tco2e = round(htc_hydrochar_tons_yr * 1.45, 1)
    htc_net_avoided_tco2e = round(max(5.0, baseline_tco2e_yr * 0.82 + htc_coal_offset_tco2e * 0.55), 1)

    # Pathway 2: Cement Kiln AFR Co-Processing (1450C clinker mineral lock)
    afr_eligible = (gcv >= 1500.0 or not is_heavy_metal_hazardous)
    afr_avoided_tco2e = round(max(4.0, baseline_tco2e_yr * 0.88 + ds_tons_yr * (gcv / 4500.0) * 1.6), 1)

    best_avoided_tco2e = max(htc_net_avoided_tco2e, afr_avoided_tco2e if afr_eligible else 0.0)
    # Indian Carbon Credit Trading Scheme (CCTS) indicative domestic credit value ~ ₹1,150 / tCO2e
    ccts_credit_revenue_inr_yr = round(best_avoided_tco2e * 1150.0, 0)

    recommended_circular_route = (
        "Cement Kiln AFR Co-Processing (CPCB Rule 9)"
        if (gcv >= 2000.0 and cake_moisture_pct <= 45.0)
        else "Subcritical Hydrothermal Carbonization (HTC Hydrochar — No Pre-Drying Needed)"
        if cake_moisture_pct >= 65.0 and vss >= 40.0
        else "Membrane Filter Press + Cement Clinker Mineral Co-Processing"
    )

    return {
        "annual_dry_solids_tons": round(ds_tons_yr, 1),
        "annual_wet_cake_tons": round(wet_tons_yr, 1),
        "baseline_landfill_tco2e_yr": baseline_tco2e_yr,
        "htc_hydrochar_tons_yr": htc_hydrochar_tons_yr,
        "avoided_tco2e_yr": best_avoided_tco2e,
        "india_ccts_carbon_credit_inr_yr": ccts_credit_revenue_inr_yr,
        "recommended_circular_route": recommended_circular_route
    }
