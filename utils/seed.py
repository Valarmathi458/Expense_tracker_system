"""
utils/seed.py — Sample Data Seeder
=====================================
Creates demo@example.com / demo1234 with 3 months of realistic data.
Safe to call on every startup — exits immediately if demo user exists.
"""

from extensions import db, bcrypt
from models import User, Expense, Income, Budget
from datetime import date, timedelta
import random


def seed_sample_data():
    if User.query.filter_by(email="demo@example.com").first():
        return

    pw   = bcrypt.generate_password_hash("demo1234").decode("utf-8")
    user = User(username="Demo User", email="demo@example.com", password_hash=pw)
    db.session.add(user)
    db.session.flush()

    today = date.today()

    # ── Expenses ──────────────────────────────────────────────────────────────
    sample = [
        ("Grocery run",         "Food",          85.50),
        ("Coffee shop",         "Food",          12.00),
        ("Restaurant dinner",   "Food",          64.00),
        ("Lunch delivery",      "Food",          18.75),
        ("Supermarket",         "Food",         102.30),
        ("Electricity bill",    "Bills",        110.00),
        ("Internet plan",       "Bills",         49.99),
        ("Phone bill",          "Bills",         45.00),
        ("Water bill",          "Bills",         30.00),
        ("Uber ride",           "Travel",        22.50),
        ("Gas station",         "Travel",        55.00),
        ("Flight tickets",      "Travel",       320.00),
        ("Hotel stay",          "Travel",       180.00),
        ("Clothing store",      "Shopping",      95.00),
        ("Amazon order",        "Shopping",      47.80),
        ("Electronics",         "Shopping",     220.00),
        ("Netflix",             "Entertainment", 15.99),
        ("Cinema",              "Entertainment", 28.00),
        ("Spotify",             "Entertainment",  9.99),
        ("Concert tickets",     "Entertainment", 75.00),
        ("Pharmacy",            "Health",        34.50),
        ("Gym membership",      "Health",        40.00),
        ("Doctor visit",        "Health",        80.00),
    ]

    for title, cat, amount in sample:
        days_ago = random.randint(0, 89)
        db.session.add(Expense(
            user_id=user.id, title=title, amount=amount,
            category=cat, date=today - timedelta(days=days_ago),
            note=f"Sample: {title}",
        ))

    # ── Income ────────────────────────────────────────────────────────────────
    for i in range(3):
        d = today.replace(day=1) - timedelta(days=i * 30)
        db.session.add(Income(
            user_id=user.id, title="Monthly Salary", amount=3500.00,
            category="Salary", date=d, note="Regular salary",
        ))
    db.session.add(Income(
        user_id=user.id, title="Freelance Project", amount=850.00,
        category="Freelance", date=today - timedelta(days=15), note="Web project",
    ))

    # ── Budgets (current month) ───────────────────────────────────────────────
    for cat, lim in [("Food", 400), ("Bills", 300), ("Travel", 200),
                     ("Shopping", 250), ("Entertainment", 100), ("Health", 150)]:
        db.session.add(Budget(
            user_id=user.id, category=cat, monthly_limit=lim,
            month=today.month, year=today.year,
        ))

    db.session.commit()
    # ASCII-only: avoid Windows cp1252 UnicodeEncodeError on some consoles.
    print("Demo data seeded -> demo@example.com / demo1234")
