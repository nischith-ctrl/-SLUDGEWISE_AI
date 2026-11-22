# SLUDGEWISE AI – Smart Industrial Sludge Management & Decision Support System

[![Platform: Enterprise ETP](https://img.shields.io/badge/Platform-Industrial%20ETP%20Decision%20Support-0f766e.svg)](#)
[![Compliance: CPCB & SPCB](https://img.shields.io/badge/Compliance-CPCB%20%26%20SPCB%20HOWM%202016-d97706.svg)](#)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://python.org)
[![Framework: Flask](https://img.shields.io/badge/Framework-Flask%203.1-000000.svg)](https://flask.palletsprojects.com/)
[![Database: SQLite & SQLAlchemy](https://img.shields.io/badge/Database-SQLite%20%2B%20SQLAlchemy-0284c7.svg)](https://sqlite.org/)
[![Reports: ReportLab & OpenPyXL](https://img.shields.io/badge/Reporting-ReportLab%20%2B%20OpenPyXL-16a34a.svg)](#)
[![Test Suite: 23/23 Passing](https://img.shields.io/badge/Tests-23%2F23%20Passing-success.svg)](#automated-testing)

---

## 1. Executive Summary & Problem Overview

In industrial wastewater treatment plants (ETPs and CETPs), sludge management is often the most operationally challenging, costly, and legally precarious component of environmental management. Mishandled sludge leads to hazardous material spills, toxic leachate discharges into groundwater, non-compliance with statutory storage limitations, and severe penalties under environmental safety laws.

**SLUDGEWISE AI** is a smart decision support and lifecycle management system addressing **Industrial Sludge Management and Safe Handling in Effluent Treatment Plants (ETPs/CETPs)**.

The system combines:
1. **Chemical & Environmental Engineering Calculations** (mass balances, solid/liquid phase split, dry solids conservation, water removal volume ratios).
2. **Transparent, Explainable Rule-Based Intelligence** (multi-criteria suitability ranking, diagnostic root-cause resolution, toxicity characteristic screening).
3. **End-to-End Custody & Logistics Tracking** (storage yard capacity allocation, environmental inspections, Form 10 hazardous manifest verification, destination receipt confirmation).
4. **Statutory Compliance Management** (CPCB guidelines, KSPCB consent terms, Environment (Protection) Act 1986, Hazardous & Other Wastes Rules 2016).
5. **Advanced Audit Reporting Hub** (two-pass dynamic header/footer PDF generation via ReportLab, formatted Excel workbooks via OpenPyXL across 12 modules).

> [!NOTE]
> **Engineering & Regulatory Disclaimer:** SLUDGEWISE AI uses verified chemical engineering principles, mass balance conservation formulas, and explainable statutory rules. It does not provide certified legal advice or claim automated government authority; all unverified local site consent limits are explicitly flagged as **Verification Required**. Industrial wastewater sludge is evaluated through laboratory characterisation and Toxicity Characteristic Leaching Procedure (TCLP) rather than generalised assumptions.

---

## 2. Core Functional Modules

The platform is structured into **15 interconnected modules** accessible via the sidebar navigation:

| # | Module | Route | Key Capabilities |
|---|---|---|---|
| **1** | **Operational Dashboard** | `/` | 12 real-time KPIs, Chart.js telemetry, quick diagnostic launchers, recent batch timeline. |
| **2** | **Sludge Generation Tracker** | `/generation/` | Daily treated wastewater ($m^3$), wet sludge ($kg$), moisture %, generation rate ($kg/m^3$), dry solids mass. |
| **3** | **Sludge Characterisation** | `/characterisation/` | Full laboratory test register (pH, TS, TSS, COD, Oil & Grease, heavy metals: Cr, Pb, Cd, Ni, Zn, Cu, As, TCLP leachability) + PDF certificate upload. |
| **4** | **Handling Difficulties** | `/handling/` | Operational tracking for thickening, dewatering, and drying issues (cloth blinding, polymer overdose, pin-floc) with explainable root causes and corrective actions. |
| **5** | **Treatment Recommendations** | `/recommendations/` | Hybrid multi-criteria decision engine ranking 7 industrial technologies with explainable suitability scoring and engineering tradeoffs. |
| **6** | **Volume Reduction Simulator** | `/simulator/` | Interactive engineering mass balance calculator showing dry solids conservation, final wet cake, and water removal across technologies. |
| **7** | **Cost Analysis** | `/cost-analysis/` | Comprehensive CAPEX, OPEX, electricity, chemical, transport, labour, maintenance, and 3-scenario sensitivity comparison. |
| **8** | **Storage Management** | `/lifecycle/storage` | Holding bay registers, capacity limits, real-time utilisation %, secondary containment bunds, and transfer tracking. |
| **9** | **Sludge Inventory** | `/lifecycle/inventory` | Real-time batch-wise inventory tracking moisture %, conserved dry solids, storage bays, and holding status. |
| **10** | **Transportation** | `/lifecycle/transport` | Form 10 manifest tracking, authorized vehicle & driver credentials, dispatch quantities, checkpoints, and arrival confirmations. |
| **11** | **Disposal Tracking** | `/lifecycle/disposal` | Authorised TSDF secured landfill entombment, cement kiln AFR co-processing, weighbridge receipts, and destruction certificates. |
| **12** | **Compliance Management** | `/compliance/` | Compliance console, 4-pillar statutory checklists, automated alert scanner, and framework reference library. |
| **13** | **Advanced Reporting** | `/reports/` | Publication-ready PDF dossiers and Excel spreadsheets across 12 modules. |
| **14** | **User Management (RBAC)** | `/settings/users` | 4-tier Role-Based Access Control (`Admin`, `Plant Engineer`, `EHS Officer`, `Operator`). |
| **15** | **System Settings** | `/settings/` | Configurable statutory storage limits, threshold triggers, SPCB consent references, and simulated demo dataset reset. |

---

## 3. Technologies Evaluated

The hybrid recommendation engine, volume reduction simulator, and cost analysis module evaluate and compare **7 industrial sludge treatment and dewatering technologies**:

1. **Gravity Thickener:** Gravity sedimentation for dilute primary and biological sludges (feed solids 0.5%–3.0%, output solids 2%–6%).
2. **Filter Press (Plate & Frame / Membrane):** High-pressure batch filtration producing dry, transportable cake (feed solids 1.5%–10.0%, output solids 30%–45%).
3. **Belt Filter Press:** Continuous chemical conditioning and gravity/pressure belt dewatering (feed solids 1.0%–5.0%, output solids 18%–28%).
4. **Decanter Centrifuge:** Continuous high-speed centrifugal separation for biological and oily sludges (feed solids 1.0%–8.0%, output solids 20%–32%).
5. **Screw Press (Volute):** Low-speed, energy-efficient continuous dewatering resistant to wear and blinding (feed solids 0.5%–4.0%, output solids 18%–26%).
6. **Solar Sludge Drying Bed:** Concrete drying beds with greenhouse enclosures utilizing solar radiation (feed solids 15%–25%, output solids 60%–85%).
7. **Thermal Dryer (Direct / Indirect Drum):** Industrial hot-gas / steam contact drying for extreme mass reduction (feed solids 18%–30%, output solids 85%–95%).

---

## 4. Statutory Compliance & Regulatory Framework

SLUDGEWISE AI models and enforces Indian environmental statutory requirements without hardcoding unverified legal assumptions:

* **HOWM Rules 2016 (Rule 8):** Maximum 90-day holding time in storage yards. Automated alerts trigger when batches approach statutory holding thresholds.
* **HOWM Rules 2016 (Rule 16):** Form 10 hazardous waste movement tracking with 7-copy manifest reconciliation and Emergency Response Card (TREMCARD) verification.
* **HOWM Rules 2016 (Rule 9):** Priority utilization of high-calorific or mineral-rich sludge for Cement Kiln Co-Processing (AFR) over landfilling.
* **Environment (Protection) Act, 1986 & CPCB Guidelines:** Periodic certified laboratory testing for heavy metals (Cr, Pb, Cd, Ni, Zn, Cu, As) and Toxicity Characteristic Leaching Procedure (TCLP).
* **KSPCB / SPCB Consent to Operate (CTO) Conditions:** Impermeable concrete bunding (minimum 300 mm freeboard), 110% secondary containment, leachate collection sumps, and statutory hazardous labelling placards.
* **Verification Required Tracking:** Local site consent variations are clearly designated as `Verification Required` with user-configurable requirement and official document reference fields.

---

## 5. Technology Stack

* **Backend Framework:** Python 3.10+ with Flask 3.1.2
* **ORM & Database:** SQLAlchemy 2.0+ with SQLite (ACID-compliant relational database)
* **Authentication & RBAC:** Flask-Login with Werkzeug PBKDF2/SHA256 password hashing
* **Document & Report Generation:**
  * **ReportLab 4.4+:** Two-pass `NumberedCanvas` generating publication-grade PDFs with running headers and `Page X of Y` footers.
  * **OpenPyXL 3.1+:** Formatted Excel workbooks with colored headers, borders, numeric alignment, and column auto-widths.
* **Frontend Architecture:** HTML5, CSS3, JavaScript (Vanilla ES6+), Bootstrap 5.3, Bootstrap Icons, Google Fonts (Plus Jakarta Sans & JetBrains Mono)
* **Telemetry & Visualisation:** Chart.js 4.4 for operational telemetry (generation trends, moisture profiles, cost sensitivity charts)

---

## 6. Installation & Setup Instructions (Windows / Local Deployment)

### Prerequisites
* Windows 10/11
* Python 3.10 or higher installed and added to `PATH`
* Git (optional, for cloning)

### Step 1: Open Project in VS Code or Terminal
Open PowerShell or Windows Command Prompt in the project folder:
```powershell
cd c:\Users\hp\OneDrive\Desktop\SLUDGEWISE_AI
```

### Step 2: Create and Activate Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
*(If PowerShell restricts script execution, run: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`)*

### Step 3: Install Required Dependencies
```powershell
pip install -r requirements.txt
```

### Step 4: Initialise & Seed the Database
Run the comprehensive seed script to create all database tables and populate production demo data:
```powershell
python seed.py
```

### Step 5: Start the Application
```powershell
python run.py
```
The application will launch on: **`http://127.0.0.1:5000/`**

---

## 7. Pre-Configured Demo Credentials

The database comes pre-seeded with 4 accounts representing the four operational roles:

| Role | Username | Email | Password | Access Privileges |
|---|---|---|---|---|
| **Admin** | `admin` | `admin@sludgewise.ai` | `Admin@123` | Full administrative access, user management, system parameters, demo dataset reset. |
| **Plant Engineer** | `engineer` | `engineer@sludgewise.ai` | `Engineer@123` | Generation logging, technology recommendation engine, volume reduction simulator, cost analysis. |
| **EHS Officer** | `ehs` | `ehs@sludgewise.ai` | `Ehs@123` | Compliance checklist updates, evidence review, yard safety inspections, Form 10 audits. |
| **Operator** | `operator` | `operator@sludgewise.ai` | `Operator@123` | Daily operational logging, storage allocations, vehicle weighbridge receipt recordings. |

---

## 8. Sample 12-Step Demonstration Workflow

For evaluators, follow this end-to-end workflow to demonstrate the full capabilities of SLUDGEWISE AI:

1. **Log In:** Go to `http://127.0.0.1:5000/` and sign in with `admin@sludgewise.ai` / `Admin@123`.
2. **Dashboard Overview:** Review the 12 live operational KPIs, real-time Chart.js telemetry, active regulatory alerts banner, and statutory compliance status card.
3. **Record Daily Generation:** Navigate to **Sludge Generation** (`/generation/`), click **Add Daily Record**, and log `3,500 m³` wastewater and `11,000 kg` wet sludge at `96.5%` moisture. Notice the automatic calculation of `3.14 kg/m³` generation rate, dry solids, and water mass.
4. **Log Laboratory Characterisation:** Navigate to **Laboratory Analysis** (`/characterisation/`), view existing NABL test results, and click **Record Lab Test** to enter pH, TSS, COD, and heavy metals (Cr, Pb, Cd) with compliance evaluation.
5. **Diagnose Handling Difficulty:** Navigate to **Handling Difficulties** (`/handling/`), examine the filter cloth blinding and polymer overdose records with explainable engineering root-cause guidance and corrective action steps.
6. **Generate Treatment Recommendations:** Navigate to **Treatment Recommendations** (`/recommendations/`), enter operational parameters (`Biological Sludge`, `97%` initial moisture, `30%` desired solids), click **Evaluate Technologies**, and view the multi-criteria suitability ranking with technical pros/cons.
7. **Simulate Volume Reduction:** Navigate to **Volume Reduction Simulator** (`/simulator/`), select **Belt Filter Press**, initial mass `12,000 kg` at `97%` moisture to target `25%` solids. View the exact dry solids conservation, `10,560 kg` water removed, and `88%` mass reduction.
8. **Analyze Financial Costs:** Navigate to **Cost Analysis** (`/cost-analysis/`), select **Filter Press vs Centrifuge**, and review the automated CAPEX, OPEX, cost per dry ton, and 3-scenario sensitivity chart.
9. **Assign Batch to Storage Yard:** Navigate to **Storage Management** (`/lifecycle/storage`), inspect the storage bays, verify capacity limits, and assign dewatered sludge to an active holding bay.
10. **Conduct Safety Inspection:** Navigate to **Storage Inspections**, log an environmental safety inspection checking for leakage, leachate sumps, odour, and ventilation.
11. **Dispatch Transport with Form 10 Manifest:** Navigate to **Transportation** (`/lifecycle/transport`), click **Dispatch Consignment**, enter transporter authorization, GPS vehicle registration, driver license, and generate the Form 10 tracking manifest.
12. **Verify Final Disposal & Export Dossier:** Navigate to **Disposal Tracking** (`/lifecycle/disposal`) to review cement kiln AFR receipt. Finally, go to **Reports** (`/reports/`) and click **Download Master Dossier (PDF)** to view the complete publication-ready ReportLab audit dossier with running page numbers.

---

## 9. Automated Testing

SLUDGEWISE AI includes a complete automated test suite in `test_app.py` covering all unit operations, engineering calculations, routes, RBAC security, PDF/Excel generation, and the 12-step end-to-end integration workflow.

To execute the test suite:
```powershell
python test_app.py
```

### Verified Test Coverage (23 Tests, 100% Passing):
* `test_unauthenticated_redirect`: Unauthenticated access redirection to login.
* `test_dashboard_integration_all_phases`: Dashboard integration across all 15 modules.
* `test_generation_tracker_workflow`: Daily wastewater logging, generation rate calculation, dry solids conservation.
* `test_characterisation_workflow`: Laboratory test logging and heavy metal toxicity evaluation.
* `test_handling_issues_workflow`: Diagnostic issues logging, causes, and corrective action workflows.
* `test_treatment_technologies_catalog`: Verification of all 7 industrial technologies in catalog.
* `test_recommendation_engine_scoring`: Hybrid multi-criteria ranking algorithm and score weighting.
* `test_volume_reduction_simulation_math`: Pure mathematical verification of dry solids conservation formulas.
* `test_simulator_web_routes`: Simulator form submission, mass reduction calculation, scenario matrix.
* `test_cost_analysis_engine_calculations`: Financial CAPEX, OPEX, electricity, chemical, and scenario math.
* `test_cost_analysis_web_routes`: Technology financial comparison views and scenario generation.
* `test_phase6_storage_capacity_enforcement`: Prevention of storage bay overflow beyond available capacity.
* `test_phase6_internal_transfer`: Sludge transfers between bays with source/target balance tracking.
* `test_phase6_inspection_alerts`: Safety hazard inspection flags (leakage, spillage, overflow risk).
* `test_phase6_transport_dispatch_and_status_transitions`: Form 10 manifest validation and state machine transitions.
* `test_phase6_disposal_confirmation_and_duplicate_prevention`: Final destruction confirmation and duplicate prevention.
* `test_phase6_lifecycle_timeline_and_routes`: 5-stage chain of custody timeline aggregation.
* `test_phase7_compliance_dashboard_and_checklist`: Compliance console, checklist updates, and atomic audit logging.
* `test_phase7_statutory_framework_and_verification`: Statutory frameworks library and toggling `Verification Required` $\to$ `Verified`.
* `test_phase7_compliance_alerts`: Automated detection of missing certificates, manifests, and overdue inspections.
* `test_phase8_pdf_and_excel_exports`: PDF generation (`%PDF-` validation) and Excel export across 12 modules.
* `test_phase8_settings_and_user_management`: System settings configuration and RBAC role restrictions.
* `test_phase8_end_to_end_integrated_workflow`: Full 12-step integrated industrial sludge lifecycle test.

---

## 10. Folder Structure

```
SLUDGEWISE_AI/
├── app/
│   ├── __init__.py                 # Flask application factory & blueprint registration
│   ├── models.py                   # SQLAlchemy ORM models (22 industrial models)
│   ├── engine/                     # Engineering calculation & decision engines
│   │   ├── diagnostics.py          # Generation metrics & diagnostic root-cause intelligence
│   │   ├── recommendations.py      # Multi-criteria scoring & technology recommendation engine
│   │   ├── simulator.py            # Mass balance & volume reduction engineering simulator
│   │   ├── cost_analysis.py        # CAPEX / OPEX / sensitivity financial comparison engine
│   │   ├── lifecycle.py            # Custody, storage capacity, inspection, logistics engine
│   │   ├── compliance.py           # Regulatory framework, 4-pillar checklist & alerts engine
│   │   └── reports.py              # ReportLab PDF & OpenPyXL Excel generation engine
│   ├── routes/                     # Blueprint controllers
│   │   ├── auth.py                 # Authentication (Login/Logout/RBAC)
│   │   ├── dashboard.py            # Central operational dashboard & KPI aggregator
│   │   ├── generation.py           # Sludge generation tracker routes
│   │   ├── characterisation.py     # Laboratory analysis & report upload routes
│   │   ├── handling.py             # Handling difficulty analysis routes
│   │   ├── recommendations.py      # Recommendation engine routes
│   │   ├── simulator.py            # Volume reduction simulator routes
│   │   ├── cost_analysis.py        # Cost analysis & technology comparison routes
│   │   ├── lifecycle.py            # Storage, inventory, transport & disposal routes
│   │   ├── compliance.py           # Statutory compliance & audit routes
│   │   ├── reports.py              # Advanced PDF & Excel export hub routes
│   │   └── settings.py             # System configuration & user management routes
│   ├── static/                     # Static assets
│   │   ├── css/custom.css          # Industrial dark/light styling & typography
│   │   ├── js/                     # Custom telemetry scripts
│   │   └── uploads/reports/        # Uploaded laboratory test certificates & manifests
│   └── templates/                  # Jinja2 HTML5 templates
│       ├── base.html               # Main industrial layout & 15-module sidebar navigation
│       ├── dashboard.html          # Operational dashboard with 12 KPIs
│       ├── login.html              # Secure credentials portal
│       ├── generation/             # Sludge generation tracker templates
│       ├── characterisation/       # Laboratory analysis & test entry templates
│       ├── handling/               # Handling difficulties & diagnostics templates
│       ├── recommendations/        # Technology recommendation templates
│       ├── simulator/              # Mass balance volume reduction simulator templates
│       ├── cost_analysis/          # Financial comparison & scenario analysis templates
│       ├── lifecycle/              # Storage, inventory, transport & disposal templates
│       ├── compliance/             # Regulatory compliance & audit checklist templates
│       ├── reports/                # Central 12-module reporting hub templates
│       └── settings/               # System configuration & user management templates
├── seed.py                         # Complete production database seeder
├── test_app.py                     # Master automated test suite (23/23 passing)
├── run.py                          # Local development server entrypoint
├── requirements.txt                # Python package dependencies
└── README.md                       # Comprehensive platform documentation
```

---

## 11. Platform Architecture & Enterprise Highlights

When evaluating SLUDGEWISE AI:

1. **Authentic Industrial Realism:** Real industrial data from textile dyeing ETP, bulk drug CETP, and dairy agro ETP with authentic chemical dosages, operational issues, and actual Indian rupee costs.
2. **Explainable AI, Not a Black Box:** Recommendations explain *why* each technology is suggested (solids capture, footprint, polymer consumption) without synthetic ML claims.
3. **Zero Data Silos:** Sludge moves seamlessly from daily generation $\to$ lab analysis $\to$ recommendation $\to$ simulator $\to$ financial analysis $\to$ storage yard $\to$ transport manifest $\to$ final disposal $\to$ compliance audit dossier.
4. **Publication-Ready Outputs:** Instant one-click PDF and Excel downloads designed to meet SPCB/CPCB environmental audit filing standards.
5. **Strict Data & Transaction Integrity:** Zero division-by-zero errors, strict capacity protection preventing storage yard overflow, immutable audit logs for compliance actions, and BCrypt password security.

---

*SLUDGEWISE AI – Smart Industrial Sludge Management & Decision Support System*  
*Industrial Sludge Analysis, Optimisation & Management*
