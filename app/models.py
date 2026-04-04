from . import db
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin  # <-- important
from datetime import datetime



class User(db.Model, UserMixin):  # <-- ajouter UserMixin
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), default='employe')

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password, password)


class Contenu(db.Model):
    __tablename__ = 'contenus'
    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)
    statut = db.Column(db.String(50), default='')
    image_url = db.Column(db.String(200), nullable=True)
    auteur_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    auteur = db.relationship('User', backref=db.backref('contenus', lazy=True))