import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'sludgewise-ai-enterprise-secret-key-2026')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL', f"sqlite:///{os.path.join(BASE_DIR, 'sludgewise.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'reports')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'xlsx', 'csv', 'txt'}
    APP_NAME = "SLUDGEWISE AI"
    APP_TAGLINE = "Smart Sludge Management & Decision Support System"
    PLATFORM_TITLE = "Industrial Sludge Analysis, Optimisation & Management"
    INDUSTRY_PARTNER = "Industrial ETP Operations"
    PROBLEM_STATEMENT = "Industrial Sludge Analysis, Optimisation & Management"
