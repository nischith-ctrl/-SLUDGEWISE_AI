import os
from app import create_app
from app.models import db

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"================================================================")
    print(f"  SLUDGEWISE AI – Smart Sludge Management & Decision Support    ")
    print(f"  Industrial Sludge Analysis, Optimisation & Management         ")
    print(f"  Running on: http://127.0.0.1:{port}                           ")
    print(f"  Admin: admin@sludgewise.ai / Admin@123                        ")
    print(f"  Engineer: engineer@sludgewise.ai / Engineer@123               ")
    print(f"================================================================")
    app.run(host='127.0.0.1', port=port, debug=True)
