"""
app.py — Flask Application Factory
=====================================
Creates and configures the Flask app.
All extensions imported from extensions.py — zero circular imports.
"""

from flask import Flask
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from the project-local .env file explicitly.
load_dotenv(Path(__file__).with_name(".env"))


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def create_app():
    app = Flask(__name__)

    # ── Config ────────────────────────────────────────────────────────────────
    app.config.update(
        SECRET_KEY               = os.environ.get("SECRET_KEY", "change-me-in-production-32chars!"),
        SQLALCHEMY_DATABASE_URI  = os.environ.get("DATABASE_URL", "sqlite:///expenseiq.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS = False,
        JWT_SECRET_KEY           = os.environ.get("JWT_SECRET_KEY", "jwt-secret-change-me!"),
        JWT_ACCESS_TOKEN_EXPIRES = False,

        # Flask-Mail (configure SMTP to enable real emails; default: console output)
        MAIL_SERVER              = os.environ.get("MAIL_SERVER", "smtp.gmail.com"),
        MAIL_PORT                = int(os.environ.get("MAIL_PORT", 587)),
        MAIL_USE_TLS             = _env_bool("MAIL_USE_TLS", True),
        MAIL_USE_SSL             = _env_bool("MAIL_USE_SSL", False),
        EMAIL_CREDENTIALS_KEY    = os.environ.get("EMAIL_CREDENTIALS_KEY", ""),
        BASE_URL                 = (os.environ.get("BASE_URL") or "").strip(),
        APP_BASE_URL             = (os.environ.get("APP_BASE_URL") or "").strip(),
        RESET_PASSWORD_BASE_URL  = (os.environ.get("RESET_PASSWORD_BASE_URL") or "").strip(),
    )

    # ── Extensions ────────────────────────────────────────────────────────────
    from extensions import db, login_manager, bcrypt, jwt, mail
    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)

    login_manager.login_view         = "auth.login"
    login_manager.login_message      = "Please log in to access this page."
    login_manager.login_message_category = "warning"

    # ── Blueprints ────────────────────────────────────────────────────────────
    from routes.auth      import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.expenses  import expenses_bp
    from routes.income    import income_bp
    from routes.budgets   import budgets_bp
    from routes.reports   import reports_bp
    from routes.api       import api_bp
    from routes.ocr       import ocr_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(income_bp)
    app.register_blueprint(budgets_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(ocr_bp)
    
    # ── Template helpers ──────────────────────────────────────────────────────
    from utils.helpers import register_helpers
    register_helpers(app)

    # ── DB init + seed ────────────────────────────────────────────────────────
    with app.app_context():
        db.create_all()
        # Ensure new columns exist 
        from sqlalchemy import text
        try:
            db.session.execute(text("ALTER TABLE expenses ADD COLUMN bill_image VARCHAR(500)"))
            db.session.commit()
        except:
            db.session.rollback()
        try:
            db.session.execute(text("ALTER TABLE expenses ADD COLUMN extracted_text TEXT"))
            db.session.commit()
        except:
            db.session.rollback()
        for statement in [
            "ALTER TABLE users ADD COLUMN app_password_encrypted TEXT",
            "ALTER TABLE expenses ADD COLUMN is_deleted BOOLEAN DEFAULT 0",
            "ALTER TABLE expenses ADD COLUMN deleted_at DATETIME",
            "ALTER TABLE expenses ADD COLUMN created_at DATETIME",
            "ALTER TABLE expenses ADD COLUMN updated_at DATETIME",
            "ALTER TABLE incomes ADD COLUMN is_deleted BOOLEAN DEFAULT 0",
            "ALTER TABLE incomes ADD COLUMN deleted_at DATETIME",
            "ALTER TABLE incomes ADD COLUMN created_at DATETIME",
            "ALTER TABLE incomes ADD COLUMN updated_at DATETIME",
            "ALTER TABLE budgets ADD COLUMN is_deleted BOOLEAN DEFAULT 0",
            "ALTER TABLE budgets ADD COLUMN deleted_at DATETIME",
            "ALTER TABLE budgets ADD COLUMN created_at DATETIME",
            "ALTER TABLE budgets ADD COLUMN updated_at DATETIME",
        ]:
            try:
                db.session.execute(text(statement))
                db.session.commit()
            except:
                db.session.rollback()
        try:
            db.session.execute(text(
                "UPDATE budgets "
                "SET created_at = year || '-' || printf('%02d', month) || '-01 00:00:00' "
                "WHERE created_at IS NULL"
            ))
            db.session.commit()
        except:
            db.session.rollback()
        try:
            db.session.execute(text(
                "UPDATE expenses "
                "SET created_at = COALESCE(created_at, CURRENT_TIMESTAMP), "
                "updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP) "
                "WHERE created_at IS NULL OR updated_at IS NULL"
            ))
            db.session.commit()
        except:
            db.session.rollback()
        try:
            db.session.execute(text(
                "UPDATE incomes "
                "SET created_at = COALESCE(created_at, CURRENT_TIMESTAMP), "
                "updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP) "
                "WHERE created_at IS NULL OR updated_at IS NULL"
            ))
            db.session.commit()
        except:
            db.session.rollback()
        try:
            db.session.execute(text(
                "UPDATE budgets "
                "SET updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP) "
                "WHERE updated_at IS NULL"
            ))
            db.session.commit()
        except:
            db.session.rollback()
            
        from utils.seed import seed_sample_data
        seed_sample_data()

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host='0.0.0.0', debug=True, port=5000)
