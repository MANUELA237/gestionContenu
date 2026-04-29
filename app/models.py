from . import db
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from datetime import datetime


class User(db.Model, UserMixin):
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
    image_url = db.Column(db.String(200), nullable=True)

    date_creation = db.Column(db.DateTime, default=datetime.utcnow)

    statut = db.Column(db.String(50), default="en_attente")

    validation_admin = db.Column(db.Boolean, default=False)
    validation_departement = db.Column(db.Boolean, default=False)

    auteur_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    auteur = db.relationship('User', backref='contenus')

    def update_statut(self):
        if self.validation_admin and self.validation_departement:
            self.statut = "publie"
        else:
            self.statut = "en_attente"




class Parametre(db.Model):
    __tablename__ = 'parametres'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))

    facebook_access_token = db.Column(db.Text)
    facebook_page_id = db.Column(db.String(100))
    facebook_page_name = db.Column(db.String(255))
    auto_publish = db.Column(db.Boolean, default=False)
    default_prompt = db.Column(db.Text)


class Planification(db.Model):
    __tablename__ = 'planification'

    id = db.Column(db.Integer, primary_key=True)

    contenu_id = db.Column(
        db.Integer,
        db.ForeignKey('contenus.id'),
        nullable=False
    )

    date_programmee = db.Column(db.DateTime, nullable=False)
    statut = db.Column(db.String(20), default='en_attente')

    contenu = db.relationship('Contenu', backref='planifications')