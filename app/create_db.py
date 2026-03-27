from app import create_app, db
from app.models import User  # <-- importe ton modèle depuis models.py

app = create_app()

with app.app_context():
    db.create_all()
    print("Tables créées avec succès !")