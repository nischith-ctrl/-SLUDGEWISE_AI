from flask import Flask, request, session, redirect, url_for
from flask_login import LoginManager, login_required
from app.config import Config
from app.models import db, User, Plant
from app.security import init_security, is_safe_redirect_url

login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access the SludgeWise Industrial Control Console.'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure upload directory exists outside public static folder
    upload_dir = app.config.get('UPLOAD_FOLDER')
    if upload_dir:
        import os
        os.makedirs(upload_dir, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    init_security(app)

    # Register Blueprints
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.generation import generation_bp
    from app.routes.characterisation import characterisation_bp
    from app.routes.handling import handling_bp
    from app.routes.recommendations import recommendations_bp
    from app.routes.simulator import simulator_bp
    from app.routes.cost_analysis import cost_analysis_bp
    from app.routes.lifecycle import lifecycle_bp
    from app.routes.compliance import compliance_bp
    from app.routes.gap_analysis import gap_analysis_bp
    from app.routes.reports import reports_bp
    from app.routes.settings import settings_bp
    from app.routes.ai_optimizer import ai_optimizer_bp
    from app.routes.worker_guardian import worker_guardian_bp
    from app.routes.digital_twin import digital_twin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(generation_bp)
    app.register_blueprint(characterisation_bp)
    app.register_blueprint(handling_bp)
    app.register_blueprint(recommendations_bp)
    app.register_blueprint(simulator_bp)
    app.register_blueprint(cost_analysis_bp)
    app.register_blueprint(lifecycle_bp)
    app.register_blueprint(compliance_bp)
    app.register_blueprint(gap_analysis_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(ai_optimizer_bp)
    app.register_blueprint(worker_guardian_bp)
    app.register_blueprint(digital_twin_bp)

    from app.engine.cost_analysis import format_inr
    app.jinja_env.filters['inr'] = format_inr

    @app.route('/favicon.ico')
    def favicon():
        return ('', 204)

    @app.route('/switch-facility', methods=['POST', 'GET'])
    @login_required
    def switch_facility():
        raw_pid = request.values.get('plant_id', '').strip()
        if raw_pid in ('', 'all', '0'):
            session.pop('active_plant_id', None)
        else:
            try:
                pid = int(raw_pid)
                if db.session.get(Plant, pid):
                    session['active_plant_id'] = pid
            except (ValueError, TypeError):
                pass
        nxt = request.values.get('next') or request.referrer
        if nxt and is_safe_redirect_url(nxt):
            return redirect(nxt)
        return redirect(url_for('dashboard.index'))

    @app.context_processor
    def inject_app_meta():
        global_plants = []
        active_plant = None
        active_pid = session.get('active_plant_id')
        try:
            global_plants = Plant.query.order_by(Plant.id.asc()).all()
            if active_pid:
                active_plant = db.session.get(Plant, int(active_pid))
        except Exception:
            pass
        return {
            'APP_NAME': app.config.get('APP_NAME', 'SLUDGEWISE AI'),
            'APP_TAGLINE': app.config.get('APP_TAGLINE', 'Smart Sludge Management & Decision Support System'),
            'PLATFORM_TITLE': app.config.get('PLATFORM_TITLE', 'Industrial Sludge Analysis, Optimisation & Management'),
            'INDUSTRY_PARTNER': app.config.get('INDUSTRY_PARTNER', 'Industrial ETP Operations'),
            'PROBLEM_STATEMENT': app.config.get('PROBLEM_STATEMENT', 'Industrial Sludge Analysis, Optimisation & Management'),
            'GLOBAL_PLANTS': global_plants,
            'ACTIVE_PLANT_ID': active_plant.id if active_plant else None,
            'ACTIVE_PLANT': active_plant
        }

    with app.app_context():
        try:
            db.create_all()
            from app.engine.bootstrap import seed_default_accounts_if_empty, sync_production_admin_from_env
            seed_default_accounts_if_empty()
            sync_production_admin_from_env()
        except Exception as e:
            app.logger.warning(f"Database table verification/bootstrap notice: {e}")

    return app
