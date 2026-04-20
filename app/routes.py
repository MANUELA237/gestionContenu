from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, flash
from flask_login import login_required, current_user
from .models import User, Contenu
from . import db
from openai import OpenAI
from werkzeug.security import check_password_hash
from . import login_manager
from flask_login import login_user
import re
import requests
from flask_login import logout_user
from flask import redirect, url_for


main = Blueprint('main', __name__)

# --- CLIENT OPENAI ---
client = OpenAI(
    api_key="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",
    base_url="https://openrouter.ai/api/v1"
)




@main.route('/')
def home():
    return redirect(url_for('main.login'))




@main.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("main.login"))




@main.route('/dashboard')
def dashboard():

    page_id = "1073911515802942"
    access_token = "EAAMNAnSWJiMBRSXZB9JAGxuhLOuUiEwDzHEpxfjOnc6LW3ZATuCwSyxWtAyvBNPlrcpZCfFUY1MZC75VhxMFgWKckdDHVrorTwzdtCq4k86EgaFJoTSTinw156azroix7UPlOaDZBUnCbOsYB8DFTCsY0EyDqYJh7nOiJwSLr0NcrO5yeS2noik2PxjX4yCZCkEANWmZB8E4YGtQL5GcWmyZCKWSLflWYMqkhnKZBS3wZD"

    followers = 0
    previous_followers = 1000
    growth_percent = 0
    commentaires = []
    page_name = ""

    posts = []  # 🔥 IMPORTANT

    try:
        import requests

        # -------- Infos page --------
        url = f"https://graph.facebook.com/v18.0/{page_id}"
        params = {
            "fields": "name,followers_count",
            "access_token": access_token
        }

        response = requests.get(url, params=params, timeout=5)
        data = response.json()

        if "error" not in data:
            page_name = data.get("name", "Page inconnue")
            followers = data.get("followers_count", 0)

            if previous_followers > 0:
                growth_percent = ((followers - previous_followers) / previous_followers) * 100

        # -------- POSTS FACEBOOK --------
        posts_url = f"https://graph.facebook.com/v18.0/{page_id}/posts"
        posts_params = {
            "fields": "id,message,created_time",
            "limit": 10,
            "access_token": access_token
        }

        posts_response = requests.get(posts_url, params=posts_params, timeout=5)
        posts_data = posts_response.json()

        # 🔥 transformation pour graphe INOV
        for post in posts_data.get("data", []):
            posts.append({
                "date": post.get("created_time", "")[:10],
                "views": len(post.get("message", ""))  # fallback simple (sinon insights API)
            })

        # -------- COMMENTAIRES --------
        for post in posts_data.get("data", []):
            post_id = post.get("id")

            comments_url = f"https://graph.facebook.com/v18.0/{post_id}/comments"
            comments_params = {
                "fields": "from,message",
                "access_token": access_token
            }

            comments_response = requests.get(comments_url, params=comments_params, timeout=5)
            comments_data = comments_response.json()

            for comment in comments_data.get("data", []):
                commentaires.append({
                    "nom": comment.get("from", {}).get("name", "Inconnu"),
                    "message": comment.get("message", "")
                })

        commentaires = commentaires[:5]

    except Exception as e:
        print("Erreur API :", e)

    contenus = Contenu.query.filter_by(auteur_id=current_user.id)\
        .order_by(Contenu.date_creation.asc())\
        .all()

    return render_template(
        "dashboard.html",
        followers=followers,
        growth_percent=growth_percent,
        page_name=page_name,
        commentaires=commentaires,
        contenus=contenus,
        posts=posts   # 🔥 IMPORTANT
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



@main.route("/creation")
def creation():
    contenus = Contenu.query.order_by(Contenu.date_creation.desc()).all()

    return render_template(
        "creation.html",
        contenus=contenus
    )



@main.route("/generate_content", methods=["POST"])
@login_required
def generate_content():

    # ✅ FormData
    user_message = request.form.get("message", "")

    image = request.files.get("image")

    if not user_message and not image:
        return jsonify({"message": "Message vide"}), 400

    if "chat_history" not in session:
        session["chat_history"] = []

    session["chat_history"].append({
        "role": "user",
        "content": user_message
    })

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
    3. Tu ajoutes à la fin du post une liste de hashtags pertinents (5 à 10), en minuscules, sans accents, au format : #exempleHashtag.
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

        session["chat_history"].append({
            "role": "assistant",
            "content": bot_message
        })

        session["last_generated"] = bot_message

        return jsonify({"message": bot_message})

    except Exception as e:
        print("Erreur IA :", e)
        return jsonify({"message": "Erreur serveur IA"}), 500





@main.route("/validate_content", methods=["POST"])
@login_required
def validate_content():
    data = request.get_json()

    approved = data.get("approved", False)
    content = data.get("content")

    if not content:
        return jsonify({"error": "Aucun contenu reçu"}), 400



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




@main.route('/contenu/<int:id>')
@login_required
def detail_contenu(id):
    contenu = Contenu.query.get_or_404(id)

    if contenu.auteur_id != current_user.id:
        flash("Accès non autorisé")
        return redirect(url_for('main.contenus'))

    return render_template('detail_contenu.html', contenu=contenu)





@main.route('/publier_facebook/<int:id>', methods=['POST'])
@login_required
def publier_facebook(id):
    contenu = Contenu.query.get_or_404(id)

    if contenu.auteur_id != current_user.id:
        return jsonify({"error": "Non autorisé"}), 403

    page_id = "1073911515802942"
    access_token = "EAAMNAnSWJiMBRSXZB9JAGxuhLOuUiEwDzHEpxfjOnc6LW3ZATuCwSyxWtAyvBNPlrcpZCfFUY1MZC75VhxMFgWKckdDHVrorTwzdtCq4k86EgaFJoTSTinw156azroix7UPlOaDZBUnCbOsYB8DFTCsY0EyDqYJh7nOiJwSLr0NcrO5yeS2noik2PxjX4yCZCkEANWmZB8E4YGtQL5GcWmyZCKWSLflWYMqkhnKZBS3wZD"

    message = f"{contenu.titre}\n\n{contenu.description}"

    # Vérifie si un fichier image est envoyé
    image = request.files.get("image")

    try:
        if image:

            url = f"https://graph.facebook.com/v18.0/{page_id}/photos"
            files = {"source": (image.filename, image.stream, image.mimetype)}
            payload = {
                "caption": message,
                "access_token": access_token
            }
            response = requests.post(url, files=files, data=payload)
        else:
            # 📌 POST texte seulement
            url = f"https://graph.facebook.com/v18.0/{page_id}/feed"
            payload = {
                "message": message,
                "access_token": access_token
            }
            response = requests.post(url, data=payload)

        result = response.json()
        print("FB RESPONSE:", result)

        if "id" in result:
            contenu.statut = "publié"
            db.session.commit()
            return jsonify({"success": True})
        else:
            return jsonify({"error": result})

    except Exception as e:
        return jsonify({"error": str(e)})




@main.route('/modifier_contenu/<int:id>', methods=['PUT'])
@login_required
def modifier_contenu(id):
    contenu = Contenu.query.get_or_404(id)

    # sécurité : seul l’auteur peut modifier
    if contenu.auteur_id != current_user.id:
        return jsonify({"error": "Non autorisé"}), 403

    data = request.get_json()

    titre = data.get("titre")
    description = data.get("description")

    # validation
    if not titre or not description:
        return jsonify({"error": "Titre ou description vide"}), 400

    try:
        contenu.titre = titre
        contenu.description = description

        db.session.commit()

        return jsonify({"success": True})

    except Exception as e:
        db.session.rollback()
        print(e)
        return jsonify({"error": "Erreur serveur"}), 500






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

    contenus = Contenu.query.filter_by(auteur_id=current_user.id).all()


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




def get_facebook_posts():
    page_id = "1073911515802942"

    access_token = "EAAMNAnSWJiMBRSXZB9JAGxuhLOuUiEwDzHEpxfjOnc6LW3ZATuCwSyxWtAyvBNPlrcpZCfFUY1MZC75VhxMFgWKckdDHVrorTwzdtCq4k86EgaFJoTSTinw156azroix7UPlOaDZBUnCbOsYB8DFTCsY0EyDqYJh7nOiJwSLr0NcrO5yeS2noik2PxjX4yCZCkEANWmZB8E4YGtQL5GcWmyZCKWSLflWYMqkhnKZBS3wZD"

    url = f"https://graph.facebook.com/v18.0/{page_id}/feed"
    params = {
        "fields": "message,created_time,full_picture,permalink_url,comments.summary(true),reactions.summary(true),insights.metric(post_impressions_unique)",
        "access_token": access_token
    }

    try:
        response = requests.get(url, params=params)
        data = response.json()


        if "error" in data:
            print(f"--- ERREUR FACEBOOK API --- : {data['error'].get('message')}")
            return []

        posts = data.get("data", [])
        formatted_posts = []

        for post in posts:

            views = 0
            if 'insights' in post:
                for item in post['insights'].get('data', []):
                    if item['name'] == 'post_impressions_unique':
                        views = item['values'][0]['value']


            formatted_posts.append({
                'message': post.get('message', 'Aucun texte'),
                'full_picture': post.get('full_picture'),
                'created_time': post.get('created_time', ''),
                'views': views,
                'comment_count': post.get('comments', {}).get('summary', {}).get('total_count', 0),
                'interaction_count': post.get('reactions', {}).get('summary', {}).get('total_count', 0),
                'permalink_url': post.get('permalink_url')
            })

        return formatted_posts

    except Exception as e:
        print(f"Erreur de connexion : {e}")
        return []





@main.route('/facebook_posts')
@login_required
def facebook_posts():

    posts = get_facebook_posts()


    if not posts:
        posts = []

    return render_template('facebook_posts.html', posts=posts)



@main.route("/delete_facebook_post", methods=["POST"])
@login_required
def delete_facebook_post():
    data = request.get_json()
    permalink = data.get("permalink")


    return jsonify({
        "success": True,
        "message": "Suppression simulée (Facebook API nécessite post_id)"
    })



from datetime import datetime, timedelta

@main.route("/rapports")
@login_required
def rapports():

    period = request.args.get("period", type=int)
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    today = datetime.today()

    # 🔥 DATES
    if period:
        start = today - timedelta(days=period)
        end = today
    elif start_date and end_date:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    else:
        period = 30
        start = today - timedelta(days=30)
        end = today

    posts = get_facebook_posts()

    filtered_posts = []

    total_views = 0
    total_comments = 0
    total_interactions = 0

    # 🔥 FILTRAGE
    for p in posts:

        post_date = p.get("created_time", "")

        if post_date:
            try:
                post_dt = datetime.strptime(post_date[:10], "%Y-%m-%d")

                if post_dt < start or post_dt > end:
                    continue

            except:
                pass

        views = p.get("views", 0)
        comments = p.get("comment_count", 0)
        interactions = p.get("interaction_count", 0)

        total_views += views
        total_comments += comments
        total_interactions += interactions

        filtered_posts.append({
            "date": post_date,
            "message": p.get("message", ""),
            "views": views,
            "likes": interactions,
            "comments": comments
        })

    # 🔥 ICI ON CRÉE STATS (IMPORTANT)
    stats = {
        "vues": total_views,
        "commentaires": total_comments,
        "interactions": total_interactions,
        "posts": len(filtered_posts)
    }

    return render_template(
        "rapports.html",
        posts=filtered_posts,
        stats=stats,
        start_date=start_date,
        end_date=end_date,
        period=period
    )




@main.route("/rapports/print")
@login_required
def print_rapport():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    posts = get_facebook_posts()
    filtered_posts = []

    total_views = 0
    total_comments = 0
    total_interactions = 0

    for p in posts:

        post_date = p.get("created_time", "")

        if post_date:
            try:
                post_dt = datetime.strptime(post_date[:10], "%Y-%m-%d")

                if start_date:
                    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
                    if post_dt < start_dt:
                        continue

                if end_date:
                    end_dt = datetime.strptime(end_date, "%Y-%m-%d")
                    if post_dt > end_dt:
                        continue

            except:
                continue

        views = p.get("views", 0)
        comments = p.get("comment_count", 0)
        interactions = p.get("interaction_count", 0)

        total_views += views
        total_comments += comments
        total_interactions += interactions

        filtered_posts.append({
            "date": post_date,
            "message": (p.get("message") or ""),
            "views": views,
            "likes": interactions,
            "comments": comments
        })

    stats = {
        "vues": total_views,
        "comments": total_comments,
        "interactions": total_interactions,
        "posts": len(filtered_posts)
    }


    contenus_ia = Contenu.query.filter_by(auteur_id=current_user.id).all()

    return render_template(
        "imprimer_rapport.html",
        posts=filtered_posts,
        stats=stats,
        start_date=start_date,
        end_date=end_date,
        contenus=contenus_ia
    )


# 🔥 pagination
def add_page_number(canvas, doc):
    page_num = canvas.getPageNumber()
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(550, 15, f"Page {page_num}")


from flask import request, make_response
from flask_login import login_required
from playwright.sync_api import sync_playwright

@main.route('/export-facebook-pdf')
@login_required
def export_facebook_pdf():

    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')


    url = request.host_url + "rapports/print?export=1"

    params = []
    if start_date:
        params.append(f"start_date={start_date}")
    if end_date:
        params.append(f"end_date={end_date}")

    if params:
        url += "&" + "&".join(params)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        context = browser.new_context(
            viewport={"width": 1280, "height": 720}
        )

        page = context.new_page()

        # 🔐 conserver session Flask
        for name, value in request.cookies.items():
            context.add_cookies([{
                "name": name,
                "value": value,
                "domain": request.host.split(":")[0],
                "path": "/"
            }])

        # 🔥 charger page
        page.goto(url, wait_until="networkidle")

        # ⏳ attendre rendu (charts + DOM)
        page.wait_for_timeout(4000)

        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(1000)

        # 📄 génération PDF
        pdf_bytes = page.pdf(
            format="A4",
            print_background=True,
            scale=0.9,
            margin={
                "top": "10mm",
                "bottom": "10mm",
                "left": "10mm",
                "right": "10mm"
            }
        )

        browser.close()

    response = make_response(pdf_bytes)
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = "attachment; filename=rapport_facebook.pdf"

    return response