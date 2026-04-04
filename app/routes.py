from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, flash
from flask_login import login_required, current_user
from .models import User, Contenu
from . import db
from openai import OpenAI
from werkzeug.security import check_password_hash
from . import login_manager
from flask_login import login_user
import re


main = Blueprint('main', __name__)

# --- CLIENT OPENAI ---
client = OpenAI(
    api_key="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",
    base_url="https://openrouter.ai/api/v1"
)




@main.route('/')
def home():
    return redirect(url_for('main.login'))



@main.route('/dashboard')
def dashboard():
    page_id = 120034961097169
    access_token = ""

    followers = 0
    previous_followers = 1000
    growth_percent = 0

    if access_token != "TON_ACCESS_TOKEN":
        try:
            import requests
            url = f"https://graph.facebook.com/v18.0/{page_id}"
            params = {
                "fields": "followers_count",
                "access_token": access_token
            }
            response = requests.get(url, params=params, timeout=5)
            data = response.json()

            if "error" not in data:
                followers = data.get("followers_count", 0)
                if previous_followers > 0:
                    growth_percent = ((followers - previous_followers) / previous_followers) * 100
        except Exception as e:
            print("Erreur API :", e)

    return render_template(
        "dashboard.html",
        followers=followers,
        growth_percent=growth_percent
    )




@main.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)  # <-- connexion ici
            return redirect(url_for('main.dashboard'))
        else:
            flash("Email ou mot de passe incorrect")
    return render_template('login.html')



@main.route('/inscription', methods=['GET', 'POST'])
def inscription():
    if request.method == 'POST':
        nom = request.form.get('nom')
        email = request.form.get('email')
        password = request.form.get('password')
        confirmer = request.form.get('confirmer')

        if User.query.filter_by(email=email).first():
            flash("Cet email existe déjà")
            return redirect(url_for('main.inscription'))
        if password != confirmer:
            flash("Les mots de passe ne correspondent pas")
            return redirect(url_for('main.inscription'))

        user = User(nom=nom, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash("Compte créé avec succès ! Connecte-toi")
        return redirect(url_for('main.login'))

    return render_template('inscription.html')





@main.route('/creation')
@login_required
def creation():
    return render_template('creation.html')


# --- ROUTES IA ---
@main.route("/generate_content", methods=["POST"])
@login_required
def generate_content():
    user_message = request.json.get("message", "")
    if not user_message:
        return jsonify({"message": "Message vide"}), 400

    if "chat_history" not in session:
        session["chat_history"] = []

    session["chat_history"].append({"role": "user", "content": user_message})
    session["chat_history"] = session["chat_history"][-10:]

    try:
        response = client.chat.completions.create(
            model="openai/gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": """Tu es un *puissant* créateur de contenu francophone pour les réseaux sociaux.
    Ta mission :
    1. On te donne un TITRE : tu commences par le reformuler en un titre plus accrocheur.
    2. Tu écris ensuite un texte optimisé pour Facebook, en style conversationnel, avec un hook au début et un appel à l’action à la fin.
    3. Tu ajoutes à la fin du post une liste de hashtags pertinents (5 à 10)., en minuscules, sans accents, au format : #exempleHashtag.
    4. Le contenu doit être original, clair, adapté à un public africain francophone (style naturel, pas trop formel).
    5. Le texte doit commencer naturellement (pas de "hey" répété inutilement).
    6. Évite les répétitions et sois fluide.

Réponds uniquement avec :
- le titre (une seule ligne)
- le contenu directement (sans étiquette)
- les hashtags à la fin
"""
},

                *session["chat_history"]
            ],
            max_tokens=1000
        )

        bot_message = response.choices[0].message.content
        session["chat_history"].append({"role": "assistant", "content": bot_message})
        session["last_generated"] = bot_message

        return jsonify({"message": bot_message})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"message": "Erreur serveur"}), 500






@main.route("/validate_content", methods=["POST"])
@login_required
def validate_content():
    data = request.get_json()

    approved = data.get("approved", False)
    content = data.get("content")

    if not content:
        return jsonify({"error": "Aucun contenu reçu"}), 400

    # Séparation titre / description

    # Nettoyage complet
    content_clean = content

    # Supprimer "Texte pour Facebook" (toutes formes)
    content_clean = re.sub(r"(?i)\*?\*?\s*texte pour facebook\s*:?\s*\*?\*?", "", content_clean)

    # Supprimer "Hashtags"
    content_clean = re.sub(r"(?i)\*?\*?\s*hashtags\s*:?\s*\*?\*?", "", content_clean)

    # Supprimer "Titre reformulé"
    content_clean = re.sub(r"(?i)\*?\*?\s*titre reformulé\s*:?\s*\*?\*?", "", content_clean)

    # Supprimer les ** (markdown)
    content_clean = content_clean.replace("**", "")

    # Nettoyer les espaces et lignes vides
    lignes = [l.strip() for l in content_clean.split("\n") if l.strip()]

    # Titre
    titre = lignes[0][:150] if lignes else "Sans titre"

    # Description
    description = "\n".join(lignes[1:]) if len(lignes) > 1 else ""




    try:
        nouveau = Contenu(
            titre=titre,
            description=description,
            statut="approuvé" if approved else "brouillon",
            auteur_id=current_user.id
        )

        db.session.add(nouveau)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Contenu enregistré avec succès"
        })

    except Exception as e:
        db.session.rollback()
        print("Erreur DB :", e)
        return jsonify({"error": "Erreur base de données"}), 500



@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@main.route('/contenus')
@login_required
def contenus():
    # Récupère tous les contenus de l'utilisateur depuis la base
    contenus = Contenu.query.filter_by(auteur_id=current_user.id).all()
    return render_template('contenus.html', contenus=contenus)





@main.route('/supprimer_contenu/<int:contenu_id>', methods=['DELETE'])
@login_required
def supprimer_contenu(contenu_id):
    contenu = Contenu.query.get_or_404(contenu_id)

    if contenu.auteur_id != current_user.id:
        return jsonify({"error": "Action non autorisée"}), 403

    try:
        db.session.delete(contenu)
        db.session.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.session.rollback()
        print("Erreur DB :", e)
        return jsonify({"error": "Erreur base de données"}), 500


@main.route('/api/contenus')
@login_required
def api_contenus():
    # Récupère tous les contenus de l'utilisateur
    contenus = Contenu.query.filter_by(auteur_id=current_user.id).all()

    # Transforme en liste de dictionnaires
    data = []
    for c in contenus:
        data.append({
            "id": c.id,
            "titre": c.titre,
            "description": c.description,
            "date_creation": c.date_creation.strftime('%d/%m/%Y %H:%M') if c.date_creation else "-",
            "statut": c.statut,
            "image_url": c.image_url or "-",
            "auteur_id": c.auteur_id
        })

    return jsonify({"data": data})