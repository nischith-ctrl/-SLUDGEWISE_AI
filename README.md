# SLUDGEWISE AI — Industrial ETP Sludge Operations, 3D Digital Twin & Physical AI Platform

[![Platform: Enterprise ETP](https://img.shields.io/badge/Platform-Industrial%20ETP%20%26%20SCADA-059669.svg)](#)
[![Physical AI: NVIDIA NIM + Three.js](https://img.shields.io/badge/Physical%20AI-NVIDIA%20NIM%20%2B%20Three.js%20r160-76b900.svg)](#)
[![ML Engine: Conformal GBDT + XAI](https://img.shields.io/badge/ML-Split%20Conformal%20GBDT%20%2B%20Shapley%20XAI-0284c7.svg)](#)
[![Compliance: CPCB HOWM 2016](https://img.shields.io/badge/Compliance-CPCB%20HOWM%20Rules%202016-d97706.svg)](#)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B%20%7C%20Flask%203-blue.svg)](https://python.org)
[![Verification: 37 Tests | 114 Audit Checks](https://img.shields.io/badge/Verified-37%2F37%20Tests%20%7C%20114%2F114%20Audit-16a34a.svg)](#9-automated-verification--test-suite)

---

## 1. Executive Summary & Real-World Problem Solved

In industrial Effluent Treatment Plants (**ETPs**) and Common Effluent Treatment Plants (**CETPs**) across textiles, pharmaceuticals, chemicals, electroplating, and food/dairy clusters, traditional sludge management suffers from **three acute physical and operational blind spots**:

1. **Lethal Floor & Confined-Space Worker Hazards:** Anaerobic sulfate-reducing bacteria in stagnant sludge sumps and thickeners generate **Hydrogen Sulfide ($\text{H}_2\text{S}$)**—a heavier-than-air gas that **paralyzes the human olfactory nerve above `100 ppm` (NIOSH IDLH)** within seconds so workers cannot smell lethal concentrations. Meanwhile, floor operators wearing chemical gloves wait **5–7 days** for external NABL laboratory results just to diagnose filter-cloth blinding or pin-floc carryover.
2. **Spatial Infrastructure Blindness:** Flat spreadsheet tables (`Bay 2: 78% full, Uncovered, Moisture 81%`) fail to reveal physical vulnerabilities—such as uncovered drying beds exposed to monsoon cloudbursts, bund walls approaching leachate overtopping, or batches nearing the **CPCB 90-day statutory storage ceiling**.
3. **Sub-Optimal Polymer Dosing & High Disposal Spend:** Manual polyelectrolyte dosing swings between under-flocculated turbid filtrate and overdosed slimy cloth blinding, inflating wet cake tonnage hauled to secured landfills (**TSDFs**) instead of unlocking circular valorisation (**Cement Kiln AFR** or **Subcritical Hydrothermal Carbonization**).

**SLUDGEWISE AI** unifies **verified SQLAlchemy plant telemetry**, **Three.js 3D spatial simulation**, **NVIDIA NIM multimodal vision & reasoning**, **Conformal Machine Learning with Local Shapley Explainability**, and **CPCB HOWM Rules 2016 custody governance** into a single industrial control platform.

---

## 2. System Architecture

```mermaid
flowchart LR
    subgraph Data["Verified Facility Layer (SQLAlchemy)"]
        PlantDB["Plants, WastewaterLogs & DewateringLogs"]
        LabDB["NABL LabAnalysis & 3-Gate HOWM Class"]
        YardDB["StorageAreas, SludgeInventory & Form 10"]
    end

    subgraph Intelligence["Physical AI, Conformal ML & Kinetics"]
        NIM_VL["NVIDIA NIM Vision (nemotron-3.5-super-vl-120b)"]
        NIM_LLM["NVIDIA NIM Brain (nemotron-3.5-lightning-30b)"]
        ConfML["Split Conformal Quantile GBDT + Local Shapley XAI"]
        Physics["H2S pKa1 Dissociation + IsolationForest OCEMS Guard"]
    end

    subgraph Interfaces["Operator & Spatial Control Interfaces"]
        Twin3D["10-Stage Three.js r160 ETP Digital Twin & Time-Machine"]
        WorkerHUD["Field Worker Vision, Bilingual Voice & Digital PTW"]
        SCADA["18-Module Industrial SCADA + Scannable QR Form 10"]
    end

    PlantDB --> ConfML
    PlantDB --> Physics
    LabDB --> Physics
    YardDB --> Twin3D
    ConfML --> SCADA
    Physics --> Twin3D
    Physics --> WorkerHUD
    NIM_VL --> WorkerHUD
    NIM_LLM --> Twin3D
    NIM_LLM --> SCADA
    WorkerHUD -->|"Pins Live Hazard Beacon"| Twin3D
```

---

## 3. Flagship Innovations

### 3.1 Architecturally Accurate 10-Stage 3D ETP Digital Twin & Time-Machine (`/digital-twin/`)
* **100% Driven by Verified Database Infrastructure:** Switching facilities in the top header dynamically rebuilds the 3D factory to match that plant's effluent stream, dewatering equipment (`Recessed Chamber Filter Press` vs. `Decanter Centrifuge`), covered portal-frame sheds vs. open drying beds, and active Form 10 trucks.
* **Complete 10-Stage Industrial Layout (`Three.js r160` + `IS-2379` Color-Coded Pipe Rack):**
  1. `INLET-01`: Concrete raw effluent channel, **60° inclined SS-304 mechanical bar screen** with animated rake, and **confined-space wet sump** with yellow cage railings & forced-draft blower.
  2. `EQ-TANK`: **Air-Agitated Equalization Basin** with catwalk, submerged coarse-bubble diffuser grid, Roots blowers, and rising aeration bubbles.
  3. `FM-FLOC`: Elevated **High-RPM Flash Mixer** + **Slow-Paddle Flocculator** connected by a gravity launder chute.
  4. `CLAR-01`: **Primary Radial-Flow Clarifier** with peripheral V-notch weir launder, central stilling feedwell, rotating truss bridge, **submerged bottom V-plow scrapers** (visible in **X-Ray Cutaway Mode**), and **OCEMS** analyzer cabinet.
  5. `THICK-01`: **Gravity Sludge Thickener** + **Duty/Standby Progressive Cavity Screw Pumps**.
  6. `POLY-LIME`: **3-Chamber Stainless Auto-Polymer Make-Down Skid**, IBC tote on spill pallet, and **Conical-Hopper Hydrated Lime Silo** (`Ca(OH)₂`).
  7. `PRESS-MEZZ`: **2-Story Elevated Structural Steel Dewatering Mezzanine** with overhead orange maintenance bridge crane, upper-deck 14-plate **Filter Press** / **Centrifuge**, gravity V-hoppers, ground-floor **Filtrate Receiver Tank**, and inclined troughed **Belt Conveyor**.
  8. `HTC-205C`: **205°C Subcritical Hydrothermal Carbonization (HTC) Reactor** for zero-pre-drying hydrochar biofuel conversion.
  9. `BAY-A..N`: Verified **Portal-Frame Covered Hazardous Sheds** vs. **Open Drying Yards** with `300 mm` containment bunds, Schedule II hazard placards, deformable sludge mounds, and monsoon leachate flood pools.
  10. `CCR / WB-01`: Glazed **Central Control Room & MCC Substation**, **Pitless Electronic Weighbridge**, articulated patrol worker with safety-zone halo, and 6-wheel **Form 10 Hazmat Container Truck**.
* **Docked Predictive Time-Machine (`NOW` → `+6h` → `+24h` → `+72h` → `+7d` → `+30d`) & Natural-Language NVIDIA NIM Scenarios:** Scrub forward or type custom scenarios (*"Monsoon storm while dyeing flow surges 50%"*) into NVIDIA NIM to animate future consequences without obstructing a single pixel of the 3D viewport.

### 3.2 NVIDIA NIM Vision & Bilingual Voice Field Worker Guardian (`/worker-assist/`)
* **Multimodal Scene Inspection:** Supports live device camera, photo uploads, and **4 built-in procedural ETP field camera presets** analyzed by **`nvidia/nemotron-3.5-super-vl-120b-a12b`** alongside a deterministic 7-biomarker optical CV extractor (specular wet-water sheen, crumble fracture gradient, anaerobic black-sulfide crust, amber leachate chromaticity).
* **pH-Dissociated $\text{H}_2\text{S}$ Flashing Thermodynamics & Digital Permit-to-Work (PTW):** Models temperature-adjusted acid-base dissociation ($\text{H}_2\text{S}_{(aq)} \rightleftharpoons \text{HS}^- + \text{H}^+$, $pK_{a1} \approx 7.04$) and Henry's Law mechanical disturbance stripping (`4.2x` burst when raking crust). Includes 1-click **"Dose Lime → pH 8.5"** simulation suppressing $>94\%$ of volatile gas and **English + Hindi spoken safety callouts** via Web Speech API for hands-free dirty-glove operations.

### 3.3 Split Conformal ML, Local Shapley XAI & OCEMS Anomaly Guard (`/ai-optimizer/`)
* **Benchmark + Live Plant Calibrated Soft-Sensor:** Trained on `app/data/etp_dewatering_benchmark.csv` and recalibratable online with live `DewateringLog` records (`POST /ai-optimizer/api/recalibrate`).
* **90% Split Conformal Quantile Intervals & Local Shapley Waterfall:** Quantifies heteroscedastic uncertainty on every prediction and decomposes exact per-batch feature contributions (`Feed %TS`, `pH`, `Oil & Grease`, `Volatile Organics`, `SVI`, `Equipment`, `CPAM Dose`).
* **Multi-Stage Pareto Train Synthesizer:** Ranks 6 industrial 2-stage and 3-stage trains across **5-Year NPV**, **Payback Months**, **Footprint ($m^2$)**, and **Net Carbon ($\text{kg CO}_2\text{e/day}$)**.
* **Multivariate `IsolationForest` + CPCB OCEMS Mass-Balance Reconciliation:** Cross-verifies treated effluent loads against conserved dry solids to flag unreported sludge bypasses, coagulant overdosing, and moisture breakthroughs.
* **Scannable ISO-18004 QR Digital Form 10 Gate Pass:** Pure-Python Reed-Solomon GF(256) SVG QR generator + HOWM Rule 19 **7-Copy Color-Coded Statutory Manifest Chain** (`White / Yellow / Pink / Orange / Green / Blue / Red`).

---

## 4. Complete 18-Module Platform Map

| # | Module | Route | Core Capabilities |
|---|---|---|---|
| **1** | **Command Center** | `/` | Real-time mass-balance KPIs, H₂S/OCEMS/CCTS strip, Chart.js telemetry, batch tracker. |
| **2** | **3D Plant Digital Twin** | `/digital-twin/` | 10-stage Three.js ETP plant, X-Ray cutaway, 8 camera stations, `NOW → +30d` Time-Machine, NIM What-If simulator. |
| **3** | **Worker Vision & PTW** | `/worker-assist/` | NVIDIA NIM Vision inspection, webcam/upload/4 presets, H₂S $pK_a$ PTW interlock, EN/HI voice alerts, 3D hazard pinning. |
| **4** | **Polymer & Train Lab** | `/ai-optimizer/` | Conformal GBDT soft-sensor, Local Shapley XAI, SciPy dose optimizer, 6-train Pareto NPV/CO₂e synthesizer, NABL parser. |
| **5** | **Tech Recommender** | `/recommendations/` | 10-criteria configurable weighted decision engine ranking 7 treatment technologies with radar breakdown. |
| **6** | **Mass-Balance Simulator** | `/simulator/` | Strict `DS In = DS Out` volume/water extraction calculator & 7-technology side-by-side matrix (`/simulator/compare`). |
| **7** | **CAPEX / OPEX TCO** | `/cost-analysis/` | Itemized capital & operating cost benchmarking, 5-year NPV, payback period, and 3-scenario sensitivity analysis. |
| **8** | **Sludge Generation** | `/generation/` | Daily effluent ($m^3$) & wet sludge ($kg$) logs, 1-click batch promotion, periodic trends & anomaly analytics (`/generation/analysis`). |
| **9** | **Lab Characterisation** | `/characterisation/` | NABL physico-chemical & heavy metal register (`Cr, Pb, Cd, Ni, Zn, Cu, As`, TCLP) + 3-Gate HOWM 2016 classifier. |
| **10** | **Handling Diagnostics** | `/handling/` | Thickening, dewatering & drying issue tracker with 17+ root-cause engineering SOPs. |
| **11** | **Lifecycle Console** | `/lifecycle/` | End-to-end custody dashboard, safety alerts, and 5-stage batch timeline (`/lifecycle/batch/<id>`). |
| **12** | **Storage Bays** | `/lifecycle/storage` | Covered shed vs. open bed capacity enforcement, inter-bay transfers, and weekly safety inspections. |
| **13** | **Batch Inventory** | `/lifecycle/inventory` | Conserved dry-solids inventory register with search, filters, and Excel export. |
| **14** | **Form 10 Transport** | `/lifecycle/transport` | GPS hazmat vehicle dispatch, scannable ISO-18004 QR gate pass, and 7-copy HOWM Rule 19 status chain. |
| **15** | **Disposal & AFR** | `/lifecycle/disposal` | TSDF landfill & Cement Kiln AFR weighbridge confirmation, duplicate-manifest prevention, destruction certificates. |
| **16** | **11-Domain Gap Audit** | `/gap-analysis/` | CPCB 11-domain practice readiness scoring, risk matrix, and CAPEX remediation tracker. |
| **17** | **CPCB / SPCB Compliance** | `/compliance/` | 4-pillar statutory checklists, immutable audit logs, HOWM Rule 8 90-day holding scanner, framework library. |
| **18** | **Audit Dossiers & Settings** | `/reports/`, `/settings/` | 16-section Master Assessment (`/reports/assessment`), two-pass ReportLab PDFs, 12 OpenPyXL workbooks, 4-role RBAC. |

*(Plus global **`Ctrl+K` Quick-Jump Command Palette** and header-docked **`Ctrl+/` NVIDIA NIM Grounded Copilot** across every page.)*

---

## 5. Installation & Quick Start

### Prerequisites
* **Python 3.10+**
* Modern browser with WebGL enabled (Chrome, Edge, Firefox, Safari)

### Step 1: Clone & Enter Repository
```bash
git clone https://github.com/nischith-ctrl/-SLUDGEWISE_AI.git
cd -SLUDGEWISE_AI
```

### Step 2: Create & Activate Virtual Environment
```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables (`.env`)
Copy `.env.example` to `.env` and add your **NVIDIA NIM API Key** (from [build.nvidia.com](https://build.nvidia.com)):
```powershell
# Windows PowerShell
copy .env.example .env
```
```bash
# macOS / Linux
cp .env.example .env
```
> **Offline Resilience Note:** Even if `NVIDIA_API_KEY` is omitted or venue Wi-Fi is unavailable, all modules—including the 3D Digital Twin, Optical Biomarker Inspector, H₂S $pK_a$ Safety Interlock, and Grounded Telemetry Copilot—remain **100% functional** via the built-in local physics and `scikit-learn` engines.

### Step 5: Seed Demo Multi-Plant Database & Launch
```bash
python seed.py
python run.py
```
Open **`http://127.0.0.1:5000/`** in your browser.

---

## 6. Demo Role Credentials (Local Seeded Accounts)

| Role | Username | Email | Password | Scope |
|---|---|---|---|---|
| **Admin** | `admin` | `admin@sludgewise.ai` | `Admin@123` | Full platform, RBAC user admin, statutory settings, all plants. |
| **Plant Engineer** | `engineer` | `engineer@sludgewise.ai` | `Engineer@123` | 3D Twin, AI Polymer/Train Lab, simulator, cost TCO, storage creation. |
| **EHS Officer** | `ehs` | `ehs@sludgewise.ai` | `Ehs@123` | Worker Vision PTW, CPCB checklists, inspections, QR Form 10 audits. |
| **Operator** | `operator` | `operator@sludgewise.ai` | `Operator@123` | Field safety HUD, daily generation logging, bay/dispatch checkpoints. |

---

## 7. Recommended 90-Second Judge / Evaluator Walkthrough

Click **`Walkthrough`** in the top header bar from any screen to surface the 5-step guided flow:
1. **3D Plant & Forecast (`/digital-twin/`):** Toggle **X-Ray Cutaway** to inspect submerged clarifier scrapers and mezzanine hoppers, switch between **Monsoon Flood**, **Acidic H₂S Shock**, and **AI Optimal Cure**, or type a custom scenario into **NIM What-If**.
2. **Sump H₂S & Vision PTW (`/worker-assist/`):** Scan the confined-space anaerobic sump with **NVIDIA NIM Vision**, hear the **English / Hindi** audio lockout callout, click **Dose Lime → pH 8.5** to watch volatile $\text{H}_2\text{S}$ drop by $>94\%$, and click **Pin Hazard Beacon to 3D Twin**.
3. **Conformal Polymer & Train XAI (`/ai-optimizer/`):** Inspect the 90% Split Conformal dose-response curve, per-batch **Local Shapley Attribution Waterfall**, and 6-train Pareto NPV vs. Carbon scatter plot.
4. **QR Form 10 Custody (`/lifecycle/transport`):** Open any active consignment to scan the **ISO-18004 SVG QR Gate Pass** with a phone camera and verify the **7-Copy Color-Coded HOWM Rule 19** chain.
5. **16-Section Statutory PDF (`/reports/assessment`):** Export the publication-grade multi-page ReportLab PDF or multi-sheet OpenPyXL Excel audit dossier.

---

## 8. Automated Verification & Test Suite

Run both automated verification suites before deployment:

```bash
# 1. Master Unit & Integration Suite (37/37 Tests)
python test_app.py

# 2. Comprehensive 9-Phase System Health Audit (114/114 Checks)
python comprehensive_audit_runner.py
```

---

## 9. Repository Structure

```text
SLUDGEWISE_AI/
├── .env.example                        # Safe environment variable template (NVIDIA NIM, Flask, DB)
├── .gitignore                          # Strict secret, DB, WAL, venv & runtime upload exclusions
├── Procfile                            # Gunicorn production process definition
├── requirements.txt                    # Python dependencies (Flask, scikit-learn, SciPy, Pillow, ReportLab)
├── run.py                              # Local server entrypoint
├── seed.py                             # Multi-facility industrial ETP database seeder
├── test_app.py                         # 37-test unit & end-to-end integration suite
├── comprehensive_audit_runner.py       # 114-check automated system audit
└── app/
    ├── __init__.py                     # Flask app factory, security init & 16 blueprints
    ├── config.py                       # Automatic dotenv loader & environment configuration
    ├── models.py                       # 22 SQLAlchemy relational models
    ├── security.py                     # Session CSRF protection & safe redirect validation
    ├── data/
    │   └── etp_dewatering_benchmark.csv # Industrial ETP conditioning & filtration dataset
    ├── engine/
    │   ├── nvidia_nim.py               # Multi-tier NVIDIA NIM Vision & LLM adapter + offline fallback
    │   ├── digital_twin_3d.py          # Verified 10-stage 3D scene compiler & NIM What-If engine
    │   ├── worker_guardian.py          # Multimodal field safety inspector, optical CV & RAG Copilot
    │   ├── predictive_brain.py         # H2S pKa1 flashing kinetics, IsolationForest OCEMS & CCTS credits
    │   ├── ai_optimizer.py             # Split Conformal GBDT, Shapley XAI, Pareto trains & NABL parser
    │   ├── qr_manifest.py              # Pure-Python ISO-18004 QR SVG & HOWM 7-copy Form 10 engine
    │   ├── diagnostics.py              # Generation analytics & 3-Gate HOWM 2016 interpretation
    │   ├── recommendations.py          # 10-criteria MCDA technology ranking engine
    │   ├── simulator.py                # Dry-solids-conserved volume reduction simulator
    │   ├── cost_analysis.py            # CAPEX/OPEX/NPV & sensitivity comparison engine
    │   ├── lifecycle.py                # Storage capacity, transfers, inspections & Form 10 state machine
    │   ├── compliance.py               # 4-pillar statutory checklist & HOWM Rule 8 90-day scanner
    │   ├── gap_analysis.py             # 11-domain CPCB practice gap audit engine
    │   ├── bootstrap.py                # Idempotent non-destructive production DB bootstrapper
    │   └── reports.py                  # Two-pass ReportLab PDF & 12-module OpenPyXL Excel generator
    ├── routes/                         # Modular Flask Blueprint controllers (16 modules)
    ├── static/
    │   ├── css/custom.css              # "Calm Factory" industrial HMI design system
    │   └── js/
    │       ├── dashboard.js            # Chart.js operational telemetry
    │       └── plant_twin_3d.js        # Procedural Three.js r160 10-stage ETP WebGL engine
    └── templates/                      # 48 harmonized Jinja2 HTML5 templates
```

---

*SLUDGEWISE AI — Industrial ETP Sludge Analysis, 3D Spatial Simulation & Worker Safety Platform*
