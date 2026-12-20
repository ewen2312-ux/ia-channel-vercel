
import os
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv

from flask import (
    Flask, flash, jsonify, redirect, render_template,
    request, url_for, session
)

from flask_login import (
    LoginManager, UserMixin, current_user,
    login_required, login_user, logout_user
)

from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.secret_key = app.config["SECRET_KEY"]

database_url = os.environ.get("DATABASE_URL", "sqlite:///simple_chanel.db")
# SQLAlchemy doit utiliser le pilote psycopg 3 installé dans requirements.txt.
if database_url.startswith("postgres://"):
    database_url = "postgresql+psycopg://" + database_url[len("postgres://"):]
elif database_url.startswith("postgresql://"):
    database_url = "postgresql+psycopg://" + database_url[len("postgresql://"):]
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"
app.config["WTF_CSRF_TIME_LIMIT"] = 3600



if not app.config["SECRET_KEY"]:
    raise RuntimeError("Définis FLASK_SECRET_KEY dans le fichier .env avant de démarrer.")

FERNET_KEY = os.environ.get("FERNET_KEY", "")
if not FERNET_KEY:
    raise RuntimeError("Définis FERNET_KEY dans le fichier .env avant de démarrer.")
try:
    cipher = Fernet(FERNET_KEY.encode())
except Exception as exc:
    raise RuntimeError("FERNET_KEY invalide. Génère-la avec Fernet.generate_key().") from exc

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH", "")
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "contact@example.com")
CONTACT_SNAP = os.environ.get("CONTACT_SNAP", "À configurer")
SITE_NAME = "IA Channel"
TUTORIAL_VIDEO_URL = os.environ.get("TUTORIAL_VIDEO_URL", "").strip()


def get_tutorial_embed_url(value):
    """Convertit les URL YouTube usuelles en URL d'intégration sûre."""
    if not value:
        return ""
    from urllib.parse import urlparse, parse_qs
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    video_id = ""
    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif parsed.path.startswith(("/embed/", "/shorts/")):
            video_id = parsed.path.split("/")[2] if len(parsed.path.split("/")) > 2 else ""
    elif host in {"vimeo.com", "www.vimeo.com"}:
        video_id = parsed.path.strip("/").split("/")[0]
        if video_id.isdigit():
            return f"https://player.vimeo.com/video/{video_id}"
    if video_id and all(ch.isalnum() or ch in "_-" for ch in video_id):
        return f"https://www.youtube-nocookie.com/embed/{video_id}"
    return ""

db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "admin_login"
login_manager.login_message = "Connecte-toi pour accéder à l'administration."

class License(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    api_key_encrypted = db.Column(db.LargeBinary, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default="active")
    note = db.Column(db.String(120), nullable=True)

    @property
    def effective_status(self):
        if self.status == "suspended":
            return "suspended"
        expiry = self.expires_at
        # SQLite peut restituer un datetime sans fuseau horaire.
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            return "expired"
        return "active"

class AdminUser(UserMixin):
    id = "admin"

@login_manager.user_loader
def load_user(user_id):
    return AdminUser() if user_id == "admin" else None

def admin_password_ok(password):
    return bool(ADMIN_PASSWORD_HASH) and check_password_hash(ADMIN_PASSWORD_HASH, password)

def make_code():
    return "SC-" + secrets.token_hex(2).upper() + "-" + secrets.token_hex(2).upper()

def encrypt_api_key(value):
    return cipher.encrypt(value.strip().encode("utf-8"))

def decrypt_api_key(license_obj):
    try:
        return cipher.decrypt(license_obj.api_key_encrypted).decode("utf-8")
    except InvalidToken:
        app.logger.error("Impossible de déchiffrer la clé API de la licence %s", license_obj.id)
        raise

@app.context_processor
def inject_site_settings():
    return {"site_name": SITE_NAME, "contact_email": CONTACT_EMAIL, "contact_snap": CONTACT_SNAP}

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/tarifs")
def pricing():
    return render_template("pricing.html")

@app.get("/contact")
def contact():
    return render_template("contact.html")

@app.before_request
def verifier_acceptation():
    if request.endpoint in ("accept_rules", "static"):
        return

    if not session.get("rules_accepted"):
        return redirect(url_for("accept_rules"))


@app.route("/accepter-regles", methods=["GET", "POST"])
def accept_rules():
    if request.method == "POST":
        if request.form.get("accept_rules") == "yes":
            session["rules_accepted"] = True
            return redirect(url_for("home"))

    return render_template("accept_rules.html")

@app.route("/responsabilite")
def responsabilite():
    return render_template("responsabilite.html")

@app.get("/tutoriel")
def tutorial():
    return render_template("tutorial.html", tutorial_embed_url=get_tutorial_embed_url(TUTORIAL_VIDEO_URL))

@app.route("/verifier", methods=["GET", "POST"])
def verify_license():
    result = None
    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        if len(code) > 32:
            result = {"status": "invalid"}
        else:
            license_obj = License.query.filter_by(code=code).first()
            if not license_obj:
                result = {"status": "invalid"}
            else:
                status = license_obj.effective_status
                expiry = license_obj.expires_at
                if expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=timezone.utc)
                remaining = max(0, int((expiry - datetime.now(timezone.utc)).total_seconds()))
                result = {
                    "status": status,
                    "days": remaining // 86400,
                    "hours": (remaining % 86400) // 3600,
                    "expires": license_obj.expires_at.strftime("%d/%m/%Y à %H:%M UTC"),
                }
    return render_template("verify.html", result=result)

