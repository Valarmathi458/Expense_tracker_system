"""
models.py — SQLAlchemy ORM Models
===================================
All models import db from extensions.py (NOT from app.py) to
avoid the circular-import / SQLAlchemy RuntimeError.

Tables:
  users         — auth & profile
  expenses      — expense transactions
  incomes       — income transactions
  budgets       — per-category monthly limits
  notifications — in-app alerts
  password_reset_tokens — forgot-password tokens
"""

from extensions import db, login_manager
from flask_login import UserMixin
from datetime import datetime, timezone


# ── User loader (Flask-Login) ─────────────────────────────────────────────────
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ── Constants ─────────────────────────────────────────────────────────────────
EXPENSE_CATEGORIES = [
    "Food", "Travel", "Bills", "Shopping",
    "Entertainment", "Health", "Education", "Other"
]

INCOME_CATEGORIES = [
    "Salary", "Freelance", "Investment", "Gift", "Other"
]

CURRENCIES = ["INR"]


# ── USER ──────────────────────────────────────────────────────────────────────
class User(db.Model, UserMixin):
    """Stores user credentials and preferences."""
    __tablename__ = "users"

    id          = db.Column(db.Integer, primary_key=True)
    username    = db.Column(db.String(80),  unique=True, nullable=False)
    email       = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    app_password_encrypted = db.Column(db.Text, nullable=True)
    dark_mode   = db.Column(db.Boolean, default=False)
    currency    = db.Column(db.String(10), default="INR")
    created_at  = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships — cascade deletes child records when user is deleted
    expenses      = db.relationship("Expense",      backref="user", lazy=True, cascade="all, delete-orphan")
    incomes       = db.relationship("Income",       backref="user", lazy=True, cascade="all, delete-orphan")
    budgets       = db.relationship("Budget",       backref="user", lazy=True, cascade="all, delete-orphan")
    notifications = db.relationship("Notification", backref="user", lazy=True, cascade="all, delete-orphan")
    reset_tokens  = db.relationship("PasswordResetToken", backref="user", lazy=True, cascade="all, delete-orphan")
    categories    = db.relationship("Category",     backref="user", lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User {self.username}>"


# ── CATEGORY ──────────────────────────────────────────────────────────────────
class Category(db.Model):
    """Custom categories for income/expenses."""
    __tablename__ = "categories"

    id      = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name    = db.Column(db.String(50), nullable=False)
    type    = db.Column(db.String(20), nullable=False) # 'income' or 'expense'

    def to_dict(self):
        return {"id": self.id, "name": self.name, "type": self.type}


# ── EXPENSE ───────────────────────────────────────────────────────────────────
class Expense(db.Model):
    """One expense transaction."""
    __tablename__ = "expenses"

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title        = db.Column(db.String(200), nullable=False)
    amount       = db.Column(db.Float, nullable=False)
    category     = db.Column(db.String(50), nullable=False, default="Other")
    date         = db.Column(db.Date, nullable=False, default=lambda: datetime.now(timezone.utc).date())
    system_date  = db.Column(db.Date, nullable=False, default=lambda: datetime.now(timezone.utc).date())
    note         = db.Column(db.Text, default="")
    bill_image   = db.Column(db.String(500), nullable=True)
    extracted_text = db.Column(db.Text, nullable=True)
    is_recurring = db.Column(db.Boolean, default=False)
    is_deleted   = db.Column(db.Boolean, default=False, nullable=False)
    deleted_at   = db.Column(db.DateTime, nullable=True)
    created_at   = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at   = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id, "title": self.title, "amount": self.amount,
            "category": self.category, "date": self.date.strftime("%Y-%m-%d"),
            "note": self.note, "is_recurring": self.is_recurring,
            "bill_image": self.bill_image, "extracted_text": self.extracted_text,
        }


# ── INCOME ────────────────────────────────────────────────────────────────────
class Income(db.Model):
    """One income transaction."""
    __tablename__ = "incomes"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title      = db.Column(db.String(200), nullable=False)
    amount     = db.Column(db.Float, nullable=False)
    category   = db.Column(db.String(50), nullable=False, default="Salary")
    date       = db.Column(db.Date, nullable=False, default=lambda: datetime.now(timezone.utc).date())
    system_date = db.Column(db.Date, nullable=False, default=lambda: datetime.now(timezone.utc).date())
    note       = db.Column(db.Text, default="")
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)
    deleted_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id, "title": self.title, "amount": self.amount,
            "category": self.category, "date": self.date.strftime("%Y-%m-%d"), "note": self.note,
        }


# ── BUDGET ────────────────────────────────────────────────────────────────────
class Budget(db.Model):
    """Monthly spending limit for one category."""
    __tablename__ = "budgets"

    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    category      = db.Column(db.String(50), nullable=False)
    monthly_limit = db.Column(db.Float, nullable=False)
    month         = db.Column(db.Integer, nullable=False)   # 1–12
    year          = db.Column(db.Integer, nullable=False)
    is_deleted    = db.Column(db.Boolean, default=False, nullable=False)
    deleted_at    = db.Column(db.DateTime, nullable=True)
    created_at    = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at    = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id, "category": self.category,
            "monthly_limit": self.monthly_limit, "month": self.month, "year": self.year,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M") if self.created_at else None,
            "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M") if self.updated_at else None,
        }


# ── NOTIFICATION ──────────────────────────────────────────────────────────────
class Notification(db.Model):
    """In-app alert (budget warning, etc.)."""
    __tablename__ = "notifications"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message    = db.Column(db.String(500), nullable=False)
    type       = db.Column(db.String(50), default="info")   # info | warning | danger
    is_read    = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id, "message": self.message, "type": self.type,
            "is_read": self.is_read, "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }


# ── PASSWORD RESET TOKEN ──────────────────────────────────────────────────────
class PasswordResetToken(db.Model):
    """One-time token for forgot-password flow."""
    __tablename__ = "password_reset_tokens"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    token      = db.Column(db.String(256), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used       = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def is_valid(self):
        expires_at = self.expires_at
        if expires_at is None:
            return False

        # SQLite commonly returns naive datetimes even when UTC values were stored.
        # Normalize them to UTC before comparing so reset links don't fail validation.
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        return not self.used and expires_at > datetime.now(timezone.utc)
