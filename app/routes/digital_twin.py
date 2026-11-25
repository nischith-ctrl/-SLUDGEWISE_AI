"""
SLUDGEWISE AI – Verified-Infrastructure 3D Digital Twin & Predictive Time-Machine Routes
"""

from flask import Blueprint, render_template, request, jsonify, session
from flask_login import login_required, current_user

from app.models import (
    db, Plant, WastewaterLog, SludgeBatch, LabAnalysis,
    DewateringLog, StorageArea, TransportRecord, HandlingIssue
)
from app.engine.digital_twin_3d import (
    SCENARIO_PRESETS,
    build_verified_3d_twin_state,
    compile_nim_whatif_scenario,
)

digital_twin_bp = Blueprint("digital_twin", __name__, url_prefix="/digital-twin")

_DB_MODELS = {
    "WastewaterLog": WastewaterLog,
    "SludgeBatch": SludgeBatch,
    "LabAnalysis": LabAnalysis,
    "DewateringLog": DewateringLog,
    "StorageArea": StorageArea,
    "TransportRecord": TransportRecord,
    "HandlingIssue": HandlingIssue,
}


def _resolve_plant(explicit_pid=None):
    plants = Plant.query.order_by(Plant.id.asc()).all()
    pid = explicit_pid or request.args.get("plant_id", type=int) or session.get("active_plant_id")
    plant = db.session.get(Plant, int(pid)) if pid else None
    if not plant:
        plant = current_user.plant or (plants[0] if plants else None)
    return plant, plants


@digital_twin_bp.route("/", methods=["GET"])
@login_required
def index():
    plant, plants = _resolve_plant()
    scenario_key = request.args.get("scenario", "live_bau")
    twin_state = build_verified_3d_twin_state(plant, _DB_MODELS, scenario_key=scenario_key)
    return render_template(
        "digital_twin/index.html",
        plant=plant,
        plants=plants,
        scenarios=SCENARIO_PRESETS,
        twin_state=twin_state,
    )


@digital_twin_bp.route("/api/state", methods=["GET"])
@login_required
def api_state():
    plant, _ = _resolve_plant()
    scenario_key = request.args.get("scenario", "live_bau")
    return jsonify(build_verified_3d_twin_state(plant, _DB_MODELS, scenario_key=scenario_key))


@digital_twin_bp.route("/api/whatif", methods=["POST"])
@login_required
def api_whatif():
    data = request.get_json(silent=True) or {}
    plant, _ = _resolve_plant(data.get("plant_id"))
    prompt = data.get("prompt", "")
    state = compile_nim_whatif_scenario(prompt, plant, _DB_MODELS)
    return jsonify(state)
