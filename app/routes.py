import requests
from flask import Blueprint, render_template, request, redirect, url_for, flash
from .models import User
from . import db
from openai import OpenAI
from flask import request, jsonify
from flask import Flask, render_template, request, jsonify
from werkzeug.security import check_password_hash

main = Blueprint('main', __name__)


@main.route('/')
def home():
    return redirect(url_for('main.login'))



@main.route('/dashboard')
def dashboard():
    page_id = 120034961097169
    access_token = "EAAMNAnSWJiMBRPlBDFABdg4TRcgZCXIjeDmVKZAfdCwZBM6vk62oQwRghUYjtpssgQNZA4FUgXWs9213nYvwlKZAJcyOY3Y3ggpuyHO7CZA9EaMLsuf5owQnNQHtYnZBlgZBnKO8D0qRjtOhCYhpTJhuItuIYrgX4KI1ZA7juttQXEBqic1X6e6Vlh72koP9pAx5A91nWW6Cq8vaLrX13qGTWTLpd4gvAbBGCTB6AA0PJeDgZCmujNq3I6e6wZAyVt6Y4wA1OmYWEaLpCYZD"

    followers = 0
    previous_followers = 1000  # Valeur précédente
    growth_percent = 0

    if access_token != "TON_ACCESS_TOKEN":
        try:
            url = f"https://graph.facebook.com/v18.0/{page_id}"
            params = {
                "fields": "followers_count",
                "access_token": access_token
            }
            response = requests.get(url, params=params, timeout=5)
            data = response.json()

            if "error" in data:
                print("Erreur API Facebook :", data["error"])
            else:
                followers = data.get("followers_count", 0)
                # Calcul du pourcentage
                if previous_followers > 0:
                    growth_percent = ((followers - previous_followers) / previous_followers) * 100

        except requests.exceptions.RequestException as e:
            print("Erreur requête Facebook :", e)
        except Exception as e:
            print("Erreur inattendue :", e)

    return render_template("dashboard.html", followers=followers, growth_percent=growth_percent)




@main.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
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

        user_exist = User.query.filter_by(email=email).first()
        if user_exist:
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
def creation():
    return render_template('creation.html')




client = OpenAI(
    api_key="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",
    base_url="https://openrouter.ai/api/v1"
)

@main.route("/generate_content", methods=["POST"])
def generate_content():
    user_message = request.json.get("message", "")

    try:
        response = client.chat.completions.create(
            model="openai/gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Tu es un assistant de création de contenu."},
                {"role": "user", "content": user_message}
            ],
            max_tokens=200
        )

        bot_message = response.choices[0].message.content

        return jsonify({"message": bot_message})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"message": str(e)}), 500