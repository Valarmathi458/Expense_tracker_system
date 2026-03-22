"""
routes/auth.py - Authentication
===============================
Routes:
  GET/POST /register        - new account
  GET/POST /login           - sign in (also handles / root)
  GET      /logout          - end session
  GET/POST /forgot-password - request reset email
  GET/POST /reset-password/<token> - set new password
  GET/POST /settings        - user preferences
"""

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    current_app,
    has_request_context,
)
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db, bcrypt
from models import (
    User,
    Category,
    PasswordResetToken,
    CURRENCIES,
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
)
from utils.categories import filtered_default_categories, hidden_default_names
from datetime import datetime, timedelta, timezone
import base64
import hashlib
import secrets
import re
import smtplib
from email.message import EmailMessage
from urllib.parse import urlparse
from cryptography.fernet import Fernet, InvalidToken

auth_bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def _validate_reset_email_address(email):
    if not email:
        return "Email address is required."
    if not EMAIL_RE.match(email):
        return "Invalid email address."
    return None


def _normalize_app_password(raw_password):
    # Gmail app passwords are often pasted with spaces; remove them before auth.
    return (raw_password or "").strip().replace(" ", "")


def _validate_mail_transport_config():
    cfg = current_app.config
    server = (cfg.get("MAIL_SERVER") or "").strip()
    port = cfg.get("MAIL_PORT")
    use_tls = bool(cfg.get("MAIL_USE_TLS"))
    use_ssl = bool(cfg.get("MAIL_USE_SSL"))

    if not server:
        return "Email service configuration error: MAIL_SERVER is not configured."
    if not port:
        return "Email service configuration error: MAIL_PORT is not configured."
    if use_tls and use_ssl:
        return "Email service configuration error: enable only one of MAIL_USE_TLS or MAIL_USE_SSL."
    return None


def _mail_transport():
    cfg = current_app.config
    return {
        "server": (cfg.get("MAIL_SERVER") or "smtp.gmail.com").strip(),
        "port": int(cfg.get("MAIL_PORT") or 587),
        "use_tls": bool(cfg.get("MAIL_USE_TLS")),
        "use_ssl": bool(cfg.get("MAIL_USE_SSL")),
    }


def _credentials_fernet():
    configured_key = (current_app.config.get("EMAIL_CREDENTIALS_KEY") or "").strip()
    if configured_key:
        key_bytes = configured_key.encode("utf-8")
    else:
        secret = (current_app.config.get("SECRET_KEY") or "").encode("utf-8")
        digest = hashlib.sha256(secret).digest()
        key_bytes = base64.urlsafe_b64encode(digest)
    return Fernet(key_bytes)


def _encrypt_app_password(app_password):
    return _credentials_fernet().encrypt(app_password.encode("utf-8")).decode("utf-8")


def _decrypt_app_password(encrypted_value):
    if not encrypted_value:
        return None
    try:
        return _credentials_fernet().decrypt(encrypted_value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError):
        return None


def _smtp_login_valid(email, app_password):
    config_error = _validate_mail_transport_config()
    if config_error:
        return False, config_error

    transport = _mail_transport()
    normalized_password = _normalize_app_password(app_password)
    try:
        if transport["use_ssl"]:
            with smtplib.SMTP_SSL(transport["server"], transport["port"], timeout=15) as smtp:
                smtp.login(email, normalized_password)
        else:
            with smtplib.SMTP(transport["server"], transport["port"], timeout=15) as smtp:
                smtp.ehlo()
                if transport["use_tls"]:
                    smtp.starttls()
                    smtp.ehlo()
                smtp.login(email, normalized_password)
        return True, None
    except Exception:
        return False, "Invalid email or app password."


