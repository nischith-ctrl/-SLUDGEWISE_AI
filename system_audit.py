import sys
from app import create_app
from app.models import db, User, Plant, SludgeBatch

app = create_app()

print("=" * 60)
print("SLUDGEWISE AI – System Route & Configuration Audit")
print("=" * 60)

with app.app_context():
    print(f"App Name: {app.config.get('APP_NAME')}")
    print(f"Database URI: {app.config.get('SQLALCHEMY_DATABASE_URI')}")
    print(f"Upload Folder: {app.config.get('UPLOAD_FOLDER')}")
    print(f"Testing Mode: {app.config.get('TESTING')}")

    user_count = User.query.count()
    plant_count = Plant.query.count()
    batch_count = SludgeBatch.query.count()
    print(f"DB Records: Users={user_count}, Plants={plant_count}, Batches={batch_count}")

rules = list(app.url_map.iter_rules())
print(f"\nTotal Registered Endpoints: {len(rules)}")
for r in sorted(rules, key=lambda x: x.rule):
    methods = [m for m in r.methods if m not in ('HEAD', 'OPTIONS')]
    print(f"{r.endpoint:35} {str(methods):20} {r.rule}")
