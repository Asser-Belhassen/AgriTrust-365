import sys
from pathlib import Path
from flask import Flask

# Add parent directory to path to import core modules
ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.append(str(Path(__file__).parent)) # Ensure web directory is in path for blueprints

from routes.auth import auth_bp
from routes.claims import claims_bp
from routes.admin import admin_bp
from routes.api import api_bp
from routes.preventive import preventive_bp
from routes.export import export_bp
from database import init_db

def create_app():
    app = Flask(__name__, static_folder='static', template_folder='templates')
    app.config['SECRET_KEY'] = 'insurance-secret-key-super-secure'
    
    # Initialize Database (SQLite)
    init_db()
    
    # Register Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(claims_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(preventive_bp)
    app.register_blueprint(export_bp)
    
    return app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)