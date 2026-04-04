"""
Ce fichier permet d'initialiser toutes les dépendances ou librairies que nous allons utiliser.
"""

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from config import Config

# --- Instances globales ---
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    # Définir la clé secrète
    app.secret_key = 'Doriane12'  # Remplace par une clé unique

    # Initialiser les extensions avec l'application
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    # Configurer Flask-Login
    login_manager.login_view = 'main.login'       # page de login si non connecté
    login_manager.login_message_category = 'info' # catégorie du message flash

    with app.app_context():
        # Importer et enregistrer les blueprints
        from . import routes
        app.register_blueprint(routes.main)

        # Créer les tables si elles n'existent pas
        db.create_all()

    return app