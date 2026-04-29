from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
from config import Config
import requests

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
scheduler = BackgroundScheduler()


# =========================
# FACEBOOK
# =========================
def publier_sur_facebook(message, page_id, access_token):
    url = f"https://graph.facebook.com/{page_id}/feed"

    payload = {
        "message": message,
        "access_token":"EAAMNAnSWJiMBRQIFqRzCWP53dCccmnkAxyXNdGZAByf1QYVR3ZCB1KXgMUXI72l60eEb9Kh0ib8lTwAe6X9vvOT7XtJzYZAZBZA8sA7zGfuuYhOOU0nJW2xZBRa6hKqJSIvxJdHpdpjdvZCyf7bpuvT7TiyTrK3ZBKJaf6lZAlSCJPydsGOJ3aghbpBh4JPCYv6SwoZCzq0xFPXQ3aYTs1sJwdZCjxhEGonO0efWCZCFEq8M"
    }

    return requests.post(url, data=payload).json()


# =========================
# JOB AUTOMATIQUE
# =========================
from datetime import datetime
import requests


def verifier_et_publier(app):
    with app.app_context():
        from .models import Planification, Parametre

        now = datetime.now()

        param = Parametre.query.first()
        if not param:
            print("❌ Paramètres Facebook manquants")
            return

        planifs = Planification.query.filter(
            Planification.date_programmee <= now,
            Planification.statut == "en_attente"
        ).all()

        print(f"📌 Planifications trouvées: {len(planifs)}")

        for p in planifs:
            try:
                contenu = p.contenu

                message = f"{contenu.titre}\n\n{contenu.description}"

                result = publier_sur_facebook(
                    message,
                    param.facebook_page_id,
                    param.facebook_access_token
                )

                if result.get("id"):
                    p.statut = "publie"
                    contenu.statut = "publié"
                else:
                    p.statut = "erreur"

            except Exception as e:
                print("❌ Erreur publication:", e)
                p.statut = "erreur"

        db.session.commit()





# =========================
# APP FACTORY
# =========================
def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    app.config['SECRET_KEY'] = 'Doriane12'

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    login_manager.login_view = 'main.login'

    from . import routes
    app.register_blueprint(routes.main)

    with app.app_context():
        db.create_all()

    # =========================
    # SCHEDULER (IMPORTANT FIX)
    # =========================
    if not scheduler.running:
        scheduler.add_job(
            func=verifier_et_publier,
            trigger='interval',
            minutes=1,
            args=[app],
            id="facebook_auto_publish",
            replace_existing=True
        )
        scheduler.start()

        print("🚀 Scheduler démarré avec succès")

    return app