@app.post("/api/license/check")
@csrf.exempt
def api_license_check():
    data = request.get_json(silent=True) or {}
    code = str(data.get("code", "")).strip().upper()
    if not code or len(code) > 32:
        return jsonify({"valid": False, "reason": "invalid"}), 400
    license_obj = License.query.filter_by(code=code).first()
    if not license_obj:
        return jsonify({"valid": False, "reason": "invalid"}), 404
    status = license_obj.effective_status
    if status != "active":
        return jsonify({"valid": False, "reason": status}), 403
    return jsonify({"valid": True, "expires_at": license_obj.expires_at.isoformat()})

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if current_user.is_authenticated:
        return redirect(url_for("admin_dashboard"))
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if secrets.compare_digest(username, ADMIN_USERNAME) and admin_password_ok(password):
            login_user(AdminUser())
            return redirect(url_for("admin_dashboard"))
        error = "Identifiants incorrects."
    return render_template("admin_login.html", error=error)

@app.get("/admin/logout")
@login_required
def admin_logout():
    logout_user()
    flash("Tu es déconnecté.", "success")
    return redirect(url_for("home"))

@app.get("/admin")
@login_required
def admin_dashboard():
    search = request.args.get("q", "").strip().upper()
    query = License.query
    if search:
        query = query.filter(License.code.contains(search))
    licenses = query.order_by(License.created_at.desc()).all()
    counts = {
        "total": License.query.count(),
        "active": sum(1 for item in License.query.all() if item.effective_status == "active"),
        "expired": sum(1 for item in License.query.all() if item.effective_status == "expired"),
        "suspended": License.query.filter_by(status="suspended").count(),
    }
    return render_template("admin_dashboard.html", licenses=licenses, counts=counts, search=search, decrypt_api_key=decrypt_api_key)

@app.post("/admin/licenses/create")
@login_required
def create_license():
    api_key = request.form.get("api_key", "").strip()
    try:
        months = int(request.form.get("months", "1"))
    except ValueError:
        months = -1
    note = request.form.get("note", "").strip()[:120]
    if not api_key.startswith("sk-or-") or len(api_key) < 20:
        flash("La clé ne ressemble pas à une clé OpenRouter valide. Vérifie-la.", "error")
    elif months not in (1, 3, 6, 12, 0):
        flash("Choisis une durée autorisée : 1, 3, 6, 12 mois ou à vie.", "error")
    else:
        code = make_code()
        while License.query.filter_by(code=code).first():
            code = make_code()
        now = datetime.now(timezone.utc)
        expiry = now + (timedelta(days=36500) if months == 0 else timedelta(days=30 * months))
        item = License(code=code, api_key_encrypted=encrypt_api_key(api_key),
                       created_at=now, expires_at=expiry, status="active", note=note or None)
        db.session.add(item)
        db.session.commit()
        flash(f"Licence créée : {code}. La clé API est consultable dans le tableau administrateur.", "success")
    return redirect(url_for("admin_dashboard"))

@app.post("/admin/licenses/<int:license_id>/extend")
@login_required
def extend_license(license_id):
    item = db.get_or_404(License, license_id)
    try:
        months = int(request.form.get("months", "1"))
    except ValueError:
        months = 0
    if months not in (1, 3, 6, 12):
        flash("Durée invalide.", "error")
    else:
        now = datetime.now(timezone.utc)
        current_expiry = item.expires_at
        if current_expiry.tzinfo is None:
            current_expiry = current_expiry.replace(tzinfo=timezone.utc)
        base = current_expiry if current_expiry > now else now
        item.expires_at = base + timedelta(days=30 * months)
        item.status = "active"
        db.session.commit()
        flash(f"La licence {item.code} a été prolongée.", "success")
    return redirect(url_for("admin_dashboard"))

@app.post("/admin/licenses/<int:license_id>/toggle")
@login_required
def toggle_license(license_id):
    item = db.get_or_404(License, license_id)
    item.status = "active" if item.status == "suspended" else "suspended"
    db.session.commit()
    flash(f"Statut mis à jour pour {item.code}.", "success")
    return redirect(url_for("admin_dashboard"))

@app.post("/admin/licenses/<int:license_id>/delete")
@login_required
def delete_license(license_id):
    item = db.get_or_404(License, license_id)
    db.session.delete(item)
    db.session.commit()
    flash("Licence supprimée.", "success")
    return redirect(url_for("admin_dashboard"))

@app.cli.command("init-db")
def init_db_command():
    db.create_all()
    print("Base de données initialisée.")

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(host="127.0.0.1", port=5000, debug=False)

