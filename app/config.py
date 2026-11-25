import os

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(os.path.dirname(__file__))), '.env'))
except Exception:
    pass


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'sludgewise-ai-enterprise-secret-key-2026')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))

    # Handle Render / Heroku DATABASE_URL format (postgres:// -> postgresql://)
    _db_url = os.environ.get('DATABASE_URL')
    if _db_url:
        if _db_url.startswith('postgres://'):
            _db_url = _db_url.replace('postgres://', 'postgresql://', 1)
        SQLALCHEMY_DATABASE_URI = _db_url
    else:
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'sludgewise.db')}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
    }
    UPLOAD_FOLDER = os.path.join(os.path.dirname(BASE_DIR), 'instance', 'uploads', 'reports')
    LEGACY_UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'reports')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'xlsx', 'csv', 'txt'}
    APP_NAME = "SLUDGEWISE AI"
    APP_TAGLINE = "Smart Sludge Management & Decision Support System"
    PLATFORM_TITLE = "Industrial Sludge Analysis, Optimisation & Management"
    INDUSTRY_PARTNER = "Industrial ETP Operations"
    PROBLEM_STATEMENT = "Industrial Sludge Analysis, Optimisation & Management"