def _send_mail_with_user_credentials(user, subject, text_body, html_body):
    app_password = _decrypt_app_password(user.app_password_encrypted)
    if not app_password:
        return False, "Email service configuration error: app password is missing or invalid for this account."

    transport = _mail_transport()
    normalized_password = _normalize_app_password(app_password)
    sender_email = (user.email or "").strip().lower()
    try:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = sender_email
        message["To"] = sender_email
        message.set_content(text_body)
        message.add_alternative(html_body, subtype="html")

        if transport["use_ssl"]:
            with smtplib.SMTP_SSL(transport["server"], transport["port"], timeout=20) as smtp:
                smtp.login(sender_email, normalized_password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(transport["server"], transport["port"], timeout=20) as smtp:
                smtp.ehlo()
                if transport["use_tls"]:
                    smtp.starttls()
                    smtp.ehlo()
                smtp.login(sender_email, normalized_password)
                smtp.send_message(message)

        return True, None
    except Exception as e:
        return False, f"Email delivery failed: {e}"


def _build_external_url(endpoint, prefer_request_host=False, **values):
    path = url_for(endpoint, **values)
    base_url = _resolve_public_base_url(prefer_request_host=prefer_request_host)
    if base_url:
        return f"{base_url}{path}"
    return url_for(endpoint, _external=True, **values)


def _build_reset_url(token, prefer_request_host=False):
    reset_ui_base = _sanitize_public_base_url(current_app.config.get("RESET_PASSWORD_BASE_URL"))
    if reset_ui_base and not prefer_request_host:
        return f"{reset_ui_base}/reset-password/{token}"
    return _build_external_url("auth.reset_password", token=token, prefer_request_host=prefer_request_host)


def _sanitize_public_base_url(raw_base):
    base = (raw_base or "").strip().rstrip("/")
    if not base:
        return None
    parsed = urlparse(base)
    if parsed.scheme in {"http", "https"}:
        if (parsed.hostname or "").lower() in LOOPBACK_HOSTS:
            return None
    return base


def _resolve_public_base_url(prefer_request_host=False):
    if prefer_request_host and has_request_context():
        request_base = _sanitize_public_base_url(request.url_root)
        if request_base:
            return request_base

    for key in ("BASE_URL", "APP_BASE_URL"):
        normalized = _sanitize_public_base_url(current_app.config.get(key))
        if normalized:
            return normalized

    if has_request_context():
        request_base = _sanitize_public_base_url(request.url_root)
        if request_base:
            return request_base

    return None


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        app_password = _normalize_app_password(request.form.get("app_password", ""))
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not all([username, email, app_password, password, confirm]):
            flash("All fields are required.", "danger")
            return render_template("auth/register.html")

        if not EMAIL_RE.match(email):
            flash("Invalid email address.", "danger")
            return render_template("auth/register.html")

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("auth/register.html")

        if User.query.filter_by(email=email).first():
            flash("Email already registered. Try logging in.", "danger")
            return render_template("auth/register.html")

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return render_template("auth/register.html")

        login_ok, login_error = _smtp_login_valid(email, app_password)
        if not login_ok:
            flash(login_error or "Invalid email or app password.", "danger")
            return render_template("auth/register.html")

        user = User(
            username=username,
            email=email,
            app_password_encrypted=_encrypt_app_password(app_password),
            password_hash=bcrypt.generate_password_hash(password).decode("utf-8"),
        )
        db.session.add(user)
        db.session.commit()
        flash("Account created! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/", methods=["GET", "POST"])
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()
        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            nxt = request.args.get("next")
            return redirect(nxt or url_for("dashboard.index"))
        flash("Invalid email or password.", "danger")

    return render_template("auth/login.html")


def send_password_reset_email(user, prefer_request_host=False):
    """Internal helper to generate token and send reset email."""
    config_error = _validate_mail_transport_config()
    if config_error:
        current_app.logger.error("Password reset email configuration error for %s: %s", user.email, config_error)
        return False, config_error

    PasswordResetToken.query.filter_by(user_id=user.id, used=False).update({"used": True})
    db.session.commit()

    token_str = secrets.token_urlsafe(48)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    token = PasswordResetToken(user_id=user.id, token=token_str, expires_at=expires_at)
    db.session.add(token)
    db.session.commit()

    reset_url = _build_reset_url(token_str, prefer_request_host=prefer_request_host)

    try:
        sent, send_error = _send_mail_with_user_credentials(
            user=user,
            subject="ExpenseIQ - Password Reset",
            text_body=(
                f"Hi {user.username},\n\n"
                "Use the link below to reset your password. This link expires in 15 minutes.\n\n"
                f"{reset_url}\n\n"
                "If you didn't request this, you can ignore this email."
            ),
            html_body=f"""
            <div style="font-family:sans-serif;max-width:480px;margin:auto">
              <h2 style="color:#1a1a2e">Reset your password</h2>
              <p>Hi <strong>{user.username}</strong>,</p>
              <p>Click the button below to reset your password. This link expires in <strong>15 minutes</strong>.</p>
              <a href="{reset_url}"
                 style="display:inline-block;padding:12px 28px;background:#6c63ff;color:#fff;
                        border-radius:8px;text-decoration:none;font-weight:600;margin:16px 0">
                Reset Password
              </a>
              <p style="color:#888;font-size:13px">If you didn't request this, just ignore the email.</p>
              <hr style="border:none;border-top:1px solid #eee">
              <p style="color:#aaa;font-size:11px">ExpenseIQ · {reset_url}</p>
            </div>
            """,
        )
        if not sent:
            raise RuntimeError(send_error or "Unable to send email.")
        return True, None
    except Exception as e:
        current_app.logger.exception("Failed to send password reset email to %s", user.email)
        try:
            db.session.delete(token)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return False, f"Email delivery failed: {e}"


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You've been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Generate a reset token and email it to the user."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        email_error = _validate_reset_email_address(email)
        if email_error:
            flash(email_error, "danger")
            return render_template("auth/forgot_password.html")

        user = User.query.filter_by(email=email).first()
        if not user:
            flash("User not found.", "danger")
            return render_template("auth/forgot_password.html")

        sent, error = send_password_reset_email(user)
        if sent:
            flash(f"A reset link has been sent to {user.email}.", "success")
            return redirect(url_for("auth.login"))

        flash(error or "Failed to send reset email.", "danger")
        return render_template("auth/forgot_password.html")

    return render_template("auth/forgot_password.html")


@auth_bp.route("/settings/request-reset", methods=["POST"])
@login_required
def request_settings_reset():
    """Trigger a reset email for the currently logged-in user."""
    sent, error = send_password_reset_email(current_user, prefer_request_host=True)
    if sent:
        flash(f"A password reset link has been sent to {current_user.email}.", "success")
    else:
        flash(error or "Failed to send reset email.", "danger")
    return redirect(url_for("auth.settings"))


@auth_bp.route("/reset-password")
def reset_password_missing_token():
    # Keep reset-link entry points out of any authenticated in-app session.
    if current_user.is_authenticated:
        logout_user()
    flash("Invalid or expired reset link.", "danger")
    return redirect(url_for("auth.forgot_password"))


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """Validate token and allow the user to set a new password."""
    # Reset links must always open the reset form flow, never an active app session.
    if current_user.is_authenticated:
        logout_user()

    token_obj = PasswordResetToken.query.filter_by(token=token).first()
    if token_obj and not token_obj.is_valid():
        token_obj.used = True
        db.session.commit()

    if not token_obj or not token_obj.is_valid():
        flash("Invalid or expired reset link.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("auth/reset_password.html", token=token)

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/reset_password.html", token=token)

        user = token_obj.user
        user.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
        token_obj.used = True
        PasswordResetToken.query.filter_by(user_id=user.id, used=False).update({"used": True})
        db.session.commit()

        flash("Password reset successful", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token)


@auth_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        current_user.currency = "INR"

        if "dark_mode" in request.form:
            current_user.dark_mode = request.form.get("dark_mode") == "on"

        old_password = request.form.get("old_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if new_password:
            if not old_password:
                flash("Current password is required to set a new one.", "danger")
                return redirect(url_for("auth.settings"))

            if not bcrypt.check_password_hash(current_user.password_hash, old_password):
                flash("Incorrect current password.", "danger")
                return redirect(url_for("auth.settings"))

            if len(new_password) < 6:
                flash("New password must be at least 6 characters.", "danger")
                return redirect(url_for("auth.settings"))

            if new_password != confirm_password:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("auth.settings"))

            current_user.password_hash = bcrypt.generate_password_hash(new_password).decode("utf-8")
            flash("Password updated successfully.", "success")

        db.session.commit()
        flash("Settings saved.", "success")
        return redirect(url_for("auth.settings"))

    expense_cats = Category.query.filter_by(user_id=current_user.id, type="expense").all()
    income_cats = Category.query.filter_by(user_id=current_user.id, type="income").all()

    return render_template(
        "auth/settings.html",
        currencies=CURRENCIES,
        expense_categories=expense_cats,
        income_categories=income_cats,
        default_expense_categories=filtered_default_categories(current_user.id, "expense"),
        default_income_categories=filtered_default_categories(current_user.id, "income"),
    )


@auth_bp.route("/settings/categories/add", methods=["POST"])
@login_required
def add_category():
    name = request.form.get("name", "").strip()
    cat_type = request.form.get("type", "expense")

    if not name:
        return {"message": "Category name is required."}, 400

    base_defaults = EXPENSE_CATEGORIES if cat_type == "expense" else INCOME_CATEGORIES
    if name in base_defaults:
        hidden = hidden_default_names(current_user.id, cat_type)
        if name in hidden:
            marker = Category.query.filter_by(
                user_id=current_user.id,
                name=name,
                type=f"{cat_type}_def_hide",
            ).first()
            if marker:
                db.session.delete(marker)
                db.session.commit()
            return {"message": f"Category '{name}' restored successfully.", "default_restored": True, "name": name}
        return {"message": f"Category '{name}' already exists."}, 400

    existing = Category.query.filter_by(user_id=current_user.id, name=name, type=cat_type).first()
    if existing:
        return {"message": f"Category '{name}' already exists."}, 400

    new_cat = Category(user_id=current_user.id, name=name, type=cat_type)
    db.session.add(new_cat)
    db.session.commit()
    return {"message": f"Category '{name}' added successfully.", "id": new_cat.id}


@auth_bp.route("/settings/categories/delete/<int:cat_id>", methods=["POST"])
@login_required
def delete_category(cat_id):
    cat = Category.query.get_or_404(cat_id)
    if cat.user_id != current_user.id:
        return {"message": "Unauthorized action."}, 403

    db.session.delete(cat)
    db.session.commit()
    return {"message": "Category deleted successfully."}


@auth_bp.route("/settings/categories/delete-default", methods=["POST"])
@login_required
def delete_default_category():
    name = request.form.get("name", "").strip()
    cat_type = request.form.get("type", "expense")

    base_defaults = EXPENSE_CATEGORIES if cat_type == "expense" else INCOME_CATEGORIES
    if not name or name not in base_defaults:
        return {"message": "Invalid default category."}, 400

    marker_type = f"{cat_type}_def_hide"
    existing = Category.query.filter_by(user_id=current_user.id, name=name, type=marker_type).first()
    if not existing:
        db.session.add(Category(user_id=current_user.id, name=name, type=marker_type))
        db.session.commit()

    return {"message": "Category deleted successfully."}
